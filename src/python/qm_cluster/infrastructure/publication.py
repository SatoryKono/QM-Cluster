"""Stage a run in its destination directory and issue a receipt only after commit."""

import hashlib
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from ..domain.models import LogData
from .json_writer import export_json
from .csv_writer import write_csv


def publish(
    data: LogData, path: Path, json_output: bool, csv_output: bool
) -> dict[str, object]:
    lock = path.with_name("." + path.stem + ".qm-lock")
    lock.mkdir()
    try:
        with TemporaryDirectory(prefix=".qm-stage-", dir=path.parent) as folder:
            stage = Path(folder)
            if json_output:
                export_json(data, stage / path.with_suffix(".json").name)
            if csv_output:
                write_csv(data, stage / path.name)
            staged = sorted(stage.iterdir())
            hashes = {
                item.name: hashlib.sha256(item.read_bytes()).hexdigest()
                for item in staged
            }
            backup = stage / "previous"
            backup.mkdir()
            for item in staged:
                target = path.parent / item.name
                if (
                    target.resolve() == path.resolve()
                    or target.is_symlink()
                    or (target.exists() and not target.is_file())
                ):
                    raise ValueError(f"Недопустимый путь вывода: {target}")
                if target.exists():
                    shutil.copy2(target, backup / item.name)
            installed = []
            try:
                for item in staged:
                    target = path.parent / item.name
                    os.replace(item, target)
                    installed.append(target)
            except OSError:
                for target in reversed(installed):
                    saved = backup / target.name
                    if saved.exists():
                        os.replace(saved, target)
                    else:
                        target.unlink()
                raise
            return {"run_id": str(uuid4()), "sha256": hashes}
    finally:
        lock.rmdir()
