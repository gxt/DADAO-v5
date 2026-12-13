/*
 * moderows-tiny.lds — mode-row 探针在 WumingTinyConfig 上的链接布局。
 *
 * Kaiwu-Tiny 固定应用入口 = WumingTinyAddressMap.appEntry = 0xffff_ff00_2000
 * （`+loadmem` 要求 ELF e_entry 精确等于该值）；签名区/退出块在 SRAM 低端，
 * 运行期写，不进镜像。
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
    *(.text*)
  } : image

  .data : {
    *(.data*)
  } : image

  ASSERT(SIZEOF(.text) + SIZEOF(.data) <= 0x1e000,
         "moderows: .text+.data 越过 Tiny SRAM 窗口")

  /DISCARD/ : {
    *(.note.GNU-stack)
    *(.comment)
  }
}
