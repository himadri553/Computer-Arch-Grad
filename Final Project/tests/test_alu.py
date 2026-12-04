'''
test_alu.py
    - 

'''

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import alu as alu_mod  # noqa: E402
from alu import alu, equal, wrap  # noqa: E402
from isa import ALU_MNEMONICS  # noqa: E402


# ---------------------------------------------------------------------------
# Table and helpers
# ---------------------------------------------------------------------------
def test_table_covers_every_alu_mnemonic():
    assert set(alu_mod._OPERATIONS) == set(ALU_MNEMONICS)


def test_wrap_keeps_low_eight_bits():
    assert wrap(0) == 0
    assert wrap(255) == 255
    assert wrap(256) == 0
    assert wrap(257) == 1
    assert wrap(-1) == 255


# ---------------------------------------------------------------------------
# Normal results
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "op, a, b, expected",
    [
        ("ADD", 3, 14, 17),
        ("SUB", 14, 3, 11),
        ("AND", 0b1100, 0b1010, 0b1000),
        ("OR", 0b1100, 0b1010, 0b1110),
        ("XOR", 0b1100, 0b1010, 0b0110),
    ],
)
def test_two_operand_results(op, a, b, expected):
    assert alu(op, a, b) == expected


@pytest.mark.parametrize(
    "op, a, expected",
    [
        ("SHL", 1, 2),
        ("SHL", 5, 10),
        ("SHR", 2, 1),
        ("SHR", 7, 3),
    ],
)
def test_shift_results(op, a, expected):
    assert alu(op, a) == expected


# ---------------------------------------------------------------------------
# Benchmark values
# ---------------------------------------------------------------------------
def test_b1_sum_of_test_data():
    total = 0
    for value in (3, 14, 7, 0, 15, 9, 2, 11):
        total = alu("ADD", total, value)
    assert total == 61


def test_b2_shift_and_add_13_times_11():
    a, b, product = 13, 11, 0
    while b != 0:
        if alu("AND", b, 1):
            product = alu("ADD", product, a)
        a = alu("SHL", a)
        b = alu("SHR", b)
    assert product == 143


# ---------------------------------------------------------------------------
# Wrap-around
# ---------------------------------------------------------------------------
def test_add_wraps_past_255():
    assert alu("ADD", 200, 100) == 44
    assert alu("ADD", 255, 1) == 0


def test_sub_wraps_below_zero():
    assert alu("SUB", 0, 1) == 255
    assert alu("SUB", 3, 5) == 254


def test_shl_drops_bit_seven():
    assert alu("SHL", 0x80) == 0x00
    assert alu("SHL", 0xFF) == 0xFE


def test_shr_fills_high_bit_with_zero():
    assert alu("SHR", 0x01) == 0x00
    assert alu("SHR", 0xFF) == 0x7F


# ---------------------------------------------------------------------------
# One-operand ops ignore the second value
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("op", ["SHL", "SHR"])
def test_shift_ignores_second_operand(op):
    assert alu(op, 6, 0) == alu(op, 6, 99)


# ---------------------------------------------------------------------------
# Equality (used by BEQ and BNE)
# ---------------------------------------------------------------------------
def test_equal_true_for_same_values():
    assert equal(4, 4) is True
    assert equal(0, 0) is True


def test_equal_false_for_different_values():
    assert equal(4, 5) is False
    assert equal(0, 255) is False


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------
def test_unknown_operation_raises():
    with pytest.raises(ValueError):
        alu("MUL", 2, 3)


@pytest.mark.parametrize("a, b", [(-1, 0), (256, 0), (0, -1), (0, 256)])
def test_out_of_range_inputs_raise(a, b):
    with pytest.raises(ValueError):
        alu("ADD", a, b)


def test_non_integer_input_raises():
    with pytest.raises(TypeError):
        alu("ADD", 1.5, 2)


def test_bool_input_raises():
    with pytest.raises(TypeError):
        alu("ADD", True, 2)
