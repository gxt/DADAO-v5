/*
 * tdd/arch/cache/cache_rtl.lds — cfx5 承载（chipyard WumingVastConfig / 板级）
 * 的链接布局。
 *
 *   ENTRY + 0x0000  .text     探针主体（hmon SRAM `+0x2000`，16 KiB 子窗口）
 *   SIGNATURE      签名区（hmon SRAM `+0x1000`，运行期写，不进镜像；SIG_BUF）
 *   EXIT_BLOCK     SYS_EXIT 参数块（hmon SRAM `+0x0030`，运行期写；EXITB）
 *
 * 页表由探针在运行期造好后经 `cfx_pmem` DMA 写入 PA（仿真与板级同一路径；
 * 板级没有 `+loadmem`）。
 */

ENTRY(_start)

MEMORY
{
  HMON (rx) : ORIGIN = 0x0fff00002000, LENGTH = 0xA000
}

SECTIONS
{
  . = ORIGIN(HMON);

  .text : ALIGN(4) {
    *(.text .text.*)
    *(.rodata .rodata.*)
    *(.data .data.*)
  } > HMON

  ASSERT(SIZEOF(.text) <= 0x9E00,
         "cache_rtl: text runs into the hmon stack at +0xC000")

  /DISCARD/ : {
    *(.note.GNU-stack)
    *(.comment)
  }
}
