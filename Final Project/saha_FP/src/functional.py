"""Functional engine: runs one whole instruction at a time, with no pipeline.

This is the reference answer. Pipeline mode must end with the same
registers and data memory (self-check, S6).

Two control models (the "control" argument):

delay (default, the M2 design). After a BEQ, BNE, JAL or JR, the next
DELAY_SLOTS (2) instructions always run. The jump takes effect after them.
  - Taken branch: next PC = PC + 1 + offset.
  - Branch not taken: next PC = PC + 3 (past its two delay slots).
  - JAL: saves PC + 3 in rd, then jumps to addr8.
  - JR: jumps to the address in rs.
  A control instruction may not sit inside another instruction's delay slot.

flush (hazard level "full"). No delay slots. The next instruction is the
target if the jump is taken, otherwise the one after it.
  - Taken branch: next PC = PC + 1 + offset.
  - Branch not taken: next PC = PC + 1.
  - JAL: saves PC + 1 in rd, then jumps to addr8.
  - JR: jumps to the address in rs.

HALT counts as a retired instruction. Once HALT runs, nothing else runs.
"""

from alu import alu, equal
from decoder import decode
from isa import (
    ADDR_MASK,
    ALU_MNEMONICS,
    CONTROL_MNEMONICS,
    DELAY_SLOTS,
    JAL_RETURN_OFFSET,
)
from regfile import RegisterFile

CONTROL_MODELS = ("delay", "flush")


class FunctionalError(RuntimeError):
    """Raised for a run that breaks the rules (bad control flow, no HALT)."""


class FunctionalCPU:
    """Runs a program one instruction at a time."""

    def __init__(self, imem, dmem, control="delay"):
        if control not in CONTROL_MODELS:
            raise FunctionalError(f"control must be 'delay' or 'flush', got {control!r}")
        self.imem = imem
        self.dmem = dmem
        self.control = control
        self.regs = RegisterFile()
        self.pc = 0
        self.halted = False
        self.retired = 0
        self._delay_left = 0      # delay slots still to run after a control instruction
        self._target = None       # where to jump once the delay slots have run

    def step(self):
        """Run one instruction and update the PC. Does nothing after HALT."""
        if self.halted:
            return

        pc = self.pc
        instr = decode(self.imem.fetch(pc))

        if self.control == "flush":
            target = self._execute(instr, pc)
            self.retired += 1
            if self.halted:
                return
            self.pc = (target if target is not None else pc + 1) & ADDR_MASK
            return

        is_control = instr.mnemonic in CONTROL_MNEMONICS
        if is_control and self._delay_left:
            raise FunctionalError(
                f"control instruction at address {pc} is inside a delay slot"
            )

        target = self._execute(instr, pc)
        self.retired += 1
        if self.halted:
            return

        next_pc = (pc + 1) & ADDR_MASK
        if self._delay_left:
            # This instruction is a delay slot.
            self._delay_left -= 1
            if self._delay_left == 0:
                next_pc = self._target
        if is_control:
            self._delay_left = DELAY_SLOTS
            self._target = target
        self.pc = next_pc

    def run(self, max_steps=100_000):
        """Step until HALT. Returns the number of retired instructions."""
        steps = 0
        while not self.halted:
            if steps >= max_steps:
                raise FunctionalError(f"no HALT after {max_steps} steps")
            self.step()
            steps += 1
        return self.retired

    def state(self):
        """Final state, in the form the self-check compares."""
        return {
            "pc": self.pc,
            "registers": self.regs.snapshot(),
            "data": self.dmem.snapshot(),
            "retired": self.retired,
            "halted": self.halted,
        }

    def _execute(self, instr, pc):
        """Carry out one instruction. Returns a jump target for control instructions.

        In flush mode a branch that is not taken returns None.
        """
        m = instr.mnemonic
        regs = self.regs
        flush = self.control == "flush"

        if m == "HALT":
            self.halted = True
            return None

        if m in ALU_MNEMONICS:
            if m in ("SHL", "SHR"):
                result = alu(m, regs.read(instr.rd))
            else:
                result = alu(m, regs.read(instr.rs), regs.read(instr.rt))
            regs.write(instr.rd, result)
            return None

        if m == "LD":
            regs.write(instr.rd, self.dmem.read(instr.addr))
            return None

        if m == "LDR":
            regs.write(instr.rd, self.dmem.read(regs.read(instr.rs)))
            return None

        if m == "ST":
            self.dmem.write(instr.addr, regs.read(instr.rs))
            return None

        if m in ("BEQ", "BNE"):
            same = equal(regs.read(instr.rs), regs.read(instr.rt))
            taken = same if m == "BEQ" else not same
            if taken:
                return (pc + 1 + instr.offset) & ADDR_MASK
            if flush:
                return None
            return (pc + 1 + DELAY_SLOTS) & ADDR_MASK

        if m == "JAL":
            ret = 1 if flush else JAL_RETURN_OFFSET
            regs.write(instr.rd, (pc + ret) & ADDR_MASK)
            return instr.addr

        if m == "JR":
            return regs.read(instr.rs)

        raise FunctionalError(f"no behavior defined for {m}")  # pragma: no cover