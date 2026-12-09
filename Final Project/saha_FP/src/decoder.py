from dataclasses import dataclass
from typing import Optional

from isa import (
    FMT_B,
    FMT_H,
    FMT_J,
    FMT_M,
    FMT_MI,
    FMT_R,
    FMT_R1,
    HALT_WORD,
    INSTR_BITS,
    MNEMONICS,
    NOP_WORD,
    OFF_BITS,
    OP_RESERVED,
    FORMATS,
)


class DecodeError(ValueError):
    """Raised when a word is not a valid instruction."""


@dataclass(frozen=True)
class Instruction:
    """One decoded instruction. Fields that a format does not use are None.

    rd, rs, rt : register numbers 0..7
    addr       : 8-bit address (LD, ST, JAL)
    offset     : signed 6-bit branch offset (BEQ, BNE)
    """

    word: int
    opcode: int
    mnemonic: str
    fmt: str
    rd: Optional[int] = None
    rs: Optional[int] = None
    rt: Optional[int] = None
    addr: Optional[int] = None
    offset: Optional[int] = None

    @property
    def is_nop(self):
        return self.word == NOP_WORD

    @property
    def is_halt(self):
        return self.word == HALT_WORD


def sign_extend(value, bits):
    """Read value as a two's-complement number of the given width."""
    sign = 1 << (bits - 1)
    return (value ^ sign) - sign


def _reg(word, shift):
    """Return the 3-bit register field that starts at bit `shift`."""
    return (word >> shift) & 0b111


def _require_zero(word, mask, mnemonic):
    """Raise DecodeError if any bit under mask is set."""
    if word & mask:
        raise DecodeError(
            f"{mnemonic}: unused bits must be zero in {word:#06x}"
        )


def decode(word):
    """Turn one 16-bit word into an Instruction.

    Raises DecodeError for a non-integer, a value outside 0..0xFFFF,
    the reserved opcode, or any set bit in an unused field.
    """
    if isinstance(word, bool) or not isinstance(word, int):
        raise DecodeError(f"word must be an int, got {type(word).__name__}")
    if not 0 <= word < (1 << INSTR_BITS):
        raise DecodeError(f"word must fit in {INSTR_BITS} bits, got {word}")

    opcode = word >> 12
    if opcode == OP_RESERVED:
        raise DecodeError(f"reserved opcode in word {word:#06x}")

    mnemonic = MNEMONICS[opcode]
    fmt = FORMATS[mnemonic]

    if fmt == FMT_H:
        _require_zero(word, 0x0FFF, mnemonic)
        return Instruction(word, opcode, mnemonic, fmt)

    if fmt == FMT_R:
        _require_zero(word, 0b111, mnemonic)
        return Instruction(
            word, opcode, mnemonic, fmt,
            rd=_reg(word, 9), rs=_reg(word, 6), rt=_reg(word, 3),
        )

    if fmt == FMT_R1:
        _require_zero(word, 0x1FF, mnemonic)
        reg = _reg(word, 9)
        if mnemonic == "JR":
            return Instruction(word, opcode, mnemonic, fmt, rs=reg)
        return Instruction(word, opcode, mnemonic, fmt, rd=reg)

    if fmt == FMT_M:
        _require_zero(word, 0x100, mnemonic)
        reg = _reg(word, 9)
        addr = word & 0xFF
        if mnemonic == "LD":
            return Instruction(word, opcode, mnemonic, fmt, rd=reg, addr=addr)
        return Instruction(word, opcode, mnemonic, fmt, rs=reg, addr=addr)

    if fmt == FMT_MI:
        _require_zero(word, 0x3F, mnemonic)
        return Instruction(
            word, opcode, mnemonic, fmt,
            rd=_reg(word, 9), rs=_reg(word, 6),
        )

    if fmt == FMT_B:
        return Instruction(
            word, opcode, mnemonic, fmt,
            rs=_reg(word, 9), rt=_reg(word, 6),
            offset=sign_extend(word & 0x3F, OFF_BITS),
        )

    if fmt == FMT_J:
        _require_zero(word, 0x100, mnemonic)
        return Instruction(
            word, opcode, mnemonic, fmt,
            rd=_reg(word, 9), addr=word & 0xFF,
        )

    raise DecodeError(f"no decoder for format {fmt!r}")  # pragma: no cover
