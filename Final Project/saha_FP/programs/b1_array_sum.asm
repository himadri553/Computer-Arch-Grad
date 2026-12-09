# B1: array sum (NOPs added for the no-forwarding pipeline)
# Data: values at 0..7, constant 1 at 8, constant 8 at 9, result at 10.
        XOR  R1, R1, R1      # ptr = 0
        XOR  R3, R3, R3      # sum = 0
        LD   R4, [8]         # R4 = 1
        LD   R5, [9]         # R5 = 8 (end pointer)
        NOP
        NOP
loop:   LDR  R2, [R1]        # R2 = mem[ptr]
        NOP
        NOP
        ADD  R3, R3, R2      # sum += value
        ADD  R1, R1, R4      # ptr += 1
        NOP
        NOP
        BNE  R1, R5, loop    # repeat until ptr == 8
        NOP                  # delay slot
        NOP                  # delay slot
        ST   R3, [10]        # store result (61 for test data)
        HALT
