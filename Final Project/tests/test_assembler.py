"""Tests for src/assembler.py."""

import os
import sys

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from assembler import AsmError, assemble, assemble_to_hex  # noqa: E402
from isa import HALT_WORD, NOP_WORD  # noqa: E402
from loader import load_program, parse_program  # noqa: E402


def words(text):
    rows, _ = assemble(text)
    return [w for w, _, _ in rows]


# Encodings checked against the M2 card (same values as tests/test_isa.py).
@pytest.mark.parametrize(
    "line, word",
    [
        ("ADD R3, R3, R2", 0x16D0),
        ("JAL R7, 32", 0xDE20),
        ("LD R1, [16]", 0x8210),
        ("LDR R2, [R1]", 0x9440),
        ("ST R3, [20]", 0xA614),
        ("SHL R1", 0x6200),
        ("SHL R1, R1", 0x6200),
        ("JR R7", 0xEE00),
        ("NOP", NOP_WORD),
        ("HALT", HALT_WORD),
    ],
)
def test_single_instruction_encodings(line, word):
    assert words(line) == [word]


def test_numeric_branch_target_is_an_absolute_address():
    # BNE at address 0 with target 0: offset = 0 - (0 + 1) = -1
    assert words("BNE R1, R5, 0\n") == [0xC000 | 1 << 9 | 5 << 6 | 0x3F]


def test_label_branch_offset_is_relative_to_next_word():
    text = "loop: NOP\nNOP\nBNE R1, R5, loop\n"
    assert words(text)[2] == (0xC000 | 1 << 9 | 5 << 6 | ((0 - 3) & 0x3F))


def test_forward_label_for_jal():
    text = "JAL R7, sub\nHALT\nsub: JR R7\n"
    assert words(text)[0] == 0xDE00 | 7 << 9 | 2


def test_equ_name_in_memory_operand():
    text = "buf .equ 40\nST R3, [buf]\n"
    assert words(text) == [0xA000 | 3 << 9 | 40]


def test_data_section_is_collected():
    _, data = assemble("HALT\n.data\n8 1\n16 0x0D\n")
    assert data == {8: 1, 16: 13}


def test_hex_output_loads_back():
    source = "LD R1, [8]\nADD R2, R1, R1\nHALT\n.data\n8 5\n"
    program = parse_program(assemble_to_hex(source))
    assert program.words == [0x8000 | 1 << 9 | 8, 0x1000 | 2 << 9 | 1 << 6 | 1 << 3, 0]
    assert program.data == {8: 5}


def test_all_benchmarks_assemble_to_their_hex_words():
    programs = os.path.join(HERE, "..", "programs")
    for name in ("b1_array_sum", "b2_standalone", "b3_function_call", "b4_max"):
        with open(os.path.join(programs, f"{name}.asm"), encoding="utf-8") as f:
            rows, _ = assemble(f.read())
        expected = load_program(os.path.join(programs, f"{name}.hex")).words
        assert [w for w, _, _ in rows] == expected, name


@pytest.mark.parametrize(
    "source, line",
    [
        ("HALT\nFOO R1\n", 2),                 # unknown mnemonic
        ("ADD R1, R2\n", 1),                   # too few operands
        ("ADD R1, R2, R9\n", 1),               # bad register
        ("BNE R1, R5, nowhere\n", 1),          # unknown label
        ("x: NOP\nx: NOP\n", 2),               # label defined twice
        ("NOP\n\nLD R1, 16\n", 3),             # memory operand needs brackets
        (".data\n8 300\n", 2),                 # value does not fit in 8 bits
        ("SHL R1, R2\n", 1),                   # shift needs the same register
    ],
)
def test_errors_report_the_line_number(source, line):
    with pytest.raises(AsmError) as info:
        assemble(source)
    assert info.value.line_no == line
    assert str(info.value).startswith(f"line {line}:")


def test_branch_out_of_range_is_an_error():
    body = "NOP\n" * 40
    with pytest.raises(AsmError):
        assemble(f"far: NOP\n{body}BEQ R0, R0, far\n")
