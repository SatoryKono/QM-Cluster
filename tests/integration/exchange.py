"""Exercise installed executables on new files; compare with hand-written fixtures."""

import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
FIX = HERE.parent / "fixtures/brsccp/v1"


def verify(mode: str, python: str, rscript: str) -> None:
    for case in ("negative", "positive", "zero", "empty"):
        with tempfile.TemporaryDirectory() as td:
            work = Path(td)
            path = work / "sample.log"
            path.write_bytes((FIX / case / "case.log").read_bytes())
            subprocess.run(
                [python, "-I", "-m", "qm_cluster", str(path), "--" + mode],
                cwd=work,
                check=True,
            )
            expected = FIX / case / "expected.json"

            def read(*paths: Path, valid=True):
                result = subprocess.run(
                    [
                        rscript,
                        "--vanilla",
                        str(HERE / ("read_" + mode + ".R")),
                        *map(str, paths),
                        str(expected),
                    ],
                    cwd=work,
                    capture_output=True,
                )
                if (result.returncode == 0) != valid:
                    raise AssertionError(
                        result.stderr.decode(errors="replace")
                        or "Mutation was not detected"
                    )

            if mode == "json":
                out = path.with_suffix(".json")
                read(out)
                if case == "negative":
                    data = json.loads(out.read_text(encoding="utf-8"))
                    data["thermodynamics"]["ddg_kcal_mol"] *= -1
                    out.write_text(json.dumps(data), encoding="utf-8")
                    read(out, valid=False)
            else:
                main, shifts = work / "sample_main.csv", work / "sample_shifts.csv"
                read(main, shifts)
                if case == "negative":
                    original = main.read_bytes()
                    main.write_bytes(original.replace(b"ddg_kcal_mol", b"ddg_other"))
                    read(main, shifts, valid=False)
                    main.write_bytes(original)
                    with shifts.open(encoding="utf-8", newline="") as f:
                        rows = list(csv.reader(f))
                    with shifts.open("w", encoding="utf-8", newline="") as f:
                        csv.writer(f).writerows(rows[:-1])
                    read(main, shifts, valid=False)
