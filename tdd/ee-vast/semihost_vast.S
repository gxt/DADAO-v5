@@ semihost_vast.S — Kaiwu-Vast semihosting probe (guest ABI probe)
@@
@@ Runs as a raw kernel through the k0 chain (`power -> hmon_k0 -> smon_k0 ->
@@ kernel`) on QEMU, gem5 and the FPGA.  It uses only the unified guest ABI
@@ from `sdd/contracts/contract-semihosting.md`: `trap cfx_hmon, 0x3FF00`
@@ with the service in `rd16`, the argument in `rb16` (physical address for
@@ pointers) and the return in `rd8`.  No tohost/fromhost and no FPGA branch.
@@
@@ Flow (input script or interactive line, terminated by '\n'):
@@   1. SYS_WRITE0 prints "semihost-vast\n";
@@   2. SYS_WRITEC prints '!';
@@   3. SYS_READC reads characters up to '\n' (or EOF); every byte is echoed
@@      with SYS_WRITEC through a preloaded 0..255 byte table;
@@   4. length 5 and byte sum 532 ("hello") prints "OK\n" and exits 0;
@@      other lines print "FAIL\n" and exit 0xE1; input EOF prints "EOF\n"
@@      and exits 0xE2;
@@   5. the exit is SYS_EXIT (0x18) or SYS_EXIT_EXTENDED (0x20) per
@@      `PROBE_EXIT_EXTENDED`.  `PROBE_SPIN=1` prints steps 1-2 then spins,
@@      so the host can exercise its idle-request timeout.
@@
@@ Every pointer handed to the guest ABI is a PA.  The data blocks live in
@@ `.rodata` (loaded into DDR by the host, never dirtied by the CPU), so the
@@ probe stays coherent with a write-back D-cache whose cfx_cache face is not
@@ opened to the kernel.  The kernel runs with the PTW identity superpage, so
@@ VA -> PA is the fixed 2 TiB contract bias.

	.include "tdd/shared/asm/machine-vast.inc"

	.ifndef	VA_PA_OFFSET
	.equ	VA_PA_OFFSET, 0x020000000000
	.endif

	.ifdef	PROBE_EXIT_EXTENDED
	.equ	EXIT_SERVICE, 0x20
	.else
	.equ	EXIT_SERVICE, 0x18
	.endif

	.equ	SEMSYS_WRITEC, 0x03
	.equ	SEMSYS_WRITE0, 0x04
	.equ	SEMSYS_READC,  0x07
	.equ	EXIT_PASS,      0x00
	.equ	EXIT_FAIL,      0xe1
	.equ	EXIT_EOF,       0xe2
	.equ	LINE_LEN,       5
	.equ	LINE_SUM,       532

@@ Materialize the PA of static data \sym (linked at a VA, loaded at PA).
.macro	LOAD_PA dst, sym
	set.rb	rb4, \sym
	set.rb	rb5, VA_PA_OFFSET
	sub.o	rd4, rb4, rb5
	rd2rb	{\dst:\dst}, {rd4:rd4}
.endm

@@ One service call: \service -> rd8.
.macro	SEMI_CALL service
	set.rd	rd16, \service
	trap	cfx_hmon, 0x3FF00
.endm

@@ Print a NUL-terminated PA string through SYS_WRITE0.
.macro	PRINT0 sym
	LOAD_PA rb16, \sym
	SEMI_CALL SEMSYS_WRITE0
.endm

.text
.globl	_start

_start:
	@@ rb20 = PA of the 0..255 byte table (used to echo any byte with WRITEC)
	LOAD_PA rb20, char_table

	PRINT0	str_intro
	LOAD_PA rb16, byte_mark
	SEMI_CALL SEMSYS_WRITEC

.ifdef	PROBE_SPIN
spin_forever:
	jump	[rb0, spin_forever]
	swym	0
.endif

	@@ rd20 = line length, rb23 = byte sum
	set.rd	rd20, 0
	set.rb	rb23, 0

read_loop:
	set.rd	rd16, SEMSYS_READC
	set.rb	rb16, 0
	trap	cfx_hmon, 0x3FF00

	set.rd	rd9, -1
	cmp.uo	rd10, rd8, rd9
	br.z	{rd10}?, [rb0, probe_eof]

	set.rd	rd9, 10
	cmp.uo	rd10, rd8, rd9
	br.z	{rd10}?, [rb0, probe_newline]

	@@ echo the received byte with SYS_WRITEC; account for it before the
	@@ call overwrites rd8 with the no-return marker
	add.o	rb16, rb20, rd8
	add.si	rd20, 1
	add.o	rb23, rb23, rd8
	SEMI_CALL SEMSYS_WRITEC
	jump	[rb0, read_loop]

probe_newline:
	@@ echo the newline, then verify the line
	add.o	rb16, rb20, rd9
	SEMI_CALL SEMSYS_WRITEC

	set.rd	rd9, LINE_LEN
	cmp.uo	rd10, rd20, rd9
	br.nz	{rd10}?, [rb0, probe_fail]
	rb2rd	rd5, rb23, 1
	set.rd	rd9, LINE_SUM
	cmp.uo	rd10, rd5, rd9
	br.nz	{rd10}?, [rb0, probe_fail]

	PRINT0	str_ok
	LOAD_PA rb16, exit_pass
	jump	[rb0, probe_exit]

probe_fail:
	PRINT0	str_fail
	LOAD_PA rb16, exit_fail
	jump	[rb0, probe_exit]

probe_eof:
	PRINT0	str_eof
	LOAD_PA rb16, exit_eof
	jump	[rb0, probe_exit]

probe_exit:
	set.rd	rd16, EXIT_SERVICE
	trap	cfx_hmon, 0x3FF00
probe_hang:
	jump	[rb0, probe_hang]
	swym	0

.rodata
str_intro:
	.asciz	"semihost-vast\n"
str_ok:
	.asciz	"OK\n"
str_fail:
	.asciz	"FAIL\n"
str_eof:
	.asciz	"EOF\n"
byte_mark:
	.dd.b08	0x21

	.balign	8
exit_pass:
	.dd.o64 0x0000000000020026, 0x0000000000000000
exit_fail:
	.dd.o64 0x0000000000020026, 0x00000000000000e1
exit_eof:
	.dd.o64 0x0000000000020026, 0x00000000000000e2

	.balign	8
char_table:
	.set	__i, 0
	.rept	256
	.dd.b08	__i
	.set	__i, __i + 1
	.endr
