/*
 * ptw_vast.lds — link layout for `tests/ee-vast/ptw_vast.S`
 * (m22-testcases-006).
 *
 * Board delivery as cfx_power/hypv: the flat image is loaded at the hmon code
 * window (`base + 0x2000`, `spec/Kaiwu` Vast 64 KiB mode-SRAM layout) and every
 * address the probe touches is absolute.  The page tables are **not** in the
 * image: they are built in the cfx_pmem SRAM and DMA'd to PA 0x1_0000 /
 * 0x2_0000 before the PTW is enabled (the board has no `+loadmem`).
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
    *(.data .data.*)
  } > HMON

  /DISCARD/ : {
    *(.note.GNU-stack)
  }

  ASSERT(SIZEOF(.text) <= 0x9E00,
         "ptw_vast: text runs into the hmon stack at +0xC000")
}
