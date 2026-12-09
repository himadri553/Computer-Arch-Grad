"""Per-cycle pipeline diagram (S5).

One row per cycle. Each column shows the instruction sitting in that stage
at the start of the cycle. "-" means the stage is empty (a bubble).
An "x" after an ID entry means EX has seen HALT, so that entry is squashed.
"""

from decoder import DecodeError, decode
from loader import load_into
from memory import DataMemory, InstructionMemory
from pipeline import PipelineCPU, PipelineError

STAGES = ("IF", "ID", "EX", "MEM", "WB")
CELL_WIDTH = 14


def _cell(instr, pc=None, note=""):
    """Text for one stage: 'pc mnemonic' when the address is known."""
    if instr is None:
        return "-"
    text = instr.mnemonic if pc is None else f"{pc:02d} {instr.mnemonic}"
    return text + note


def _decode_or_unknown(word):
    """Decode a word for display only. Unknown words show as '??'."""
    try:
        return decode(word)
    except DecodeError:
        return None


def _row(cpu):
    """Return the cells for the cycle that is about to run."""
    # IF: the word at the PC that this cycle will fetch.
    if cpu._halt_seen:
        fetch = "-"
    else:
        fetch_instr = _decode_or_unknown(cpu.imem.fetch(cpu.pc))
        fetch = _cell(fetch_instr, cpu.pc) if fetch_instr else f"{cpu.pc:02d} ??"

    # ID: the instruction in the IF/ID register.
    fd = cpu.if_id
    if fd.valid:
        instr = _decode_or_unknown(fd.word)
        note = " x" if cpu._halt_seen else ""
        decode_cell = _cell(instr, fd.pc, note) if instr else f"{fd.pc:02d} ??"
    else:
        decode_cell = "-"

    # EX, MEM, WB: the instructions in the ID/EX, EX/MEM and MEM/WB registers.
    ex = cpu.id_ex
    ex_cell = _cell(ex.instr, ex.pc) if ex.valid else "-"
    mem = cpu.ex_mem
    mem_cell = _cell(mem.instr, mem.pc) if mem.valid else "-"
    wb = cpu.mem_wb
    wb_cell = _cell(wb.instr) if wb.valid else "-"

    return [fetch, decode_cell, ex_cell, mem_cell, wb_cell]


def render_trace(program, max_cycles=100_000):
    """Run the program on the pipeline and return the diagram as text."""
    imem, dmem = InstructionMemory(), DataMemory()
    load_into(program, imem, dmem)
    cpu = PipelineCPU(imem, dmem)

    header = "Cycle".ljust(7) + "".join(s.ljust(CELL_WIDTH) for s in STAGES)
    lines = [header, "-" * len(header)]

    while not cpu.halted:
        if cpu.cycles >= max_cycles:
            raise PipelineError(f"no HALT retired after {max_cycles} cycles")
        cells = _row(cpu)
        number = cpu.cycles + 1
        lines.append(
            f"{number:<7}" + "".join(c.ljust(CELL_WIDTH) for c in cells).rstrip()
        )
        cpu.step()

    lines.append("")
    lines.append(
        f"Cycles: {cpu.cycles}   Retired: {cpu.retired}   CPI: {cpu.cpi():.2f}"
    )
    return "\n".join(lines)
