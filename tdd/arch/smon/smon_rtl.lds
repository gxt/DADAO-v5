/*
 * tdd/arch/smon/smon_rtl.lds — `smon_rtl.S` 的链接布局
 *
 * BootROM / 板上 loader 把 flat 镜像装在 hmon 代码窗口起点（base+0x2000）；
 * 签名区 `HMON_BASE+0x1000` 与 EXIT_BLOCK `HMON_BASE+0x0030` 运行期写，不进镜像。
 */

ENTRY(_start)

PHDRS
{
  image PT_LOAD FLAGS(7);
}

SECTIONS
{
  . = 0x0fff00002000;

  .text : {
    *(.text*)
  } : image

  .data : {
    *(.data*)
  } : image

  ASSERT(SIZEOF(.text) + SIZEOF(.data) <= 0x6000,
         "smon_rtl: image exceeds the hmon code window")
  ASSERT(s_probe_start - _start < 0x800 && s_handler_start - s_probe_start <= 0x800,
         "smon_rtl: probe blob exceeds the 0x800-byte copy window")
  ASSERT(s_handler_end - s_handler_start <= 0x400,
         "smon_rtl: handler blob exceeds the 0x400-byte copy window")

  /DISCARD/ : {
    *(.note.GNU-stack)
    *(.comment)
  }
}
