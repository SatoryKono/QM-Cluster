import argparse
from pathlib import Path
from ..composition.wiring import run_file


def main() -> None:
    parser = argparse.ArgumentParser(description="Парсер логов BRSCCP")
    parser.add_argument("log_file", type=Path)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--csv", action="store_true")
    args = parser.parse_args()
    if not args.json and not args.csv:
        parser.error("Укажите --json или --csv")
    try:
        run_file(args.log_file, args.json, args.csv)
    except (ValueError, RuntimeError) as error:
        print(error)
        return
    print("Экспорт завершён.")
