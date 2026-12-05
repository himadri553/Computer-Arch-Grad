# B3: a*b + c*d, calling B2 twice
# Data: a=16, b=17, c=18, d=19, temporary=20, result=21, constant 1 at 8.
# Calling convention: arguments in R1 and R2, result in R3, return address in R7.
        LD   R1, [16]        # a
        LD   R2, [17]        # b
        JAL  R7, B2          # call 1: R3 = a*b
        NOP                  # delay slot
        NOP                  # delay slot
        ST   R3, [20]        # save first product (B2 overwrites registers)
        LD   R1, [18]        # c
        LD   R2, [19]        # d
        JAL  R7, B2          # call 2: R3 = c*d
        NOP                  # delay slot
        NOP                  # delay slot
        LD   R4, [20]        # first product
        NOP
        NOP
        ADD  R3, R3, R4      # a*b + c*d (87 for test data)
        NOP
        NOP
        ST   R3, [21]        # store result
        HALT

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
