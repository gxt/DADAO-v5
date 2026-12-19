@@ clobber_sret zeroes rb16 and returns; check_sret_tail calls sret_tail and
@@ verifies rb16 still holds big_out on return (DADAO-21 sret return contract).
    .bss
    .p2align 3, 0
    .globl big_out
    .type big_out,%object
big_out:
    .zero 80

    .text
    .globl clobber_sret
    .type clobber_sret,%function
clobber_sret:
    set.zw rb16, wp0, 0
    ret rd0, 0

    .globl check_sret_tail
    .type check_sret_tail,%function
check_sret_tail:
    add.si rb1, -16
    set.zw rb16, wp0, big_out
    or.w rb16, wp1, big_out
    or.w rb16, wp2, big_out
    st.o rb16, [rb1, 0]
    call [rb0, sret_tail]
    ld.o rb4, [rb1, 0]
    rb2rd {rd4}, {rb16}
    rb2rd {rd5}, {rb4}
    cmp.so rd4, rd4, rd5
    br.z {rd4}?, [rb0, .Lsret_tail_ok]
    set.zw rd8, wp0, 1
    add.si rb1, 16
    ret rd0, 0
.Lsret_tail_ok:
    set.zw rd8, wp0, 0
    add.si rb1, 16
    ret rd0, 0
