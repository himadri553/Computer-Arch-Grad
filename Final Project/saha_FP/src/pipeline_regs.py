"""Pipeline registers and the control signals they carry.

Each pipeline register is a plain record. valid=False means a bubble,
which does nothing. The four registers are:
  IFID  : between IF and ID
  IDEX  : between ID and EX
  EXMEM : between EX and MEM
  MEMWB : between MEM and WB
"""

from dataclasses import dataclass, field
from typing import Optional

from decoder import Instruction
from isa import ALU_MNEMONICS


@dataclass(frozen=True)
class Control:
    """Control signals an instruction carries down the pipeline."""

    reg_write: bool = False     # WB writes rd
    mem_read: bool = False      # MEM reads data memory
    mem_write: bool = False     # MEM writes data memory
    is_control: bool = False    # changes the PC (has delay slots)
    is_halt: bool = False       # stops the simulator


def control_for(mnemonic):
    """Return the control signals for one mnemonic (used for the W5 table)."""
    if mnemonic == "HALT":
        return Control(is_halt=True)
    if mnemonic in ALU_MNEMONICS:
        return Control(reg_write=True)
    if mnemonic in ("LD", "LDR"):
        return Control(reg_write=True, mem_read=True)
    if mnemonic == "ST":
        return Control(mem_write=True)
    if mnemonic in ("BEQ", "BNE", "JR"):
        return Control(is_control=True)
    if mnemonic == "JAL":
        return Control(reg_write=True, is_control=True)
    raise ValueError(f"no control signals defined for {mnemonic}")


@dataclass
class IFID:
    valid: bool = False
    pc: int = 0
    word: int = 0


@dataclass
class IDEX:
    valid: bool = False
    pc: int = 0
    instr: Optional[Instruction] = None
    val_a: int = 0            # first register value read in ID
    val_b: int = 0            # second register value read in ID
    ctrl: Control = field(default_factory=Control)


@dataclass
class EXMEM:
    valid: bool = False
    pc: int = 0
    instr: Optional[Instruction] = None
    result: int = 0           # ALU result, memory address, or return address
    store_value: int = 0      # value written by ST
    dest: Optional[int] = None
    ctrl: Control = field(default_factory=Control)


@dataclass
class MEMWB:
    valid: bool = False
    instr: Optional[Instruction] = None
    dest: Optional[int] = None
    value: int = 0