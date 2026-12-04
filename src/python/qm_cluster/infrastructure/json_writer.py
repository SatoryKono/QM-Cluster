import json
from pathlib import Path
from typing import Dict, Any
from dataclasses import asdict
from ..domain.models import LogData


def export_json(data: LogData, output_path: Path) -> None:
    """Экспорт данных в иерархический JSON."""
    result: Dict[str, Any] = {
        "metadata": {
            "version": data.metadata.brsccp_version,
            "run_time": data.metadata.total_run_time,
            "status": data.metadata.status,
        },
        "parameters": asdict(data.parameters),
        "shifts": [asdict(s) for s in data.shifts],
        "thermodynamics": {
            "energy_complex_1_h": data.thermodynamics.energy_complex_1,
            "energy_complex_2_h": data.thermodynamics.energy_complex_2,
            "ddg_incompatible": data.thermodynamics.ddg,
            "activity_ratio": data.thermodynamics.activity_ratio,
        },
    }
    output_path.write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
