"""Tests for src/regfile.py."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from regfile import RegisterFile  # noqa: E402


def test_starts_all_zero():
    rf = RegisterFile()
    assert rf.snapshot() == [0] * 8


def test_write_then_read():
    rf = RegisterFile()
    rf.write(3, 42)
    assert rf.read(3) == 42


def test_writes_do_not_touch_other_registers():
    rf = RegisterFile()
    rf.write(3, 42)
    assert rf.snapshot() == [0, 0, 0, 42, 0, 0, 0, 0]


def test_r0_is_a_normal_register():
    rf = RegisterFile()
    rf.write(0, 7)
    assert rf.read(0) == 7


def test_all_eight_registers_are_independent():
    rf = RegisterFile()
    for n in range(8):
        rf.write(n, n + 10)
    assert rf.snapshot() == [10, 11, 12, 13, 14, 15, 16, 17]


def test_overwrite_replaces_value():
    rf = RegisterFile()
    rf.write(1, 5)
    rf.write(1, 9)
    assert rf.read(1) == 9


def test_boundary_values_are_stored():
    rf = RegisterFile()
    rf.write(2, 0)
    rf.write(2, 255)
    assert rf.read(2) == 255


def test_snapshot_is_a_copy():
    rf = RegisterFile()
    snap = rf.snapshot()
    snap[0] = 99
    assert rf.read(0) == 0


def test_reset_clears_all_registers():
    rf = RegisterFile()
    rf.write(4, 200)
    rf.reset()
    assert rf.snapshot() == [0] * 8


@pytest.mark.parametrize("n", [-1, 8, 15])
def test_bad_register_number_raises(n):
    rf = RegisterFile()
    with pytest.raises(ValueError):
        rf.read(n)
    with pytest.raises(ValueError):
        rf.write(n, 1)


@pytest.mark.parametrize("value", [-1, 256])
def test_value_out_of_range_raises(value):
    rf = RegisterFile()
    with pytest.raises(ValueError):
        rf.write(0, value)


def test_non_int_register_raises():
    rf = RegisterFile()
    with pytest.raises(TypeError):
        rf.read(1.0)


def test_bool_value_raises():
    rf = RegisterFile()
    with pytest.raises(TypeError):
        rf.write(0, True)
