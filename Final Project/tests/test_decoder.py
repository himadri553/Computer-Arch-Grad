import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from decoder import DecodeError, Instruction, decode, sign_extend  # noqa: E402
from isa import MNEMONICS, OP_RESERVED  # noqa: E402


# ---------------------------------------------------------------------------
# sign_extend
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "value, bits, expected",
    [
        (0b111100, 6, -4),
        (0b100000, 6, -32),
        (0b011111, 6, 31),
        (0b000000, 6, 0),
        (0xFF, 8, -1),
        (0x7F, 8, 127),
    ],
)
def test_sign_extend(value, bits, expected):
    assert sign_extend(value, bits) == expected


# ---------------------------------------------------------------------------
# Card words decode to the expected fields
# ---------------------------------------------------------------------------
CARD_DECODES = [
    (0x16D0, "ADD", {"rd": 3, "rs": 3, "rt": 2}),
    (0x2298, "SUB", {"rd": 1, "rs": 2, "rt": 3}),
    (0x38B0, "AND", {"rd": 4, "rs": 2, "rt": 6}),
    (0x46C8, "OR", {"rd": 3, "rs": 3, "rt": 1}),
    (0x5248, "XOR", {"rd": 1, "rs": 1, "rt": 1}),
    (0x6200, "SHL", {"rd": 1}),
    (0x7400, "SHR", {"rd": 2}),
    (0x8210, "LD", {"rd": 1, "addr": 16}),
    (0x8808, "LD", {"rd": 4, "addr": 8}),
    (0x9440, "LDR", {"rd": 2, "rs": 1}),
    (0xA60A, "ST", {"rs": 3, "addr": 10}),
    (0xB54E, "BEQ", {"rs": 2, "rt": 5, "offset": 14}),
    (0xB943, "BEQ", {"rs": 4, "rt": 5, "offset": 3}),
    (0xBB73, "BEQ", {"rs": 5, "rt": 5, "offset": -13}),
    (0xC37C, "BNE", {"rs": 1, "rt": 5, "offset": -4}),
    (0xDE20, "JAL", {"rd": 7, "addr": 32}),
    (0xEE00, "JR", {"rs": 7}),
    (0x0000, "HALT", {}),
    (0x4000, "OR", {"rd": 0, "rs": 0, "rt": 0}),
]


@pytest.mark.parametrize("word, mnemonic, fields", CARD_DECODES)
def test_card_word_decodes(word, mnemonic, fields):
    instr = decode(word)
    assert isinstance(instr, Instruction)
    assert instr.word == word
    assert instr.mnemonic == mnemonic
    for name, value in fields.items():
        assert getattr(instr, name) == value, name
    # Fields the format does not use must stay None.
    for name in ("rd", "rs", "rt", "addr", "offset"):
        if name not in fields:
            assert getattr(instr, name) is None, name


def test_ld_puts_register_in_rd_and_st_puts_it_in_rs():
    assert decode(0x8210).rd == 1 and decode(0x8210).rs is None
    assert decode(0xA60A).rs == 3 and decode(0xA60A).rd is None


def test_jr_puts_register_in_rs():
    instr = decode(0xEE00)
    assert instr.rs == 7 and instr.rd is None


def test_shift_puts_register_in_rd():
    instr = decode(0x6200)
    assert instr.rd == 1 and instr.rs is None


# ---------------------------------------------------------------------------
# Flags
# ---------------------------------------------------------------------------
def test_halt_flag():
    assert decode(0x0000).is_halt is True
    assert decode(0x0000).is_nop is False


def test_nop_flag():
    assert decode(0x4000).is_nop is True
    assert decode(0x4000).is_halt is False


def test_ordinary_instruction_has_no_flags():
    instr = decode(0x16D0)
    assert instr.is_nop is False
    assert instr.is_halt is False


# ---------------------------------------------------------------------------
# Branch offset extremes
# ---------------------------------------------------------------------------
def test_offset_most_negative():
    assert decode(0xC000 | (0b100000)).offset == -32


def test_offset_most_positive():
    assert decode(0xC000 | (0b011111)).offset == 31


# ---------------------------------------------------------------------------
# Every opcode decodes when its operand fields are zero
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("opcode", sorted(MNEMONICS))
def test_every_opcode_decodes(opcode):
    instr = decode(opcode << 12)
    assert instr.mnemonic == MNEMONICS[opcode]
    assert instr.opcode == opcode


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------
def test_reserved_opcode_raises():
    with pytest.raises(DecodeError):
        decode(OP_RESERVED << 12)


@pytest.mark.parametrize(
    "word",
    [
        0x16D1,  # ADD: bit 0 set (must be 0)
        0x6201,  # SHL: bit 0 set
        0x8100,  # LD: bit 8 set
        0xDF20,  # JAL: bit 8 set
        0xEE01,  # JR: low bit set
        0x0001,  # HALT: low bit set
    ],
)
def test_unused_bits_must_be_zero(word):
    with pytest.raises(DecodeError):
        decode(word)


@pytest.mark.parametrize("word", [-1, 0x10000, 0x1FFFF])
def test_word_out_of_range_raises(word):
    with pytest.raises(DecodeError):
        decode(word)


def test_non_integer_raises():
    with pytest.raises(DecodeError):
        decode(1.5)


def test_bool_raises():
    with pytest.raises(DecodeError):
        decode(True)
