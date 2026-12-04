"""Usage: python tests/acceptance/test_installed_python.py path/to/package.whl"""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import venv


def check(wheel: Path) -> None:
    wheel = wheel.resolve(strict=True)
    with tempfile.TemporaryDirectory() as directory:
        outer = Path(directory)
        envdir = outer / "environment"
        venv.EnvBuilder(with_pip=True).create(envdir)
        binary = envdir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        env = dict(os.environ)
        env.pop("PYTHONPATH", None)
        env["PATH"] = str(binary.parent)

        def run(*args):
            subprocess.run([str(binary), *args], cwd=outer, env=env, check=True)

        run("-m", "pip", "install", "--no-index", "--no-deps", str(wheel))
        run(
            "-I",
            "-c",
            "import qm_cluster,sys,pathlib,shutil; assert pathlib.Path(qm_cluster.__file__).is_relative_to(sys.prefix); assert shutil.which('Rscript') is None",
        )
        path = outer / "input.log"
        path.write_text(
            "Relative binding energy, ddG (dG(ligand 2) - dG(ligand 1)): -2 kcal/mol\n",
            encoding="utf-8",
        )
        run("-I", "-m", "qm_cluster", str(path), "--json")
        result = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        assert set(result) == {"metadata", "parameters", "thermodynamics", "shifts"}
        assert result["thermodynamics"]["ddg_kcal_mol"] == -2


if __name__ == "__main__":
    check(Path(sys.argv[1]))
