import re
from typing import List
from .models import LogData, Shift

RE_VERSION = re.compile(r"brsccp\s+version\s+([\d\.]+)\s+from\s+[\d\.]+")
RE_RUN_TIME = re.compile(r"TOTAL RUN TIME:\s+([\d:\.]+)")
RE_STATUS = re.compile(r"(NORMAL TERMINATION|ERROR)")

RE_LIGAND_CHARGE = re.compile(r"ligand_charge\s*=\s*(-?\d+)")
RE_MODEL_CHARGE = re.compile(r"model_charge\s*=\s*(-?\d+)")
RE_CHAIN = re.compile(r"chain\s*=\s*\[(.*?)\]", re.DOTALL)
RE_REMOVE_BY_RESNAME = re.compile(r"remove_by_resname\s*=\s*\[(.*?)\]", re.DOTALL)
RE_REPLACEMENT_TYPE = re.compile(r"replacement_type\s*=\s*'([^']+)'")
RE_MODEL_NAME = re.compile(r"model_name_after_repl\s*=\s*'([^']+)'")

RE_SHIFTS = re.compile(
    r"WARNING\s+([A-Z0-9']+)\s*@\s*([A-Z]+)\((\d+)\)\s+has shift\s+([\d\.]+)\s*>\s*1\.0 A!"
)

RE_ENERGY_1 = re.compile(r"Energy of complex 1 after optimization:\s+(-?[\d\.]+)\s+h")
RE_ENERGY_2 = re.compile(r"Energy of complex 2 after optimization:\s+(-?[\d\.]+)\s+h")
RE_DDG = re.compile(r"Relative binding energy, ddG[^:]*:\s+(-?[\d\.]+)\s+kcal/mol")
RE_ACTIVITY = re.compile(r"Activity ratio, exp\(-ddG/RT\):\s+([\d\.]+)")


def parse_array(text: str) -> List[str]:
    """Очистка и парсинг строкового представления списка."""
    items = []
    for item in text.split(","):
        clean = item.strip().strip("'").strip('"').strip()
        if clean:
            items.append(clean)
    return items


def parse_text(content: str) -> LogData:
    data = LogData()

    # Meta
    if m := RE_VERSION.search(content):
        data.metadata.brsccp_version = m.group(1)
    if m := RE_RUN_TIME.search(content):
        data.metadata.total_run_time = m.group(1)
    if m := RE_STATUS.search(content):
        data.metadata.status = m.group(1)

    # Parameters
    if m := RE_LIGAND_CHARGE.search(content):
        data.parameters.ligand_charge = int(m.group(1))
    if m := RE_MODEL_CHARGE.search(content):
        data.parameters.model_charge = int(m.group(1))
    if m := RE_CHAIN.search(content):
        data.parameters.chain = parse_array(m.group(1))
    if m := RE_REMOVE_BY_RESNAME.search(content):
        data.parameters.remove_by_resname = parse_array(m.group(1))
    if m := RE_REPLACEMENT_TYPE.search(content):
        data.parameters.replacement_type = m.group(1)
    if m := RE_MODEL_NAME.search(content):
        data.parameters.model_name_after_repl = m.group(1)

    # Shifts
    for m in RE_SHIFTS.finditer(content):
        data.shifts.append(
            Shift(
                atom=m.group(1),
                residue=m.group(2),
                resid=int(m.group(3)),
                shift=float(m.group(4)),
            )
        )

    # Thermodynamics
    if m := RE_ENERGY_1.search(content):
        data.thermodynamics.energy_complex_1 = float(m.group(1))
    if m := RE_ENERGY_2.search(content):
        data.thermodynamics.energy_complex_2 = float(m.group(1))
    if m := RE_DDG.search(content):
        data.thermodynamics.ddg = float(m.group(1))
    if m := RE_ACTIVITY.search(content):
        data.thermodynamics.activity_ratio = float(m.group(1))

    return data
