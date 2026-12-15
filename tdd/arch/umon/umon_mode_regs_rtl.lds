/*
 * umon_mode_regs_rtl.lds — arch-umon-011 RTL 承载的链接布局。
 *
 *   ENTRY + 0x0000  .text + .bodycode  外壳与双方共用的 body（hmon SRAM +0x2000）
 *   SIGNATURE       hmon SRAM +0x1000（运行期写，不进镜像）
 *   EXIT_BLOCK      hmon SRAM +0x0030（运行期写）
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
    *(.bodycode*)
  } : image

  ASSERT(SIZEOF(.text) <= 0x4000, "umon_mode_regs_rtl: 代码越过 16 KiB 窗口")

  /DISCARD/ : {
    *(.note.GNU-stack)
    *(.comment)
  }
}
