"""Tests for src/loader.py."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from loader import LoadError, load_into, load_program, parse_program  # noqa: E402
from memory import DataMemory, InstructionMemory  # noqa: E402


# ---------------------------------------------------------------------------
# Code section
# ---------------------------------------------------------------------------
def test_hex_instructions_are_parsed():
    prog = parse_program("0x16D0\n0x8210\n0x0000\n")
    assert prog.words == [0x16D0, 0x8210, 0x0000]


def test_binary_instructions_are_parsed():
    prog = parse_program("0b0001011011010000\n")
    assert prog.words == [0x16D0]


def test_short_values_are_zero_extended():
    prog = parse_program("0b1\n0x5\n")
    assert prog.words == [1, 5]


def test_prefix_is_case_insensitive():
    prog = parse_program("0X16d0\n0B1\n")
    assert prog.words == [0x16D0, 1]


def test_comments_and_blank_lines_are_ignored():
    text = """
    # full line comment
    ; another comment style

    0x16D0   # ADD R3, R3, R2
    0x0000   ; HALT
    """
    assert parse_program(text).words == [0x16D0, 0x0000]


def test_empty_program_has_no_words():
    prog = parse_program("# nothing here\n")
    assert prog.words == []
    assert prog.data == {}


def test_code_without_prefix_raises_with_line_number():
    with pytest.raises(LoadError, match="line 2"):
        parse_program("0x16D0\n16D0\n")


def test_two_tokens_on_one_instruction_line_raise():
    with pytest.raises(LoadError, match="line 1"):
        parse_program("0x16D0 0x0000\n")


def test_bad_hex_digits_raise():
    with pytest.raises(LoadError, match="line 1"):
        parse_program("0xZZ\n")


def test_instruction_too_wide_raises():
    with pytest.raises(LoadError, match="line 1"):
        parse_program("0x10000\n")


def test_too_many_instructions_raises():
    text = "0x0000\n" * 257
    with pytest.raises(LoadError, match="257"):
        parse_program(text)


def test_256_instructions_is_allowed():
    text = "0x0000\n" * 256
    assert len(parse_program(text).words) == 256


# ---------------------------------------------------------------------------
# Data section
# ---------------------------------------------------------------------------
def test_data_section_with_decimal_values():
    text = """
    0x16D0
    .data
    16 3
    17 14
    """
    prog = parse_program(text)
    assert prog.words == [0x16D0]
    assert prog.data == {16: 3, 17: 14}


def test_data_section_accepts_hex_and_binary():
    text = ".data\n0x10 0x0F\n0b10001 0b11111111\n"
    prog = parse_program(text)
    assert prog.data == {16: 15, 17: 255}


def test_data_section_can_be_empty():
    prog = parse_program("0x0000\n.data\n")
    assert prog.data == {}


def test_data_directive_is_case_insensitive():
    prog = parse_program("0x0000\n.DATA\n8 1\n")
    assert prog.data == {8: 1}


def test_data_line_needs_two_fields():
    with pytest.raises(LoadError, match="line 2"):
        parse_program(".data\n16\n")


def test_data_address_out_of_range_raises():
    with pytest.raises(LoadError, match="line 2"):
        parse_program(".data\n256 1\n")


def test_data_value_out_of_range_raises():
    with pytest.raises(LoadError, match="line 2"):
        parse_program(".data\n16 256\n")


def test_data_address_set_twice_raises():
    with pytest.raises(LoadError, match="line 3"):
        parse_program(".data\n16 1\n16 2\n")


def test_bad_data_number_raises():
    with pytest.raises(LoadError, match="line 2"):
        parse_program(".data\n16 abc\n")


# ---------------------------------------------------------------------------
# Loading into memory
# ---------------------------------------------------------------------------
def test_load_into_fills_both_memories():
    prog = parse_program("0x8210\n0x0000\n.data\n16 9\n")
    imem = InstructionMemory()
    dmem = DataMemory()
    load_into(prog, imem, dmem)
    assert imem.fetch(0) == 0x8210
    assert imem.fetch(1) == 0x0000
    assert imem.fetch(2) == 0x0000  # unused slots stay zero (HALT)
    assert dmem.read(16) == 9


def test_load_program_reads_a_file(tmp_path):
    path = tmp_path / "b1.hex"
    path.write_text("# test\n0x16D0\n.data\n8 1\n", encoding="utf-8")
    prog = load_program(str(path))
    assert prog.words == [0x16D0]
    assert prog.data == {8: 1}


def test_load_program_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_program(str(tmp_path / "nope.hex"))
