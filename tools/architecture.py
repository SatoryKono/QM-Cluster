"""Read-only architecture inventory. Reports on a snapshot, or on Git-tracked files."""

import argparse, ast, csv, datetime, json, re, subprocess
from collections import defaultdict
from pathlib import Path
from r_tree import Parser, build
from naming import check_naming

HERE = Path(__file__).resolve().parents[1]
LAYERS = ("domain", "application", "infrastructure", "composition", "interfaces")
PYROOT = "src/python/qm_cluster/"
RROOT = "src/R/qm_cluster/R/"
ROOTS = (
    "src/python/pyproject.toml",
    "src/python/qm_cluster/__init__.py",
    "src/R/qm_cluster/DESCRIPTION",
    "src/R/qm_cluster/NAMESPACE",
)
SNAKE = re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$")


def records(p):
    with Path(p).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def layer_map():
    rows = records(HERE / "config/architecture/layer_matrix.csv")
    return {r["from"]: {k for k in LAYERS if r[k] == "1"} for r in rows}


def tracked(root):
    if (root / ".git").exists():
        data = subprocess.check_output(["git", "-C", str(root), "ls-files", "-z"])
        return sorted(p.decode() for p in data.split(b"\0") if p)
    return sorted(
        p.relative_to(root).as_posix()
        for p in root.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    )


def field(n, k):
    return next((x for x in n["children"] if x.get("field") == k), {})


def walk(n):
    yield n
    for ch in n["children"]:
        yield from walk(ch)


def audit(root, parser):
    paths = tracked(root)
    issues = []
    raw_edges = []
    inventory = []
    metadata = {}

    def add(code, path, line, detail):
        entry = {"code": code, "path": path, "line": line, "detail": detail}
        if entry not in issues:
            issues.append(entry)

    for p in ROOTS:
        if p not in paths:
            add("MISSING", p, 0, "Обязательный путь целевой структуры отсутствует")
    seen = {}
    for p in paths:
        if p.casefold() in seen:
            add("CASE", p, 0, "Коллизия с " + seen[p.casefold()])
        seen[p.casefold()] = p
        for target in (
            "src/python/qm_cluster/",
            "src/R/qm_cluster/",
            "src/R/qm_cluster/R/",
        ):
            if p.casefold().startswith(target.casefold()) and not p.startswith(target):
                add("CASE", p, 0, "Требуется регистр " + target)
        if p.startswith("src/") and (
            p.endswith(".py")
            and not p.startswith(PYROOT)
            or p.lower().endswith(".r")
            and not (p.startswith(RROOT) or p.startswith("src/R/qm_cluster/tests/"))
        ):
            add("LAYOUT", p, 0, "Рабочий исходник вне разрешённого пути")
        if p.endswith((".py", ".R", ".r")) and "/" not in p and p != "brsccp_parser.py":
            add("LAYOUT", p, 0, "Дополнительная корневая реализация")
    modules = {}
    py = {}
    r_trees = {}  # R syntax trees indexed by path
    for p in paths:
        if p == "brsccp_parser.py" or p.startswith(PYROOT) and p.endswith(".py"):
            try:
                n = ast.parse((root / p).read_text(encoding="utf-8"), filename=p)
            except (SyntaxError, UnicodeError) as e:
                add("SYNTAX", p, getattr(e, "lineno", 0), str(e))
                continue
            funcs = [
                {"name": s.name, "line": s.lineno}
                for s in n.body
                if isinstance(s, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
            ]
            if p == "brsccp_parser.py":
                metadata["legacy_definitions"] = funcs
                metadata["stdlib_import_roots"] = sorted(
                    {
                        k.name.split(".")[0]
                        for z in n.body
                        if isinstance(z, ast.Import)
                        for k in z.names
                    }
                    | {
                        (z.module or "").split(".")[0]
                        for z in n.body
                        if isinstance(z, ast.ImportFrom)
                    }
                )
                ancillary = [
                    {"name": z.func.attr, "line": z.lineno}
                    for z in ast.walk(n)
                    if isinstance(z, ast.Call)
                    and isinstance(z.func, ast.Attribute)
                    and z.func.attr in ("open", "write_text", "read_text")
                ]
                metadata["legacy_io"] = ancillary
                if len(funcs) > 1 or ancillary:
                    add(
                        "LEGACY",
                        p,
                        funcs[0]["line"] if funcs else 0,
                        "В корневом модуле находятся модели, разбор и файловые операции",
                    )
                continue
            rel = p[len(PYROOT) :]
            mod = "qm_cluster." + rel[:-3].replace("/", ".")
            mod = mod.removesuffix(".__init__")
            lyr = rel.split("/")[0] if "/" in rel else None
            modules[mod] = p
            py[p] = (mod, lyr, n)
            if lyr not in LAYERS and rel not in ("__init__.py", "__main__.py"):
                add("NAME", p, 0, "Модуль без слоя")
            if Path(p).stem not in ("__init__", "__main__") and not SNAKE.fullmatch(
                Path(p).stem
            ):
                add("NAME", p, 0, "Имя файла Python")
            for f in n.body:
                if isinstance(
                    f, (ast.FunctionDef, ast.AsyncFunctionDef)
                ) and not SNAKE.fullmatch(f.name.lstrip("_")):
                    add("NAME", p, f.lineno, f.name)
                if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    for arg in [*f.args.posonlyargs, *f.args.args, *f.args.kwonlyargs]:
                        if not SNAKE.fullmatch(arg.arg.lstrip("_")):
                            add("NAME", p, arg.lineno, arg.arg)
                if isinstance(f, ast.ClassDef) and not re.fullmatch(
                    "[A-Z][A-Za-z0-9]*", f.name
                ):
                    add("NAME", p, f.lineno, f.name)
        elif p.startswith(RROOT) and p.lower().endswith(".r"):
            lyr = Path(p).stem.split("_")[0]
            if (
                not p.endswith(".R")
                or lyr not in LAYERS
                or not SNAKE.fullmatch(Path(p).stem)
            ):
                add("NAME", p, 0, "Имя R-файла должно быть <слой>_<предмет>.R")
            try:
                r_trees[p] = (lyr, parser.parse((root / p).read_text(encoding="utf-8")))
            except (SyntaxError, UnicodeError) as e:
                add("SYNTAX", p, 0, str(e))
    manifest = {p: v[1] for p, v in py.items()} | {p: v[0] for p, v in r_trees.items()}
    matrix = layer_map()

    def edge(p, d, line):
        if p == d:
            return
        raw_edges.append((p, d, line))
        if manifest[p] in matrix and manifest[d] not in matrix[manifest[p]]:
            add("EDGE", p, line, "Прямая связь → " + d)

    for p, (mod, lyr, n) in py.items():
        aliases = {}
        parent = mod if p.endswith("/__init__.py") else mod.rpartition(".")[0]
        for z in ast.walk(n):
            imports = []
            if isinstance(z, ast.Import):
                for a in z.names:
                    imports.append(a.name)
                    aliases[a.asname or a.name.split(".")[0]] = (
                        a.name if a.asname else a.name.split(".")[0]
                    )
            if isinstance(z, ast.ImportFrom):
                parts = parent.split(".")
                base = (
                    ".".join(
                        parts[: len(parts) - z.level + 1]
                        + ([z.module] if z.module else [])
                    )
                    if z.level
                    else z.module or ""
                )
                for a in z.names:
                    full = base + "." + a.name
                    imports.append(full if full in modules else base)
                    aliases[a.asname or a.name] = full
            for imp in imports:
                if imp in modules:
                    edge(p, modules[imp], z.lineno)
                if imp.split(".")[0] in ("rpy2", "rpy"):
                    add("CROSS", p, z.lineno, imp)
        for z in ast.walk(n):
            if not isinstance(z, ast.Call):
                continue
            fn = ast.unparse(z.func)
            first, *tail = fn.split(".")
            resolved = ".".join([aliases.get(first, first), *tail])
            if resolved in ("__import__", "importlib.import_module", "eval", "exec"):
                add("REVIEW", p, z.lineno, "Динамический вызов " + resolved)
            if lyr == "domain" and (
                resolved
                in (
                    "open",
                    "os.chdir",
                    "subprocess.run",
                    "os.system",
                    "time.time",
                    "random.seed",
                )
                or resolved.endswith((".read_text", ".write_text", ".open"))
            ):
                add("IO", p, z.lineno, resolved)
            if (
                resolved
                in (
                    "subprocess.run",
                    "subprocess.call",
                    "subprocess.Popen",
                    "os.system",
                )
                and z.args
                and any(
                    isinstance(x, ast.Constant)
                    and isinstance(x.value, str)
                    and re.search(r"(^|[/\\\s])R(script)?(\.exe)?($|\s)", x.value)
                    for x in ast.walk(z.args[0])
                )
            ):
                add("CROSS", p, z.lineno, resolved)
    if "src/python/pyproject.toml" in paths and not any(
        v[1] in LAYERS for v in py.values()
    ):
        add("NO_CODE", PYROOT, 0, "Метаданные есть, слоевые модули не найдены")
    if "src/R/qm_cluster/DESCRIPTION" in paths and not r_trees:
        add("NO_CODE", RROOT, 0, "Метаданные есть, рабочие R-файлы не найдены")
    definitions = {}

    def definitions_in(n):
        for top in n["children"]:
            lhs = field(top, "lhs")
            rhs = field(top, "rhs")
            op = field(top, "operator").get("text")
            if (
                op in ("<-", "=")
                and lhs.get("type") == "identifier"
                and rhs.get("type") == "function_definition"
            ):
                yield lhs["text"], rhs

    for p, (lyr, n) in r_trees.items():
        for name, f in definitions_in(n):
            if name in definitions:
                add("DUPLICATE", p, f["line"], "Определение " + name)
            definitions[name] = p
            if (
                lyr in LAYERS
                and lyr != "interfaces"
                and not name.startswith(lyr + "_")
                and "." not in name
            ):
                add("NAME", p, f["line"], "Префикс внутреннего символа: " + name)
            for param in field(f, "parameters").get("children", []):
                if param.get("type") == "parameter":
                    key = field(param, "name").get("text", "")
                    if key != "..." and not SNAKE.fullmatch(key):
                        add("NAME", p, f["line"], "Параметр " + key)
            if not SNAKE.fullmatch(name) and name not in {"print.qmcluster_result"}:
                add("NAME", p, f["line"], name)

    def check_r(p, lyr, n, local):
        typ = n["type"]
        line = n["line"]
        if typ == "function_definition":
            parameters = field(n, "parameters")
            local = local | {
                field(ch, "name").get("text")
                for ch in parameters.get("children", [])
                if ch["type"] == "parameter"
            }
        if typ == "identifier" and n["text"] in definitions and n["text"] not in local:
            edge(p, definitions[n["text"]], line)
        if typ == "call":
            f = field(n, "function").get("text", "")
            base = f.split("::")[-1].lstrip(":")
            if base in {"system", "system2"} and re.search(
                r"""['"\s/]python(?:3|\.exe)?['"\s]""", n["text"], re.I
            ):
                add("CROSS", p, line, f)
            if f.startswith("reticulate::") or base in (
                "py_run_string",
                "source_python",
            ):
                add("CROSS", p, line, f)
            if base in (
                "get",
                "do.call",
                "eval",
                "match.fun",
                "source",
                "getFromNamespace",
            ):
                add("REVIEW", p, line, f)
            if lyr == "domain" and base in (
                "read.csv",
                "write.csv",
                "readLines",
                "writeLines",
                "setwd",
                "set.seed",
                "Sys.time",
                "system",
                "system2",
            ):
                add("IO", p, line, f)
        for child in n["children"]:
            if typ == "namespace_operator" or child.get("field") in (
                "parameters",
                "operator",
            ):
                continue
            check_r(p, lyr, child, local)

    for p, (lyr, n) in r_trees.items():
        for name, f in definitions_in(n):
            check_r(p, lyr, f, set())
    graph = defaultdict(set)
    for src, dest, line in raw_edges:
        graph[src].add(dest)
    active = []
    visited = set()

    def visit(p):
        if p in active:
            cycle = active[active.index(p) :] + [p]
            add("CYCLE", p, 0, " → ".join(cycle))
            return
        if p in visited:
            return
        active.append(p)
        for d in sorted(graph[p]):
            visit(d)
        active.pop()
        visited.add(p)

    for p in manifest:
        visit(p)
    metadata["r_functions"] = sorted(definitions)
    return {
        "files": paths,
        "sources": manifest,
        "edges": [list(t) for t in sorted(set(raw_edges))],
        "metadata": metadata,
        "issues": issues,
        "coverage": {
            "Python": sum(1 for p in py if manifest[p] in LAYERS),
            "R": len(r_trees),
        },
        "matrix": {k: sorted(v) for k, v in matrix.items()},
    }


def governance(base, asof):
    faults = []
    req = records(base / "docs/01-requirements/requirements.csv")
    exc = records(base / "config/architecture/exceptions.csv")
    codes = set()
    for r in req:
        if r.get("status") not in {"Принята", "Проверено", "Проект нормы"}:
            faults.append("BAD_STATUS " + r["id"])
        if r.get("status") == "Проверено" and not r.get("evidence"):
            faults.append("NO_EVIDENCE " + r["id"])
        if r["id"] in codes or not all(r.values()):
            faults.append("BAD_REQ " + r["id"])
        codes.add(r["id"])
        if not (base / r["source"]).is_file():
            faults.append("BAD_LINK " + r["source"])
        if r["modality"] not in ("MUST", "MUST NOT", "SHOULD", "MAY"):
            faults.append("BAD_MODALITY " + r["id"])
        if not re.fullmatch(r"(W\d{2})(,W\d{2})*", r["tasks"]):
            faults.append("BAD_TASK " + r["id"])
    for e in exc:
        if (
            e["req"] not in codes
            or not all(e.values())
            or datetime.date.fromisoformat(e["until"]) < asof
        ):
            faults.append("BAD_EXCEPTION " + e["req"])
    return faults


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("repo", type=Path)
    a.add_argument("report", type=Path)
    a.add_argument("--build", type=Path, required=True)
    a.add_argument("--mode", choices=["transition", "target"], default="target")
    args = a.parse_args()
    v = audit(args.repo, Parser(build(args.build)))
    v["governance"] = governance(args.repo, datetime.date.today()) + check_naming(
        args.repo
    )
    v["mode"] = args.mode
    v["exit_policy"] = (
        "В transition откладываются только MISSING и LEGACY; остальные замечания требуют разбора."
    )
    args.report.write_text(json.dumps(v, indent=2, ensure_ascii=False) + "\n")
    blocked = [
        x
        for x in v["issues"]
        if args.mode == "target" or x["code"] not in ("MISSING", "LEGACY")
    ]
    print(len(v["issues"]), "findings;", len(blocked), "blocking;", v["coverage"])
    raise SystemExit(bool(blocked or v["governance"]))
