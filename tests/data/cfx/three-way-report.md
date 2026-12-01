# cfx/cg/rc 三方一致性实测报告（m20-integ-002 初版；m20-integ-005 新几何复核）

> **口径变更（m20-integ-010）**：探针改为「每 cfxha 一组 + 按 action 派生槽位 +
> 每子批 ≤240 槽 + reserved 不占槽 + 三腿签名统一落 `SIGNATURE`(base+0x1000)」。
> 本文的**分组/槽数/行数**是 m20-integ-005 状态的快照，尚未按新口径重生成；
> 新口径的现场统计以 `m20-integ-010` 的运行期证据与 `run_probe` 报告为准。

期望源：`tests/data/cfx/cfx-register-matrix.tsv`（md5 `fd54f3a580ae0dcd97a79f7af8ff51dd`）。探针由 `tools/testcases/integ/cfx3/gen_probe.py`从矩阵生成，同一份源在 QEMU / gem5 / chipyard 上运行。

## 覆盖统计

- vast × qemu：行 758（PASS 758 / FAIL 0），采样点 1057，复位检查点 343（PASS 343）
- vast × gem5：行 758（PASS 758 / FAIL 0），采样点 1057，复位检查点 343（PASS 343）
- vast × chipyard：行 758（PASS 758 / FAIL 0），采样点 1057，复位检查点 343（PASS 343）
- tiny × qemu：行 758（PASS 758 / FAIL 0），采样点 1057，复位检查点 58（PASS 58）
- tiny × gem5：行 758（PASS 758 / FAIL 0），采样点 1057，复位检查点 58（PASS 58）
- tiny × chipyard：行 758（PASS 758 / FAIL 0），采样点 1057，复位检查点 58（PASS 58）

矩阵行数 753 + reserved cfxha 代表 5；`qemu_user` 平台：not-applicable（无寄存器面，见矩阵 basis）。

复位值判定（从 `results.json` 现场计数；定义随数字给出）：

- 分母：753 矩阵行 × 2 个 system 机型 = 1506 个「行×机型」组合；取 `row[机型] == 'implemented'` 得 **617** 个（Vast 522 / Tiny 95）。`qemu_user` 与 5 个 synthetic reserved cfxha 不在分母。
- 可断言 **398 行**（Vast 340 / Tiny 58）＝ **401 个签名检查点**（Vast 343 / Tiny 58）；检查点 = 该行采样点数（数组/区间行可能 >1）。
- 不判 `n/a` **219 行**（Vast 182 / Tiny 37），每行只计一类（优先级：非数值 > 动态/硬件 > RO pending > 平台固件移交）：

  - `reset` 非数值 **104**（Vast 88 / Tiny 16）：矩阵 `reset` ∈ `{HW, 未定义, —, =exist, SRAM_start|platform}`。
  - 动态/硬件类 **87**（Vast 75 / Tiny 12）：`class` ∈ `counter/sync-cause/ptw-fault/time/hart-counter/dma/async-entry`。
  - RO pending **2**（Vast 2 / Tiny 0）：`class` ∈ `dma-irq/uart-irq` 且 `access == RO`。
  - 平台固件移交 **26**（Vast 17 / Tiny 9）：命中 `gen_probe.HANDOFF_ROWS`（BootROM 在探针可见前已写）。

- 来源字段：`results.json` 的 `rows.*.{vast,tiny,reset,class,access,points}`（平台列/复位/类别/访问/采样点）与 `gen_probe.HANDOFF_ROWS`、`DYNAMIC_CLASSES`；不与 `stats.*.reset_*`（按采样点计）混用。

## 结论

753 行矩阵 + 5 个 reserved cfxha 代表在三引擎/两机型上均有实测结果，逐行一致（0 条差异）。m20-integ-002 登记的 4 类「一方有、另一方无」跨引擎缺口均已在后续任务关闭，本报告不再保留已关闭条目：

1. **Vast cfx1 `jmon`**：2026-11-29 用户裁定 Vast 不实现 cfx1，矩阵/适用性已改 `not-applicable`。
2. **RTL Vast cfx3 `hmon` / cfx4 `ptw` 与 RTL Tiny cfx3/cfx63 的 mode rows**：已随 `m20-chipyard-003` 打开 `commonRows`，`ISS-m20-018` 关闭。
3. **gem5 Tiny cfx3/cfx63 的 `cg0-cg2` `switch_run_mode`/`excp_vector`**：已由 `m20-gem5-006` 关闭。

## 差异清单

未发现差异：三方逐行一致，无 fatal、无已登记例外。

## 跨引擎（spec 未定字段）

WO 读、HW 写等矩阵未规定结果面的字段：三方观测一致（或同为异常/同为成功）。

## 口径与不适用范围

- 采样：每个矩阵行取其 cg 端点 × rc 端点（区间取首尾；数组取首尾元素）；行级判定 = 全部采样点一致。
- 探针载体（m20-integ-005 随 Vast 新几何）：QEMU/gem5 的 Vast 内核 flat bin 落 PA `0x10_0000`，签名/退出块在 `0x3FF8_0000` 起；chipyard Vast 用 hmon SRAM 窗口（入口 `0x0FFF_0000_2000`、签名在窗口尾部 `0x0FFF_0000_C000`），并加载 `POWER_RTL_BODY=1` 的 `bootrom_vast.bin`；Tiny 仍为 `MAIN_SRAM_BASE+0x2000`。
- `reserved` 槽（定义 cfx 内未定义 cg/rc）期望读写均 `CFXREG`；reserved cfxha（6/16/33/35/60 代表）期望 `ILLI`。
- `Tiny` 非适用 cfx 的矩阵状态为 `not-applicable`，探针仍实测其访问效果（期望 `CFXREG`），不是跳过。
- `qemu_user` 无 cfx 寄存器面，无法运行 system 探针；按矩阵 `machine#user`/`exec-envs#user` 依据记 not-applicable。
- 矩阵修正（本件）：`cfx_hart_timer_mask`/`cfx_pmem_dma_mask`/`cfx_uart_irq_mask` 的 reset 由「全1」改为定义位数值（`0x1`/`0x1`/`0x3_0000_0000`；保留位读 0，DADAO-12 §4.7/§4.8/§4.10）。
- 已知基线红（不属于本件）：`tests/inst/11-cfx` 陈旧向量、`check_ptw_regs.py` §3.6 锚点、`gem5.opt` md5 不稳、`run_arch --self-test` 6 项驱动 selfcheck（与干净 master 逐行相同）。
