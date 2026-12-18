/*
 * ptw_sig.lds — `tdd/arch/ptw/ptw_sig.S` 的链接布局。
 *
 * 两套地址：
 *   * 探针代码在 Vast H 态 hmon mode-SRAM 的**固定应用入口**
 *     `0x0fff_0000_2000`（= `hmon base + 0x2000`，loader 强制 `e_entry` 等于它；
 *     VA[47:42] ≠ 0 ⇒ 不经 PTW；`+loadmem` 装入）；
 *   * 页表按 **PA** 预置（`p_paddr`）：L1 0x3FF0_0000、L1B 0x3FF4_0000、
 *     L2 0x3FF2_0000 —— 与 `ptw_carrier_tlb.py`（QEMU/gem5）的 QEMU 场景同一组
 *     值。数据页由探针在运行期经 VA = PA + 2 TiB 写入（超页 L1[0x1003]）。
 *
 * 末尾 ASSERT 回读校验每段的起始地址（与 `gen_ptw_sig_tables.py` 的常量
 * 互校；手写错一位即链接失败）。
 */

ENTRY(_start)

PHDRS
{
  text  PT_LOAD FLAGS(7);
  ptl1  PT_LOAD FLAGS(6);
  ptl1b PT_LOAD FLAGS(6);
  ptl2b PT_LOAD FLAGS(6);
  ptl2  PT_LOAD FLAGS(6);
  ptstub PT_LOAD FLAGS(7);
  ptda  PT_LOAD FLAGS(7);
  ptda_m PT_LOAD FLAGS(7);
}

SECTIONS
{
  . = 0x0fff00002000;
  .text : {
    *(.text)
  } : text

  ASSERT(SIZEOF(.text) <= 0x4000, "ptw_sig: .text 越过 16 KiB 窗口")

  . = 0x3ff00000;
  .ptl1 : { *(.ptl1) } : ptl1

  . = 0x3ff40000;
  .ptl1b : { *(.ptl1b) } : ptl1b

  . = 0x3ff60000;
  .ptl2b : { *(.ptl2b) } : ptl2b

  . = 0x3ff20000;
  .ptl2 : { *(.ptl2) } : ptl2

  /* 015：内存窗口页内的 ILLI 用 stub —— 镜像装到 PA RAM
   * （`+loadmem` 的 PA 窗口），经 `L1[0x1003]` 的 512 MiB 超页映射成 VA 后取指。
   * 与页表段同一手法：VMA = PA（stub 不引用自身绝对地址）。 */
  . = 0x2e000000;
  .ptstub : { *(.ptstub) } : ptstub

  /* 024/025：普通页 warm→missing 的两个取指 stub 与缺失片段 guard
   * （PA = DA + 片段偏移；经 L2 普通页映射成 VA 后取指）。 */
  . = 0x20002000;
  .ptda : { *(.ptda) } : ptda

  . = 0x20004000;
  .ptda_m : { *(.ptda_m) } : ptda_m

  /DISCARD/ : {
    *(.note.GNU-stack)
    *(.comment)
  }
}

ASSERT(ADDR(.ptl1) == 0x3ff00000, "ptw_sig: L1 must be at 0x3ff00000")
ASSERT(ADDR(.ptl1b) == 0x3ff40000, "ptw_sig: L1B must be at 0x3ff40000")
ASSERT(ADDR(.ptl2b) == 0x3ff60000, "ptw_sig: L2B must be at 0x3ff60000")
ASSERT(ADDR(.ptl2) == 0x3ff20000, "ptw_sig: L2 must be at 0x3ff20000")
ASSERT(ADDR(.ptstub) == 0x2e000000, "ptw_sig: stub must be at 0x2e000000")
ASSERT(SIZEOF(.ptstub) <= 0x40, "ptw_sig: stub 越过 64 B")
ASSERT(ADDR(.ptda) == 0x20002000, "ptw_sig: warm fragment stub must be at 0x20002000")
ASSERT(ADDR(.ptda_m) == 0x20004000, "ptw_sig: missing fragment guard must be at 0x20004000")
ASSERT(SIZEOF(.ptda) <= 0x200, "ptw_sig: .ptda 越过存在片段内的 stub 区")
ASSERT(SIZEOF(.ptda_m) <= 0x40, "ptw_sig: .ptda_m 越过 64 B")
