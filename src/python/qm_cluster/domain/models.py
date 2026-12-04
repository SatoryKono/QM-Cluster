from dataclasses import dataclass, field
from typing import Optional, List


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
