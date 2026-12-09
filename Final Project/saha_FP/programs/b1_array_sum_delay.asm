# B1 array sum, delay-slot version (for -hazards stall or forward).
# Data hazards are handled by hardware, so no NOPs. Branch delay slots stay.
# Data: values at 0..7, constant 1 at 8, constant 8 at 9, result at 10.
        XOR  R1, R1, R1      # ptr = 0
        XOR  R3, R3, R3      # sum = 0
        LD   R4, [8]         # R4 = 1
        LD   R5, [9]         # R5 = 8 (end pointer)
loop:   LDR  R2, [R1]        # R2 = mem[ptr]
        ADD  R3, R3, R2      # sum += value
        ADD  R1, R1, R4      # ptr += 1
        BNE  R1, R5, loop    # repeat until ptr == 8
        NOP                  # delay slot
        NOP                  # delay slot
        ST   R3, [10]        # store result (61 for test data)
        HALT
.data
0 3
1 14
2 7
3 0
4 15
5 9
6 2
7 11
8 1
9 8
