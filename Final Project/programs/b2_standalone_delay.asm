# B2 multiply, delay-slot version (for -hazards stall or forward).
# Driver first, then the subroutine. Data: a = 13 at 16, b = 11 at 17, constant 1 at 8.
# Expected: R3 = 143, R7 = return address.
        LD   R1, [16]        # a
        LD   R2, [17]        # b
        JAL  R7, B2          # call
        NOP                  # delay slot
        NOP                  # delay slot
        HALT

B2:     XOR  R3, R3, R3      # product = 0
        XOR  R5, R5, R5      # R5 = 0
        LD   R6, [8]         # R6 = 1 (bit mask)
loop:   BEQ  R2, R5, done    # stop when b == 0
        NOP                  # delay slot
        NOP                  # delay slot
        AND  R4, R2, R6      # R4 = lowest bit of b
        BEQ  R4, R5, skip    # bit is 0, skip the add
        NOP                  # delay slot
        NOP                  # delay slot
        ADD  R3, R3, R1      # product += a
skip:   SHL  R1, R1          # a = a * 2
        SHR  R2, R2          # b = b / 2
        BEQ  R5, R5, loop    # always jump back
        NOP                  # delay slot
        NOP                  # delay slot
done:   JR   R7              # return
        NOP                  # delay slot
        NOP                  # delay slot
.data
8 1
16 13
17 11
