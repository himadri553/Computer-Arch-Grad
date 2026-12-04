'''
alu.py
    - Returns an 8bit result based on operation name and 1 or 2 bit values 

'''

from isa import ALU_MNEMONICS, WORD_MASK


def _check_byte(name, value):
    """Raise an error unless value is an int from 0 to 255."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    if not 0 <= value <= WORD_MASK:
        raise ValueError(f"{name} must be in 0..{WORD_MASK}, got {value}")


def wrap(value):
    """Keep only the low 8 bits of value."""
    return value & WORD_MASK


def add(a, b):
    return wrap(a + b)


def sub(a, b):
    return wrap(a - b)


def and_(a, b):
    return wrap(a & b)


def or_(a, b):
    return wrap(a | b)


def xor(a, b):
    return wrap(a ^ b)


def shl(a):
    """Shift left by one. Bit 0 becomes 0; bit 7 is lost."""
    return wrap(a << 1)


def shr(a):
    """Logical shift right by one. Bit 7 becomes 0."""
    return a >> 1


def equal(a, b):
    """True when the two values are the same. BNE uses `not equal`."""
    return a == b


# Operations that take one operand (the second is ignored).
_ONE_OPERAND = {"SHL", "SHR"}

_OPERATIONS = {
    "ADD": add,
    "SUB": sub,
    "AND": and_,
    "OR": or_,
    "XOR": xor,
    "SHL": shl,
    "SHR": shr,
}

assert set(_OPERATIONS) == set(ALU_MNEMONICS), "ALU table must match isa.py"


def alu(op, a, b=0):
    """Run one ALU operation on 8-bit values and return the 8-bit result.

    op is a mnemonic from ALU_MNEMONICS. For SHL and SHR, b is ignored.
    Raises ValueError for an unknown op, or TypeError/ValueError for bad inputs.
    """
    if op not in _OPERATIONS:
        raise ValueError(f"unknown ALU operation: {op!r}")
    _check_byte("a", a)
    _check_byte("b", b)
    if op in _ONE_OPERAND:
        return _OPERATIONS[op](a)
    return _OPERATIONS[op](a, b)
