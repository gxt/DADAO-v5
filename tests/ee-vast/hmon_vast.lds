/*
 * hmon.lds — INTEG-046t step5 hmon carrier (ADR-0043 D4)
 * hmon SRAM: 0x0fff_0000_0000, 64 KiB.  m20-testcases-028 places the carrier in
 * the code window at `base + 0x2000` (spec/Kaiwu §1.1 Vast 64 KiB mode SRAM
 * layout); e_entry is the hmon H-mode vector set by power.
 *
 * Layout: +0x1000 SIGNATURE, +0x2000..+0xBFFF code, +0xC000..+0xFFFF stack
 * (SP = base + 0x10000).  The carrier's scratch data lives at +0xBE00, so the
 * linked text must stay below it.
 */

ENTRY(_start)

MEMORY
{
  HMON (rx) : ORIGIN = 0x0fff00002000, LENGTH = 0xA000
}

SECTIONS
{
  . = ORIGIN(HMON);

  .text : ALIGN(4) {
    *(.text .text.*)
    *(.rodata .rodata.*)
  } > HMON

  /DISCARD/ : {
    *(.note.GNU-stack)
  }

  /* Scratch (page-table template / SYS_EXIT block) starts at base+0xBE00. */
  ASSERT(SIZEOF(.text) <= 0x9E00,
         "step5 hmon text runs into its scratch area at +0xBE00")
  ASSERT(SIZEOF(.text) <= LENGTH(HMON), "step5 hmon exceeds the 40 KiB code window")
}
