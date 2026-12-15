/*
 * umon_rtl.lds — cfx0 umon board/RTL chain probe 的链接布局。
 *
 * 整幅镜像从 hmon SRAM `+0x2000` 装入（flat payload 由板级 loader 放到
 * hmon+0x2000）；S/U 执行体是镜像内的标签，S 阶段把 U 执行体拷到 umon 保留区
 * VA `0x03ff_0000_2000` 后进入 user。
 *
 *   ENTRY + 0x0000  .text  H 阶段 + S 阶段 + U 阶段
 *   SIGNATURE / EXIT_BLOCK 在 hmon `+0x1000` / `+0x0030`（运行期写，不进镜像）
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
    *(.rodata*)
  } : image

  ASSERT(SIZEOF(.text) <= 0x4000, "umon_rtl: .text 越过 16 KiB 窗口")

  /DISCARD/ : {
    *(.note.GNU-stack)
    *(.comment)
  }
}
