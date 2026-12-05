"""Tests for src/pipeline.py.

Each program is run on the functional engine and the pipeline engine.
Their final registers, data memory and retired counts must match.
The programs put NOPs between dependent instructions, as the project rules require.
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from functional import FunctionalCPU  # noqa: E402
from loader import load_into, parse_program  # noqa: E402
from memory import DataMemory, InstructionMemory  # noqa: E402
from pipeline import PipelineCPU  # noqa: E402


def _machine(text):
    prog = parse_program(text)
    imem, dmem = InstructionMemory(), DataMemory()
    load_into(prog, imem, dmem)
    return imem, dmem


def run_functional(text):
    imem, dmem = _machine(text)
    cpu = FunctionalCPU(imem, dmem)
    cpu.run()
    return cpu


def run_pipeline(text):
    imem, dmem = _machine(text)
    cpu = PipelineCPU(imem, dmem)
    cpu.run()
    return cpu


def assert_same_result(text):
    f = run_functional(text).state()
    p = run_pipeline(text).state()
    assert p["registers"] == f["registers"]
    assert p["data"] == f["data"]
    assert p["retired"] == f["retired"]
    assert p["halted"] is True
    return p


# ---------------------------------------------------------------------------
# Basic timing
# ---------------------------------------------------------------------------
def test_halt_alone_takes_five_cycles():
    cpu = run_pipeline("0x0000\n")
    assert cpu.halted is True
    assert cpu.retired == 1
    assert cpu.cycles == 5   # IF, ID, EX, MEM, WB


def test_cpi_is_cycles_over_retired():
    cpu = run_pipeline("0x0000\n")
    assert cpu.cpi() == pytest.approx(5.0)


# ---------------------------------------------------------------------------
# Programs that must match the functional engine
# ---------------------------------------------------------------------------
ALU_PROGRAM = """
0x8210      # LD R1, [16]
0x8411      # LD R2, [17]
0x4000      # NOP
0x4000      # NOP
0x1650      # ADD R3, R1, R2
0x4000      # NOP
0x4000      # NOP
0xA614      # ST R3, [20]
0x0000      # HALT
.data
16 5
17 7
"""


def test_alu_program_matches_and_gives_twelve():
    state = assert_same_result(ALU_PROGRAM)
    assert state["data"][20] == 12


DELAY_PROGRAM = """
0x5248      # 0: XOR R1, R1, R1
0x4000      # 1: NOP
0x4000      # 2: NOP
0xB243      # 3: BEQ R1, R1, +3 (target 7)
0x8610      # 4: LD R3, [16]   (delay slot, runs)
0x4000      # 5: NOP           (delay slot, runs)
0x8810      # 6: LD R4, [16]   (skipped)
0x0000      # 7: HALT
.data
16 1
"""


def test_taken_branch_matches_and_skips_correctly():
    state = assert_same_result(DELAY_PROGRAM)
    assert state["registers"][3] == 1    # delay slot ran
    assert state["registers"][4] == 0    # skipped instruction did not run


JAL_PROGRAM = """
0xDE04      # 0: JAL R7, 4
0x4000      # 1: NOP (delay slot)
0x4000      # 2: NOP (delay slot)
0x0000      # 3: HALT (return address)
0x8210      # 4: LD R1, [16]
0xEE00      # 5: JR R7
0x4000      # 6: NOP (delay slot)
0x4000      # 7: NOP (delay slot)
.data
16 1
"""


def test_jal_and_jr_match_and_return_to_three():
    state = assert_same_result(JAL_PROGRAM)
    assert state["registers"][7] == 3
    assert state["registers"][1] == 1


HALT_SQUASH_PROGRAM = """
0x0000      # HALT
0x8210      # LD R1, [16]  (must never run)
0xA214      # ST R1, [20]  (must never run)
.data
16 1
"""


def test_instructions_after_halt_do_not_run():
    state = assert_same_result(HALT_SQUASH_PROGRAM)
    assert state["registers"][1] == 0
    assert state["data"][20] == 0


# ---------------------------------------------------------------------------
# Benchmark B2 (driver + subroutine from M2.3)
# ---------------------------------------------------------------------------
B2_STANDALONE = """
0x8210
0x8411
0xDE06
0x4000
0x4000
0x0000
0x56D8
0x5B68
0x8C08
0x4000
0xB54E
0x4000
0x4000
0x38B0
0x4000
0x4000
0xB943
0x4000
0x4000
0x16C8
0x6200
0x7400
0xBB73
0x4000
0x4000
0xEE00
0x4000
0x4000
.data
8 1
"""


@pytest.mark.parametrize(
    "a, b, expected",
    [(13, 11, 143), (0, 15, 0), (15, 15, 225), (1, 1, 1)],
)
def test_b2_matches_functional_and_gives_product(a, b, expected):
    state = assert_same_result(B2_STANDALONE + f"16 {a}\n17 {b}\n")
    assert state["registers"][3] == expected


def test_b2_pipeline_takes_more_cycles_than_instructions():
    cpu = run_pipeline(B2_STANDALONE + "16 13\n17 11\n")
    assert cpu.cycles > cpu.retired
    assert cpu.cpi() > 1.0