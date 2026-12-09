"""Text report printed at HALT (S4): registers, used data memory, cycles, CPI."""


def used_data_addresses(program, data):
    """Addresses the program uses: those in its .data section, plus any whose value changed."""
    used = set(program.data)
    for addr, value in enumerate(data):
        if value != program.data.get(addr, 0):
            used.add(addr)
    return sorted(used)


def format_run(program, engine_name, state, cycles=None):
    """Return the report for one run.

    cycles is None for the functional engine, which has no clock.
    """
    lines = [
        f"Engine: {engine_name}",
        f"Halted: {'yes' if state['halted'] else 'no'}",
        "Registers:",
    ]
    for i, value in enumerate(state["registers"]):
        lines.append(f"  R{i} = {value} ({value:#04x})")

    lines.append("Data memory used:")
    addresses = used_data_addresses(program, state["data"])
    if not addresses:
        lines.append("  (none)")
    for addr in addresses:
        value = state["data"][addr]
        lines.append(f"  [{addr}] = {value} ({value:#04x})")

    retired = state["retired"]
    lines.append(f"Instructions retired: {retired}")
    if cycles is not None:
        lines.append(f"Cycles: {cycles}")
        if retired:
            lines.append(f"CPI: {cycles / retired:.2f}")
        else:
            lines.append("CPI: n/a (no instructions retired)")
    return "\n".join(lines)
