import importlib.util
import unittest
from pathlib import Path


class PublicImports(unittest.TestCase):
    def test_root_exports(self):
        root = Path(__file__).resolve().parents[2]
        spec = importlib.util.spec_from_file_location(
            "entry", root / "brsccp_parser.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual(
            set(module.__all__),
            {
                "BRSCCPParser",
                "LogData",
                "MetaData",
                "Parameters",
                "Shift",
                "Thermodynamics",
                "export_csv",
                "export_json",
                "main",
            },
        )
        a, b = module.LogData(), module.LogData()
        a.parameters.chain.append("A")
        self.assertEqual(b.parameters.chain, [])
        self.assertEqual(module.BRSCCPParser.parse_array("'A', 'A'"), ["A", "A"])

    def test_parser_and_in_memory_ports(self):
        root = Path(__file__).resolve().parents[2]
        import sys

        sys.path.insert(0, str(root / "src/python"))
        from qm_cluster.application.run import run
        from qm_cluster.domain.parser import parse_text
        from qm_cluster.interfaces.compat import BRSCCPParser

        fixture = root / "tests/fixtures/brsccp/v1/negative/case.log"
        text = fixture.read_text(encoding="utf-8")
        self.assertEqual(parse_text(text), BRSCCPParser.parse_file(fixture))
        results = []
        run(fixture, True, False, lambda path: text, lambda *args: results.append(args))
        self.assertEqual(results, [(parse_text(text), fixture, True, False)])
