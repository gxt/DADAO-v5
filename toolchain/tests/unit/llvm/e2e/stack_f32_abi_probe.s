@@ ABI probes for stack float slots (DADAO-21).
@@
@@ The assembly callers place binary32 values in bytes 4..7 of each 8-byte
@@ stack slot and plant junk in bytes 0..3; the assembly callees check the
@@ C caller's stores at bytes 4..7.  This makes the probe independent of the
@@ compiler under test.
	.text

@@ Checks the two named stack float slots written by the C caller (17.0f in
@@ slot 0, 18.0f in slot 1).
	.globl	asm_18f32_callee
	.type	asm_18f32_callee,%function
asm_18f32_callee:
	ld.ut	rd4, [rb1, 4]
	set.rd	rd5, 0x41880000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .L18_bad0]
	ld.ut	rd4, [rb1, 12]
	set.rd	rd5, 0x41900000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .L18_bad1]
	set.rd	rd8, 0
	ret	rd0, 0
.L18_bad0:
	set.rd	rd8, 1
	ret	rd0, 0
.L18_bad1:
	set.rd	rd8, 2
	ret	rd0, 0
	.size	asm_18f32_callee, .-asm_18f32_callee

@@ Calls the C callee with two stack float slots (17.0f / 18.0f) at bytes
@@ 4..7 / 12..15 and junk in bytes 0..3 / 8..11.
	.globl	asm_caller_named
	.type	asm_caller_named,%function
asm_caller_named:
	add.si	rb1, -32
	set.rd	rd4, 0xDEADBEEF
	st.t	rd4, [rb1, 0]
	set.rd	rd4, 0x41880000
	st.t	rd4, [rb1, 4]
	set.rd	rd4, 0xCAFEBABE
	st.t	rd4, [rb1, 8]
	set.rd	rd4, 0x41900000
	st.t	rd4, [rb1, 12]
	rd2rf	{rf16}, {rd0}
	rd2rf	{rf17}, {rd0}
	rd2rf	{rf18}, {rd0}
	rd2rf	{rf19}, {rd0}
	rd2rf	{rf20}, {rd0}
	rd2rf	{rf21}, {rd0}
	rd2rf	{rf22}, {rd0}
	rd2rf	{rf23}, {rd0}
	rd2rf	{rf24}, {rd0}
	rd2rf	{rf25}, {rd0}
	rd2rf	{rf26}, {rd0}
	rd2rf	{rf27}, {rd0}
	rd2rf	{rf28}, {rd0}
	rd2rf	{rf29}, {rd0}
	rd2rf	{rf30}, {rd0}
	rd2rf	{rf31}, {rd0}
	call	[rb0, named_f32_callee]
	add.si	rb1, 32
	ret	rd0, 0
	.size	asm_caller_named, .-asm_caller_named

@@ Checks the three HFA float stack leaves (1.0f, 2.0f, 3.0f) written by the
@@ C caller at bytes 4..7 / 12..15 / 20..23.
	.globl	asm_hfa_callee
	.type	asm_hfa_callee,%function
asm_hfa_callee:
	ld.ut	rd4, [rb1, 4]
	set.rd	rd5, 0x3F800000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lhfa_bad0]
	ld.ut	rd4, [rb1, 12]
	set.rd	rd5, 0x40000000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lhfa_bad1]
	ld.ut	rd4, [rb1, 20]
	set.rd	rd5, 0x40400000
	cmp.so	rd6, rd4, rd5
	br.nz	{rd6}?, [rb0, .Lhfa_bad2]
	set.rd	rd8, 0
	ret	rd0, 0
.Lhfa_bad0:
	set.rd	rd8, 1
	ret	rd0, 0
.Lhfa_bad1:
	set.rd	rd8, 2
	ret	rd0, 0
.Lhfa_bad2:
	set.rd	rd8, 3
	ret	rd0, 0
	.size	asm_hfa_callee, .-asm_hfa_callee

@@ Calls the C HFA callee with 16 zero doubles and three stack float leaves
@@ at bytes 4..7 / 12..15 / 20..23, junk in bytes 0..3 / 8..11 / 16..19.
	.globl	asm_caller_hfa
	.type	asm_caller_hfa,%function
asm_caller_hfa:
	add.si	rb1, -32
	set.rd	rd4, 0xDEADBEEF
	st.t	rd4, [rb1, 0]
	set.rd	rd4, 0x3F800000
	st.t	rd4, [rb1, 4]
	set.rd	rd4, 0xCAFEBABE
	st.t	rd4, [rb1, 8]
	set.rd	rd4, 0x40000000
	st.t	rd4, [rb1, 12]
	set.rd	rd4, 0x12345678
	st.t	rd4, [rb1, 16]
	set.rd	rd4, 0x40400000
	st.t	rd4, [rb1, 20]
	rd2rf	{rf16}, {rd0}
	rd2rf	{rf17}, {rd0}
	rd2rf	{rf18}, {rd0}
	rd2rf	{rf19}, {rd0}
	rd2rf	{rf20}, {rd0}
	rd2rf	{rf21}, {rd0}
	rd2rf	{rf22}, {rd0}
	rd2rf	{rf23}, {rd0}
	rd2rf	{rf24}, {rd0}
	rd2rf	{rf25}, {rd0}
	rd2rf	{rf26}, {rd0}
	rd2rf	{rf27}, {rd0}
	rd2rf	{rf28}, {rd0}
	rd2rf	{rf29}, {rd0}
	rd2rf	{rf30}, {rd0}
	rd2rf	{rf31}, {rd0}
	call	[rb0, hfa_f32_callee]
	add.si	rb1, 32
	ret	rd0, 0
	.size	asm_caller_hfa, .-asm_caller_hfa

@@ Calls the C variadic va_arg callee with 16 zero named doubles and the HFA
@@ vararg on the overflow stack (leaves at bytes 4..7 / 12..15 / 20..23).
	.globl	asm_caller_va_hfa
	.type	asm_caller_va_hfa,%function
asm_caller_va_hfa:
	add.si	rb1, -32
	set.rd	rd4, 0xDEADBEEF
	st.t	rd4, [rb1, 0]
	set.rd	rd4, 0x3F800000
	st.t	rd4, [rb1, 4]
	set.rd	rd4, 0xCAFEBABE
	st.t	rd4, [rb1, 8]
	set.rd	rd4, 0x40000000
	st.t	rd4, [rb1, 12]
	set.rd	rd4, 0x12345678
	st.t	rd4, [rb1, 16]
	set.rd	rd4, 0x40400000
	st.t	rd4, [rb1, 20]
	rd2rf	{rf16}, {rd0}
	rd2rf	{rf17}, {rd0}
	rd2rf	{rf18}, {rd0}
	rd2rf	{rf19}, {rd0}
	rd2rf	{rf20}, {rd0}
	rd2rf	{rf21}, {rd0}
	rd2rf	{rf22}, {rd0}
	rd2rf	{rf23}, {rd0}
	rd2rf	{rf24}, {rd0}
	rd2rf	{rf25}, {rd0}
	rd2rf	{rf26}, {rd0}
	rd2rf	{rf27}, {rd0}
	rd2rf	{rf28}, {rd0}
	rd2rf	{rf29}, {rd0}
	rd2rf	{rf30}, {rd0}
	rd2rf	{rf31}, {rd0}
	call	[rb0, va_hfa_f32_callee]
	add.si	rb1, 32
	ret	rd0, 0
	.size	asm_caller_va_hfa, .-asm_caller_va_hfa

	.section	".note.GNU-stack","",%progbits
