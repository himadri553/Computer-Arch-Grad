"""Self-check: run a program on both engines and compare the results (S6).

Both engines must end with the same registers, data memory, retired count
and halted flag. Any difference is reported with the address or register.
"""

from dataclasses import dataclass, field

from functional import FunctionalCPU
from loader import load_into
from memory import DataMemory, InstructionMemory
from pipeline import PipelineCPU


@dataclass
class SelfCheckResult:
    ok: bool
    mismatches: list = field(default_factory=list)
    functional: dict = field(default_factory=dict)
    pipeline: dict = field(default_factory=dict)
    cycles: int = 0


def run_engine(program, engine_cls, limit=100_000):
    """Load a Program into fresh memories, run it on one engine, return the CPU."""
    imem, dmem = InstructionMemory(), DataMemory()
    load_into(program, imem, dmem)
    cpu = engine_cls(imem, dmem)
    cpu.run(limit)
    return cpu


def compare_states(func, pipe):
    """Return a list of differences between two state dicts (empty when they match)."""
    mismatches = []
    for i, (f_val, p_val) in enumerate(zip(func["registers"], pipe["registers"])):
        if f_val != p_val:
            mismatches.append(f"R{i}: functional {f_val}, pipeline {p_val}")
    for addr, (f_val, p_val) in enumerate(zip(func["data"], pipe["data"])):
        if f_val != p_val:
            mismatches.append(f"[{addr}]: functional {f_val}, pipeline {p_val}")
    if func["retired"] != pipe["retired"]:
        mismatches.append(
            f"retired: functional {func['retired']}, pipeline {pipe['retired']}"
        )
    if func["halted"] != pipe["halted"]:
        mismatches.append(
            f"halted: functional {func['halted']}, pipeline {pipe['halted']}"
        )
    return mismatches


def selfcheck(program, limit=100_000):
    """Run both engines on the program and compare their final states."""
    func_cpu = run_engine(program, FunctionalCPU, limit)
    pipe_cpu = run_engine(program, PipelineCPU, limit)
    func_state = func_cpu.state()
    pipe_state = pipe_cpu.state()
    mismatches = compare_states(func_state, pipe_state)
    return SelfCheckResult(
        ok=not mismatches,
        mismatches=mismatches,
        functional=func_state,
        pipeline=pipe_state,
        cycles=pipe_cpu.cycles,
    )


def format_selfcheck(result):
    """Return the text printed by -selfcheck."""
    if result.ok:
        return (
            "PASS: functional and pipeline engines end with the same "
            f"registers and data memory ({result.pipeline['retired']} "
            f"instructions retired, {result.cycles} pipeline cycles)."
        )
    lines = ["FAIL: the two engines disagree:"]
    lines += [f"  {line}" for line in result.mismatches]
    return "\n".join(lines)
