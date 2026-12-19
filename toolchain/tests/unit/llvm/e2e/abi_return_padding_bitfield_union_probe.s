@@ ABI return probes for padding, bit-fields and unions (DADAO-21).
@@
@@ Each expected register is derived from the C declaration (not from LLVM):
@@   Pad8/Pad16 { int a; _Alignas(8/16) int b; } -> rd8, rd9 (padding skipped)
@@   BF { a:3; b:5; :4; :0; c:7; d:9; }         -> rd8..rd11 (4 named fields)
@@   union UMix (32 B)                          -> rd8..rd11 (4 RD blocks)
@@   union U64  (64 B)                          -> rd8..rd15 (8 RD blocks)
@@   union U72  (72 B)                          -> sret via rb16 (> 64 B)
@@   Mixed                                      -> rd8..rd14, rb8, rf8
@@   PairPad { int a; _Alignas(16) i128 b; }    -> rd8, rd10+rd11 (pair skip)
@@   NinePad (9 named fields)                   -> sret via rb16
	.text

	.globl	probe_check_pad8
	.type	probe_check_pad8,%function
probe_check_pad8:
	set.rd	rd16, 0x11
	set.rd	rd17, 0x22
	call	[rb0, ret_pad8]
	set.rd	rd4, 0x11
	cmp.so	rd6, rd8, rd4
	br.nz	{rd6}?, [rb0, .Lp8_bad0]
	set.rd	rd4, 0x22
	cmp.so	rd6, rd9, rd4
	br.nz	{rd6}?, [rb0, .Lp8_bad1]
	set.rd	rd8, 0
	ret	rd0, 0
.Lp8_bad0:
	set.rd	rd8, 1
	ret	rd0, 0
.Lp8_bad1:
	set.rd	rd8, 2
	ret	rd0, 0
	.size	probe_check_pad8, .-probe_check_pad8

	.globl	probe_check_pad16
	.type	probe_check_pad16,%function
probe_check_pad16:
	set.rd	rd16, 0x33
	set.rd	rd17, 0x44
	call	[rb0, ret_pad16]
	set.rd	rd4, 0x33
	cmp.so	rd6, rd8, rd4
	br.nz	{rd6}?, [rb0, .Lp16_bad0]
	set.rd	rd4, 0x44
	cmp.so	rd6, rd9, rd4
	br.nz	{rd6}?, [rb0, .Lp16_bad1]
	set.rd	rd8, 0
	ret	rd0, 0
.Lp16_bad0:
	set.rd	rd8, 1
	ret	rd0, 0
.Lp16_bad1:
	set.rd	rd8, 2
	ret	rd0, 0
	.size	probe_check_pad16, .-probe_check_pad16

	.globl	probe_check_bf
	.type	probe_check_bf,%function
probe_check_bf:
	set.rd	rd16, 0xfffffffffffffffd
	set.rd	rd17, 0xfffffffffffffff7
	set.rd	rd18, 0xffffffffffffffdf
	set.rd	rd19, 0x155
	call	[rb0, ret_bf]
	set.rd	rd4, 0xfffffffffffffffd
	cmp.so	rd6, rd8, rd4
	br.nz	{rd6}?, [rb0, .Lbf_bad0]
	set.rd	rd4, 0xfffffffffffffff7
	cmp.so	rd6, rd9, rd4
	br.nz	{rd6}?, [rb0, .Lbf_bad1]
	set.rd	rd4, 0xffffffffffffffdf
	cmp.so	rd6, rd10, rd4
	br.nz	{rd6}?, [rb0, .Lbf_bad2]
	set.rd	rd4, 0x155
	cmp.so	rd6, rd11, rd4
	br.nz	{rd6}?, [rb0, .Lbf_bad3]
	set.rd	rd8, 0
	ret	rd0, 0
.Lbf_bad0:
	set.rd	rd8, 1
	ret	rd0, 0
.Lbf_bad1:
	set.rd	rd8, 2
	ret	rd0, 0
.Lbf_bad2:
	set.rd	rd8, 3
	ret	rd0, 0
.Lbf_bad3:
	set.rd	rd8, 4
	ret	rd0, 0
	.size	probe_check_bf, .-probe_check_bf

	.globl	probe_check_umix
	.type	probe_check_umix,%function
probe_check_umix:
	set.rd	rd16, 0x100
	call	[rb0, ret_umix]
	set.rd	rd4, 0x100
	cmp.so	rd6, rd8, rd4
	br.nz	{rd6}?, [rb0, .Lum_bad0]
	set.rd	rd4, 0x103
	cmp.so	rd6, rd11, rd4
	br.nz	{rd6}?, [rb0, .Lum_bad1]
	set.rd	rd8, 0
	ret	rd0, 0
.Lum_bad0:
	set.rd	rd8, 1
	ret	rd0, 0
.Lum_bad1:
	set.rd	rd8, 2
	ret	rd0, 0
	.size	probe_check_umix, .-probe_check_umix

	.globl	probe_check_u64
	.type	probe_check_u64,%function
probe_check_u64:
	set.rd	rd16, 0x200
	call	[rb0, ret_u64]
	set.rd	rd4, 0x200
	cmp.so	rd6, rd8, rd4
	br.nz	{rd6}?, [rb0, .Lu64_bad0]
	set.rd	rd4, 0x207
	cmp.so	rd6, rd15, rd4
	br.nz	{rd6}?, [rb0, .Lu64_bad1]
	set.rd	rd8, 0
	ret	rd0, 0
.Lu64_bad0:
	set.rd	rd8, 1
	ret	rd0, 0
.Lu64_bad1:
	set.rd	rd8, 2
	ret	rd0, 0
	.size	probe_check_u64, .-probe_check_u64

	.globl	probe_check_u72
	.type	probe_check_u72,%function
probe_check_u72:
	add.si	rb1, -128
	set.rd	rd4, 0
	st.o	rd4, [rb1, 80]
	set.rd	rd16, 0x300
	rb2rb	{rb16}, {rb1}
	rb2rb	{rb17}, {rb1}
	add.si	rb17, 80
	call	[rb0, ret_u72]
	rb2rb	{rb4}, {rb1}
	rb2rd	{rd5}, {rb4}
	rb2rd	{rd4}, {rb16}
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lu72_bad0]
	ld.o	rd4, [rb1, 80]
	set.rd	rd5, 0x55
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lu72_bad1]
	ld.o	rd4, [rb1, 0]
	set.rd	rd5, 0x300
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lu72_bad2]
	ld.o	rd4, [rb1, 32]
	set.rd	rd5, 0x304
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lu72_bad3]
	ld.o	rd4, [rb1, 64]
	set.rd	rd5, 0x308
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lu72_bad4]
	set.rd	rd8, 0
	add.si	rb1, 128
	ret	rd0, 0
.Lu72_bad0:
	set.rd	rd8, 1
	add.si	rb1, 128
	ret	rd0, 0
.Lu72_bad1:
	set.rd	rd8, 2
	add.si	rb1, 128
	ret	rd0, 0
.Lu72_bad2:
	set.rd	rd8, 3
	add.si	rb1, 128
	ret	rd0, 0
.Lu72_bad3:
	set.rd	rd8, 4
	add.si	rb1, 128
	ret	rd0, 0
.Lu72_bad4:
	set.rd	rd8, 5
	add.si	rb1, 128
	ret	rd0, 0
	.size	probe_check_u72, .-probe_check_u72

	.globl	probe_check_mixed
	.type	probe_check_mixed,%function
probe_check_mixed:
	set.rd	rd16, 0x7f
	set.rd	rd17, 0x1234
	set.rd	rd18, 0x400
	set.rd	rd19, 0xfffffffffffffff9
	set.rd	rd4, 0x5555
	rd2rb	{rb16}, {rd4}
	set.rd	rd4, 0x3FF8000000000000
	rd2rf	{rf16}, {rd4}
	call	[rb0, ret_mixed]
	set.rd	rd4, 0x7f
	cmp.so	rd6, rd8, rd4
	br.nz	{rd6}?, [rb0, .Lmx_bad0]
	set.rd	rd4, 0x1234
	cmp.so	rd6, rd9, rd4
	br.nz	{rd6}?, [rb0, .Lmx_bad1]
	set.rd	rd4, 0x403
	cmp.so	rd6, rd13, rd4
	br.nz	{rd6}?, [rb0, .Lmx_bad2]
	set.rd	rd4, 0xfffffffffffffff9
	cmp.so	rd6, rd14, rd4
	br.nz	{rd6}?, [rb0, .Lmx_bad3]
	set.rd	rd4, 0x5555
	rb2rd	{rd5}, {rb8}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lmx_bad4]
	set.rd	rd4, 0x3FF8000000000000
	rf2rd	{rd5}, {rf8}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lmx_bad5]
	set.rd	rd8, 0
	ret	rd0, 0
.Lmx_bad0:
	set.rd	rd8, 1
	ret	rd0, 0
.Lmx_bad1:
	set.rd	rd8, 2
	ret	rd0, 0
.Lmx_bad2:
	set.rd	rd8, 3
	ret	rd0, 0
.Lmx_bad3:
	set.rd	rd8, 4
	ret	rd0, 0
.Lmx_bad4:
	set.rd	rd8, 5
	ret	rd0, 0
.Lmx_bad5:
	set.rd	rd8, 6
	ret	rd0, 0
	.size	probe_check_mixed, .-probe_check_mixed

	.globl	probe_check_pairpad
	.type	probe_check_pairpad,%function
probe_check_pairpad:
	set.rd	rd16, 5
	set.rd	rd18, 0x1111222233334444
	set.rd	rd19, 0x5555666677778888
	call	[rb0, ret_pairpad]
	set.rd	rd4, 5
	cmp.so	rd6, rd8, rd4
	br.nz	{rd6}?, [rb0, .Lpp_bad0]
	set.rd	rd4, 0x1111222233334444
	cmp.so	rd6, rd10, rd4
	br.nz	{rd6}?, [rb0, .Lpp_bad1]
	set.rd	rd4, 0x5555666677778888
	cmp.so	rd6, rd11, rd4
	br.nz	{rd6}?, [rb0, .Lpp_bad2]
	set.rd	rd8, 0
	ret	rd0, 0
.Lpp_bad0:
	set.rd	rd8, 1
	ret	rd0, 0
.Lpp_bad1:
	set.rd	rd8, 2
	ret	rd0, 0
.Lpp_bad2:
	set.rd	rd8, 3
	ret	rd0, 0
	.size	probe_check_pairpad, .-probe_check_pairpad

	.globl	probe_check_ninepad
	.type	probe_check_ninepad,%function
probe_check_ninepad:
	add.si	rb1, -128
	set.rd	rd4, 0
	st.o	rd4, [rb1, 56]
	set.rd	rd16, 0x10
	rb2rb	{rb16}, {rb1}
	rb2rb	{rb17}, {rb1}
	add.si	rb17, 56
	call	[rb0, ret_ninepad]
	rb2rb	{rb4}, {rb1}
	rb2rd	{rd5}, {rb4}
	rb2rd	{rd4}, {rb16}
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lnp_bad0]
	ld.o	rd4, [rb1, 56]
	set.rd	rd5, 0x66
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lnp_bad1]
	ld.ub	rd4, [rb1, 3]
	set.rd	rd5, 0x10
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lnp_bad2]
	ld.ub	rd4, [rb1, 19]
	set.rd	rd5, 0x11
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lnp_bad3]
	ld.ub	rd4, [rb1, 47]
	set.rd	rd5, 0x18
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lnp_bad4]
	set.rd	rd8, 0
	add.si	rb1, 128
	ret	rd0, 0
.Lnp_bad0:
	set.rd	rd8, 1
	add.si	rb1, 128
	ret	rd0, 0
.Lnp_bad1:
	set.rd	rd8, 2
	add.si	rb1, 128
	ret	rd0, 0
.Lnp_bad2:
	set.rd	rd8, 3
	add.si	rb1, 128
	ret	rd0, 0
.Lnp_bad3:
	set.rd	rd8, 4
	add.si	rb1, 128
	ret	rd0, 0
.Lnp_bad4:
	set.rd	rd8, 5
	add.si	rb1, 128
	ret	rd0, 0
	.size	probe_check_ninepad, .-probe_check_ninepad

	.section	".note.GNU-stack","",%progbits
