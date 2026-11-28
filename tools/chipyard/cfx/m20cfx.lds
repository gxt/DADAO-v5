/*
 * tools/chipyard/cfx/m20cfx.lds — M20 cfx 代表探针（WumingVastConfig）布局。
 *
 * Vast 的固定应用入口 = WumingVastAddressMap.appEntry = 0xffffff010100
 * （`+loadmem` 要求 ELF e_entry 精确等于该值；窗口 = 8 MiB @ 0xffffff000000）。
 * 签名区/退出块在 SRAM 低端，运行期写，不进镜像。
 */

ENTRY(_start)

PHDRS
{
  image PT_LOAD FLAGS(7);
  ptl1  PT_LOAD FLAGS(6);
}

SECTIONS
{
  . = 0xffffff010100;

  .text : {
    *(.text*)
  } : image

  .data : {
    *(.data*)
  } : image

  /* PA0 的 L1 表项：确定为零，使 VA 0x1_0000 命中普通页缺失。 */
  . = 0x0;
  .pt_l1 : {
    *(.pt_l1)
  } : ptl1

  ASSERT(SIZEOF(.text) + SIZEOF(.data) <= 0x10000,
         "m20cfx: .text+.data 越过 64 KiB 窗口")

  /DISCARD/ : {
    *(.note.GNU-stack)
    *(.comment)
  }
}
