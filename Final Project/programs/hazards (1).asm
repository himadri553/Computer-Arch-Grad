# hazards.prog: one example of each hazard type the pipeline has.
# Run with:  python src/main.py -hazards full -trace programs/hazards.prog
# No NOPs and no delay slots. Data: 8 = 5, 9 = 3.
#  1. Load-use, distance 1: one stall.
#  2. ALU -> ALU, distance 1: forwarded from EX/MEM, no stall.
#  3. Load -> use, distance 2: forwarded from MEM/WB, no stall.
#  4. Branch not taken: no cost.
#  5. Branch taken: the two instructions behind it are flushed.
#  6. Call (JAL) and return (JR): flush at the jump; R7 forwarded into JR.
#  7. Store of a value that was just forwarded.
        LD   R1, [8]         # R1 = 5
        ADD  R2, R1, R1      # 1. load-use: stall. R2 = 10
        ADD  R3, R2, R2      # 2. ALU -> ALU. R3 = 20
        LD   R4, [9]         # R4 = 3
        XOR  R5, R5, R5      # R5 = 0 (one gap)
        ADD  R6, R4, R3      # 3. load -> use with a gap. R6 = 23
        BEQ  R3, R4, away    # 4. not taken (20 != 3)
        SUB  R7, R3, R4      # R7 = 17
        BNE  R3, R4, taken   # 5. taken (20 != 3): two instructions flushed
        ADD  R1, R1, R1      # flushed (wrong path)
        ADD  R1, R1, R1      # flushed (wrong path)
taken:  JAL  R7, sub         # 6. call. R7 = return address
        ST   R3, [20]        # 7. store R3 after return: R3 = 30
        HALT
away:   HALT                 # not reached: branch 4 is not taken
sub:    ADD  R3, R3, R2      # R3 = 20 + 10 = 30
        JR   R7              # 6. return through R7
.data
8 5
9 3
