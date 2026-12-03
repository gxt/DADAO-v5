/*
 * semihost_tohost_probe.lds — 单元探针的最小 Tiny 布局（m19-fpga-005）。
 * 单 PT_LOAD、RWX，入口 = 固定应用入口 0xffff_ff00_2000（spec/Kaiwu §6.2）。
 */

ENTRY(_start)

PHDRS
{
  image PT_LOAD FLAGS(7);
}

SECTIONS
{
  . = 0xffffff002000;

  .text : {
    *(.text)
  } : image

  .rodata : {
    *(.rodata .rodata.*)
  } : image

  /* 共享 semihosting 客户端放在正文之后，保证 `_start` 落在固定入口。 */
  .text.semihost_tohost : ALIGN(4) {
    *(.text.semihost_tohost)
  } : image

  /DISCARD/ : {
    *(.note.GNU-stack)
  }

  ASSERT(_start == 0xffffff002000, "semihost_tohost_probe: entry must be fixed ENTRY")
}
