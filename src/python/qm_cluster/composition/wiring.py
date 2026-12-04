from pathlib import Path
from ..application.run import run
from ..domain.parser import parse_text
from ..domain.models import LogData
from ..infrastructure.log_reader import read_log
from ..infrastructure.json_writer import export_json
from ..infrastructure.csv_writer import export_csv


def parse_file(file_path: Path) -> LogData:
    return parse_text(read_log(file_path))


def publish(data: LogData, path: Path, json_output: bool, csv_output: bool) -> None:
    if json_output:
        export_json(data, path.with_suffix(".json"))
    if csv_output:
        export_csv(data, path)


def run_file(path: Path, json_output: bool, csv_output: bool) -> None:
    run(path, json_output, csv_output, read_log, publish)
