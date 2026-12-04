"""Register file: 8 registers of 8 bits each (R0..R7).

Two reads and one write per call. There are no special registers here:
R0 is a normal register (it is not hard-wired to zero), and R7 is only
the link register by convention. Timing (write first, read second within
a cycle) is handled by the pipeline, not by this class.
"""

from isa import NUM_REGS, WORD_MASK


def _check_reg(n):
    if isinstance(n, bool) or not isinstance(n, int):
        raise TypeError(f"register number must be an int, got {type(n).__name__}")
    if not 0 <= n < NUM_REGS:
        raise ValueError(f"register number must be in 0..{NUM_REGS - 1}, got {n}")


def _check_value(value):
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"value must be an int, got {type(value).__name__}")
    if not 0 <= value <= WORD_MASK:
        raise ValueError(f"value must be in 0..{WORD_MASK}, got {value}")


class RegisterFile:
    """Holds the 8 general-purpose registers."""

    def __init__(self):
        self._regs = [0] * NUM_REGS

    def read(self, n):
        """Return the value in register n."""
        _check_reg(n)
        return self._regs[n]

    def write(self, n, value):
        """Store an 8-bit value in register n."""
        _check_reg(n)
        _check_value(value)
        self._regs[n] = value

    def snapshot(self):
        """Return a copy of all 8 values, R0 first. Used by reports and self-check."""
        return list(self._regs)

    def reset(self):
        """Set every register back to 0."""
        self._regs = [0] * NUM_REGS
