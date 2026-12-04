"""Black-box characterisation of brsccp_parser.py. Outputs only to temporary directories."""

import argparse, csv, hashlib, importlib.util, io, json, os, platform, subprocess, sys, tempfile
from pathlib import Path

FIX = Path(__file__).resolve().parents[1] / "fixtures/brsccp/v1"
OLD = [
    "MetaData",
    "Parameters",
    "Shift",
    "Thermodynamics",
    "LogData",
    "BRSCCPParser",
    "export_json",
    "export_csv",
    "main",
]


def tab(p):
    with p.open(encoding="utf-8", newline="") as f:
        return list(csv.reader(f))


def run(repo):
    script = (repo / "brsccp_parser.py").resolve()
    rows = []

    def test(
        key,
        descr,
        data,
        flags,
        code,
        suffixes,
        validate=None,
        finding="",
        name="case",
        fixture=None,
    ):
        with tempfile.TemporaryDirectory(prefix="qm check ") as s:
            p = Path(s)
            log = p / (name + ".log")
            if data is not None:
                log.write_bytes(data if isinstance(data, bytes) else data.encode())
            process = subprocess.run(
                [sys.executable, str(script), str(log), *flags],
                cwd=p,
                capture_output=True,
                text=True,
                encoding="utf-8",
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            )
            files = {f.name for f in p.iterdir() if f != log}
            want = {name + f for f in suffixes}
            record = {
                "id": key,
                "scenario": descr,
                "argv_flags": list(flags),
                "expected_code": code,
                "actual_code": process.returncode,
                "files": sorted(files),
                "observation": finding,
            }
            try:
                assert process.returncode == code, (process.returncode, code)
                assert files == want, (sorted(files), sorted(want))
                if fixture:
                    for suffix in suffixes:
                        actual = p / (name + suffix)
                        target = FIX / fixture / ("expected" + suffix)
                        if suffix == ".json":
                            assert json.loads(
                                actual.read_text(encoding="utf-8")
                            ) == json.loads(target.read_text(encoding="utf-8")), suffix
                        else:
                            assert tab(actual) == tab(target), suffix
                if validate:
                    validate(p, process, name)
                record["status"] = "PASS"
            except Exception as e:
                record["status"] = "FAIL"
                record["error"] = repr(e)
            record["sha256"] = {
                f: hashlib.sha256((p / f).read_bytes()).hexdigest()
                for f in sorted(files)
            }
            record["stdout"] = process.stdout.replace(str(p), "<TEMP>")
            record["stderr"] = process.stderr.replace(str(p), "<TEMP>").replace(
                str(script), "<PARSER>"
            )
            rows.append(record)

    both = ["--json", "--csv"]
    out = [".json", "_main.csv", "_shifts.csv"]
    for key, flags, suffs in [
        ("B01", ["--json"], out[:1]),
        ("B02", ["--csv"], out[1:]),
        ("B03", both, out),
    ]:
        test(
            key,
            "Режим " + ",".join(flags),
            (FIX / "negative/case.log").read_bytes(),
            flags,
            0,
            suffs,
            fixture="negative",
            name="case.v1" if key == "B03" else "case",
        )
    for key, name in [("B04", "positive"), ("B05", "zero"), ("B06", "empty")]:
        test(
            key,
            "Эталон " + name,
            (FIX / name / "case.log").read_bytes(),
            both,
            0,
            out,
            fixture=name,
        )

    def check(pred):
        def verify(p, c, n):
            assert pred(p, c, n), "Проверка наблюдения не выполнена"

        return verify

    test(
        "B07",
        "Формат не указан",
        "",
        [],
        2,
        [],
        check(lambda p, c, n: "--json" in c.stderr),
    )
    test(
        "B08",
        "Вход отсутствует",
        None,
        ["--json"],
        0,
        [],
        check(lambda p, c, n: "не найден" in c.stdout),
        "D01",
    )
    test(
        "B09",
        "Неверный UTF-8",
        b"\xff",
        ["--json"],
        0,
        [],
        check(lambda p, c, n: "Ошибка чтения" in c.stdout),
        "D01",
    )
    j = lambda p, n: json.loads((p / (n + ".json")).read_text(encoding="utf-8"))
    thermo = lambda k, x: check(lambda p, c, n: j(p, n)["thermodynamics"][k] == x)
    test(
        "B10",
        "Экспоненциальная запись activity_ratio",
        "Activity ratio, exp(-ddG/RT): 1.2e-3\n",
        ["--json"],
        0,
        [".json"],
        thermo("activity_ratio", 1.2),
        "D02",
    )
    test(
        "B11",
        "Экспоненциальная запись ddG",
        "Relative binding energy, ddG: -2e0 kcal/mol\n",
        ["--json"],
        0,
        [".json"],
        thermo("ddg_kcal_mol", None),
        "D02",
    )
    test(
        "B12",
        "Обратная подпись ddG",
        "Relative binding energy, ddG (dG(ligand 1) - dG(ligand 2)): +2 kcal/mol\n".replace(
            "+2", "2"
        ),
        ["--json"],
        0,
        [".json"],
        thermo("ddg_kcal_mol", 2),
        "D03",
    )
    test(
        "B13",
        "Повтор скалярного поля и статуса",
        "ERROR\nNORMAL TERMINATION\nRelative binding energy, ddG: 2 kcal/mol\nRelative binding energy, ddG: -5 kcal/mol\n",
        ["--json"],
        0,
        [".json"],
        check(
            lambda p, c, n: (
                j(p, n)["metadata"]["status"] == "ERROR"
                and j(p, n)["thermodynamics"]["ddg_kcal_mol"] == 2
            )
        ),
        "D04",
    )
    test(
        "B14",
        "Вертикальная черта внутри названия цепи",
        "chain = ['A|B','C']\n",
        both,
        0,
        out,
        check(
            lambda p, c, n: (
                j(p, n)["parameters"]["chain"] == ["A|B", "C"]
                and tab(p / (n + "_main.csv"))[1][5] == "A|B|C"
            )
        ),
        "D05",
    )
    test(
        "B15",
        "Существующий test_data.txt",
        (repo / "test_data.txt").read_bytes(),
        both,
        0,
        out,
        check(
            lambda p, c, n: (
                j(p, n)["thermodynamics"]
                == {
                    "energy_complex_1_h": -697.84919,
                    "energy_complex_2_h": -702.07667,
                    "ddg_kcal_mol": 2.0,
                    "activity_ratio": 0.03,
                }
                and len(j(p, n)["shifts"]) == 24
                and len(tab(p / (n + "_shifts.csv"))) == 25
            )
        ),
    )
    test(
        "B16",
        "Некорректное число ddG",
        "Relative binding energy, ddG: 2..0 kcal/mol\n",
        ["--json"],
        0,
        [],
        check(lambda p, c, n: "float" in c.stdout),
        "D01",
    )
    test(
        "B17",
        "Явный плюс у ddG",
        "Relative binding energy, ddG: +2.0 kcal/mol\n",
        ["--json"],
        0,
        [".json"],
        thermo("ddg_kcal_mol", None),
        "D02",
    )
    test(
        "B18",
        "Неизвестный флаг",
        "",
        ["--yaml"],
        2,
        [],
        check(lambda p, c, n: "--yaml" in c.stderr),
    )
    spec = importlib.util.spec_from_file_location("brsccp_parser", script)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    old = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        spec.loader.exec_module(m)
    finally:
        sys.dont_write_bytecode = old
    local = sorted(
        k
        for k, v in vars(m).items()
        if not k.startswith("_") and getattr(v, "__module__", None) == m.__name__
    )
    rows.append(
        {
            "id": "B19",
            "scenario": "Публичные собственные символы старого модуля",
            "status": "PASS" if local == sorted(OLD) else "FAIL",
            "symbols": local,
            "observation": "",
        }
    )
    test(
        "B20",
        "Параметр r_chain без собственного chain",
        "r_chain = ['B']\n",
        ["--json"],
        0,
        [".json"],
        check(lambda p, c, n: j(p, n)["parameters"]["chain"] == ["B"]),
        "D06",
    )
    test(
        "B21",
        "Нераспознанный текст",
        "This file is not a BRSCCP log.\n",
        both,
        0,
        out,
        fixture="empty",
        finding="D07",
    )
    for key, mode in [("B22", "stale"), ("B23", "partial")]:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            log = p / "case.log"
            if mode == "stale":
                target = p / "case.json"
                target.write_text("OLD")
            else:
                log.write_bytes((FIX / "positive/case.log").read_bytes())
                (p / "case_shifts.csv").mkdir()
            cp = subprocess.run(
                [sys.executable, str(script), str(log), *both],
                cwd=p,
                capture_output=True,
                text=True,
                encoding="utf-8",
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            )
            if mode == "stale":
                ok = cp.returncode == 0 and target.read_text(encoding="utf-8") == "OLD"
            else:
                ok = (
                    cp.returncode != 0
                    and (p / "case.json").is_file()
                    and (p / "case_main.csv").is_file()
                    and (p / "case_shifts.csv").is_dir()
                )
            rows.append(
                {
                    "id": key,
                    "scenario": "Прежний выход при ошибке входа"
                    if mode == "stale"
                    else "Ошибка записи последней таблицы",
                    "actual_code": cp.returncode,
                    "files": sorted(x.name for x in p.iterdir() if x.is_file()),
                    "status": "PASS" if ok else "FAIL",
                    "observation": "D08",
                    "stdout": cp.stdout.replace(str(p), "<TEMP>"),
                }
            )
    return {
        "python": platform.python_version(),
        "os": platform.platform(),
        "script_sha256": hashlib.sha256(script.read_bytes()).hexdigest(),
        "results": rows,
    }


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("repo", type=Path)
    a.add_argument("result", type=Path)
    args = a.parse_args()
    res = run(args.repo)
    args.result.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n")
    print([(r["id"], r["status"]) for r in res["results"]])
    sys.exit(any(r["status"] != "PASS" for r in res["results"]))
