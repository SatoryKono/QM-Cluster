"""Compatible entry point for source checkouts, including calls outside the clone."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "src" / "python"))
from qm_cluster._legacy import (
    BRSCCPParser,
    LogData,
    MetaData,
    Parameters,
    Shift,
    Thermodynamics,
    export_csv,
    export_json,
    main,
)

__all__ = [
    "BRSCCPParser",
    "LogData",
    "MetaData",
    "Parameters",
    "Shift",
    "Thermodynamics",
    "export_csv",
    "export_json",
    "main",
]

if __name__ == "__main__":
    main()
