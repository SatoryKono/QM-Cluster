"""Parse R syntax with a pinned Tree-sitter grammar. Only the C compiler runs."""

import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile


class Node(C.Structure):
    _fields_ = [("context", C.c_uint32 * 4), ("id", C.c_void_p), ("tree", C.c_void_p)]


def build(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    assets = Path(__file__).parent / "third_party"
    manifest = json.loads((assets / "manifest.json").read_text(encoding="utf-8"))
    suffix = ".dll" if os.name == "nt" else ".so"
    lib = directory / ("qm_r_parser" + suffix)
    key = hashlib.sha256((assets / "manifest.json").read_bytes()).hexdigest()[:16]
    lib = lib.with_name(lib.stem + "-" + key + lib.suffix)
    if lib.is_file():
        return lib.resolve()
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp)
        with tarfile.open(assets / "tree-sitter-r-sources.tar.gz") as archive:
            for project, path, sha, size in manifest:
                if Path(path).is_absolute() or ".." in Path(path).parts:
                    raise ValueError(path)
                name = project + "/" + path
                data = archive.extractfile(name).read()
                digest = hashlib.sha1(
                    b"blob " + str(len(data)).encode() + b"\0" + data
                ).hexdigest()
                if digest != sha or len(data) != size:
                    raise ValueError("Bad source hash: " + name)
                out = source / name
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(data)
        engine = source / "engine/lib"
        grammar = source / "grammar/src"
        subprocess.run(
            [
                os.environ.get("CC", "cc"),
                "-std=gnu11",
                "-shared",
                "-fPIC",
                "-O1",
                "-I" + str(engine / "include"),
                "-I" + str(engine / "src"),
                "-I" + str(grammar),
                str(engine / "src/lib.c"),
                str(grammar / "parser.c"),
                str(grammar / "scanner.c"),
                "-o",
                str(lib.resolve()),
            ],
            check=True,
        )
    return lib.resolve()


class Parser:
    def __init__(self, library):
        self.lib = C.CDLL(str(library))
        ptr, u = C.c_void_p, C.c_uint32
        signatures = {
            "tree_sitter_r": (ptr, []),
            "ts_parser_new": (ptr, []),
            "ts_parser_set_language": (C.c_bool, [ptr, ptr]),
            "ts_parser_parse_string": (ptr, [ptr, ptr, C.c_char_p, u]),
            "ts_tree_root_node": (Node, [ptr]),
            "ts_node_type": (C.c_char_p, [Node]),
            "ts_node_child_count": (u, [Node]),
            "ts_node_child": (Node, [Node, u]),
            "ts_node_field_name_for_child": (C.c_char_p, [Node, u]),
            "ts_node_is_named": (C.c_bool, [Node]),
            "ts_node_start_byte": (u, [Node]),
            "ts_node_end_byte": (u, [Node]),
            "ts_node_has_error": (C.c_bool, [Node]),
            "ts_tree_delete": (None, [ptr]),
            "ts_parser_delete": (None, [ptr]),
        }
        for name, (res, args) in signatures.items():
            f = getattr(self.lib, name)
            f.argtypes = args
            f.restype = res

    def parse(self, text):
        lib = self.lib
        raw = text.encode()
        p = lib.ts_parser_new()
        try:
            if not lib.ts_parser_set_language(p, lib.tree_sitter_r()):
                raise ValueError("ABI mismatch")
            tree = lib.ts_parser_parse_string(p, None, raw, len(raw))
            try:
                root = lib.ts_tree_root_node(tree)
                if lib.ts_node_has_error(root):
                    raise SyntaxError("Invalid R syntax")

                def walk(n):
                    begin, end = lib.ts_node_start_byte(n), lib.ts_node_end_byte(n)
                    out = {
                        "type": lib.ts_node_type(n).decode(),
                        "line": raw.count(b"\n", 0, begin) + 1,
                        "text": raw[begin:end].decode(),
                        "children": [],
                    }
                    for i in range(lib.ts_node_child_count(n)):
                        ch = lib.ts_node_child(n, i)
                        field = lib.ts_node_field_name_for_child(n, i)
                        if lib.ts_node_is_named(ch) or field:
                            v = walk(ch)
                            v["field"] = field.decode() if field else None
                            out["children"].append(v)
                    return out

                return walk(root)
            finally:
                lib.ts_tree_delete(tree)
        finally:
            lib.ts_parser_delete(p)
