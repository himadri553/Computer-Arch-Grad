"""Tests for src/trace.py (the per-cycle pipeline diagram)."""

import os
import sys

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "src"))
B1 = os.path.join(HERE, "..", "programs", "b1_array_sum.hex")

from loader import load_program, parse_program  # noqa: E402
from pipeline import PipelineCPU, PipelineError  # noqa: E402
from trace import render_trace  # noqa: E402


def _rows(text):
    """Table rows only: skip the header, the dashed line, and the footer."""
    lines = text.splitlines()
    return lines[2:-2]


def test_halt_alone_takes_five_cycles():
    text = render_trace(parse_program("0x0000\n"))
    rows = _rows(text)
    assert len(rows) == 5
    assert "Cycles: 5" in text


def test_first_cycle_fetches_the_first_instruction():
    text = render_trace(parse_program("0x0000\n"))
    first_row = _rows(text)[0]
    assert first_row.startswith("1")
    assert "00 HALT" in first_row


def test_halt_reaches_wb_in_last_cycle():
    text = render_trace(parse_program("0x0000\n"))
    last_row = _rows(text)[-1]
    assert "HALT" in last_row
    assert last_row.rstrip().endswith("HALT")


def test_footer_matches_the_pipeline_engine():
    program = load_program(B1)
    text = render_trace(program)
    cpu = PipelineCPU(*_memories_for(program))
    cpu.run()
    footer = text.splitlines()[-1]
    assert f"Cycles: {cpu.cycles}" in footer
    assert f"Retired: {cpu.retired}" in footer


def test_row_count_equals_cycle_count():
    program = load_program(B1)
    text = render_trace(program)
    cpu = PipelineCPU(*_memories_for(program))
    cpu.run()
    assert len(_rows(text)) == cpu.cycles


def test_runaway_limit_raises():
    with pytest.raises(PipelineError):
        render_trace(parse_program("0x0000\n"), max_cycles=3)


def _memories_for(program):
    from loader import load_into
    from memory import DataMemory, InstructionMemory

    imem, dmem = InstructionMemory(), DataMemory()
    load_into(program, imem, dmem)
    return imem, dmem
