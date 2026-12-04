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
