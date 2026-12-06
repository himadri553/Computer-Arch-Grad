"""Pipeline engine: five stages, one cycle at a time (IF, ID, EX, MEM, WB).

Timing rules:
  * Each cycle runs WB, MEM, EX, ID, IF from the current pipeline
    registers, then copies the results into the next registers.
  * The register file is written in WB and read in ID, in the same cycle.
  * HALT is decided in EX: instructions behind it are squashed and no more
    are fetched. HALT retires in WB, which ends the run.
  * Cycles count every pass through the loop until HALT retires.

Hazard levels (-hazards on the command line):
  off      No hazard hardware. Programs must use NOPs between a producer and
           its consumer. Branches and jumps have two delay slots that always
           run. This is the M2 design.
  stall    Data hazards stall. ID waits while a producer is in EX or MEM.
           No forwarding. Delay slots are still used for control.
  forward  Forwarding from EX/MEM and MEM/WB into EX. The only stall is a
           load followed right away by a use. Delay slots are still used.
  full     forward, plus flush: a taken branch or jump squashes the two
           wrong-path instructions behind it. No delay slots are needed.
           Not-taken branches cost nothing. JAL saves PC + 1.

In delay-slot levels, a control instruction in EX sets a pending redirect.
The redirect is applied when the instruction at the control's address + 2
(its second delay slot) is fetched. A stall can hold that fetch, so the
redirect waits until the fetch happens.
"""

from dataclasses import replace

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

HAZARD_LEVELS = ("off", "stall", "forward", "full")


class PipelineError(RuntimeError):
    """Raised for a bad setting or a run that cannot finish (no HALT in time)."""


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

    def __init__(self, imem, dmem, hazards="off"):
        if hazards not in HAZARD_LEVELS:
            raise PipelineError(
                f"hazards must be one of {', '.join(HAZARD_LEVELS)}, got {hazards!r}"
            )
        self.imem = imem
        self.dmem = dmem
        self.hazards = hazards
        self.stall_enabled = hazards != "off"
        self.forwarding = hazards in ("forward", "full")
        self.flush_control = hazards == "full"
        self.control = "flush" if self.flush_control else "delay"
        self.regs = RegisterFile()
        self.pc = 0
        self.if_id = IFID()
        self.id_ex = IDEX()
        self.ex_mem = EXMEM()
        self.mem_wb = MEMWB()
        self.cycles = 0
        self.retired = 0
        self.halted = False
        self.stalls = 0           # cycles where ID waited
        self.flushes = 0          # cycles where a taken branch squashed two instructions
        self.forwards = 0         # operands that came from a forwarding path
        self.last_event = ""      # what the last cycle did: "stall", "flush" or ""
        self._halt_seen = False   # HALT has reached EX: squash younger work
        self._pending = None      # (address of 2nd delay slot, redirect target)

    # -- one clock cycle ----------------------------------------------------
    def step(self):
        """Advance the pipeline by one cycle. Does nothing after HALT retires."""
        if self.halted:
            return
        self.cycles += 1
        self.last_event = ""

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
        flush_target = None       # taken branch or jump in flush mode
        if ex.valid:
            a_reg, b_reg = _sources(ex.instr)
            a = self._forward(a_reg, ex.val_a)
            b = self._forward(b_reg, ex.val_b)
            result, store_value, target = self._execute(ex, a, b)
            dest = ex.instr.rd if ex.ctrl.reg_write else None
            new_ex_mem = EXMEM(
                valid=True, pc=ex.pc, instr=ex.instr, result=result,
                store_value=store_value, dest=dest, ctrl=ex.ctrl,
            )
            if ex.ctrl.is_control:
                if self.flush_control:
                    flush_target = target
                else:
                    self._pending = ((ex.pc + DELAY_SLOTS) & ADDR_MASK, target)

        # ID: decode and read the source registers, unless the cycle is
        # stalled (ID waits) or flushed (the instruction is on a wrong path).
        flush = flush_target is not None
        stall = False
        new_id_ex = IDEX()
        fd = self.if_id
        if fd.valid and not self._halt_seen and not flush:
            instr = decode(fd.word)
            a_reg, b_reg = _sources(instr)
            if self.stall_enabled and self._must_stall(a_reg, b_reg):
                stall = True
            else:
                new_id_ex = IDEX(
                    valid=True, pc=fd.pc, instr=instr,
                    val_a=self.regs.read(a_reg) if a_reg is not None else 0,
                    val_b=self.regs.read(b_reg) if b_reg is not None else 0,
                    ctrl=control_for(instr.mnemonic),
                )

        # IF: fetch the next word, or hold, or squash.
        new_if_id = IFID()
        if stall:
            new_if_id = self.if_id          # hold the instruction in ID; PC holds too
            self.stalls += 1
            self.last_event = "stall"
        elif flush:
            self.pc = flush_target & ADDR_MASK
            self.flushes += 1
            self.last_event = "flush"
        elif not self._halt_seen:
            fetch_pc = self.pc
            new_if_id = IFID(valid=True, pc=fetch_pc, word=self.imem.fetch(fetch_pc))
            if self._pending is not None and fetch_pc == self._pending[0]:
                self.pc = self._pending[1] & ADDR_MASK
                self._pending = None
            else:
                self.pc = (fetch_pc + 1) & ADDR_MASK

        # Clock edge: copy the next registers into the current ones.
        self.mem_wb = new_mem_wb
        self.ex_mem = new_ex_mem
        self.id_ex = new_id_ex
        self.if_id = new_if_id

    # -- hazard logic ---------------------------------------------------------
    def _must_stall(self, a_reg, b_reg):
        """True if the instruction in ID needs a value that is not ready yet."""
        wanted = {r for r in (a_reg, b_reg) if r is not None}
        if not wanted:
            return False
        producers = [self.id_ex]          # in EX this cycle
        if not self.forwarding:
            producers.append(self.ex_mem)  # in MEM this cycle: no forwarding, must wait
        for p in producers:
            if not p.valid or p.dest is None or p.instr.is_nop:
                continue
            if p.dest not in wanted:
                continue
            if self.forwarding and not p.ctrl.mem_read:
                continue                   # ALU result is forwarded in EX, no stall
            return True
        return False

    def _forward(self, reg, value):
        """Return the newest value for reg: from EX/MEM, then MEM/WB, else value."""
        if not self.forwarding or reg is None:
            return value
        m = self.ex_mem
        if (m.valid and m.dest == reg and not m.ctrl.mem_read
                and not m.instr.is_nop):
            self.forwards += 1
            return m.result
        w = self.mem_wb
        if w.valid and w.dest == reg and not w.instr.is_nop:
            self.forwards += 1
            return w.value
        return value

    # -- helpers -------------------------------------------------------------
    def _execute(self, ex, a, b):
        """Return (result, store_value, jump_target) for one instruction in EX.

        jump_target is None unless the instruction redirects the PC.
        In flush mode a branch that is not taken has no target.
        """
        instr = ex.instr
        m = instr.mnemonic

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
            if self.flush_control:
                return 0, 0, None
            return 0, 0, (ex.pc + 1 + DELAY_SLOTS) & ADDR_MASK

        if m == "JAL":
            ret = JAL_RETURN_OFFSET if not self.flush_control else 1
            return (ex.pc + ret) & ADDR_MASK, 0, instr.addr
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
        """Final state. The self-check compares the first five keys."""
        return {
            "pc": self.pc,
            "registers": self.regs.snapshot(),
            "data": self.dmem.snapshot(),
            "retired": self.retired,
            "halted": self.halted,
            "cycles": self.cycles,
            "stalls": self.stalls,
            "flushes": self.flushes,
            "forwards": self.forwards,
        }