# B4 largest of 8 values, delay-slot version (for -hazards stall or forward).
# Test: diff = v - max (8-bit wrap); bit 7 of diff = 0 means v >= max. Values 0..127 only.
# Data: constant 1 at 8, end pointer 32 at 9, mask 0x80 at 10, start pointer 25 at 11.
# Values at 24..31. Result at 40.
        LD   R1, [11]        # ptr = 25
        LD   R3, [24]        # max = first value
        LD   R4, [8]         # R4 = 1
        LD   R5, [9]         # R5 = 32 (end pointer)
        LD   R6, [10]        # R6 = 0x80 (sign-bit mask)
loop:   LDR  R2, [R1]        # v = mem[ptr]
        SUB  R7, R2, R3      # diff = v - max
        AND  R7, R7, R6      # keep bit 7 of diff
        BEQ  R7, R0, take    # bit 7 = 0 means v >= max
        NOP                  # delay slot
        NOP                  # delay slot
        BEQ  R0, R0, next    # otherwise skip the update
        NOP                  # delay slot
        NOP                  # delay slot
take:   ADD  R3, R2, R0      # max = v
next:   ADD  R1, R1, R4      # ptr += 1
        BNE  R1, R5, loop    # until ptr == 32
        NOP                  # delay slot
        NOP                  # delay slot
        ST   R3, [40]        # store result (101 for test data)
        HALT
.data
8 1
9 32
10 128
11 25
24 12
25 90
26 33
27 7
28 101
29 64
30 55
31 90
