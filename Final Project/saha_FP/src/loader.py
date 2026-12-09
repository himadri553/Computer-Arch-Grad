"""Load a machine-code program file into instruction and data memory.

File format
-----------
  * Comments start with '#' or ';' and run to the end of the line.
  * Blank lines are ignored.
  * Code section (the default): one instruction per line.
      - Hex needs the 0x prefix:    0x16D0
      - Binary needs the 0b prefix: 0b0001011011010000
      - Shorter values are fine; they are treated as zero-extended.
  * Data section: a line containing only '.data' starts it.
      Each line after it is:  address value
      - Numbers may be 0x hex, 0b binary, or plain decimal.
      - Addresses 0..255, values 0..255. Each address may appear once.

Errors raise LoadError with the line number.
"""

from dataclasses import dataclass, field

from isa import ADDR_MASK, INSTR_BITS, WORD_MASK

MEM_SIZE = ADDR_MASK + 1
COMMENT_MARKERS = ("#", ";")
DATA_DIRECTIVE = ".data"


class LoadError(ValueError):
    """Raised for any problem in a program file."""


@dataclass
class Program:
    """A parsed program: code words start at address 0; data maps address -> value."""

    words: list = field(default_factory=list)
    data: dict = field(default_factory=dict)


def _strip_comment(line):
    for marker in COMMENT_MARKERS:
        index = line.find(marker)
        if index != -1:
            line = line[:index]
    return line.strip()


def _to_int(token, base, lineno, what):
    try:
        return int(token, base)
    except ValueError:
        raise LoadError(f"line {lineno}: bad {what} {token!r}") from None


def _parse_instruction(token, lineno):
    """Code section: the value must have a 0x or 0b prefix."""
    lower = token.lower()
    if lower.startswith("0x"):
        value = _to_int(lower[2:], 16, lineno, "hex instruction")
    elif lower.startswith("0b"):
        value = _to_int(lower[2:], 2, lineno, "binary instruction")
    else:
        raise LoadError(
            f"line {lineno}: instruction must start with 0x or 0b, got {token!r}"
        )
    if not 0 <= value < (1 << INSTR_BITS):
        raise LoadError(f"line {lineno}: instruction must fit in {INSTR_BITS} bits")
    return value


def _parse_number(token, lineno, what):
    """Data section: 0x hex, 0b binary, or plain decimal."""
    lower = token.lower()
    if lower.startswith("0x"):
        return _to_int(lower[2:], 16, lineno, what)
    if lower.startswith("0b"):
        return _to_int(lower[2:], 2, lineno, what)
    return _to_int(lower, 10, lineno, what)


def parse_program(text):
    """Parse program text and return a Program. Raises LoadError on bad input."""
    program = Program()
    in_data = False

    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = _strip_comment(raw)
        if not line:
            continue

        if line.lower() == DATA_DIRECTIVE:
            in_data = True
            continue

        if in_data:
            parts = line.split()
            if len(parts) != 2:
                raise LoadError(f"line {lineno}: data line must be 'address value'")
            addr = _parse_number(parts[0], lineno, "address")
            value = _parse_number(parts[1], lineno, "value")
            if not 0 <= addr < MEM_SIZE:
                raise LoadError(f"line {lineno}: data address {addr} is out of range")
            if not 0 <= value <= WORD_MASK:
                raise LoadError(f"line {lineno}: data value {value} is out of range")
            if addr in program.data:
                raise LoadError(f"line {lineno}: data address {addr} is set twice")
            program.data[addr] = value
        else:
            parts = line.split()
            if len(parts) != 1:
                raise LoadError(f"line {lineno}: one instruction per line")
            program.words.append(_parse_instruction(parts[0], lineno))

    if len(program.words) > MEM_SIZE:
        raise LoadError(
            f"program has {len(program.words)} instructions; "
            f"instruction memory holds {MEM_SIZE}"
        )
    return program


def load_program(path):
    """Read a program file from disk and parse it."""
    with open(path, encoding="utf-8") as f:
        return parse_program(f.read())


def load_into(program, imem, dmem):
    """Copy a parsed Program into the instruction and data memories."""
    for addr, word in enumerate(program.words):
        imem.load(addr, word)
    for addr, value in program.data.items():
        dmem.write(addr, value)
