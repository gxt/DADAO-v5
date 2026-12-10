/*
 * tests/arch/hmon/hmon_rtl.lds — cfx_hmon RTL/板级探针的链接布局
 * （m22-testcases-003；同 `time_rtl.lds`）。
 *
 *   ENTRY + 0x0000  .text        探针主体（`hmon_rtl.S`；hmon SRAM `+0x2000`）
 *   SIGNATURE      签名区（hmon SRAM `+0x1000`，运行期写，不进镜像；SIG_BUF）
 *   EXIT_BLOCK     退出块（hmon SRAM `+0x0030`，运行期写；EXITB）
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

  ASSERT(SIZEOF(.text) + SIZEOF(.data) <= 0x3000,
         "hmon_rtl: .text+.data 越过 12 KiB 窗口")

  /DISCARD/ : {
    *(.note.GNU-stack)
    *(.comment)
  }
}
