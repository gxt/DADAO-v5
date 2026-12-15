/*
 * hmon.lds — K1 boot hmon
 * hmon SRAM: 0x0fff_0000_0000, 64 KiB; e_entry is the hmon H-mode vector.
 */

ENTRY(_start)

MEMORY
{
  HMON (rx) : ORIGIN = 0x0fff00000000, LENGTH = 64K
}

SECTIONS
{
  . = ORIGIN(HMON);

  .text : ALIGN(4) {
    *(.text .text.*)
    *(.rodata .rodata.*)
  } > HMON

  ASSERT(SIZEOF(.text) <= 0x500,
         "k0 hmon: boot body overflows the legacy handler slot at +0x500")

  /* Legacy cfx board save-and-jump handler (cfx_hmon_tiny semantics).  The
   * rb0-relative store of rb63 needs its IP at +0x500 to reach +0xC28 with a
   * signed 12-bit immediate; the data page starts at +0xC00. */
  .legacy ORIGIN(HMON) + 0x500 : {
    *(.legacy)
  } > HMON

  ASSERT(hmon_legacy_fault == ORIGIN(HMON) + 0x500,
         "k0 hmon: legacy handler is not at +0x500")
  ASSERT(SIZEOF(.legacy) <= 0x700,
         "k0 hmon: legacy handler crosses the hmon data page")

  /DISCARD/ : {
    *(.note.GNU-stack)
  }

  ASSERT(SIZEOF(.text) + SIZEOF(.legacy) <= LENGTH(HMON),
         "k0 hmon exceeds 64 KiB")
}
