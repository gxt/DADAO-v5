@@ Calls make_big with big_out as the sret pointer and verifies that rb16 still
@@ holds that address after the call returns (DADAO-21 sret return contract).
    .bss
    .p2align 3, 0
    .globl big_out
    .type big_out,%object
big_out:
    .zero 80

    .text
    .globl check_sret_rb16
    .type check_sret_rb16,%function
check_sret_rb16:
    add.si rb1, -16
    set.zw rb16, wp0, big_out
    or.w rb16, wp1, big_out
    or.w rb16, wp2, big_out
    st.o rb16, [rb1, 0]
    set.zw rd16, wp0, 7
    call [rb0, make_big]
    ld.o rb4, [rb1, 0]
    rb2rd {rd4}, {rb16}
    rb2rd {rd5}, {rb4}
    cmp.so rd4, rd4, rd5
    br.z {rd4}?, [rb0, .Lsret_ok]
    set.zw rd8, wp0, 1
    add.si rb1, 16
    ret rd0, 0
.Lsret_ok:
    set.zw rd8, wp0, 0
    add.si rb1, 16
    ret rd0, 0
