@@ ABI return-pairing probes (DADAO-21).
@@
@@ Calls the C callees with the ABI argument registers and verifies the
@@ return registers directly: a scalar return at rd8/rf8 followed by a
@@ 16-byte return uses the next even/odd pair (rd10+rd11 / rf10+rf11).
	.text

	.globl	check_ret_i64_i128
	.type	check_ret_i64_i128,%function
check_ret_i64_i128:
	set.rd	rd16, 0x1234
	set.rd	rd18, 0x11112222
	set.rd	rd19, 0x33334444
	call	[rb0, ret_i64_i128]
	set.rd	rd4, 0x1234
	cmp.so	rd5, rd8, rd4
	br.nz	{rd5}?, [rb0, .Li64_bad0]
	set.rd	rd4, 0x11112222
	cmp.so	rd5, rd10, rd4
	br.nz	{rd5}?, [rb0, .Li64_bad1]
	set.rd	rd4, 0x33334444
	cmp.so	rd5, rd11, rd4
	br.nz	{rd5}?, [rb0, .Li64_bad2]
	set.rd	rd8, 0
	ret	rd0, 0
.Li64_bad0:
	set.rd	rd8, 1
	ret	rd0, 0
.Li64_bad1:
	set.rd	rd8, 2
	ret	rd0, 0
.Li64_bad2:
	set.rd	rd8, 3
	ret	rd0, 0
	.size	check_ret_i64_i128, .-check_ret_i64_i128

	.globl	check_ret_f64_f128
	.type	check_ret_f64_f128,%function
check_ret_f64_f128:
	set.rd	rd4, 0x3FF0000000000000
	rd2rf	{rf16}, {rd4}
	set.rd	rd5, 0x4000400000000000
	rd2rf	{rf18}, {rd5}
	set.rd	rd6, 0x0000000011223344
	rd2rf	{rf19}, {rd6}
	call	[rb0, ret_f64_f128]
	set.rd	rd4, 0x3FF0000000000000
	rf2rd	{rd7}, {rf8}
	cmp.so	rd8, rd7, rd4
	br.nz	{rd8}?, [rb0, .Lf64_bad0]
	set.rd	rd5, 0x4000400000000000
	rf2rd	{rd7}, {rf10}
	cmp.so	rd8, rd7, rd5
	br.nz	{rd8}?, [rb0, .Lf64_bad1]
	set.rd	rd6, 0x0000000011223344
	rf2rd	{rd7}, {rf11}
	cmp.so	rd8, rd7, rd6
	br.nz	{rd8}?, [rb0, .Lf64_bad2]
	set.rd	rd8, 0
	ret	rd0, 0
.Lf64_bad0:
	set.rd	rd8, 1
	ret	rd0, 0
.Lf64_bad1:
	set.rd	rd8, 2
	ret	rd0, 0
.Lf64_bad2:
	set.rd	rd8, 3
	ret	rd0, 0
	.size	check_ret_f64_f128, .-check_ret_f64_f128

@@ Five scalar returns fill rd8..rd12; the i128 pair skips odd rd13 and must
@@ land in rd14 (high) / rd15 (low).
	.globl	check_ret_boundary
	.type	check_ret_boundary,%function
check_ret_boundary:
	set.rd	rd16, 0x10
	set.rd	rd17, 0x11
	set.rd	rd18, 0x12
	set.rd	rd19, 0x13
	set.rd	rd20, 0x14
	set.rd	rd22, 0x11112222
	set.rd	rd23, 0x33334444
	call	[rb0, ret_boundary]
	set.rd	rd4, 0x10
	cmp.so	rd5, rd8, rd4
	br.nz	{rd5}?, [rb0, .Lbnd_bad0]
	set.rd	rd4, 0x14
	cmp.so	rd5, rd12, rd4
	br.nz	{rd5}?, [rb0, .Lbnd_bad1]
	set.rd	rd4, 0x11112222
	cmp.so	rd5, rd14, rd4
	br.nz	{rd5}?, [rb0, .Lbnd_bad2]
	set.rd	rd4, 0x33334444
	cmp.so	rd5, rd15, rd4
	br.nz	{rd5}?, [rb0, .Lbnd_bad3]
	set.rd	rd8, 0
	ret	rd0, 0
.Lbnd_bad0:
	set.rd	rd8, 1
	ret	rd0, 0
.Lbnd_bad1:
	set.rd	rd8, 2
	ret	rd0, 0
.Lbnd_bad2:
	set.rd	rd8, 3
	ret	rd0, 0
.Lbnd_bad3:
	set.rd	rd8, 4
	ret	rd0, 0
	.size	check_ret_boundary, .-check_ret_boundary

	.section	".note.GNU-stack","",%progbits
