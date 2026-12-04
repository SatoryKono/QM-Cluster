"""Isolated fixtures. Each negative check must produce the expected finding code."""

import argparse, csv, datetime, io, json, shutil, sys, tempfile
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from architecture import audit, governance, HERE, PYROOT, RROOT
from r_tree import Parser, build


def run(library):
    parser = Parser(library)
    base = {
        "src/python/pyproject.toml": '[project]\nname="sample"\nversion="0.1"\n',
        PYROOT + "__init__.py": "",
        "src/R/qm_cluster/DESCRIPTION": "Package: qmclusterR\n",
        "src/R/qm_cluster/NAMESPACE": "",
        PYROOT + "domain/energy.py": "def energy(x):\n    return abs(x)\n",
        PYROOT + "application/compute.py": "from ..domain.energy import energy\n",
        RROOT + "domain_energy.R": "domain_energy <- function(x) abs(x)\n",
        RROOT + "interfaces_energy.R": "energy <- function(x) domain_energy(x)\n",
    }
    cases = [
        ("A01", "Корректные деревья и связи", {}, set()),
        (
            "A02",
            "Ошибка регистра пути R",
            {"src/r/qm_cluster/R/domain_energy.R": "x <- 1"},
            {"CASE", "LAYOUT"},
        ),
        ("A03", "Коллизия регистра", {"README.md": "", "ReadMe.md": ""}, {"CASE"}),
        (
            "A04",
            "Python: запрещённая относительная связь",
            {
                PYROOT
                + "domain/other.py": "from ..infrastructure.reader import read\n",
                PYROOT + "infrastructure/reader.py": "def read(): pass\n",
            },
            {"EDGE"},
        ),
        (
            "A05",
            "Python: межмодульный цикл",
            {
                PYROOT + "domain/a.py": "from . import b\n",
                PYROOT + "domain/b.py": "from . import a\n",
            },
            {"CYCLE"},
        ),
        (
            "A06",
            "Python: допустимый путь через composition",
            {
                PYROOT + "interfaces/cli.py": "from ..composition import wiring",
                PYROOT + "composition/wiring.py": "from ..infrastructure import reader",
                PYROOT + "infrastructure/reader.py": "value = 1",
            },
            set(),
        ),
        (
            "A07",
            "Python: динамический импорт",
            {
                PYROOT
                + "domain/unsafe.py": "from importlib import import_module as load\ndef resolve(n): return load(n)"
            },
            {"REVIEW"},
        ),
        (
            "A08",
            "Python: побочный эффект",
            {PYROOT + "domain/reader.py": "def read(n): return open(n)"},
            {"IO"},
        ),
        (
            "A09",
            "Python: прямой вызов R",
            {
                PYROOT
                + "interfaces/run.py": 'import subprocess\ndef run(): return subprocess.run(["Rscript","f.R"])'
            },
            {"CROSS"},
        ),
        (
            "A10",
            "Python: ошибочные имена",
            {
                PYROOT
                + "domain/BadName.py": "class badClass: pass\ndef BadFunction(BadArg): pass"
            },
            {"NAME"},
        ),
        (
            "A11",
            "R: прямой вызов запрещённого слоя",
            {RROOT + "domain_other.R": "domain_other <- function(x) energy(x)"},
            {"EDGE"},
        ),
        (
            "A12",
            "R: межмодульный цикл",
            {
                RROOT + "domain_a.R": "domain_a <- function(x) domain_b(x)",
                RROOT + "domain_b.R": "domain_b <- function(x) domain_a(x)",
            },
            {"CYCLE"},
        ),
        (
            "A13",
            "R: порт с именем символа другого слоя",
            {
                RROOT
                + "application_run.R": "application_run <- function(energy, x) energy(x)"
            },
            set(),
        ),
        (
            "A14",
            "R: ссылка на функцию, переданную аргументом",
            {RROOT + "domain_other.R": "domain_other <- function(x) lapply(x, energy)"},
            {"EDGE"},
        ),
        (
            "A15",
            "R: квалифицированный вызов ввода-вывода",
            {RROOT + "domain_load.R": "domain_load <- function(x) utils::read.csv(x)"},
            {"IO"},
        ),
        (
            "A16",
            "R: динамическая цель",
            {
                RROOT
                + "domain_resolve.R": "domain_resolve <- function(n,x) do.call(get(n),list(x))"
            },
            {"REVIEW"},
        ),
        (
            "A17",
            "R: прямая зависимость от Python",
            {
                RROOT
                + "interfaces_run.R": "run <- function(x) reticulate::py_run_string(x)"
            },
            {"CROSS"},
        ),
        (
            "A18",
            "R: допустимый метод S3",
            {
                RROOT
                + "interfaces_print.R": "print.qmcluster_result <- function(x, ...) x"
            },
            set(),
        ),
        (
            "A19",
            "R: недопустимое имя и формальный параметр",
            {RROOT + "interfaces_misc.R": "WrongName <- function(BadArg) BadArg"},
            {"NAME"},
        ),
        (
            "A20",
            "R: ошибочное выражение",
            {RROOT + "domain_broken.R": "domain_broken <- function( {"},
            {"SYNTAX"},
        ),
        (
            "A21",
            "Повтор глобального определения R",
            {RROOT + "domain_again.R": "domain_energy <- function(x) x"},
            {"DUPLICATE"},
        ),
        (
            "A22",
            "Дубликат корневой реализации",
            {"another_parser.py": "x=2"},
            {"LAYOUT"},
        ),
        (
            "A23",
            "Рабочий код в корневом запускателе",
            {"brsccp_parser.py": "def a(): pass\ndef b(): pass"},
            {"LEGACY"},
        ),
        ("A24", "Пустое целевое дерево", None, {"MISSING"}),
    ]
    rows = []
    cases.extend(
        [
            (
                "A31",
                "R: direct Python process",
                {
                    RROOT
                    + "interfaces_other.R": 'other <- function(x) system2("python", x)'
                },
                {"CROSS"},
            ),
            (
                "A32",
                "R: change of directory",
                {RROOT + "domain_other.R": "domain_other <- function(x) setwd(x)"},
                {"IO"},
            ),
        ]
    )
    for key, label, updates, expect in cases:
        files = {} if updates is None else base | updates
        with tempfile.TemporaryDirectory() as path:
            d = Path(path)
            for p, src in files.items():
                f = d / p
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(src)
            res = audit(d, parser)
            actual = {i["code"] for i in res["issues"]}
            # A valid tree must also contain the expected direct edges in both languages.
            ok = actual == expect
            if key == "A01":
                ok = (
                    ok
                    and len(res["edges"]) == 2
                    and res["coverage"] == {"Python": 2, "R": 2}
                )
            rows.append(
                {
                    "id": key,
                    "case": label,
                    "status": "PASS" if ok else "FAIL",
                    "expected": sorted(expect),
                    "actual": sorted(actual),
                    "edges": res["edges"],
                }
            )
    for k, label, mutation, expected in [
        ("A25", "Нормативный комплект", None, None),
        ("A26", "Дубликат требования", "duplicate", "BAD_REQ"),
        ("A27", "Несуществующий источник", "link", "BAD_LINK"),
        ("A28", "Истёкшее исключение", "expiry", "BAD_EXCEPTION"),
        ("A29", "Статус без свидетельства", "status", "NO_EVIDENCE"),
        ("A30", "Активное ограниченное исключение", "live", None),
    ]:
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            for sub in ["docs", "config"]:
                shutil.copytree(HERE / sub, d / sub)
            rq = d / "docs/01-requirements/requirements.csv"
            ex = d / "config/architecture/exceptions.csv"
            if mutation == "duplicate":
                with rq.open("a") as f:
                    f.write(rq.read_text(encoding="utf-8-sig").splitlines()[1] + "\n")
            if mutation == "link":
                rq.write_text(
                    rq.read_text(encoding="utf-8").replace(
                        "docs/00-project/RULES.md", "missing.md", 1
                    )
                )
            if mutation == "status":
                rq.write_text(
                    rq.read_text(encoding="utf-8").replace("Принята", "Проверено", 1)
                )
            if mutation in ("expiry", "live"):
                with ex.open("a") as f:
                    f.write(
                        "REQ-LAY-001;demo.py;owner;пример;"
                        + ("2026-12-01" if mutation == "expiry" else "2026-12-31")
                        + ";A05\n"
                    )
            faults = governance(d, datetime.date(2026, 12, 4))
            ok = (
                not faults
                if expected is None
                else expected in {v.split()[0] for v in faults}
            )
            rows.append(
                {
                    "id": k,
                    "case": label,
                    "status": "PASS" if ok else "FAIL",
                    "expected": expected,
                    "actual": faults,
                }
            )
    from naming import check_naming

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        for folder in ("docs", "config", "contracts"):
            shutil.copytree(HERE / folder, root / folder)
        assert not check_naming(root)
        fields = root / "contracts/brsccp/v1/fields.csv"
        fields.write_text(
            fields.read_text(encoding="utf-8").replace(";ddg_kcal_mol;", ";ddg_other;"),
            encoding="utf-8",
        )
        assert any("ddg_other" in fault for fault in check_naming(root))
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("result", type=Path)
    p.add_argument("--build", type=Path, required=True)
    args = p.parse_args()
    rows = run(build(args.build))
    args.result.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")
    print("PASS", sum(r["status"] == "PASS" for r in rows), "/", len(rows))
    print([r for r in rows if r["status"] == "FAIL"])
    raise SystemExit(any(r["status"] != "PASS" for r in rows))
