"""Benchmark tests: B1, B3 and B4 from the programs folder.

Each program is run on the functional engine and the pipeline engine with
several input sets. The two engines must end with the same registers and
data memory, and the result must be correct. The code part of each .hex
file is kept, and only the .data section is replaced for each input set.
"""

import os
import sys

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "src"))
PROGRAMS = os.path.join(HERE, "..", "programs")

from functional import FunctionalCPU  # noqa: E402
from loader import load_into, parse_program  # noqa: E402
from memory import DataMemory, InstructionMemory  # noqa: E402
from pipeline import PipelineCPU  # noqa: E402


def _code_only(name):
    with open(os.path.join(PROGRAMS, name), encoding="utf-8") as f:
        text = f.read()
    return text.split("\n.data")[0] + "\n"


def _data_text(pairs):
    return ".data\n" + "".join(f"{addr} {value}\n" for addr, value in pairs)


def run_both(name, data_pairs):
    """Run one program with the given data on both engines. Return both states."""
    text = _code_only(name) + _data_text(data_pairs)
    states = []
    for engine in (FunctionalCPU, PipelineCPU):
        imem, dmem = InstructionMemory(), DataMemory()
        load_into(parse_program(text), imem, dmem)
        cpu = engine(imem, dmem)
        cpu.run()
        states.append(cpu.state())
    func, pipe = states
    assert pipe["registers"] == func["registers"]
    assert pipe["data"] == func["data"]
    assert pipe["retired"] == func["retired"]
    return func, pipe


# ---------------------------------------------------------------------------
# B1: array sum (values at 0..7, constants 1 at 8 and 8 at 9, result at 10)
# ---------------------------------------------------------------------------
B1_CONSTANTS = [(8, 1), (9, 8)]


@pytest.mark.parametrize(
    "values, expected",
    [
        ([3, 14, 7, 0, 15, 9, 2, 11], 61),   # test data from the spec
        ([0] * 8, 0),
        ([15] * 8, 120),                      # largest possible sum
        ([1, 2, 3, 4, 5, 6, 7, 8], 36),
    ],
)
def test_b1_array_sum(values, expected):
    data = list(enumerate(values)) + B1_CONSTANTS
    func, pipe = run_both("b1_array_sum.hex", data)
    assert func["data"][10] == expected
    assert pipe["data"][10] == expected
    assert func["halted"] is True


# ---------------------------------------------------------------------------
# B3: a*b + c*d using B2 twice (a=16, b=17, c=18, d=19, temp=20, result=21)
# ---------------------------------------------------------------------------
B3_CONSTANTS = [(8, 1)]


@pytest.mark.parametrize(
    "a, b, c, d, expected",
    [
        (6, 7, 5, 9, 87),        # test data from the spec
        (0, 0, 0, 0, 0),
        (11, 11, 11, 11, 242),   # largest possible result
        (1, 2, 3, 4, 14),
    ],
)
def test_b3_function_call(a, b, c, d, expected):
    data = [(16, a), (17, b), (18, c), (19, d)] + B3_CONSTANTS
    func, pipe = run_both("b3_function_call.hex", data)
    assert func["data"][21] == expected
    assert pipe["data"][21] == expected


# ---------------------------------------------------------------------------
# B4: largest of 8 values (values at 24..31, result at 40).
# Values must be 0..127 (see the note in b4_max.hex).
# ---------------------------------------------------------------------------
B4_CONSTANTS = [(8, 1), (9, 32), (10, 128), (11, 25)]


@pytest.mark.parametrize(
    "values, expected",
    [
        ([12, 90, 33, 7, 101, 64, 55, 90], 101),   # test data
        ([0] * 8, 0),
        ([5] * 8, 5),
        ([1, 2, 3, 4, 5, 6, 7, 127], 127),
        ([127, 0, 0, 0, 0, 0, 0, 0], 127),         # maximum is the first value
    ],
)
def test_b4_max(values, expected):
    data = list(zip(range(24, 32), values)) + B4_CONSTANTS
    func, pipe = run_both("b4_max.hex", data)
    assert func["data"][40] == expected
    assert pipe["data"][40] == expected
