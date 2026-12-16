/*
 * semihost_vast.lds — link layout for `tdd/ee-vast/semihost_vast.S`.
 *
 * One PT_LOAD at the k0 kernel window VA (0x0200_0010_0000), 64 KiB aligned;
 * the raw host loader places the flat image at PA 0x0010_0000 and smon's
 * prebuilt superpage maps it at VA = PA + 2 TiB.
 */

ENTRY(_start)

MEMORY
{
  KVA (rwx) : ORIGIN = 0x020000100000, LENGTH = 63M
}

SECTIONS
{
  . = ORIGIN(KVA);

  .text : ALIGN(16) {
    *(.text .text.*)
    *(.rodata .rodata.*)
  } > KVA

  /DISCARD/ : {
    *(.note.GNU-stack)
    *(.comment)
  }

  ASSERT(SIZEOF(.text) <= 0x10000, "semihost probe exceeds one 64 KiB page")
}
