/*
 * ddr_vast.lds — link layout for `tests/ee-vast/ddr_vast.S` (m22-fpga-002).
 *
 * Same board delivery as `tests/unit/host/vast_smoke_app.S`: the flat image is
 * loaded at the hmon code window (`base + 0x2000`, `spec/Kaiwu` Vast 64 KiB
 * mode-SRAM layout) and everything it touches is an absolute address, so the
 * link only has to place `.text`/`.data` inside that window.  No PT_LOAD
 * segment below `base + 0x2000` (the board loader cannot write there).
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
         "ddr_vast: text runs into the hmon stack at +0xC000")
}
