"""Check import and computation in an isolated working directory."""

from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory() as folder:
    code = """import sys
sys.path.insert(0, sys.argv[1])
from qm_cluster.domain.parser import parse_text
assert parse_text("NORMAL TERMINATION").metadata.status == "NORMAL TERMINATION"
"""
    subprocess.run(
        [sys.executable, "-I", "-B", "-c", code, str(ROOT / "src/python")],
        cwd=folder,
        check=True,
    )
    assert not list(Path(folder).iterdir())
