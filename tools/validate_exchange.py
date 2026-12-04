"""Reference structural validator of v1, used for diagnosis (not the production R reader)."""

import argparse, copy, csv, json, math, sys, tempfile
from pathlib import Path
from jsonschema import Draft202012Validator, ValidationError

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "contracts/brsccp/v1"
LAY = json.loads((SPEC / "csv-layout.json").read_text(encoding="utf-8"))
SCHEMA = json.loads((SPEC / "schema.json").read_text(encoding="utf-8"))
VALID = Draft202012Validator(SCHEMA)


def parse_csv(path, names):
    with path.open(encoding="utf8", newline="") as f:
        allrows = list(csv.reader(f, strict=True))
    if not allrows or allrows[0] != names:
        raise ValueError("header " + path.name)
    if any(len(r) != len(names) for r in allrows[1:]):
        raise ValueError("width")
    return [dict(zip(names, r)) for r in allrows[1:]]


def pair(main, shifts):
    if (
        main.parent.resolve() != shifts.parent.resolve()
        or not main.name.endswith("_main.csv")
        or main.name[:-9] + "_shifts.csv" != shifts.name
    ):
        raise ValueError("pair")
    m = parse_csv(main, LAY["main"])
    s = parse_csv(shifts, LAY["shifts"])
    if len(m) != 1:
        raise ValueError("main rows")
    m = m[0]

    def val(col, v):
        if col in ("chain", "remove_by_resname"):
            return v.split("|") if v else []
        if v == "":
            return None
        if col in ("resid", "model_charge", "ligand_charge"):
            return int(v)
        if col in (
            "energy_complex_1_h",
            "energy_complex_2_h",
            "ddg_kcal_mol",
            "activity_ratio",
            "shift",
        ):
            num = float(v)
            if not math.isfinite(num):
                raise ValueError("nonfinite " + col)
            return num
        return v

    out = {
        k: {c: val(c, m[c]) for c in cols}
        for k, cols in [
            ("metadata", LAY["main"][:3]),
            ("parameters", LAY["main"][3:9]),
            ("thermodynamics", LAY["main"][9:]),
        ]
    }
    if any(r["model_name"] != m["model_name_after_repl"] for r in s):
        raise ValueError("model mismatch")
    out["shifts"] = [{c: val(c, r[c]) for c in LAY["shifts"][1:]} for r in s]
    VALID.validate(out)
    return out


def main(out):
    Draft202012Validator.check_schema(SCHEMA)
    cases = []

    def test(k, label, f, should_accept):
        try:
            f()
            accepted = True
        except (ValueError, ValidationError, csv.Error):
            accepted = False
        cases.append(
            {
                "id": k,
                "case": label,
                "status": "PASS" if accepted == should_accept else "FAIL",
                "expected_accept": should_accept,
                "accepted": accepted,
            }
        )

    fixtures = ROOT / "tests/fixtures/brsccp/v1"
    for i, n in enumerate(("negative", "positive", "empty", "zero"), 1):
        d = fixtures / n
        j = json.loads((d / "expected.json").read_text(encoding="utf-8"))

        def compare():
            VALID.validate(j)
            if pair(d / "expected_main.csv", d / "expected_shifts.csv") != j:
                raise ValueError("expected")

        test("V0" + str(i), n, compare, True)
    j = json.loads((fixtures / "negative/expected.json").read_text(encoding="utf-8"))
    for i, desc, cb, accept in [
        (
            5,
            "Новая необязательная колонка JSON",
            lambda x: x.update({"optional_field": 2}),
            True,
        ),
        (
            6,
            "Отсутствующий ddg",
            lambda x: x["thermodynamics"].pop("ddg_kcal_mol"),
            False,
        ),
        (
            7,
            "Число в виде строки",
            lambda x: x["thermodynamics"].update(ddg_kcal_mol="-2"),
            False,
        ),
        (8, "Неизвестная версия", lambda x: x.update(schema_version="2"), False),
        (9, "Допустимая метка v1", lambda x: x.update(schema_version="1"), True),
        (10, "Некорректный resid", lambda x: x["shifts"][0].update(resid=None), False),
    ]:
        v = copy.deepcopy(j)
        cb(v)
        test("V%02d" % i, desc, lambda: VALID.validate(v), accept)
    d = fixtures / "negative"
    for i, desc, mut in [
        (11, "Путь другой пары", "path"),
        (12, "Повреждённый заголовок", "header"),
        (13, "Несовпадение модели", "model"),
        (14, "Потеря строки shifts", "loss"),
        (15, "Инверсия знака ddG", "sign"),
    ]:
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp) / "case_main.csv"
            b = Path(tmp) / ("wrong_shifts.csv" if mut == "path" else "case_shifts.csv")
            a.write_bytes((d / "expected_main.csv").read_bytes())
            b.write_bytes((d / "expected_shifts.csv").read_bytes())
            if mut == "header":
                a.write_text(
                    a.read_text(encoding="utf-8").replace("ddg_kcal_mol", "ddg")
                )
            if mut == "model":
                b.write_text(b.read_text(encoding="utf-8").replace("Модель,1", "Other"))
            if mut == "loss":
                b.write_text(
                    "\n".join(b.read_text(encoding="utf-8").splitlines()[:-1]) + "\n"
                )
            if mut == "sign":
                a.write_text(a.read_text(encoding="utf-8").replace("-2.0,", "2.0,"))

            def meaningful():
                if pair(a, b) != j:
                    raise ValueError("independent expectation")

            test("V%02d" % i, desc, meaningful, False)
    out.write_text(json.dumps(cases, ensure_ascii=False, indent=2) + "\n")
    print("PASS", sum(c["status"] == "PASS" for c in cases), "/", len(cases))
    return any(c["status"] != "PASS" for c in cases)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("result", type=Path)
    a = p.parse_args()
    sys.exit(main(a.result))
