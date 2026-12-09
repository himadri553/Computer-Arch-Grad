# B4: largest of 8 values (my choice; shows a weakness).
# There is no "less than" branch. Test: diff = v - max (8-bit wrap).
# If bit 7 of diff is 0, then v >= max. This only works for values 0..127.
# Data: constant 1 at 8, end pointer 32 at 9, mask 0x80 at 10, start pointer 25 at 11.
# Values at 24..31. Result at 40. R0 is never written, so it stays 0.
        LD   R1, [11]        # ptr = 25
        LD   R3, [24]        # max = first value
        LD   R4, [8]         # R4 = 1
        LD   R5, [9]         # R5 = 32 (end pointer)
        LD   R6, [10]        # R6 = 0x80 (sign-bit mask)
        NOP
        NOP
loop:   LDR  R2, [R1]        # v = mem[ptr]
        NOP
        NOP
        SUB  R7, R2, R3      # diff = v - max
        NOP
        NOP
        AND  R7, R7, R6      # keep bit 7 of diff
        NOP
        NOP
        BEQ  R7, R0, take    # bit 7 = 0 means v >= max
        NOP                  # delay slot
        NOP                  # delay slot
        BEQ  R0, R0, next    # otherwise skip the update
        NOP                  # delay slot
        NOP                  # delay slot
take:   ADD  R3, R2, R0      # max = v
        NOP
        NOP
next:   ADD  R1, R1, R4      # ptr += 1
        NOP
        NOP
        BNE  R1, R5, loop    # until ptr == 32
        NOP                  # delay slot
        NOP                  # delay slot
        ST   R3, [40]        # store result (101 for test data)
        HALT
