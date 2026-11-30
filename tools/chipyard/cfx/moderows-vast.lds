/*
 * moderows-vast.lds — mode-row 探针在 WumingVastConfig 上的链接布局。
 *
 * Vast H 态固定应用入口 = hmon mode-SRAM `base + 0x2000` = `0x0fff_0000_2000`
 * （`+loadmem` 要求 ELF e_entry 精确等于该值；派生自 `contracts/machine.yaml`
 * + `spec/Kaiwu §1.1`）；签名区（`+0x1000`）/退出块（`+0x30`）在 SRAM 头区，
 * 运行期写，不进镜像。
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

  ASSERT(SIZEOF(.text) + SIZEOF(.data) <= 0x10000,
         "moderows: .text+.data 越过 64 KiB 窗口")

  /DISCARD/ : {
    *(.note.GNU-stack)
    *(.comment)
  }
}
