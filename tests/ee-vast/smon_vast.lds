/*
 * smon.lds — INTEG-046t step5 smon carrier (ADR-0043 D5)
 * smon SRAM: 0x0bff_0000_0000, 64 KiB.  m20-testcases-028 places the carrier in
 * the code window at `base + 0x2000` (spec/Kaiwu §1.1 Vast 64 KiB mode SRAM
 * layout); e_entry is the smon S-mode vector.
 *
 * Layout: +0x1000 SIGNATURE, +0x2000..+0xBFFF code, +0xC000..+0xFFFF stack
 * (SP = base + 0x10000).  The carrier's scratch data lives at +0xBE00, so the
 * linked text must stay below it.
 */

ENTRY(_start)

MEMORY
{
  SMON (rx) : ORIGIN = 0x0bff00002000, LENGTH = 0xA000
}

SECTIONS
{
  . = ORIGIN(SMON);

  .text : ALIGN(4) {
    *(.text .text.*)
    *(.rodata .rodata.*)
  } > SMON

  /DISCARD/ : {
    *(.note.GNU-stack)
  }

  /* Scratch (SMON marker / SYS_EXIT block) starts at base+0xBE00. */
  ASSERT(SIZEOF(.text) <= 0x9E00,
         "step5 smon text runs into its scratch area at +0xBE00")
  ASSERT(SIZEOF(.text) <= LENGTH(SMON), "step5 smon exceeds the 40 KiB code window")
}
