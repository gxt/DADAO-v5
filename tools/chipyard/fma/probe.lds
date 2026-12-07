/*
 * probe.lds — the `tools/chipyard/{fma,mul}` probe layout (m21-chipyard-002).
 *
 * Same loading contract as `tests/ee-tiny/tests_inst_tiny.lds` (one PT_LOAD,
 * entry = the fixed Kaiwu-Tiny application entry `0xffff_ff00_2000`), without
 * the `.testdata` / `.faultpad` / `.faulttab` sections the inst books carry, so
 * the image size assertions of the inst layout do not apply.
 */

ENTRY_ADDR = 0xffffff002000;

ENTRY(_start)

PHDRS
{
  image PT_LOAD FLAGS(7);
}

SECTIONS
{
  . = ENTRY_ADDR;

  .text : {
    *(.text .text.*)
    *(.rodata .rodata.*)
  } :image

  /DISCARD/ : {
    *(.note.GNU-stack)
  }

  ASSERT(_start == ENTRY_ADDR, "probe: entry must be the fixed Tiny entry")
}
