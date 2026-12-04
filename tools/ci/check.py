"""Commands shared by the Linux and Windows GitHub runners."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
PYTHON = sys.executable


def command(args, cwd=ROOT, env=None):
    subprocess.run(list(map(str, args)), cwd=cwd, env=env, check=True)


def wheel(folder):
    command([PYTHON, "-m", "build", "--wheel", "--outdir", folder, "src/python"])
    (result,) = folder.glob("*.whl")
    return result


def installed_r(folder, check_archive):
    env = dict(os.environ)
    r = shutil.which("R")
    rscript = shutil.which("Rscript")
    if not r or not rscript:
        raise RuntimeError("R and Rscript are required")
    query = 'cat(normalizePath(renv::paths$library(), winslash = "/"))'
    project_lib = (
        subprocess.check_output([rscript, "-e", query], cwd=ROOT, text=True)
        .strip()
        .splitlines()[-1]
    )
    library = folder / "lib"
    library.mkdir()
    env.update(R_LIBS_USER=str(library), R_LIBS=project_lib)
    command([r, "CMD", "build", ROOT / "src/R/qm_cluster"], folder, env)
    (archive,) = folder.glob("qmclusterR_*.tar.gz")
    if check_archive:
        command([r, "CMD", "check", "--no-manual", archive], folder, env)
        log = (folder / "qmclusterR.Rcheck/00check.log").read_text(
            encoding="utf-8", errors="replace"
        )
        if "Status: OK" not in log:
            print(log)
            raise RuntimeError(
                "Inspect R CMD check status, including WARNINGS and NOTES"
            )
    command([r, "CMD", "INSTALL", "-l", library, archive], folder, env)
    return rscript, env


def run(job, folder):
    print(
        "Commit",
        os.getenv("GITHUB_SHA", "local"),
        sys.platform,
        sys.version,
        flush=True,
    )
    if job == "python":
        command([PYTHON, "-m", "unittest", "discover", "-s", "tests/compat"])
        command(
            [
                PYTHON,
                "tests/compat/compatibility.py",
                ".",
                folder / "compatibility.json",
            ]
        )
        historical = folder / "historical"
        command(
            [
                "git",
                "worktree",
                "add",
                "--detach",
                historical,
                "c70f0c74d951a3f4ffbb9434b998adbd6fde2e66",
            ]
        )
        try:
            command(
                [PYTHON, "tests/compat/probe.py", historical, folder / "baseline.json"]
            )
        finally:
            command(["git", "worktree", "remove", "--force", historical])
        command([PYTHON, "tests/architecture/test_python_purity.py"])
        command([PYTHON, "tests/acceptance/test_installed_python.py", wheel(folder)])
    elif job == "architecture":
        cache = folder / "build"
        command(
            [
                PYTHON,
                "tests/architecture/selftest.py",
                folder / "controls.json",
                "--build",
                cache,
            ]
        )
        command(
            [
                PYTHON,
                "tools/architecture.py",
                ".",
                folder / "report.json",
                "--build",
                cache,
                "--mode",
                "target",
            ]
        )
        command([PYTHON, "tools/validate_exchange.py", folder / "formats.json"])
        command([PYTHON, "tests/architecture/test_python_purity.py"])
        rscript, env = installed_r(folder, False)
        command(
            [rscript, "--vanilla", ROOT / "tests/architecture/test_r_purity.R"],
            folder,
            env,
        )
    elif job == "r":
        rscript, env = installed_r(folder, True)
        command(
            [
                rscript,
                "--vanilla",
                ROOT / "tests/acceptance/check_installed_r.R",
                ROOT / "tests/fixtures/brsccp/v1",
            ],
            folder,
            env,
        )
    else:
        rscript, env = installed_r(folder, False)
        command([PYTHON, "-m", "pip", "install", "--no-deps", wheel(folder)])
        failures = []
        for mode in ("json", "csv"):
            print(f"Testing {mode} exchange", flush=True)
            try:
                command(
                    [
                        PYTHON,
                        ROOT / f"tests/integration/test_{mode}_exchange.py",
                        PYTHON,
                        rscript,
                    ],
                    folder,
                    env,
                )
            except subprocess.CalledProcessError:
                failures.append(mode)
        if failures:
            raise RuntimeError(f"Exchange failed: {failures}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("job", choices=["python", "r", "architecture", "exchange"])
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        run(args.job, Path(directory))
