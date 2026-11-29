/*
 * power.lds — INTEG-046t step5 BootROM power flat segment
 *
 * m20-testcases-028: Vast 64 KiB BootROM (contracts/machine.yaml).  The power
 * stage starts the image (offset 0) and is linked at the reset vector
 * (RESET_PC = 0xffff_ffff_0000 = BOOTROM_BASE).  The image builder packs the
 * flat bytes at image offset 0; the hmon ELF follows at the fixed offset
 * 0x2800 (m20-chipyard-004), so the power segment must stay within that area.
 *
 * Shared routines are placed at fixed offsets so hmon can call them by
 * absolute address (RESET_PC + 0x2000 / + 0x2400).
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

  ASSERT(rom_validate_table == ORIGIN(ROM) + 0x2000,
         "step5: rom_validate_table must be at ROM offset 0x2000")
  ASSERT(elf_loader == ORIGIN(ROM) + 0x2400,
         "step5: elf_loader must be at ROM offset 0x2400")
  /* The hmon payload starts at image offset 0x2800 (m20-chipyard-004). */
  ASSERT(SIZEOF(.text) <= 0x2800,
         "step5 power exceeds its 10 KiB image area (hmon starts at 0x2800)")
}
