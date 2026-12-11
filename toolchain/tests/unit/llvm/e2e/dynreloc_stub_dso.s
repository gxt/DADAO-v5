	.file	"dynreloc_stub_dso.s"
	.data
	.globl	environ
	.type	environ,%object
	.p2align 3
environ:
	.dd.o64	0
	.size	environ, 8
