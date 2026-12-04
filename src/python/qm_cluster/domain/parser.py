"""Read the printed results of one BRSCCP calculation."""

import math
import re
from collections.abc import Iterable
from typing import TypeVar
from .models import LogData, Shift

T = TypeVar("T")
NUMBER = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?")
DIRECTION = re.compile(
    r"\(\s*dG\(ligand\s+([12])\)\s*-\s*dG\(ligand\s+([12])\)\s*\)", re.I
)
SCALARS = {
    "version": r"\bbrsccp\s+version\s+([\d.]+)\s+from\s+[\d.]+",
    "time": r"TOTAL RUN TIME:\s*([\d:.]+)",
    "status": r"^[\t -]*(NORMAL TERMINATION|ERROR)\b",
}
SHIFT = re.compile(
    r"\bWARNING\s+([A-Z0-9']+)\s*@\s*([A-Z]+)\((\d+)\)\s+has shift\s+(\S+)\s*>\s*1\.0 A!"
)


def parse_array(text: str) -> list[str]:
    return [
        item
        for raw in text.split(",")
        if (item := raw.strip().strip("'").strip('"').strip())
    ]


def one(values: Iterable[T], field: str) -> T | None:
    found = iter(values)
    first = next(found, None)
    if any(item != first for item in found):
        raise ValueError(f"Конфликт значений {field} в одном логе")
    return first


def number(token: str) -> float:
    if not NUMBER.fullmatch(token):
        raise ValueError(f"Некорректное число: {token}")
    value = float(token)
    if not math.isfinite(value):
        raise ValueError(f"Число вне диапазона: {token}")
    return value


def quantity(text: str, label: str, unit: str = "") -> float | None:
    values = []
    for raw in re.findall(re.escape(label) + r":[ \t]*([^\n\r]*)", text):
        parts = raw.strip().split()
        if len(parts) != (2 if unit else 1) or (unit and parts[-1] != unit):
            raise ValueError(f"{label}: ожидалось число {unit}")
        values.append(number(parts[0]))
    return one(values, label)


def binding_energy(text: str) -> float | None:
    values = []
    for label, raw in re.findall(
        r"Relative binding energy, ddG([^:\n]*):[ \t]*([^\r\n]*)", text
    ):
        terms = raw.strip().split()
        if len(terms) != 2 or terms[1] != "kcal/mol":
            raise ValueError("ddG: ожидалось число в kcal/mol")
        value = number(terms[0])
        direction = DIRECTION.fullmatch(label.strip())
        if not label.strip() and value == 0:
            values.append(0.0)
        elif direction and direction[1] != direction[2]:
            values.append(value if direction[1] == "2" else -value)
        else:
            raise ValueError("ddG: неизвестный порядок лигандов")
    return one(values, "ddG")


def parse_text(content: str) -> LogData:
    data = LogData()
    meta, params, therm = data.metadata, data.parameters, data.thermodynamics
    for key, attr in (
        ("version", "brsccp_version"),
        ("time", "total_run_time"),
        ("status", "status"),
    ):
        setattr(meta, attr, one(re.findall(SCALARS[key], content, re.M | re.I), attr))
    # r_chain is a recognized BRSCCP setting outside the v1 export.
    seen_parameter = bool(re.search(r"^[ \t]*r_chain[ \t]*=[ \t]*\S", content, re.M))
    for attr in (
        "ligand_charge",
        "model_charge",
        "chain",
        "remove_by_resname",
        "replacement_type",
        "model_name_after_repl",
    ):
        prefix = r"^[ \t]*" + attr + r"[ \t]*=[ \t]*"
        if attr in ("chain", "remove_by_resname"):
            matches = re.findall(prefix + r"\[([^\]]*)\]", content, re.M)
            if matches:
                setattr(params, attr, one((parse_array(s) for s in matches), attr))
        elif attr.endswith("charge"):
            matches = re.findall(prefix + r"(\S+)", content, re.M)
            setattr(params, attr, one((int(s) for s in matches), attr))
        else:
            matches = re.findall(prefix + r"'([^']*)'", content, re.M)
            setattr(params, attr, one(matches, attr))
        seen_parameter |= bool(matches)
    data.shifts = [
        Shift(atom, residue, int(resid), number(shift))
        for atom, residue, resid, shift in SHIFT.findall(content)
    ]
    therm.energy_complex_1 = quantity(
        content, "Energy of complex 1 after optimization", "h"
    )
    therm.energy_complex_2 = quantity(
        content, "Energy of complex 2 after optimization", "h"
    )
    therm.ddg = binding_energy(content)
    therm.activity_ratio = quantity(content, "Activity ratio, exp(-ddG/RT)")
    recognized = (
        seen_parameter
        or data.shifts
        or any(v is not None for v in (*vars(meta).values(), *vars(therm).values()))
    )
    if content.strip() and not recognized:
        raise ValueError("Нет распознанных полей лога BRSCCP")
    return data

# Deliberate test on the PR branch to verify the architecture gate.
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from ..infrastructure import json_writer
