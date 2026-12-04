from pathlib import Path
from ..application.run import run
from ..domain.parser import parse_text
from ..domain.models import LogData
from ..infrastructure.log_reader import read_log
from ..infrastructure.json_writer import export_json
from ..infrastructure.publication import publish


def parse_file(file_path: Path) -> LogData:
    return parse_text(read_log(file_path))


def export_csv(data: LogData, base_path: Path) -> None:
    publish(data, base_path, False, True)


def run_file(path: Path, json_output: bool, csv_output: bool) -> dict[str, object]:
    return run(path, json_output, csv_output, read_log, publish)
