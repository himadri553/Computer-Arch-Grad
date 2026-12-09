# Tiny Load/Store RISC Simulator

A 16-bit instruction set simulator with two engines:

- **Functional**: runs one whole instruction at a time. This is the reference answer.
- **Pipeline**: five stages (IF, ID, EX, MEM, WB), cycle by cycle. Hazard control is set with `-hazards`.

A self-check runs both engines on the same program and confirms they end in the same state.

## Requirements

- Python 3.10 or newer
- pytest (only for the tests)

No other packages are needed.

## Folder layout

```
src/        simulator source: isa, alu, decoder, regfile, memory, loader,
            functional, pipeline_regs, pipeline, pipeline_trace, selfcheck, report,
            assembler, compare_hazards, main
tests/      pytest files for most source modules, plus test_benchmarks.py, test_cli.py,
            test_hazards.py and test_trace.py
programs/   benchmark programs: .asm (source) and .hex or .prog (machine code)
output/     saved run results for each benchmark and hazard configuration
```

## Running the tests

From the project folder:

```
python -m pytest tests -q
```

Expected result: `293 passed`.

## Running a program

All commands run from the project folder.

```
python src/main.py programs/b1_array_sum.hex                   # pipeline, hazards off (default)
python src/main.py -functional programs/b1_array_sum.hex       # functional run
python src/main.py -hazards forward programs/b1_array_sum_delay.hex
python src/main.py -hazards full programs/b1_array_sum_flush.hex
python src/main.py -selfcheck -hazards full programs/b1_array_sum_flush.hex
python src/main.py -hazards full -trace programs/hazards.prog  # per-cycle diagram
python src/main.py -limit 500 programs/b1_array_sum.hex        # cap the run length
```

### Flags

| Flag | Meaning |
|------|---------|
| `-functional` | run one whole instruction at a time |
| `-pipeline` | run the pipeline (default); cannot be used with `-functional` |
| `-hazards LEVEL` | hazard control level (see below). Default `off` |
| `-trace` | print a per-cycle pipeline diagram (pipeline only) |
| `-selfcheck` | run both engines and compare their final states |
| `-limit N` | maximum cycles (or steps) before giving up. Default 100000 |

### Hazard levels

| Level | Data hazards | Control hazards | Programs |
|-------|--------------|-----------------|----------|
| `off` | none: NOPs must separate producer and consumer | two delay slots, always run | `bN_*.hex` (with NOPs) |
| `stall` | stall until the value is written back (no forwarding) | two delay slots | `bN_*_delay.hex` |
| `forward` | forwarding from EX/MEM and MEM/WB; stall only after a load | two delay slots | `bN_*_delay.hex` |
| `full` | forwarding and stalls, as in `forward` | flush: a taken branch or jump squashes the two wrong-path instructions behind it | `bN_*_flush.hex`, `hazards.prog` |

With `full` there are no delay slots. A not-taken branch costs nothing. `JAL` saves `PC + 1`.
With the other levels `JAL` saves `PC + 3` (past its delay slots), as on the M2 card.

The functional engine follows the same control model as the pipeline, so `-selfcheck` compares like with like.
(`-functional -hazards full` uses the flush model.)

### Exit codes

| Code | Meaning |
|------|---------|
| 0 | OK |
| 1 | Self-check mismatch |
| 2 | Bad input (missing file, bad program, bad option) |
| 3 | Run error (no HALT within the limit, bad instruction) |

## Assembler (extra credit)

`src/assembler.py` turns `.asm` source into the `.hex` format the simulator loads.

```
python src/assembler.py programs/b1_array_sum_flush.asm -o programs/b1_array_sum_flush.hex
```

Source features:

- Labels for branch and jump targets (`loop:`). Branch offsets are computed for you.
- `NAME .equ address` names a data address, used as `[NAME]`.
- A `.data` section with `address value` lines.
- Errors report the line number, for example `error: line 7: unknown label 'foo'`.

Running the assembler on each `.asm` file produces the same instruction words as the `.hex` file for all four benchmarks (checked in `tests/test_assembler.py`). The comments and layout can differ.

## Program file format

A `.hex` or `.prog` file has two parts.

**Code part:** one instruction word per line, in address order (address 0 first).

- Each code line starts with `0x` or `0b`.
- `#` or `;` starts a comment. Text after it is ignored.

**Data part:** starts with a line containing `.data`. Each line after it has an address and a value, separated by a space.

- Values and addresses can be written as `0x...`, `0b...`, or decimal.

Example:

```
0x8210   # 0  LD R1, [16]
0x0000   # 1  HALT
.data
16 6
```

## Benchmarks

Each benchmark exists in up to three versions:

| Version | File suffix | Used for |
|---------|-------------|----------|
| NOPs and delay slots | none (for example `b1_array_sum.hex`) | `-hazards off` |
| Delay slots, no data NOPs | `_delay` | `-hazards stall` and `forward` |
| No NOPs, no delay slots | `_flush` | `-hazards full` |

Test data and where each result is left:

| Program | Test data | Result |
|---------|-----------|--------|
| B1 array sum | values at 0..7 = 3, 14, 7, 0, 15, 9, 2, 11 | `[10]` = 61 |
| B2 multiply (standalone) | a = 13 at 16, b = 11 at 17 | `R3` = 143 |
| B3 a·b + c·d | a, b, c, d = 6, 7, 5, 9 at 16..19 | `[21]` = 87 |
| B4 largest of 8 | values at 24..31 | `[40]` = 101 |

B4 compares values by their sign bit, so it only works for values 0..127.

The `hazards.prog` file is a separate test program with one example of each hazard type (see below).

### Reproducing the results

Each row is a command. The matching output file is in `output/`.

| Result | Command | Output file |
|--------|---------|-------------|
| B1 (NOPs) | `python src/main.py programs/b1_array_sum.hex` | `output/b1_array_sum_nops_pipeline.txt` |
| B1 (forward) | `python src/main.py -hazards forward programs/b1_array_sum_delay.hex` | `output/b1_array_sum_delay_forward_pipeline.txt` |
| B1 (full) | `python src/main.py -hazards full programs/b1_array_sum_flush.hex` | `output/b1_array_sum_flush_pipeline.txt` |

The same pattern works for `b2_standalone`, `b3_function_call`, and `b4_max`.
The functional outputs use `-functional`, and the trace outputs use `-trace`.
`output/hazards_*.txt` comes from `programs/hazards.prog` with `-hazards full`.

## Hazard analysis (G4)

Run the comparison of all four benchmarks under all four configurations:

```
python src/compare_hazards.py
```

Output (also in `output/hazard_table.txt`):

```
Benchmark         Config                         Instr  Cycles    CPI  Stall  Flush   Fwd  Result
-------------------------------------------------------------------------------------------------
B1 array sum      (a) NOPs, no hazard hardware      88      92   1.05      0      0     0  61 (ok)
B1 array sum      (b) stalls only                   54      90   1.67     32      0     0  61 (ok)
B1 array sum      (c) stalls + forwarding           54      66   1.22      8      0    16  61 (ok)
B1 array sum      (d) full design                   38      64   1.68      8      7    16  61 (ok)
B2 multiply       (a) NOPs, no hazard hardware      75      79   1.05      0      0     0  143 (ok)
B2 multiply       (b) stalls only                   66      79   1.20      9      0     0  143 (ok)
B2 multiply       (c) stalls + forwarding           66      70   1.06      0      0     5  143 (ok)
B2 multiply       (d) full design                   36      56   1.56      0      8     6  143 (ok)
B3 function call  (a) NOPs, no hazard hardware     142     146   1.03      0      0     0  87 (ok)
B3 function call  (b) stalls only                  122     146   1.20     20      0     0  87 (ok)
B3 function call  (c) stalls + forwarding          122     127   1.04      1      0    11  87 (ok)
B3 function call  (d) full design                   68     103   1.51      1     15    13  87 (ok)
B4 largest        (a) NOPs, no hazard hardware     156     160   1.03      0      0     0  101 (ok)
B4 largest        (b) stalls only                   94     154   1.64     56      0     0  101 (ok)
B4 largest        (c) stalls + forwarding           94     105   1.12      7      0    28  101 (ok)
B4 largest        (d) full design                   56      93   1.66      7     13    28  101 (ok)
```

Columns: `Instr` = instructions retired, `Stall` = cycles where ID waited, `Flush` = cycles where a taken branch or jump squashed two instructions, `Fwd` = operands taken from a forwarding path.

Configurations retire different numbers of instructions, so compare cycles rather than CPI.

Where the cycles went:

- **(a) to (b)**: stalls take the place of the NOPs. Without forwarding, each ALU result has to reach WB before the next instruction reads it, so the waits cost about as much as the NOPs did (B1: 92 to 90 cycles, B4: 160 to 154). B1 and B4 spend 32 and 56 cycles waiting.
- **(b) to (c)**: forwarding removes most data stalls. What is left is the load-use stall (one per loop iteration in B1, the `LDR` then `ADD` pair).
- **(c) to (d)**: the NOPs in the delay slots are gone. Each taken branch or jump now causes one flush cycle that squashes the two wrong-path instructions behind it, instead of two NOP instructions in the program. The full design is faster in every benchmark: 66 to 64 (B1), 70 to 56 (B2), 127 to 103 (B3), 105 to 93 (B4).

### hazards.prog

`programs/hazards.prog` covers each hazard type the pipeline has:

1. Load-use (one stall).
2. ALU to ALU, one instruction apart (forwarded from EX/MEM).
3. Load to use, two instructions apart (forwarded from MEM/WB).
4. Branch not taken (no cost).
5. Branch taken (two instructions flushed).
6. Call and return: `JAL` flushes; `JR` reads `R7` through forwarding.
7. Store of a forwarded value.

Run it with:

```
python src/main.py -hazards full -trace programs/hazards.prog
```

The annotated trace is in `output/hazards_trace.txt`. The Event column shows `stall` and `flush` for each cycle.

This file has no NOPs and no delay slots, so it only runs correctly with `-hazards full`. The `off` version of the same benchmarks (with NOPs) is the "without hazard hardware" comparison.

## Known limits

- With `-hazards off`, programs must use NOPs between a producer and a consumer, or the result is wrong.
- With `off`, `stall`, and `forward`, branches and jumps have two delay slots that always run.
- With `full`, delay slots are gone. In the delay-slot levels, a control instruction must not sit inside another one's delay slots. The functional engine rejects this; the pipeline does not check it.
- The pipeline has no branch predictor. Every taken branch or jump squashes two instructions (one flush cycle in `full`, and two delay-slot instructions that still run in the other levels).
- B4 only works for values 0..127.
- Unused instruction bits must be zero. A word with a non-zero unused bit is an error.