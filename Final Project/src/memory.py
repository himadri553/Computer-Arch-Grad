"""Instruction memory and data memory.

Harvard style: the two memories are separate.
  InstructionMemory: 256 entries, each 16 bits, read-only while running.
  DataMemory:        256 entries, each 8 bits, readable and writable.
Both use 8-bit addresses (0..255).
"""

from isa import ADDR_MASK, INSTR_BITS, WORD_MASK

MEM_SIZE = ADDR_MASK + 1          # 256 entries in each memory
INSTR_MASK = (1 << INSTR_BITS) - 1


def _check_addr(addr):
    if isinstance(addr, bool) or not isinstance(addr, int):
        raise TypeError(f"address must be an int, got {type(addr).__name__}")
    if not 0 <= addr < MEM_SIZE:
        raise ValueError(f"address must be in 0..{MEM_SIZE - 1}, got {addr}")


class InstructionMemory:
    """Program storage. The loader fills it; execution only reads it."""

    def __init__(self):
        self._words = [0] * MEM_SIZE

    def load(self, addr, word):
        """Used by the loader only. Store a 16-bit word at addr."""
        _check_addr(addr)
        if isinstance(word, bool) or not isinstance(word, int):
            raise TypeError(f"word must be an int, got {type(word).__name__}")
        if not 0 <= word <= INSTR_MASK:
            raise ValueError(f"word must fit in {INSTR_BITS} bits, got {word}")
        self._words[addr] = word

    def fetch(self, addr):
        """Return the 16-bit word at addr."""
        _check_addr(addr)
        return self._words[addr]


class DataMemory:
    """Data storage for inputs, constants, and results."""

    def __init__(self):
        self._bytes = [0] * MEM_SIZE

    def read(self, addr):
        """Return the 8-bit value at addr."""
        _check_addr(addr)
        return self._bytes[addr]

    def write(self, addr, value):
        """Store an 8-bit value at addr."""
        _check_addr(addr)
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"value must be an int, got {type(value).__name__}")
        if not 0 <= value <= WORD_MASK:
            raise ValueError(f"value must be in 0..{WORD_MASK}, got {value}")
        self._bytes[addr] = value

    def snapshot(self):
        """Return a copy of all 256 values. Used by reports and self-check."""
        return list(self._bytes)
