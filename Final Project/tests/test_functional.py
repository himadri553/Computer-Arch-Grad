"""Tests for src/functional.py."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from functional import FunctionalCPU, FunctionalError  # noqa: E402
from isa import OPCODES  # noqa: E402
from loader import load_into, parse_program  # noqa: E402
from memory import DataMemory, InstructionMemory  # noqa: E402


def run_text(text, max_steps=10_000):
    """Load program text (code plus optional .data), run it, return the CPU."""
    prog = parse_program(text)
    imem, dmem = InstructionMemory(), DataMemory()
    load_into(prog, imem, dmem)
    cpu = FunctionalCPU(imem, dmem)
    cpu.run(max_steps)
    return cpu


def r_word(op, rd, rs, rt):
    return (OPCODES[op] << 12) | (rd << 9) | (rs << 6) | (rt << 3)


# ---------------------------------------------------------------------------
# Simple instructions
# ---------------------------------------------------------------------------
def test_halt_alone_stops_and_counts_one():
    cpu = run_text("0x0000\n")
    assert cpu.halted is True
    assert cpu.retired == 1


def test_load_add_store():
    text = """
    0x8210      # LD R1, [16]
    0x8411      # LD R2, [17]
    0x1650      # ADD R3, R1, R2
    0xA614      # ST R3, [20]
    0x0000      # HALT
    .data
    16 5
    17 7
    """
    cpu = run_text(text)
    assert cpu.regs.read(3) == 12
    assert cpu.dmem.read(20) == 12


@pytest.mark.parametrize(
    "op, a, b, expected",
    [
        ("ADD", 200, 100, 44),
        ("SUB", 3, 5, 254),
        ("AND", 12, 10, 8),
        ("OR", 12, 10, 14),
        ("XOR", 12, 10, 6),
    ],
)
def test_two_operand_ops_through_the_engine(op, a, b, expected):
    text = (
        "0x8210\n"                       # LD R1, [16]
        "0x8411\n"                       # LD R2, [17]
        f"{r_word(op, 3, 1, 2):#06x}\n"  # op R3, R1, R2
        "0xA614\n"                       # ST R3, [20]
        "0x0000\n"                       # HALT
        f".data\n16 {a}\n17 {b}\n"
    )
    cpu = run_text(text)
    assert cpu.dmem.read(20) == expected


def test_shl_and_shr_work_on_rd():
    text = """
    0x8210      # LD R1, [16]   (R1 = 0x81)
    0x6200      # SHL R1        (R1 = 0x02)
    0xA214      # ST R1, [20]
    0x8210      # LD R1, [16]
    0x7200      # SHR R1        (R1 = 0x40)
    0xA214      # ST R1, [20]
    0x0000      # HALT
    .data
    16 129
    """
    cpu = run_text(text)
    assert cpu.dmem.read(20) == 0x40


def test_ldr_reads_address_from_register():
    text = """
    0x8210      # LD R1, [16]   (R1 = 20)
    0x9440      # LDR R2, [R1]  (R2 = mem[20])
    0xA415      # ST R2, [21]
    0x0000      # HALT
    .data
    16 20
    20 99
    """
    cpu = run_text(text)
    assert cpu.dmem.read(21) == 99


# ---------------------------------------------------------------------------
# Branches and delay slots
# ---------------------------------------------------------------------------
def test_taken_branch_runs_delay_slots_then_jumps():
    # addr 0: XOR R1,R1,R1     addr 1: BEQ R1,R1,+3 (target 5)
    # addr 2: LD R3,[16]       (delay slot)   addr 3: NOP (delay slot)
    # addr 4: LD R4,[16]       (skipped)      addr 5: HALT
    text = """
    0x5248
    0xB243
    0x8610
    0x4000
    0x8810
    0x0000
    .data
    16 1
    """
    cpu = run_text(text)
    assert cpu.regs.read(3) == 1   # delay slot ran
    assert cpu.regs.read(4) == 0   # skipped instruction did not run


def test_branch_not_taken_continues_at_plus_three():
    # addr 0: XOR R1,R1,R1     addr 1: BNE R1,R1,+3 (not taken)
    # addr 2, 3: NOP delay slots   addr 4: LD R5,[16]   addr 5: HALT
    text = """
    0x5248
    0xC243
    0x4000
    0x4000
    0x8A10
    0x0000
    .data
    16 1
    """
    cpu = run_text(text)
    assert cpu.regs.read(5) == 1


def test_jal_and_jr_call_and_return():
    # addr 0: JAL R7,4   addr 1, 2: NOP delay slots   addr 3: HALT
    # addr 4: LD R1,[16] addr 5: JR R7   addr 6, 7: NOP delay slots
    text = """
    0xDE04
    0x4000
    0x4000
    0x0000
    0x8210
    0xEE00
    0x4000
    0x4000
    .data
    16 1
    """
    cpu = run_text(text)
    assert cpu.regs.read(7) == 3          # return address = JAL address + 3
    assert cpu.regs.read(1) == 1          # subroutine ran
    assert cpu.halted is True


def test_control_instruction_in_delay_slot_raises():
    # BEQ R0,R0,0 followed directly by JR R0 (a control instruction in a delay slot)
    text = "0xB000\n0xE000\n0x4000\n0x0000\n"
    with pytest.raises(FunctionalError):
        run_text(text)


def test_program_without_halt_raises():
    # BEQ R0,R0,-1 loops on itself; NOP delay slots keep it legal.
    text = "0xB03F\n0x4000\n0x4000\n"
    with pytest.raises(FunctionalError):
        run_text(text, max_steps=200)


# ---------------------------------------------------------------------------
# Benchmark B2 (hand-assembled in M2.3, with the standalone driver)
# ---------------------------------------------------------------------------
B2_STANDALONE = """
0x8210      # driver: LD R1, [16]
0x8411      # driver: LD R2, [17]
0xDE06      # driver: JAL R7, 6
0x4000
0x4000
0x0000      # driver: HALT (return address 5)
0x56D8      # B2 start (address 6)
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
    [
        (13, 11, 143),   # test data from the project spec
        (0, 15, 0),
        (15, 15, 225),
        (1, 1, 1),
    ],
)
def test_b2_multiply(a, b, expected):
    cpu = run_text(B2_STANDALONE + f"16 {a}\n17 {b}\n")
    assert cpu.regs.read(3) == expected
    assert cpu.halted is True