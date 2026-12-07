/*
 * div.lds — `tools/chipyard/div/gen_div_probe.py` 的链接布局（m21-chipyard-001）。
 *
 * 与 `tests/ee-tiny/tests_inst_tiny.lds` 的装载约定相同（单 PT_LOAD、入口 =
 * Kaiwu-Tiny 固定应用入口 `0xffff_ff00_2000`），但探针不包含 `.testdata` /
 * `.faultpad` / `.faulttab` 段，故不套用 inst 布局的尺寸 ASSERT。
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

  ASSERT(_start == ENTRY_ADDR, "div probe: entry must be the fixed Tiny entry")
}
