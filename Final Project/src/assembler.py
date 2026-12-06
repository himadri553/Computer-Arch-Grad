"""Assembler: turns assembly source into the .hex file that loader.py reads.

Source syntax. One statement per line. '#' or ';' starts a comment.
  label: MNEMONIC operands     the label is optional
  NAME .equ address            names a data address, for use as [NAME]
  .data                        starts the data section
  address value                data section line (decimal, 0x or 0b)

Operands:
  registers        R0..R7
  LD, ST           [address]    address is a number or a .equ name
  LDR              [Rs]         address is in a register
  BEQ, BNE         rs, rt, target   target is a label (or a number address);
                                    offset = target - (this address + 1), -32..31
  JAL              rd, target   target is a label (or a number), 0..255
  JR               rs
  SHL, SHR         r  (or r, r with the same register)
  NOP              pseudo-instruction, encodes as OR R0, R0, R0
  HALT             no operands
"""

import argparse
import sys
from dataclasses import dataclass

from isa import (
    ADDR_MASK,
    FMT_B,
    FMT_H,
    FMT_J,
    FMT_M,
    FMT_MI,
    FMT_R,
    FMT_R1,
    FORMATS,
    HALT_WORD,
    NOP_WORD,
    OFF_BITS,
    OPCODES,
)


class AsmError(ValueError):
    """An error in the source. The message starts with the line number."""

    def __init__(self, line_no, message):
        super().__init__(f"line {line_no}: {message}")
        self.line_no = line_no


@dataclass
class _Stmt:
    line_no: int
    source: str
    address: int
    mnemonic: str
    operands: list


def _strip(line):
    """Remove a comment and surrounding spaces."""
    for marker in ("#", ";"):
        pos = line.find(marker)
        if pos >= 0:
            line = line[:pos]
    return line.strip()


def _number(tok, line_no):
    try:
        return int(tok, 0)
    except ValueError:
        raise AsmError(line_no, f"not a number: {tok!r}") from None


def _in_byte(value, line_no, what):
    if not 0 <= value <= ADDR_MASK:
        raise AsmError(line_no, f"{what} {value} does not fit in 8 bits")
    return value


def _reg(tok, line_no):
    t = tok.strip().upper()
    if len(t) == 2 and t[0] == "R" and t[1] in "01234567":
        return int(t[1])
    raise AsmError(line_no, f"expected a register R0..R7, got {tok!r}")


def _bracketed(tok, line_no):
    t = tok.strip()
    if not (t.startswith("[") and t.endswith("]")):
        raise AsmError(line_no, f"expected [address] or [Rs], got {tok!r}")
    return t[1:-1].strip()


def _count(ops, want, mnemonic, line_no):
    if len(ops) != want:
        raise AsmError(
            line_no, f"{mnemonic} takes {want} operand(s), got {len(ops)}"
        )


def _first_pass(lines):
    """Collect labels, .equ names, data, and the instruction statements."""
    labels, names, stmts, data = {}, {}, [], []
    in_data = False
    address = 0
    for line_no, raw in enumerate(lines, start=1):
        text = _strip(raw)
        if not text:
            continue
        parts = text.split()
        if text.lower() == ".data":
            in_data = True
            continue
        if len(parts) == 3 and parts[1].lower() == ".equ":
            names[parts[0]] = _number(parts[2], line_no)
            continue
        if in_data:
            if len(parts) != 2:
                raise AsmError(line_no, "data lines are: address value")
            addr = _in_byte(_number(parts[0], line_no), line_no, "address")
            value = _in_byte(_number(parts[1], line_no), line_no, "value")
            data.append((line_no, addr, value, text))
            continue

        if ":" in text:
            label, _, rest = text.partition(":")
            label = label.strip()
            if not label.isidentifier():
                raise AsmError(line_no, f"bad label {label!r}")
            if label in labels:
                raise AsmError(line_no, f"label {label!r} is defined twice")
            labels[label] = address
            text = rest.strip()
            if not text:
                continue

        head, _, rest = text.partition(" ")
        mnemonic = head.upper()
        if mnemonic != "NOP" and mnemonic not in OPCODES and mnemonic != "HALT":
            raise AsmError(line_no, f"unknown mnemonic {head!r}")
        operands = [o.strip() for o in rest.split(",")] if rest.strip() else []
        stmts.append(_Stmt(line_no, text, address, mnemonic, operands))
        address += 1
        if address > ADDR_MASK + 1:
            raise AsmError(line_no, "program is longer than 256 instructions")
    return labels, names, stmts, data


def _target(tok, labels, line_no):
    """A label's address, or a number taken as the address."""
    if tok in labels:
        return labels[tok]
    if tok.isidentifier():
        raise AsmError(line_no, f"unknown label {tok!r}")
    return _number(tok, line_no)


def _mem_address(tok, names, line_no):
    inner = _bracketed(tok, line_no)
    if inner in names:
        return names[inner]
    return _number(inner, line_no)


def _encode(st, labels, names):
    """Return the 16-bit word for one statement."""
    m, ops, ln = st.mnemonic, st.operands, st.line_no

    if m == "NOP":
        _count(ops, 0, m, ln)
        return NOP_WORD
    if m == "HALT":
        _count(ops, 0, m, ln)
        return HALT_WORD

    op = OPCODES[m] << 12
    fmt = FORMATS[m]

    if fmt == FMT_R:
        _count(ops, 3, m, ln)
        rd, rs, rt = (_reg(o, ln) for o in ops)
        return op | rd << 9 | rs << 6 | rt << 3

    if fmt == FMT_R1:
        if m == "JR":
            _count(ops, 1, m, ln)
            return op | _reg(ops[0], ln) << 9
        if len(ops) == 1:
            r = _reg(ops[0], ln)
        else:
            _count(ops, 2, m, ln)
            r = _reg(ops[0], ln)
            if _reg(ops[1], ln) != r:
                raise AsmError(ln, f"{m} shifts one register: both operands must match")
        return op | r << 9

    if fmt == FMT_M:
        _count(ops, 2, m, ln)
        reg = _reg(ops[0], ln)
        addr = _in_byte(_mem_address(ops[1], names, ln), ln, "address")
        return op | reg << 9 | addr

    if fmt == FMT_MI:
        _count(ops, 2, m, ln)
        rd = _reg(ops[0], ln)
        rs = _reg(_bracketed(ops[1], ln), ln)
        return op | rd << 9 | rs << 6

    if fmt == FMT_B:
        _count(ops, 3, m, ln)
        rs = _reg(ops[0], ln)
        rt = _reg(ops[1], ln)
        offset = _target(ops[2], labels, ln) - (st.address + 1)
        if not -(1 << (OFF_BITS - 1)) <= offset < (1 << (OFF_BITS - 1)):
            raise AsmError(ln, f"branch offset {offset} is out of range (-32..31)")
        return op | rs << 9 | rt << 6 | (offset & ((1 << OFF_BITS) - 1))

    if fmt == FMT_J:
        _count(ops, 2, m, ln)
        rd = _reg(ops[0], ln)
        addr = _in_byte(_target(ops[1], labels, ln), ln, "jump target")
        return op | rd << 9 | addr

    if fmt == FMT_H:  # pragma: no cover - HALT and NOP are handled above
        raise AsmError(ln, f"cannot encode {m}")

    raise AsmError(ln, f"no encoding for {m}")  # pragma: no cover


def assemble(text):
    """Assemble source text.

    Returns (rows, data) where rows is a list of (word, source line text,
    address) and data is a dict of address -> value.
    """
    labels, names, stmts, data_lines = _first_pass(text.splitlines())
    rows = []
    for st in stmts:
        rows.append((_encode(st, labels, names), st.source, st.address))
    data = {}
    for line_no, addr, value, _ in data_lines:
        if addr in data:
            raise AsmError(line_no, f"data address {addr} is set twice")
        data[addr] = value
    return rows, data


def assemble_to_hex(text):
    """Assemble source text into the .hex format that loader.py reads."""
    rows, data = assemble(text)
    out = []
    for word, source, address in rows:
        out.append(f"0x{word:04X}   # {address:3d}  {source}")
    if data:
        out.append(".data")
        for addr in sorted(data):
            out.append(f"{addr} {data[addr]}")
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Assemble a source file into a .hex file.")
    parser.add_argument("source", help="assembly source file (.asm)")
    parser.add_argument("-o", "--output", help="write the .hex file here (default: print)")
    args = parser.parse_args(argv)
    try:
        with open(args.source, encoding="utf-8") as f:
            text = f.read()
        hex_text = assemble_to_hex(text)
    except AsmError as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    except OSError as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(hex_text)
    else:
        print(hex_text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
