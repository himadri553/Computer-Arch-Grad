"""Pipeline engine: five stages, one cycle at a time (IF, ID, EX, MEM, WB).

Timing rules (from the M1.5 plan and the M2 card):
  * Each cycle runs WB, MEM, EX, ID, IF from the current pipeline
    registers, then copies the results into the next registers.
  * The register file is written in WB and read in ID, in the same cycle.
  * BEQ, BNE, JAL and JR decide their target in EX. Fetching continues
    through the two delay slots, and the PC then moves to the target.
  * There is no forwarding and no stall hardware. The programs' NOPs
    prevent data hazards.
  * HALT is decided in EX: instructions behind it are squashed and no more
    are fetched. HALT retires in WB, which ends the run.
  * Cycles count every pass through the loop until HALT retires.
"""

from alu import alu, equal
from decoder import decode
from isa import (
    ADDR_MASK,
    ALU_MNEMONICS,
    DELAY_SLOTS,
    JAL_RETURN_OFFSET,
)
from pipeline_regs import EXMEM, IDEX, IFID, MEMWB, control_for
from regfile import RegisterFile


class PipelineError(RuntimeError):
    """Raised when a run cannot finish (no HALT within the cycle limit)."""


def _sources(instr):
    """Return the register numbers that ID must read for this instruction."""
    m = instr.mnemonic
    if m in ("SHL", "SHR"):
        return instr.rd, None
    if m in ALU_MNEMONICS:
        return instr.rs, instr.rt
    if m in ("LDR", "ST", "JR"):
        return instr.rs, None
    if m in ("BEQ", "BNE"):
        return instr.rs, instr.rt
    return None, None


class PipelineCPU:
    """Runs a program on the five-stage pipeline."""

    def __init__(self, imem, dmem):
        self.imem = imem
        self.dmem = dmem
        self.regs = RegisterFile()
        self.pc = 0
        self.if_id = IFID()
        self.id_ex = IDEX()
        self.ex_mem = EXMEM()
        self.mem_wb = MEMWB()
        self.cycles = 0
        self.retired = 0
        self.halted = False
        self._halt_seen = False   # HALT has reached EX: squash younger work

    # -- one clock cycle ----------------------------------------------------
    def step(self):
        """Advance the pipeline by one cycle. Does nothing after HALT retires."""
        if self.halted:
            return
        self.cycles += 1

        # WB: write the register file and retire the instruction.
        wb = self.mem_wb
        if wb.valid:
            if wb.dest is not None:
                self.regs.write(wb.dest, wb.value)
            self.retired += 1
            if wb.instr.mnemonic == "HALT":
                self.halted = True
                return

        # MEM: read or write data memory, or pass the result through.
        mem = self.ex_mem
        new_mem_wb = MEMWB()
        if mem.valid:
            value = mem.result
            if mem.ctrl.mem_read:
                value = self.dmem.read(mem.result)
            if mem.ctrl.mem_write:
                self.dmem.write(mem.result, mem.store_value)
            new_mem_wb = MEMWB(valid=True, instr=mem.instr, dest=mem.dest, value=value)

        # EX: run the ALU, compute addresses, and decide branches and jumps.
        ex = self.id_ex
        new_ex_mem = EXMEM()
        redirect = None
        if ex.valid:
            result, store_value, target = self._execute(ex)
            dest = ex.instr.rd if ex.ctrl.reg_write else None
            new_ex_mem = EXMEM(
                valid=True, pc=ex.pc, instr=ex.instr, result=result,
                store_value=store_value, dest=dest, ctrl=ex.ctrl,
            )
            redirect = target

        # ID: decode and read the source registers.
        new_id_ex = IDEX()
        fd = self.if_id
        if fd.valid and not self._halt_seen:
            instr = decode(fd.word)
            a_reg, b_reg = _sources(instr)
            new_id_ex = IDEX(
                valid=True, pc=fd.pc, instr=instr,
                val_a=self.regs.read(a_reg) if a_reg is not None else 0,
                val_b=self.regs.read(b_reg) if b_reg is not None else 0,
                ctrl=control_for(instr.mnemonic),
            )

        # IF: fetch the next word. If EX resolved a control instruction this
        # cycle, this fetch is its second delay slot, so the PC moves to the
        # target after it.
        new_if_id = IFID()
        if not self._halt_seen:
            new_if_id = IFID(valid=True, pc=self.pc, word=self.imem.fetch(self.pc))
            if redirect is not None:
                self.pc = redirect
            else:
                self.pc = (self.pc + 1) & ADDR_MASK

        # Clock edge: copy the next registers into the current ones.
        self.mem_wb = new_mem_wb
        self.ex_mem = new_ex_mem
        self.id_ex = new_id_ex
        self.if_id = new_if_id

    # -- helpers -------------------------------------------------------------
    def _execute(self, ex):
        """Return (result, store_value, jump_target) for one instruction in EX.

        jump_target is None unless the instruction redirects the PC.
        """
        instr = ex.instr
        m = instr.mnemonic
        a, b = ex.val_a, ex.val_b

        if m == "HALT":
            self._halt_seen = True
            return 0, 0, None

        if m in ALU_MNEMONICS:
            if m in ("SHL", "SHR"):
                return alu(m, a), 0, None
            return alu(m, a, b), 0, None

        if m == "LD":
            return instr.addr, 0, None
        if m == "LDR":
            return a, 0, None
        if m == "ST":
            return instr.addr, a, None

        if m in ("BEQ", "BNE"):
            same = equal(a, b)
            taken = same if m == "BEQ" else not same
            if taken:
                return 0, 0, (ex.pc + 1 + instr.offset) & ADDR_MASK
            return 0, 0, (ex.pc + 1 + DELAY_SLOTS) & ADDR_MASK

        if m == "JAL":
            return (ex.pc + JAL_RETURN_OFFSET) & ADDR_MASK, 0, instr.addr
        if m == "JR":
            return 0, 0, a

        raise PipelineError(f"no behavior defined for {m}")  # pragma: no cover

    # -- whole runs ----------------------------------------------------------
    def run(self, max_cycles=100_000):
        """Step until HALT retires. Returns the number of cycles."""
        while not self.halted:
            if self.cycles >= max_cycles:
                raise PipelineError(f"no HALT retired after {max_cycles} cycles")
            self.step()
        return self.cycles

    def cpi(self):
        """Cycles per retired instruction."""
        return self.cycles / self.retired if self.retired else 0.0

    def state(self):
        """Final state, in the form the self-check compares."""
        return {
            "pc": self.pc,
            "registers": self.regs.snapshot(),
            "data": self.dmem.snapshot(),
            "retired": self.retired,
            "halted": self.halted,
            "cycles": self.cycles,
        }