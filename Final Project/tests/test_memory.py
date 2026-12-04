"""Tests for src/memory.py."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from memory import DataMemory, InstructionMemory, MEM_SIZE  # noqa: E402


def test_both_memories_have_256_entries():
    assert MEM_SIZE == 256
    assert len(InstructionMemory().__dict__["_words"]) == 256
    assert len(DataMemory().snapshot()) == 256


# ---------------------------------------------------------------------------
# Instruction memory
# ---------------------------------------------------------------------------
def test_instruction_memory_starts_as_zero_words():
    imem = InstructionMemory()
    assert imem.fetch(0) == 0
    assert imem.fetch(255) == 0


def test_loaded_word_is_fetched():
    imem = InstructionMemory()
    imem.load(6, 0x8210)
    assert imem.fetch(6) == 0x8210


def test_instruction_memory_holds_full_16_bits():
    imem = InstructionMemory()
    imem.load(0, 0xFFFF)
    assert imem.fetch(0) == 0xFFFF


def test_instruction_memory_has_no_write_method():
    # Execution must not change the program; only load() can store.
    imem = InstructionMemory()
    assert not hasattr(imem, "write")


@pytest.mark.parametrize("addr", [-1, 256])
def test_instruction_address_out_of_range_raises(addr):
    imem = InstructionMemory()
    with pytest.raises(ValueError):
        imem.fetch(addr)
    with pytest.raises(ValueError):
        imem.load(addr, 0)


@pytest.mark.parametrize("word", [-1, 0x10000])
def test_instruction_word_out_of_range_raises(word):
    imem = InstructionMemory()
    with pytest.raises(ValueError):
        imem.load(0, word)


# ---------------------------------------------------------------------------
# Data memory
# ---------------------------------------------------------------------------
def test_data_memory_starts_as_zero():
    dmem = DataMemory()
    assert dmem.read(0) == 0
    assert dmem.read(255) == 0


def test_data_write_then_read():
    dmem = DataMemory()
    dmem.write(10, 61)
    assert dmem.read(10) == 61


def test_data_writes_stay_in_their_own_address():
    dmem = DataMemory()
    dmem.write(8, 1)
    dmem.write(9, 8)
    assert dmem.read(8) == 1
    assert dmem.read(9) == 8
    assert dmem.read(10) == 0


def test_data_boundary_values():
    dmem = DataMemory()
    dmem.write(0, 0)
    dmem.write(0, 255)
    assert dmem.read(0) == 255


def test_data_snapshot_is_a_copy():
    dmem = DataMemory()
    dmem.write(16, 13)
    snap = dmem.snapshot()
    snap[16] = 0
    assert dmem.read(16) == 13


@pytest.mark.parametrize("addr", [-1, 256])
def test_data_address_out_of_range_raises(addr):
    dmem = DataMemory()
    with pytest.raises(ValueError):
        dmem.read(addr)
    with pytest.raises(ValueError):
        dmem.write(addr, 0)


@pytest.mark.parametrize("value", [-1, 256])
def test_data_value_out_of_range_raises(value):
    dmem = DataMemory()
    with pytest.raises(ValueError):
        dmem.write(0, value)


def test_data_non_int_address_raises():
    dmem = DataMemory()
    with pytest.raises(TypeError):
        dmem.read("8")
