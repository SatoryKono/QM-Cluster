#!/usr/bin/env python3
import re
import json
import csv
import argparse
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Optional, List, Dict, Any


@dataclass
class MetaData:
    brsccp_version: Optional[str] = None
    total_run_time: Optional[str] = None
    status: Optional[str] = None


@dataclass
class Parameters:
    ligand_charge: Optional[int] = None
    model_charge: Optional[int] = None
    chain: List[str] = field(default_factory=list)
    remove_by_resname: List[str] = field(default_factory=list)
    replacement_type: Optional[str] = None
    model_name_after_repl: Optional[str] = None


@dataclass
class Shift:
    atom: str
    residue: str
    resid: int
    shift: float


@dataclass
class Thermodynamics:
    energy_complex_1: Optional[float] = None
    energy_complex_2: Optional[float] = None
    ddg: Optional[float] = None
    activity_ratio: Optional[float] = None


@dataclass
class LogData:
    metadata: MetaData = field(default_factory=MetaData)
    parameters: Parameters = field(default_factory=Parameters)
    shifts: List[Shift] = field(default_factory=list)
    thermodynamics: Thermodynamics = field(default_factory=Thermodynamics)


class BRSCCPParser:
    """Парсер логов BRSCCP."""

    # Регулярные выражения
    RE_VERSION = re.compile(r"brsccp\s+version\s+([\d\.]+)\s+from\s+[\d\.]+")
    RE_RUN_TIME = re.compile(r"TOTAL RUN TIME:\s+([\d:\.]+)")
    RE_STATUS = re.compile(r"(NORMAL TERMINATION|ERROR)")

    RE_LIGAND_CHARGE = re.compile(r"ligand_charge\s*=\s*(-?\d+)")
    RE_MODEL_CHARGE = re.compile(r"model_charge\s*=\s*(-?\d+)")
    RE_CHAIN = re.compile(r"chain\s*=\s*\[(.*?)\]", re.DOTALL)
    RE_REMOVE_BY_RESNAME = re.compile(r"remove_by_resname\s*=\s*\[(.*?)\]", re.DOTALL)
    RE_REPLACEMENT_TYPE = re.compile(r"replacement_type\s*=\s*'([^']+)'")
    RE_MODEL_NAME = re.compile(r"model_name_after_repl\s*=\s*'([^']+)'")

    RE_SHIFTS = re.compile(r"WARNING\s+([A-Z0-9']+)\s*@\s*([A-Z]+)\((\d+)\)\s+has shift\s+([\d\.]+)\s*>\s*1\.0 A!")

    RE_ENERGY_1 = re.compile(r"Energy of complex 1 after optimization:\s+(-?[\d\.]+)\s+h")
    RE_ENERGY_2 = re.compile(r"Energy of complex 2 after optimization:\s+(-?[\d\.]+)\s+h")
    RE_DDG = re.compile(r"Relative binding energy, ddG[^:]*:\s+(-?[\d\.]+)\s+kcal/mol")
    RE_ACTIVITY = re.compile(r"Activity ratio, exp\(-ddG/RT\):\s+([\d\.]+)")

    @staticmethod
    def parse_array(text: str) -> List[str]:
        """Очистка и парсинг строкового представления списка."""
        items = []
        for item in text.split(','):
            clean = item.strip().strip("'").strip('"').strip()
            if clean:
                items.append(clean)
        return items

    @staticmethod
    def parse_file(file_path: Path) -> LogData:
        """Сплошное чтение и парсинг файла."""
        try:
            content = file_path.read_text(encoding='utf-8')
        except Exception as e:
            raise RuntimeError(f"Ошибка чтения файла {file_path}: {e}")

        data = LogData()

        # Meta
        if m := BRSCCPParser.RE_VERSION.search(content):
            data.metadata.brsccp_version = m.group(1)
        if m := BRSCCPParser.RE_RUN_TIME.search(content):
            data.metadata.total_run_time = m.group(1)
        if m := BRSCCPParser.RE_STATUS.search(content):
            data.metadata.status = m.group(1)

        # Parameters
        if m := BRSCCPParser.RE_LIGAND_CHARGE.search(content):
            data.parameters.ligand_charge = int(m.group(1))
        if m := BRSCCPParser.RE_MODEL_CHARGE.search(content):
            data.parameters.model_charge = int(m.group(1))
        if m := BRSCCPParser.RE_CHAIN.search(content):
            data.parameters.chain = BRSCCPParser.parse_array(m.group(1))
        if m := BRSCCPParser.RE_REMOVE_BY_RESNAME.search(content):
            data.parameters.remove_by_resname = BRSCCPParser.parse_array(m.group(1))
        if m := BRSCCPParser.RE_REPLACEMENT_TYPE.search(content):
            data.parameters.replacement_type = m.group(1)
        if m := BRSCCPParser.RE_MODEL_NAME.search(content):
            data.parameters.model_name_after_repl = m.group(1)

        # Shifts
        for m in BRSCCPParser.RE_SHIFTS.finditer(content):
            data.shifts.append(
                Shift(
                    atom=m.group(1),
                    residue=m.group(2),
                    resid=int(m.group(3)),
                    shift=float(m.group(4))
                )
            )

        # Thermodynamics
        if m := BRSCCPParser.RE_ENERGY_1.search(content):
            data.thermodynamics.energy_complex_1 = float(m.group(1))
        if m := BRSCCPParser.RE_ENERGY_2.search(content):
            data.thermodynamics.energy_complex_2 = float(m.group(1))
        if m := BRSCCPParser.RE_DDG.search(content):
            data.thermodynamics.ddg = float(m.group(1))
        if m := BRSCCPParser.RE_ACTIVITY.search(content):
            data.thermodynamics.activity_ratio = float(m.group(1))

        return data


def export_json(data: LogData, output_path: Path) -> None:
    """Экспорт данных в иерархический JSON."""
    result: Dict[str, Any] = {
        "metadata": {
            "version": data.metadata.brsccp_version,
            "run_time": data.metadata.total_run_time,
            "status": data.metadata.status
        },
        "parameters": asdict(data.parameters),
        "shifts": [asdict(s) for s in data.shifts],
        "thermodynamics": {
            "energy_complex_1_h": data.thermodynamics.energy_complex_1,
            "energy_complex_2_h": data.thermodynamics.energy_complex_2,
            "ddg_kcal_mol": data.thermodynamics.ddg,
            "activity_ratio": data.thermodynamics.activity_ratio
        }
    }
    output_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')


def export_csv(data: LogData, base_path: Path) -> None:
    """Экспорт данных в связанные CSV-файлы."""
    main_path = base_path.with_name(f"{base_path.stem}_main.csv")
    shifts_path = base_path.with_name(f"{base_path.stem}_shifts.csv")

    # Основная таблица (Metadata, Parameters, Thermodynamics)
    with main_path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([
            "version", "run_time", "status",
            "ligand_charge", "model_charge", "chain", "remove_by_resname",
            "replacement_type", "model_name_after_repl",
            "energy_complex_1_h", "energy_complex_2_h", "ddg_kcal_mol", "activity_ratio"
        ])

        writer.writerow([
            data.metadata.brsccp_version, data.metadata.total_run_time, data.metadata.status,
            data.parameters.ligand_charge, data.parameters.model_charge,
            "|".join(data.parameters.chain) if data.parameters.chain else None,
            "|".join(data.parameters.remove_by_resname) if data.parameters.remove_by_resname else None,
            data.parameters.replacement_type, data.parameters.model_name_after_repl,
            data.thermodynamics.energy_complex_1, data.thermodynamics.energy_complex_2,
            data.thermodynamics.ddg, data.thermodynamics.activity_ratio
        ])

    # Таблица структурных предупреждений
    with shifts_path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(["model_name", "atom", "residue", "resid", "shift"])

        model_name = data.parameters.model_name_after_repl or ""
        for shift in data.shifts:
            writer.writerow([
                model_name,
                shift.atom,
                shift.residue,
                shift.resid,
                shift.shift
            ])


def main():
    parser = argparse.ArgumentParser(description="Автоматизированный парсер логов BRSCCP")
    parser.add_argument("log_file", type=str, help="Путь к входному .log файлу")
    parser.add_argument("--json", action="store_true", help="Экспортировать в формате JSON")
    parser.add_argument("--csv", action="store_true", help="Экспортировать в формате CSV")

    args = parser.parse_args()
    log_path = Path(args.log_file)

    if not args.json and not args.csv:
        parser.error("Пожалуйста, укажите хотя бы один формат экспорта: --json или --csv")

    if not log_path.exists():
        print(f"Ошибка: Входной файл {log_path} не найден.")
        return

    try:
        data = BRSCCPParser.parse_file(log_path)
    except Exception as e:
        print(e)
        return

    if args.json:
        json_path = log_path.with_suffix('.json')
        export_json(data, json_path)
        print(f"[+] Данные успешно сохранены в {json_path}")

    if args.csv:
        export_csv(data, log_path)
        print(f"[+] Данные успешно сохранены в {log_path.stem}_main.csv и {log_path.stem}_shifts.csv")


if __name__ == "__main__":
    main()
