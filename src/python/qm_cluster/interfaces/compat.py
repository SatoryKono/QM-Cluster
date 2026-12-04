from ..domain.parser import parse_array
from ..composition.wiring import parse_file


class BRSCCPParser:
    """Stable source-checkout and package facade."""

    parse_array = staticmethod(parse_array)
    parse_file = staticmethod(parse_file)
