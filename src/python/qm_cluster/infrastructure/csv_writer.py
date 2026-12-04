import csv
from pathlib import Path
from ..domain.models import LogData


def write_csv(data: LogData, base_path: Path) -> None:
    """Экспорт данных в связанные CSV-файлы."""
    for items in (data.parameters.chain, data.parameters.remove_by_resname):
        if any("|" in value for value in items):
            raise ValueError("CSV v1: разделитель | внутри элемента списка")
    main_path = base_path.with_name(f"{base_path.stem}_main.csv")
    shifts_path = base_path.with_name(f"{base_path.stem}_shifts.csv")

    # Основная таблица (Metadata, Parameters, Thermodynamics)
    with main_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "version",
                "run_time",
                "status",
                "ligand_charge",
                "model_charge",
                "chain",
                "remove_by_resname",
                "replacement_type",
                "model_name_after_repl",
                "energy_complex_1_h",
                "energy_complex_2_h",
                "ddg_incompatible",
                "activity_ratio",
            ]
        )

        writer.writerow(
            [
                data.metadata.brsccp_version,
                data.metadata.total_run_time,
                data.metadata.status,
                data.parameters.ligand_charge,
                data.parameters.model_charge,
                "|".join(data.parameters.chain) if data.parameters.chain else None,
                "|".join(data.parameters.remove_by_resname)
                if data.parameters.remove_by_resname
                else None,
                data.parameters.replacement_type,
                data.parameters.model_name_after_repl,
                data.thermodynamics.energy_complex_1,
                data.thermodynamics.energy_complex_2,
                data.thermodynamics.ddg,
                data.thermodynamics.activity_ratio,
            ]
        )

    # Таблица структурных предупреждений
    with shifts_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["model_name", "atom", "residue", "resid", "shift"])

        model_name = data.parameters.model_name_after_repl or ""
        for shift in data.shifts:
            writer.writerow(
                [model_name, shift.atom, shift.residue, shift.resid, shift.shift]
            )
