import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src/python"))
from qm_cluster.domain.parser import parse_text
from qm_cluster.infrastructure.publication import publish


def ddg(value, label="(dG(ligand 2) - dG(ligand 1))"):
    return f"Relative binding energy, ddG {label}: {value} kcal/mol"


class CorrectedExport(unittest.TestCase):
    def test_numbers_and_orientation(self):
        for raw, want in [("-2e0", -2), ("+2.0", 2), ("0", 0), ("1.2e-3", 0.0012)]:
            self.assertEqual(parse_text(ddg(raw)).thermodynamics.ddg, want)
            self.assertEqual(
                parse_text(
                    "Activity ratio, exp(-ddG/RT): " + raw
                ).thermodynamics.activity_ratio,
                want,
            )
        self.assertEqual(
            parse_text(ddg("+2", "(dG(ligand 1) - dG(ligand 2))")).thermodynamics.ddg,
            -2,
        )
        for line in [ddg(2, ""), ddg(2, "(unknown)"), ddg("2..0"), ddg("5e9999")]:
            with self.assertRaises(ValueError):
                parse_text(line)

    def test_repeats_names_and_recognition(self):
        self.assertEqual(parse_text(ddg(2) + "\n" + ddg(2)).thermodynamics.ddg, 2)
        for text in [
            ddg(2) + "\n" + ddg(-2),
            "ERROR\nNORMAL TERMINATION",
            "arbitrary text",
        ]:
            with self.assertRaises(ValueError):
                parse_text(text)
        self.assertIsNone(parse_text("").thermodynamics.ddg)
        for text, want in [
            ("r_chain = ['X']", None),
            ("chain = ['A']", ["A"]),
            ("chain = ['A']\nr_chain = ['X']", ["A"]),
            ("r_chain = ['X']\nchain = ['A']", ["A"]),
        ]:
            log = text
            self.assertEqual(parse_text(log).parameters.chain, want or [])
        actual = parse_text((ROOT / "test_data.txt").read_text(encoding="utf-8"))
        self.assertEqual(
            (
                actual.thermodynamics.ddg,
                actual.thermodynamics.activity_ratio,
                len(actual.shifts),
            ),
            (2, 0.03, 24),
        )

    def test_v1_lists(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "case.log"
            for literal in ["[]", "['A','B']"]:
                publish(parse_text("chain = " + literal), path, True, True)
            data = parse_text("chain = ['A|B','C']")
            with self.assertRaisesRegex(ValueError, "CSV v1"):
                publish(data, path, True, True)
            publish(data, path, True, False)
            self.assertEqual(
                json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))[
                    "parameters"
                ]["chain"],
                ["A|B", "C"],
            )

    def test_cli_errors_and_receipt(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "case.log"

            def invoke():
                return subprocess.run(
                    [
                        sys.executable,
                        str(ROOT / "brsccp_parser.py"),
                        str(path),
                        "--csv",
                        "--json",
                    ],
                    capture_output=True,
                )

            for content in [None, b"\xff", ddg("2..0").encode()]:
                if content is not None:
                    path.write_bytes(content)
                proc = invoke()
                self.assertNotEqual(proc.returncode, 0)
                self.assertTrue(proc.stderr)
                self.assertFalse(proc.stdout)
                self.assertFalse(list(path.parent.glob("*.csv")))
            path.write_text(ddg(2), encoding="utf-8")
            receipt = json.loads(invoke().stdout)
            for name, digest in receipt["sha256"].items():
                self.assertEqual(
                    hashlib.sha256((path.parent / name).read_bytes()).hexdigest(),
                    digest,
                )
            path.unlink()
            self.assertNotEqual(invoke().returncode, 0)
            self.assertTrue(path.with_suffix(".json").is_file())

    def test_publication_rollback_and_retry(self):
        import os

        with TemporaryDirectory() as folder:
            path = Path(folder) / "case.log"
            old = publish(parse_text(ddg(1)), path, True, True)
            original = os.replace

            def fail_second(source, target):
                if Path(source).parent.name.startswith(".qm-stage-") and str(
                    target
                ).endswith("_shifts.csv"):
                    raise OSError("simulated write failure")
                return original(source, target)

            with patch(
                "qm_cluster.infrastructure.publication.os.replace",
                side_effect=fail_second,
            ):
                with self.assertRaises(OSError):
                    publish(parse_text(ddg(2)), path, True, True)
            for name, digest in old["sha256"].items():
                self.assertEqual(
                    hashlib.sha256((path.parent / name).read_bytes()).hexdigest(),
                    digest,
                )
            new = publish(parse_text(ddg(2)), path, True, True)
            self.assertNotEqual(old["run_id"], new["run_id"])
            self.assertNotEqual(old["sha256"]["case.json"], new["sha256"]["case.json"])
