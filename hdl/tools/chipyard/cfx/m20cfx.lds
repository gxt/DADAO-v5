/*
 * hdl/tools/chipyard/cfx/m20cfx.lds — M20 cfx 代表探针（WumingVastConfig）布局。
 *
 * Vast 的 H 态应用入口 = hmon mode-SRAM `base + 0x2000` = `0x0fff_0000_2000`
 * （`+loadmem` 要求 ELF e_entry 精确等于该值；窗口 = 64 KiB @ hmon SRAM，
 * 派生自 `sdd/data/machine.yaml` + `sdd/spec/Kaiwu`）。
 * 签名区（`+0x1000`）/退出块（`+0x30`）在 SRAM 头区，运行期写，不进镜像。
 */

ENTRY(_start)

PHDRS
{
  image PT_LOAD FLAGS(7);
  ptl1  PT_LOAD FLAGS(6);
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
