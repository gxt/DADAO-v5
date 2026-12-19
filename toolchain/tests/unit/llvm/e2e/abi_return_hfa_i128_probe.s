@@ ABI probes for HFA / 128-bit / sret returns (DADAO-21).
@@
@@ Calls the C callees with the ABI argument registers and checks the return
@@ registers directly: HFA members in rf8.. (K=8 per bank), i128/u128 in
@@ rd8 (high) / rd9 (low), and sret returns written through rb16 with rb16
@@ still holding the address on return.
	.text

	.globl	probe_check_hfa2d
	.type	probe_check_hfa2d,%function
probe_check_hfa2d:
	add.si	rb1, -32
	set.rd	rd4, 0x3FF8000000000000
	rd2rf	{rf16}, {rd4}
	set.rd	rd5, 0x4004000000000000
	rd2rf	{rf17}, {rd5}
	call	[rb0, ret_hfa2d]
	set.rd	rd4, 0x3FF8000000000000
	rf2rd	{rd5}, {rf8}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lh2_bad0]
	set.rd	rd4, 0x4004000000000000
	rf2rd	{rd5}, {rf9}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lh2_bad1]
	set.rd	rd8, 0
	add.si	rb1, 32
	ret	rd0, 0
.Lh2_bad0:
	set.rd	rd8, 1
	add.si	rb1, 32
	ret	rd0, 0
.Lh2_bad1:
	set.rd	rd8, 2
	add.si	rb1, 32
	ret	rd0, 0
	.size	probe_check_hfa2d, .-probe_check_hfa2d

	.globl	probe_check_hfa4f
	.type	probe_check_hfa4f,%function
probe_check_hfa4f:
	add.si	rb1, -32
	set.rd	rd4, 0x3F800000
	rd2rf	{rf16}, {rd4}
	set.rd	rd5, 0x40000000
	rd2rf	{rf17}, {rd5}
	set.rd	rd6, 0x40400000
	rd2rf	{rf18}, {rd6}
	set.rd	rd7, 0x40800000
	rd2rf	{rf19}, {rd7}
	call	[rb0, ret_hfa4f]
	st.t	rf8, [rb1, 0]
	st.t	rf9, [rb1, 4]
	st.t	rf10, [rb1, 8]
	st.t	rf11, [rb1, 12]
	ld.ut	rd4, [rb1, 0]
	set.rd	rd5, 0x3F800000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lh4_bad0]
	ld.ut	rd4, [rb1, 4]
	set.rd	rd5, 0x40000000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lh4_bad1]
	ld.ut	rd4, [rb1, 8]
	set.rd	rd5, 0x40400000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lh4_bad2]
	ld.ut	rd4, [rb1, 12]
	set.rd	rd5, 0x40800000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lh4_bad3]
	set.rd	rd8, 0
	add.si	rb1, 32
	ret	rd0, 0
.Lh4_bad0:
	set.rd	rd8, 1
	add.si	rb1, 32
	ret	rd0, 0
.Lh4_bad1:
	set.rd	rd8, 2
	add.si	rb1, 32
	ret	rd0, 0
.Lh4_bad2:
	set.rd	rd8, 3
	add.si	rb1, 32
	ret	rd0, 0
.Lh4_bad3:
	set.rd	rd8, 4
	add.si	rb1, 32
	ret	rd0, 0
	.size	probe_check_hfa4f, .-probe_check_hfa4f

	.globl	probe_check_hfa8d
	.type	probe_check_hfa8d,%function
probe_check_hfa8d:
	set.rd	rd4, 0x3FF0000000000000
	rd2rf	{rf16}, {rd4}
	call	[rb0, ret_hfa8d]
	set.rd	rd4, 0x3FF0000000000000
	rf2rd	{rd5}, {rf8}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lh8_bad0]
	set.rd	rd4, 0x4000000000000000
	rf2rd	{rd5}, {rf9}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lh8_bad1]
	set.rd	rd4, 0x4008000000000000
	rf2rd	{rd5}, {rf10}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lh8_bad2]
	set.rd	rd4, 0x4010000000000000
	rf2rd	{rd5}, {rf11}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lh8_bad3]
	set.rd	rd4, 0x4014000000000000
	rf2rd	{rd5}, {rf12}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lh8_bad4]
	set.rd	rd4, 0x4018000000000000
	rf2rd	{rd5}, {rf13}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lh8_bad5]
	set.rd	rd4, 0x401C000000000000
	rf2rd	{rd5}, {rf14}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lh8_bad6]
	set.rd	rd4, 0x4020000000000000
	rf2rd	{rd5}, {rf15}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lh8_bad7]
	set.rd	rd8, 0
	ret	rd0, 0
.Lh8_bad0:
	set.rd	rd8, 1
	ret	rd0, 0
.Lh8_bad1:
	set.rd	rd8, 2
	ret	rd0, 0
.Lh8_bad2:
	set.rd	rd8, 3
	ret	rd0, 0
.Lh8_bad3:
	set.rd	rd8, 4
	ret	rd0, 0
.Lh8_bad4:
	set.rd	rd8, 5
	ret	rd0, 0
.Lh8_bad5:
	set.rd	rd8, 6
	ret	rd0, 0
.Lh8_bad6:
	set.rd	rd8, 7
	ret	rd0, 0
.Lh8_bad7:
	set.rd	rd8, 8
	ret	rd0, 0
	.size	probe_check_hfa8d, .-probe_check_hfa8d

	.globl	probe_check_f8
	.type	probe_check_f8,%function
probe_check_f8:
	add.si	rb1, -48
	set.rd	rd4, 0x3F800000
	rd2rf	{rf16}, {rd4}
	call	[rb0, ret_f8]
	st.t	rf8, [rb1, 0]
	st.t	rf9, [rb1, 4]
	st.t	rf10, [rb1, 8]
	st.t	rf11, [rb1, 12]
	st.t	rf12, [rb1, 16]
	st.t	rf13, [rb1, 20]
	st.t	rf14, [rb1, 24]
	st.t	rf15, [rb1, 28]
	ld.ut	rd4, [rb1, 0]
	set.rd	rd5, 0x3F800000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lf8_bad0]
	ld.ut	rd4, [rb1, 4]
	set.rd	rd5, 0x40000000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lf8_bad1]
	ld.ut	rd4, [rb1, 8]
	set.rd	rd5, 0x40400000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lf8_bad2]
	ld.ut	rd4, [rb1, 12]
	set.rd	rd5, 0x40800000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lf8_bad3]
	ld.ut	rd4, [rb1, 16]
	set.rd	rd5, 0x40A00000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lf8_bad4]
	ld.ut	rd4, [rb1, 20]
	set.rd	rd5, 0x40C00000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lf8_bad5]
	ld.ut	rd4, [rb1, 24]
	set.rd	rd5, 0x40E00000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lf8_bad6]
	ld.ut	rd4, [rb1, 28]
	set.rd	rd5, 0x41000000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lf8_bad7]
	set.rd	rd8, 0
	add.si	rb1, 48
	ret	rd0, 0
.Lf8_bad0:
	set.rd	rd8, 1
	add.si	rb1, 48
	ret	rd0, 0
.Lf8_bad1:
	set.rd	rd8, 2
	add.si	rb1, 48
	ret	rd0, 0
.Lf8_bad2:
	set.rd	rd8, 3
	add.si	rb1, 48
	ret	rd0, 0
.Lf8_bad3:
	set.rd	rd8, 4
	add.si	rb1, 48
	ret	rd0, 0
.Lf8_bad4:
	set.rd	rd8, 5
	add.si	rb1, 48
	ret	rd0, 0
.Lf8_bad5:
	set.rd	rd8, 6
	add.si	rb1, 48
	ret	rd0, 0
.Lf8_bad6:
	set.rd	rd8, 7
	add.si	rb1, 48
	ret	rd0, 0
.Lf8_bad7:
	set.rd	rd8, 8
	add.si	rb1, 48
	ret	rd0, 0
	.size	probe_check_f8, .-probe_check_f8

@@ 9 floats (36 bytes): not an HFA (>8 leaves), so the return is demoted to
@@ hidden sret in rb16; the result memory and rb16 retention are checked.
	.globl	probe_check_f9
	.type	probe_check_f9,%function
probe_check_f9:
	add.si	rb1, -64
	set.rd	rd4, 0x3F800000
	rd2rf	{rf16}, {rd4}
	rb2rb	{rb16}, {rb1}
	call	[rb0, ret_f9]
	rb2rb	{rb4}, {rb1}
	rb2rd	{rd5}, {rb4}
	rb2rd	{rd4}, {rb16}
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lf9_bad_ret]
	ld.ut	rd4, [rb1, 0]
	set.rd	rd5, 0x3F800000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lf9_bad0]
	ld.ut	rd4, [rb1, 8]
	set.rd	rd5, 0x40400000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lf9_bad2]
	ld.ut	rd4, [rb1, 32]
	set.rd	rd5, 0x41100000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lf9_bad8]
	set.rd	rd8, 0
	add.si	rb1, 64
	ret	rd0, 0
.Lf9_bad_ret:
	set.rd	rd8, 1
	add.si	rb1, 64
	ret	rd0, 0
.Lf9_bad0:
	set.rd	rd8, 2
	add.si	rb1, 64
	ret	rd0, 0
.Lf9_bad2:
	set.rd	rd8, 3
	add.si	rb1, 64
	ret	rd0, 0
.Lf9_bad8:
	set.rd	rd8, 4
	add.si	rb1, 64
	ret	rd0, 0
	.size	probe_check_f9, .-probe_check_f9

@@ 9 doubles (72 bytes > 64): hidden sret in rb16; the following pointer
@@ arguments are rb17/rb18, the callee writes *p->y and all 9 doubles, and
@@ rb16 still holds the sret address on return.
	.globl	probe_check_hfa9d
	.type	probe_check_hfa9d,%function
probe_check_hfa9d:
	add.si	rb1, -128
	set.rd	rd4, 0x4010000000000000
	st.o	rd4, [rb1, 80]
	set.rd	rd4, 0
	st.o	rd4, [rb1, 88]
	set.rd	rd4, 0x4008000000000000
	st.o	rd4, [rb1, 96]
	set.rd	rd4, 0x3FF0000000000000
	rd2rf	{rf16}, {rd4}
	rb2rb	{rb16}, {rb1}
	rb2rb	{rb17}, {rb1}
	add.si	rb17, 80
	rb2rb	{rb18}, {rb1}
	add.si	rb18, 96
	call	[rb0, ret_hfa9d]
	rb2rb	{rb4}, {rb1}
	rb2rd	{rd5}, {rb4}
	rb2rd	{rd4}, {rb16}
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lh9_bad_ret]
	ld.o	rd4, [rb1, 88]
	set.rd	rd5, 77
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lh9_bad_y]
	ld.o	rd4, [rb1, 0]
	set.rd	rd5, 0x4020000000000000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lh9_bad0]
	ld.o	rd4, [rb1, 32]
	set.rd	rd5, 0x4028000000000000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lh9_bad4]
	ld.o	rd4, [rb1, 64]
	set.rd	rd5, 0x4030000000000000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lh9_bad8]
	set.rd	rd8, 0
	add.si	rb1, 128
	ret	rd0, 0
.Lh9_bad_ret:
	set.rd	rd8, 1
	add.si	rb1, 128
	ret	rd0, 0
.Lh9_bad_y:
	set.rd	rd8, 2
	add.si	rb1, 128
	ret	rd0, 0
.Lh9_bad0:
	set.rd	rd8, 3
	add.si	rb1, 128
	ret	rd0, 0
.Lh9_bad4:
	set.rd	rd8, 4
	add.si	rb1, 128
	ret	rd0, 0
.Lh9_bad8:
	set.rd	rd8, 5
	add.si	rb1, 128
	ret	rd0, 0
	.size	probe_check_hfa9d, .-probe_check_hfa9d

	.globl	probe_check_i128
	.type	probe_check_i128,%function
probe_check_i128:
	set.rd	rd16, 0x11112222
	set.rd	rd17, 0x33334444
	call	[rb0, ret_i128]
	set.rd	rd4, 0x11112222
	cmp.so	rd5, rd8, rd4
	br.nz	{rd5}?, [rb0, .Li128_bad0]
	set.rd	rd4, 0x33334445
	cmp.so	rd5, rd9, rd4
	br.nz	{rd5}?, [rb0, .Li128_bad1]
	set.rd	rd16, 1
	set.rd	rd17, -1
	call	[rb0, ret_i128]
	set.rd	rd4, 2
	cmp.so	rd5, rd8, rd4
	br.nz	{rd5}?, [rb0, .Li128_bad2]
	set.rd	rd4, 0
	cmp.so	rd5, rd9, rd4
	br.nz	{rd5}?, [rb0, .Li128_bad3]
	set.rd	rd8, 0
	ret	rd0, 0
.Li128_bad0:
	set.rd	rd8, 1
	ret	rd0, 0
.Li128_bad1:
	set.rd	rd8, 2
	ret	rd0, 0
.Li128_bad2:
	set.rd	rd8, 3
	ret	rd0, 0
.Li128_bad3:
	set.rd	rd8, 4
	ret	rd0, 0
	.size	probe_check_i128, .-probe_check_i128

	.globl	probe_check_u128
	.type	probe_check_u128,%function
probe_check_u128:
	set.rd	rd16, 0x11112222
	set.rd	rd17, 0x33334444
	call	[rb0, ret_u128]
	set.rd	rd4, 0x11112222
	cmp.so	rd5, rd8, rd4
	br.nz	{rd5}?, [rb0, .Lu128_bad0]
	set.rd	rd4, 0x33334445
	cmp.so	rd5, rd9, rd4
	br.nz	{rd5}?, [rb0, .Lu128_bad1]
	set.rd	rd16, 1
	set.rd	rd17, -1
	call	[rb0, ret_u128]
	set.rd	rd4, 2
	cmp.so	rd5, rd8, rd4
	br.nz	{rd5}?, [rb0, .Lu128_bad2]
	set.rd	rd4, 0
	cmp.so	rd5, rd9, rd4
	br.nz	{rd5}?, [rb0, .Lu128_bad3]
	set.rd	rd8, 0
	ret	rd0, 0
.Lu128_bad0:
	set.rd	rd8, 1
	ret	rd0, 0
.Lu128_bad1:
	set.rd	rd8, 2
	ret	rd0, 0
.Lu128_bad2:
	set.rd	rd8, 3
	ret	rd0, 0
.Lu128_bad3:
	set.rd	rd8, 4
	ret	rd0, 0
	.size	probe_check_u128, .-probe_check_u128

@@ Explicit sret IR callees: hidden pointer in rb16, subsequent pointers from
@@ rb17, stores through the pointer, and rb16 retained across the body call.
	.globl	probe_check_sret_explicit
	.type	probe_check_sret_explicit,%function
probe_check_sret_explicit:
	add.si	rb1, -48
	set.rd	rd4, 0x3FF8000000000000
	rd2rf	{rf16}, {rd4}
	set.rd	rd5, 0x4004000000000000
	rd2rf	{rf17}, {rd5}
	rb2rb	{rb16}, {rb1}
	call	[rb0, sret_h2]
	rb2rb	{rb4}, {rb1}
	rb2rd	{rd5}, {rb4}
	rb2rd	{rd4}, {rb16}
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lsx_bad0]
	ld.o	rd4, [rb1, 0]
	set.rd	rd5, 0x3FF8000000000000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lsx_bad1]
	ld.o	rd4, [rb1, 8]
	set.rd	rd5, 0x4004000000000000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lsx_bad2]
	set.rd	rd16, 0x11112222
	set.rd	rd17, 0x33334444
	rb2rb	{rb16}, {rb1}
	call	[rb0, sret_i128]
	rb2rb	{rb4}, {rb1}
	rb2rd	{rd5}, {rb4}
	rb2rd	{rd4}, {rb16}
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lsx_bad3]
	ld.o	rd4, [rb1, 0]
	set.rd	rd5, 0x11112222
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lsx_bad4]
	ld.o	rd4, [rb1, 8]
	set.rd	rd5, 0x33334444
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lsx_bad5]
	set.rd	rd4, 0
	st.o	rd4, [rb1, 16]
	set.rd	rd4, 0x3FF8000000000000
	rd2rf	{rf16}, {rd4}
	set.rd	rd5, 0x4004000000000000
	rd2rf	{rf17}, {rd5}
	rb2rb	{rb16}, {rb1}
	rb2rb	{rb17}, {rb1}
	add.si	rb17, 16
	call	[rb0, sret_clobber]
	rb2rb	{rb4}, {rb1}
	rb2rd	{rd5}, {rb4}
	rb2rd	{rd4}, {rb16}
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lsx_bad6]
	ld.o	rd4, [rb1, 0]
	set.rd	rd5, 0x3FF8000000000000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lsx_bad7]
	ld.o	rd4, [rb1, 8]
	set.rd	rd5, 0x4004000000000000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lsx_bad8]
	ld.o	rd4, [rb1, 16]
	set.rd	rd5, 77
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lsx_bad9]
	set.rd	rd8, 0
	add.si	rb1, 48
	ret	rd0, 0
.Lsx_bad0:
	set.rd	rd8, 1
	add.si	rb1, 48
	ret	rd0, 0
.Lsx_bad1:
	set.rd	rd8, 2
	add.si	rb1, 48
	ret	rd0, 0
.Lsx_bad2:
	set.rd	rd8, 3
	add.si	rb1, 48
	ret	rd0, 0
.Lsx_bad3:
	set.rd	rd8, 4
	add.si	rb1, 48
	ret	rd0, 0
.Lsx_bad4:
	set.rd	rd8, 5
	add.si	rb1, 48
	ret	rd0, 0
.Lsx_bad5:
	set.rd	rd8, 6
	add.si	rb1, 48
	ret	rd0, 0
.Lsx_bad6:
	set.rd	rd8, 7
	add.si	rb1, 48
	ret	rd0, 0
.Lsx_bad7:
	set.rd	rd8, 8
	add.si	rb1, 48
	ret	rd0, 0
.Lsx_bad8:
	set.rd	rd8, 9
	add.si	rb1, 48
	ret	rd0, 0
.Lsx_bad9:
	set.rd	rd8, 10
	add.si	rb1, 48
	ret	rd0, 0
	.size	probe_check_sret_explicit, .-probe_check_sret_explicit

	.section	".note.GNU-stack","",%progbits
