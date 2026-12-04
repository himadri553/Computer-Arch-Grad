'''
test_isa.py
    - 

'''

import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import pytest
import isa 

from isa import (  # noqa: E402
    FORMATS,
    HALT_WORD,
    MNEMONICS,
    NOP_WORD,
    OPCODES,
    OP_ADD,
    OP_AND,
    OP_BEQ,
    OP_BNE,
    OP_HALT,
    OP_JAL,
    OP_JR,
    OP_LD,
    OP_LDR,
    OP_OR,
    OP_RESERVED,
    OP_SHL,
    OP_SHR,
    OP_ST,
    OP_SUB,
    OP_XOR,
)


# ---------------------------------------------------------------------------
# Local field packers. These follow the bit layouts on the M2 card.
# They exist only for testing; the assembler will do the real encoding.
# ---------------------------------------------------------------------------
def r_type(op, rd, rs, rt):
    return (op << 12) | (rd << 9) | (rs << 6) | (rt << 3)


def r1_type(op, r):
    return (op << 12) | (r << 9)


def m_type(op, reg, addr):
    return (op << 12) | (reg << 9) | (addr & 0xFF)


def mi_type(op, rd, rs):
    return (op << 12) | (rd << 9) | (rs << 6)


def b_type(op, rs, rt, off):
    return (op << 12) | (rs << 9) | (rt << 6) | (off & 0x3F)


def j_type(op, rd, addr):
    return (op << 12) | (rd << 9) | (addr & 0xFF)


def h_type():
    return OP_HALT << 12


# ---------------------------------------------------------------------------
# Table consistency
# ---------------------------------------------------------------------------
def test_tables_are_consistent():
    isa.check_tables()


def test_every_mnemonic_has_a_format():
    assert set(OPCODES) == set(FORMATS)


def test_opcodes_are_unique_and_fit_four_bits():
    assert len(set(OPCODES.values())) == len(OPCODES)
    for op in OPCODES.values():
        assert 0 <= op <= 0b1111


def test_reserved_opcode_is_not_assigned():
    assert OP_RESERVED not in MNEMONICS


def test_there_are_fifteen_instructions():
    assert len(OPCODES) == 15


# ---------------------------------------------------------------------------
# Special words
# ---------------------------------------------------------------------------
def test_nop_is_or_r0_r0_r0():
    assert NOP_WORD == r_type(OP_OR, 0, 0, 0) == 0x4000


def test_halt_is_all_zeros():
    assert HALT_WORD == 0x0000 == h_type()


# ---------------------------------------------------------------------------
# Encodings from the M2 card and B2 listing
# ---------------------------------------------------------------------------
CARD_ENCODINGS = [
    # ALU instructions
    (r_type(OP_ADD, 3, 3, 2), 0x16D0),   # ADD R3, R3, R2
    (r_type(OP_SUB, 1, 2, 3), 0x2298),   # SUB R1, R2, R3
    (r_type(OP_AND, 4, 2, 6), 0x38B0),   # AND R4, R2, R6
    (r_type(OP_OR, 3, 3, 1), 0x46C8),    # OR R3, R3, R1
    (r_type(OP_XOR, 1, 1, 1), 0x5248),   # XOR R1, R1, R1
    (r_type(OP_XOR, 3, 3, 3), 0x56D8),   # XOR R3, R3, R3
    (r_type(OP_XOR, 5, 5, 5), 0x5B68),   # XOR R5, R5, R5
    (r1_type(OP_SHL, 1), 0x6200),        # SHL R1
    (r1_type(OP_SHR, 2), 0x7400),        # SHR R2

    # Loads and stores
    (m_type(OP_LD, 1, 16), 0x8210),      # LD R1, [16]
    (m_type(OP_LD, 2, 17), 0x8411),      # LD R2, [17]
    (m_type(OP_LD, 4, 8), 0x8808),       # LD R4, [8]
    (m_type(OP_LD, 5, 9), 0x8A09),       # LD R5, [9]
    (m_type(OP_LD, 6, 8), 0x8C08),       # LD R6, [8]
    (mi_type(OP_LDR, 2, 1), 0x9440),     # LDR R2, [R1]
    (m_type(OP_ST, 3, 10), 0xA60A),      # ST R3, [10]

    # Branches, jumps, and halt
    (b_type(OP_BEQ, 2, 5, 14), 0xB54E),  # BEQ R2, R5, +14
    (b_type(OP_BEQ, 4, 5, 3), 0xB943),   # BEQ R4, R5, +3
    (b_type(OP_BEQ, 5, 5, -13), 0xBB73), # BEQ R5, R5, -13 (always jump back)
    (b_type(OP_BNE, 1, 5, -4), 0xC37C),  # BNE R1, R5, -4
    (j_type(OP_JAL, 7, 6), 0xDE06),      # JAL R7, 6
    (j_type(OP_JAL, 7, 32), 0xDE20),     # JAL R7, 32
    (r1_type(OP_JR, 7), 0xEE00),         # JR R7
    (h_type(), 0x0000),                  # HALT
]


@pytest.mark.parametrize("word, expected", CARD_ENCODINGS)
def test_encoding_matches_card(word, expected):
    assert word == expected, f"got {word:#06x}, expected {expected:#06x}"


def test_all_card_encodings_fit_in_16_bits():
    for word, _ in CARD_ENCODINGS:
        assert 0 <= word <= 0xFFFF


def test_card_opcodes_match_the_table():
    # The top 4 bits of each encoding must be the opcode for that mnemonic.
    expected_top = {
        "ADD": 0x16D0, "SUB": 0x2298, "AND": 0x38B0, "OR": 0x46C8,
        "XOR": 0x5248, "SHL": 0x6200, "SHR": 0x7400, "LD": 0x8210,
        "LDR": 0x9440, "ST": 0xA60A, "BEQ": 0xB54E, "BNE": 0xC37C,
        "JAL": 0xDE06, "JR": 0xEE00, "HALT": 0x0000,
    }
    for name, word in expected_top.items():
        assert word >> 12 == OPCODES[name], name


# ---------------------------------------------------------------------------
# Field limits
# ---------------------------------------------------------------------------
def test_six_bit_offset_range_is_minus_32_to_31():
    # -32 is the most negative value; 31 is the most positive.
    assert b_type(OP_BEQ, 0, 0, -32) & 0x3F == 0b100000
    assert b_type(OP_BEQ, 0, 0, 31) & 0x3F == 0b011111


def test_negative_offset_four_is_111100():
    assert b_type(OP_BNE, 1, 5, -4) & 0x3F == 0b111100
