"""Migration acceptance profile. Independent of historical known defects and symbol ownership."""

from pathlib import Path
import argparse, csv, importlib.util, json, subprocess, sys, tempfile
from probe import FIX, OLD, tab


def run(repo):
    script = (repo / "brsccp_parser.py").resolve()
    cases = []
    for i, (fixture, flags) in enumerate(
        [
            ("negative", ["--json"]),
            ("negative", ["--csv"]),
            ("negative", ["--json", "--csv"]),
            ("positive", ["--json", "--csv"]),
            ("empty", ["--json", "--csv"]),
            ("zero", ["--json", "--csv"]),
        ],
        1,
    ):
        with tempfile.TemporaryDirectory(prefix="qm-compat-") as tmp:
            p = Path(tmp)
            f = p / "case.log"
            d = FIX / fixture
            f.write_bytes((d / "case.log").read_bytes())
            c = subprocess.run(
                [sys.executable, str(script), str(f), *flags],
                cwd=p,
                capture_output=True,
            )
            names = ([".json"] if "--json" in flags else []) + (
                ["_main.csv", "_shifts.csv"] if "--csv" in flags else []
            )
            ok = c.returncode == 0 and {x.name for x in p.iterdir() if x != f} == {
                "case" + s for s in names
            }
            for suffix in names:
                reader = (
                    (lambda x: json.loads(x.read_text(encoding="utf-8")))
                    if suffix == ".json"
                    else tab
                )
                if ok:
                    ok = reader(p / ("case" + suffix)) == reader(
                        d / ("expected" + suffix)
                    )
            cases.append(
                {
                    "id": f"M{i:02}",
                    "case": fixture + " " + ",".join(flags),
                    "status": "PASS" if ok else "FAIL",
                }
            )
    module = importlib.util.spec_from_file_location("brsccp_parser", script)
    m = importlib.util.module_from_spec(module)
    sys.modules[module.name] = m
    old = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        module.loader.exec_module(m)
        ok = all(callable(getattr(m, k, None)) for k in OLD) and all(
            callable(getattr(m.BRSCCPParser, k, None))
            for k in ["parse_array", "parse_file"]
        )
    finally:
        sys.dont_write_bytecode = old
    cases.append(
        {
            "id": "M07",
            "case": "Старые импорты и методы доступны и вызываемы",
            "status": "PASS" if ok else "FAIL",
        }
    )
    return cases


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("repo", type=Path)
    p.add_argument("result", type=Path)
    a = p.parse_args()
    c = run(a.repo)
    a.result.write_text(json.dumps(c, ensure_ascii=False, indent=2) + "\n")
    print("Совместимость:", sum(x["status"] == "PASS" for x in c), "/", len(c))
    raise SystemExit(any(x["status"] != "PASS" for x in c))
