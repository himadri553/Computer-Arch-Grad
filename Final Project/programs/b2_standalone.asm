# B2 standalone: shift-and-add multiply, run by a small driver.
# Driver at 0..5. The subroutine B2 starts at address 6 (same words as in B3, moved).
# Data: constant 1 at 8, input a = 13 at 16, input b = 11 at 17.
# Expected result: R3 = 143 (13 * 11), R7 = 5 (return address), then HALT.
        LD   R1, [16]        # a = 13
        LD   R2, [17]        # b = 11
        JAL  R7, B2          # call B2; R7 = 5 (address of HALT)
        NOP                  # delay slot
        NOP                  # delay slot
        HALT                 # reached after JR R7

# Subroutine B2 (multiply by shift-and-add). Returns with JR R7.
B2:     XOR  R3, R3, R3      # product = 0
        XOR  R5, R5, R5      # R5 = 0
        LD   R6, [8]         # R6 = 1 (bit mask)
        NOP
loop:   BEQ  R2, R5, done    # stop when b == 0
        NOP                  # delay slot
        NOP                  # delay slot
        AND  R4, R2, R6      # R4 = lowest bit of b
        NOP
        NOP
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
