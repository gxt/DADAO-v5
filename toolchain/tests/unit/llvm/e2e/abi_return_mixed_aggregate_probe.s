@@ ABI probes for general aggregate returns (contract-abi.md, DADAO-21).
@@
@@ Calls the C callees with the ABI argument registers and checks the return
@@ registers directly: doubles in rf8.., integers in rd8.., pointers in rb8..
@@ (each bank independently, K=8 slots), and sret returns written through
@@ rb16 with rb16 still holding the address on return and later pointer
@@ arguments starting at rb17.
	.text

	.globl	probe_check_mixed96
	.type	probe_check_mixed96,%function
probe_check_mixed96:
	set.rd	rd4, 0x3FF0000000000000
	rd2rf	{rf16}, {rd4}
	set.rd	rd4, 0xBAD
	rd2rb	{rb8}, {rd4}
	call	[rb0, ret_mixed96]
	set.rd	rd4, 0x3FF0000000000000
	rf2rd	{rd5}, {rf8}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lm96_bad0]
	set.rd	rd4, 0x4000000000000000
	rf2rd	{rd5}, {rf9}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lm96_bad1]
	set.rd	rd4, 0x4008000000000000
	rf2rd	{rd5}, {rf10}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lm96_bad2]
	set.rd	rd4, 0x4010000000000000
	rf2rd	{rd5}, {rf11}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lm96_bad3]
	set.rd	rd4, 0x10
	cmp.so	rd6, rd8, rd4
	br.nz	{rd6}?, [rb0, .Lm96_bad4]
	set.rd	rd4, 0x13
	cmp.so	rd6, rd11, rd4
	br.nz	{rd6}?, [rb0, .Lm96_bad5]
	set.rd	rd4, 0x100
	rb2rd	{rd5}, {rb8}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lm96_bad6]
	set.rd	rd4, 0x101
	rb2rd	{rd5}, {rb9}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lm96_bad7]
	set.rd	rd4, 0x102
	rb2rd	{rd5}, {rb10}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lm96_bad8]
	set.rd	rd4, 0x103
	rb2rd	{rd5}, {rb11}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lm96_bad9]
	set.rd	rd8, 0
	ret	rd0, 0
.Lm96_bad0:
	set.rd	rd8, 1
	ret	rd0, 0
.Lm96_bad1:
	set.rd	rd8, 2
	ret	rd0, 0
.Lm96_bad2:
	set.rd	rd8, 3
	ret	rd0, 0
.Lm96_bad3:
	set.rd	rd8, 4
	ret	rd0, 0
.Lm96_bad4:
	set.rd	rd8, 5
	ret	rd0, 0
.Lm96_bad5:
	set.rd	rd8, 6
	ret	rd0, 0
.Lm96_bad6:
	set.rd	rd8, 7
	ret	rd0, 0
.Lm96_bad7:
	set.rd	rd8, 8
	ret	rd0, 0
.Lm96_bad8:
	set.rd	rd8, 9
	ret	rd0, 0
.Lm96_bad9:
	set.rd	rd8, 10
	ret	rd0, 0
	.size	probe_check_mixed96, .-probe_check_mixed96

	.globl	probe_check_interleaved
	.type	probe_check_interleaved,%function
probe_check_interleaved:
	set.rd	rd16, 0x21
	set.rd	rd4, 0x202
	rd2rb	{rb16}, {rd4}
	set.rd	rd4, 0x3FF8000000000000
	rd2rf	{rf16}, {rd4}
	set.rd	rd17, 0x22
	set.rd	rd4, 0x203
	rd2rb	{rb17}, {rd4}
	set.rd	rd4, 0x4004000000000000
	rd2rf	{rf17}, {rd4}
	set.rd	rd4, 0xBAD
	rd2rb	{rb8}, {rd4}
	call	[rb0, ret_interleaved]
	set.rd	rd4, 0x21
	cmp.so	rd6, rd8, rd4
	br.nz	{rd6}?, [rb0, .Lint_bad0]
	set.rd	rd4, 0x202
	rb2rd	{rd5}, {rb8}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lint_bad1]
	set.rd	rd4, 0x3FF8000000000000
	rf2rd	{rd5}, {rf8}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lint_bad2]
	set.rd	rd4, 0x22
	cmp.so	rd6, rd9, rd4
	br.nz	{rd6}?, [rb0, .Lint_bad3]
	set.rd	rd4, 0x203
	rb2rd	{rd5}, {rb9}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lint_bad4]
	set.rd	rd4, 0x4004000000000000
	rf2rd	{rd5}, {rf9}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lint_bad5]
	set.rd	rd8, 0
	ret	rd0, 0
.Lint_bad0:
	set.rd	rd8, 1
	ret	rd0, 0
.Lint_bad1:
	set.rd	rd8, 2
	ret	rd0, 0
.Lint_bad2:
	set.rd	rd8, 3
	ret	rd0, 0
.Lint_bad3:
	set.rd	rd8, 4
	ret	rd0, 0
.Lint_bad4:
	set.rd	rd8, 5
	ret	rd0, 0
.Lint_bad5:
	set.rd	rd8, 6
	ret	rd0, 0
	.size	probe_check_interleaved, .-probe_check_interleaved

	.globl	probe_check_mix8
	.type	probe_check_mix8,%function
probe_check_mix8:
	set.rd	rd4, 0x3FF0000000000000
	rd2rf	{rf16}, {rd4}
	set.rd	rd4, 0xBAD
	rd2rb	{rb8}, {rd4}
	call	[rb0, ret_mix8]
	set.rd	rd4, 0x3FF0000000000000
	rf2rd	{rd5}, {rf8}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lm8_bad0]
	set.rd	rd4, 0x4020000000000000
	rf2rd	{rd5}, {rf15}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lm8_bad1]
	set.rd	rd4, 0x30
	cmp.so	rd6, rd8, rd4
	br.nz	{rd6}?, [rb0, .Lm8_bad2]
	set.rd	rd4, 0x37
	cmp.so	rd6, rd15, rd4
	br.nz	{rd6}?, [rb0, .Lm8_bad3]
	set.rd	rd4, 0x200
	rb2rd	{rd5}, {rb8}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lm8_bad4]
	set.rd	rd4, 0x207
	rb2rd	{rd5}, {rb15}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lm8_bad5]
	set.rd	rd8, 0
	ret	rd0, 0
.Lm8_bad0:
	set.rd	rd8, 1
	ret	rd0, 0
.Lm8_bad1:
	set.rd	rd8, 2
	ret	rd0, 0
.Lm8_bad2:
	set.rd	rd8, 3
	ret	rd0, 0
.Lm8_bad3:
	set.rd	rd8, 4
	ret	rd0, 0
.Lm8_bad4:
	set.rd	rd8, 5
	ret	rd0, 0
.Lm8_bad5:
	set.rd	rd8, 6
	ret	rd0, 0
	.size	probe_check_mix8, .-probe_check_mix8

	.globl	probe_check_hpa8
	.type	probe_check_hpa8,%function
probe_check_hpa8:
	set.rd	rd16, 0x300
	set.rd	rd4, 0xBAD
	rd2rb	{rb8}, {rd4}
	call	[rb0, ret_hpa8]
	set.rd	rd4, 0x300
	rb2rd	{rd5}, {rb8}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lhpa_bad0]
	set.rd	rd4, 0x307
	rb2rd	{rd5}, {rb15}
	cmp.so	rd6, rd5, rd4
	br.nz	{rd6}?, [rb0, .Lhpa_bad1]
	set.rd	rd8, 0
	ret	rd0, 0
.Lhpa_bad0:
	set.rd	rd8, 1
	ret	rd0, 0
.Lhpa_bad1:
	set.rd	rd8, 2
	ret	rd0, 0
	.size	probe_check_hpa8, .-probe_check_hpa8

	.globl	probe_check_mix9_rd
	.type	probe_check_mix9_rd,%function
probe_check_mix9_rd:
	add.si	rb1, -256
	set.rd	rd4, 0
	st.o	rd4, [rb1, 208]
	st.o	rd4, [rb1, 216]
	set.rd	rd4, 0x3FF0000000000000
	rd2rf	{rf16}, {rd4}
	rb2rb	{rb16}, {rb1}
	rb2rb	{rb17}, {rb1}
	add.si	rb17, 208
	rb2rb	{rb18}, {rb1}
	add.si	rb18, 216
	call	[rb0, ret_mix9_rd]
	rb2rb	{rb4}, {rb1}
	rb2rd	{rd5}, {rb4}
	rb2rd	{rd4}, {rb16}
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lm9rd_bad0]
	ld.o	rd4, [rb1, 208]
	set.rd	rd5, 0x77
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lm9rd_bad1]
	ld.o	rd4, [rb1, 216]
	set.rd	rd5, 0x88
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lm9rd_bad2]
	ld.o	rd4, [rb1, 0]
	set.rd	rd5, 0x3FF0000000000000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lm9rd_bad3]
	ld.o	rd4, [rb1, 56]
	set.rd	rd5, 0x4020000000000000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lm9rd_bad4]
	ld.o	rd4, [rb1, 64]
	set.rd	rd5, 0x40
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lm9rd_bad5]
	ld.o	rd4, [rb1, 128]
	set.rd	rd5, 0x48
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lm9rd_bad6]
	ld.o	rd4, [rb1, 136]
	set.rd	rd5, 0x300
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lm9rd_bad7]
	ld.o	rd4, [rb1, 192]
	set.rd	rd5, 0x307
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lm9rd_bad8]
	set.rd	rd8, 0
	add.si	rb1, 256
	ret	rd0, 0
.Lm9rd_bad0:
	set.rd	rd8, 1
	add.si	rb1, 256
	ret	rd0, 0
.Lm9rd_bad1:
	set.rd	rd8, 2
	add.si	rb1, 256
	ret	rd0, 0
.Lm9rd_bad2:
	set.rd	rd8, 3
	add.si	rb1, 256
	ret	rd0, 0
.Lm9rd_bad3:
	set.rd	rd8, 4
	add.si	rb1, 256
	ret	rd0, 0
.Lm9rd_bad4:
	set.rd	rd8, 5
	add.si	rb1, 256
	ret	rd0, 0
.Lm9rd_bad5:
	set.rd	rd8, 6
	add.si	rb1, 256
	ret	rd0, 0
.Lm9rd_bad6:
	set.rd	rd8, 7
	add.si	rb1, 256
	ret	rd0, 0
.Lm9rd_bad7:
	set.rd	rd8, 8
	add.si	rb1, 256
	ret	rd0, 0
.Lm9rd_bad8:
	set.rd	rd8, 9
	add.si	rb1, 256
	ret	rd0, 0
	.size	probe_check_mix9_rd, .-probe_check_mix9_rd

	.globl	probe_check_mix9_rf
	.type	probe_check_mix9_rf,%function
probe_check_mix9_rf:
	add.si	rb1, -160
	set.rd	rd4, 0x3FF0000000000000
	rd2rf	{rf16}, {rd4}
	rb2rb	{rb16}, {rb1}
	call	[rb0, ret_mix9_rf]
	rb2rb	{rb4}, {rb1}
	rb2rd	{rd5}, {rb4}
	rb2rd	{rd4}, {rb16}
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lm9rf_bad0]
	ld.o	rd4, [rb1, 0]
	set.rd	rd5, 0x3FF0000000000000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lm9rf_bad1]
	ld.o	rd4, [rb1, 64]
	set.rd	rd5, 0x4022000000000000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lm9rf_bad2]
	ld.o	rd4, [rb1, 72]
	set.rd	rd5, 0x50
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lm9rf_bad3]
	ld.o	rd4, [rb1, 128]
	set.rd	rd5, 0x57
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lm9rf_bad4]
	set.rd	rd8, 0
	add.si	rb1, 160
	ret	rd0, 0
.Lm9rf_bad0:
	set.rd	rd8, 1
	add.si	rb1, 160
	ret	rd0, 0
.Lm9rf_bad1:
	set.rd	rd8, 2
	add.si	rb1, 160
	ret	rd0, 0
.Lm9rf_bad2:
	set.rd	rd8, 3
	add.si	rb1, 160
	ret	rd0, 0
.Lm9rf_bad3:
	set.rd	rd8, 4
	add.si	rb1, 160
	ret	rd0, 0
.Lm9rf_bad4:
	set.rd	rd8, 5
	add.si	rb1, 160
	ret	rd0, 0
	.size	probe_check_mix9_rf, .-probe_check_mix9_rf

	.globl	probe_check_mix9_rb
	.type	probe_check_mix9_rb,%function
probe_check_mix9_rb:
	add.si	rb1, -96
	set.rd	rd16, 0x400
	rb2rb	{rb16}, {rb1}
	call	[rb0, ret_mix9_rb]
	rb2rb	{rb4}, {rb1}
	rb2rd	{rd5}, {rb4}
	rb2rd	{rd4}, {rb16}
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lm9rb_bad0]
	ld.o	rd4, [rb1, 0]
	set.rd	rd5, 0x400
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lm9rb_bad1]
	ld.o	rd4, [rb1, 64]
	set.rd	rd5, 0x408
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lm9rb_bad2]
	set.rd	rd8, 0
	add.si	rb1, 96
	ret	rd0, 0
.Lm9rb_bad0:
	set.rd	rd8, 1
	add.si	rb1, 96
	ret	rd0, 0
.Lm9rb_bad1:
	set.rd	rd8, 2
	add.si	rb1, 96
	ret	rd0, 0
.Lm9rb_bad2:
	set.rd	rd8, 3
	add.si	rb1, 96
	ret	rd0, 0
	.size	probe_check_mix9_rb, .-probe_check_mix9_rb

	.section	".note.GNU-stack","",%progbits
