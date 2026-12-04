Final Project/
├── README.md                     Build/run commands, program file format, reproduce commands
├── src/
│   ├── isa.py                    Opcodes, formats, field masks, NOP (0x4000), HALT (0x0000)
│   ├── decoder.py                16-bit word → fields (rd, rs, rt, addr8, off6 sign-extended)
│   ├── alu.py                    ADD, SUB, AND, OR, XOR, SHL, SHR (8-bit, wraps mod 256)
│   ├── regfile.py                8 registers, read ports and write port
│   ├── memory.py                 InstructionMemory (256×16, read-only), DataMemory (256×8)
│   ├── loader.py                 Reads machine-code file (hex/binary, comments), data section
│   ├── functional.py             Functional engine: one whole instruction per step
│   ├── pipeline_regs.py          IFID, IDEX, EXMEM, MEMWB classes and bubble constructor
│   ├── pipeline.py               Cycle loop: WB, MEM, EX, ID, IF; next → current copy; cycle count
│   ├── trace.py                  -trace pipeline diagram, one row per cycle
│   ├── report.py                 HALT output: registers, data memory, cycles, retired, CPI
│   ├── selfcheck.py              Runs both modes and compares final registers and memory
│   └── main.py                   CLI: program file, -functional / -pipeline, -trace, -selfcheck
├── src/assembler.py              (Extra credit) labels, encoding, line-numbered errors
├── tests/
│   ├── test_isa.py               Encode then decode round trip for every instruction
│   ├── test_alu.py               Each ALU op, including wrap and shift edge cases
│   ├── test_loader.py            Hex/binary parsing, comments, data section
│   ├── test_functional.py        B1 = 61, B2 = 143, B3 = 87 in functional mode
│   ├── test_pipeline.py          Pipeline registers, bubbles, delay-slot behavior
│   └── test_selfcheck.py         Functional and pipeline end state match for B1–B4
├── programs/
│   ├── b1_array_sum.asm          Assembly source
│   ├── b1_array_sum.hex          Machine code plus data section
│   ├── b2_multiply.asm           Subroutine version (args in R1, R2; ends with JR R7)
│   ├── b2_standalone.asm         Driver that loads a, b, calls B2, then halts
│   ├── b2_standalone.hex
│   ├── b3_function_call.asm      Two calls to B2
│   ├── b3_function_call.hex
│   ├── b4_max.asm                Your chosen benchmark (find largest of 8 values)
│   └── b4_max.hex
├── output/
│   ├── b1_functional.txt         One file per benchmark and mode
│   ├── b1_pipeline.txt
│   ├── b1_trace.txt              Pipeline diagram for -trace
│   ├── b2_… / b3_… / b4_…        Same three files for each of B2, B3 and B4
├── writeup.pdf                   W1–W8, about 8–12 pages
└── slides.pdf                    Two slides