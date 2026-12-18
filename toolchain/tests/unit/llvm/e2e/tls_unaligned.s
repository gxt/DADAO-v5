@@ Unaligned PT_TLS segment: local-exec and initial-exec TLS accesses to the
@@ same __thread object must both use TPOFF = DTPOFF + (p_vaddr mod p_align)
@@ (DADAO-21 / contract-dynlink.md TLS; musl arch/dadao/pthread_arch.h).
    .section .tdata,"awT",%progbits
    .globl tls_var
    .type tls_var,%object
    .p2align 6, 0
tls_var:
    .dd.o64 0x1122334455667788

    .text
    .globl read_le
    .type read_le,%function
read_le:
    set.zw rd4, wp0, tls_var
    or.w rd4, wp1, tls_var
    or.w rd4, wp2, tls_var
    add.o rb4, rb3, rd4
    ld.o rd8, [rb4, 0]
    ret rd0, 0

    .section .got,"aw",%progbits
    .p2align 3, 0
    .globl tls_ie_slot
    .type tls_ie_slot,%object
tls_ie_slot:
    .dd.o64 %tls_tprel(tls_var)
