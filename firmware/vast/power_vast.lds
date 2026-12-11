/*
 * power.lds — step5 BootROM power flat segment
 *
 * m22-testcases-001: Vast 64 KiB BootROM (contracts/machine.yaml).  The power
 * stage starts the image (offset 0) and is linked at the reset vector
 * (RESET_PC = 0xffff_ffff_0000 = BOOTROM_BASE).  The image builder places the
 * hmon/smon flat segments at the next 8-byte aligned offsets after this
 * segment, so no fixed image offset is asserted here.
 */

ENTRY(_start)

MEMORY
{
  ROM (rx) : ORIGIN = 0xffffffff0000, LENGTH = 64K
}

SECTIONS
{
  . = ORIGIN(ROM);

  .text : ALIGN(4) {
    *(.text .text.*)
    *(.rodata .rodata.*)
  } > ROM

  /DISCARD/ : {
    *(.note.GNU-stack)
  }

  ASSERT(SIZEOF(.text) <= LENGTH(ROM), "step5 power exceeds the 64 KiB BootROM")
}
