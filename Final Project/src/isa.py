'''
isa.py
    - Contains opcodes, instruction formats, and special encodings 
    
'''

# ---------------------------------------------------------------------------
# Machine parameters
# ---------------------------------------------------------------------------
WORD_BITS = 8            # data word size
WORD_MASK = 0xFF         # wrap-around mask for data values
INSTR_BITS = 16          # instruction width
NUM_REGS = 8             # R0..R7
REG_BITS = 3             # width of a register field
ADDR_BITS = 8            # address width for both memories
ADDR_MASK = 0xFF
OFF_BITS = 6             # branch offset width (signed)
LINK_REG = 7             # R7 is the return-address register by convention
JAL_RETURN_OFFSET = 3    # return address = JAL address + 3 (skips 2 delay slots)
DELAY_SLOTS = 2          # instructions after a branch/jump that always execute

# ---------------------------------------------------------------------------
# Opcodes (bits 15..12)
# ---------------------------------------------------------------------------
OP_HALT = 0b0000
OP_ADD = 0b0001
OP_SUB = 0b0010
OP_AND = 0b0011
OP_OR = 0b0100
OP_XOR = 0b0101
OP_SHL = 0b0110
OP_SHR = 0b0111
OP_LD = 0b1000           # load from absolute data address
OP_LDR = 0b1001          # load from data address held in a register
OP_ST = 0b1010           # store to absolute data address
OP_BEQ = 0b1011
OP_BNE = 0b1100
OP_JAL = 0b1101
OP_JR = 0b1110
OP_RESERVED = 0b1111     # not used; decoding it is an error

# ---------------------------------------------------------------------------
# Instruction formats
#   R   : op | rd(11-9) | rs(8-6) | rt(5-3) | 000(2-0)
#   R1  : op | r(11-9)  | zeros(8-0)
#   M   : op | reg(11-9) | 0(8) | addr8(7-0)          (LD and ST)
#   MI  : op | rd(11-9) | rs(8-6) | zeros(5-0)        (LDR)
#   B   : op | rs(11-9) | rt(8-6) | off6(5-0)         (BEQ and BNE)
#   J   : op | rd(11-9) | 0(8) | addr8(7-0)           (JAL)
#   H   : op | zeros(11-0)                           (HALT)
# ---------------------------------------------------------------------------
FMT_R = "R"
FMT_R1 = "R1"
FMT_M = "M"
FMT_MI = "MI"
FMT_B = "B"
FMT_J = "J"
FMT_H = "H"

# Mnemonic -> opcode
OPCODES = {
    "HALT": OP_HALT,
    "ADD": OP_ADD,
    "SUB": OP_SUB,
    "AND": OP_AND,
    "OR": OP_OR,
    "XOR": OP_XOR,
    "SHL": OP_SHL,
    "SHR": OP_SHR,
    "LD": OP_LD,
    "LDR": OP_LDR,
    "ST": OP_ST,
    "BEQ": OP_BEQ,
    "BNE": OP_BNE,
    "JAL": OP_JAL,
    "JR": OP_JR,
}

# Mnemonic -> format
FORMATS = {
    "HALT": FMT_H,
    "ADD": FMT_R,
    "SUB": FMT_R,
    "AND": FMT_R,
    "OR": FMT_R,
    "XOR": FMT_R,
    "SHL": FMT_R1,
    "SHR": FMT_R1,
    "LD": FMT_M,
    "LDR": FMT_MI,
    "ST": FMT_M,
    "BEQ": FMT_B,
    "BNE": FMT_B,
    "JAL": FMT_J,
    "JR": FMT_R1,
}

# Opcode -> mnemonic (inverse of OPCODES)
MNEMONICS = {op: name for name, op in OPCODES.items()}

# Groups used by the pipeline and ALU
ALU_MNEMONICS = ("ADD", "SUB", "AND", "OR", "XOR", "SHL", "SHR")
BRANCH_MNEMONICS = ("BEQ", "BNE")
CONTROL_MNEMONICS = ("BEQ", "BNE", "JAL", "JR")   # all have delay slots
MEM_LOAD_MNEMONICS = ("LD", "LDR")
MEM_STORE_MNEMONICS = ("ST",)

# ---------------------------------------------------------------------------
# Special encodings
# ---------------------------------------------------------------------------
HALT_WORD = 0x0000       # all zeros: empty memory stops the simulator
NOP_WORD = 0x4000        # OR R0, R0, R0 (writes R0 with its own value)

def check_tables():
    """
    Raise AssertionError if the tables disagree with each other.
    Called by tests/test_isa.py. Keeps the table consistent as it changes.
    """
    assert set(OPCODES) == set(FORMATS), "every mnemonic needs a format"
    assert len(MNEMONICS) == len(OPCODES), "opcodes must be unique"
    for op in OPCODES.values():
        assert 0 <= op <= 0b1111, "opcode must fit in 4 bits"
    assert OP_RESERVED not in MNEMONICS, "reserved opcode must stay unused"
    assert NOP_WORD >> 12 == OP_OR, "NOP must be an OR instruction"
    assert HALT_WORD >> 12 == OP_HALT, "HALT must use the HALT opcode"


check_tables()