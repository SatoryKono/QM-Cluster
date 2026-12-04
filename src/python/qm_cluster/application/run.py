from pathlib import Path
from typing import Callable
from ..domain.models import LogData
from ..domain.parser import parse_text


def run(
    path: Path,
    json_output: bool,
    csv_output: bool,
    read: Callable[[Path], str],
    publish: Callable[[LogData, Path, bool, bool], None],
) -> None:
    data = parse_text(read(path))
    publish(data, path, json_output, csv_output)
