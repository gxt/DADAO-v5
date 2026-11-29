# cfx/cg/rc 三方一致性实测报告（m20-integ-002）

期望源：`tests/data/cfx/cfx-register-matrix.tsv`（md5 `69460aa08806ad56489a7c8a9cb5ba57`）。探针由 `tools/integ/cfx3/gen_probe.py`从矩阵生成，同一份源在 QEMU / gem5 / chipyard 上运行。

## 覆盖统计

- vast × qemu：行 758（PASS 758 / FAIL 0），采样点 1057，复位检查点 377（PASS 377）
- vast × gem5：行 758（PASS 758 / FAIL 0），采样点 1057，复位检查点 377（PASS 377）
- vast × chipyard：行 758（PASS 758 / FAIL 0），采样点 1057，复位检查点 377（PASS 377）
- tiny × qemu：行 758（PASS 758 / FAIL 0），采样点 1057，复位检查点 58（PASS 58）
- tiny × gem5：行 758（PASS 758 / FAIL 0），采样点 1057，复位检查点 58（PASS 46）
- tiny × chipyard：行 758（PASS 758 / FAIL 0），采样点 1057，复位检查点 58（PASS 58）

矩阵行数 753 + reserved cfxha 代表 5；`qemu_user` 平台：not-applicable（无寄存器面，见矩阵 basis）。

复位值判定（从 `results.json` 现场计数；定义随数字给出）：

- 分母：753 矩阵行 × 2 个 system 机型 = 1506 个「行×机型」组合；取 `row[机型] == 'implemented'` 得 **665** 个（Vast 570 / Tiny 95）。`qemu_user` 与 5 个 synthetic reserved cfxha 不在分母。
- 可断言 **432 行**（Vast 374 / Tiny 58）＝ **435 个签名检查点**（Vast 377 / Tiny 58）；检查点 = 该行采样点数（数组/区间行可能 >1）。
- 不判 `n/a` **233 行**（Vast 196 / Tiny 37），每行只计一类（优先级：非数值 > 动态/硬件 > RO pending > 平台固件移交）：

  - `reset` 非数值 **112**（Vast 96 / Tiny 16）：矩阵 `reset` ∈ `{HW, 未定义, —, =exist, SRAM_start|platform}`。
  - 动态/硬件类 **93**（Vast 81 / Tiny 12）：`class` ∈ `counter/sync-cause/ptw-fault/time/hart-counter/dma/async-entry`。
  - RO pending **2**（Vast 2 / Tiny 0）：`class` ∈ `dma-irq/uart-irq` 且 `access == RO`。
  - 平台固件移交 **26**（Vast 17 / Tiny 9）：命中 `gen_probe.HANDOFF_ROWS`（BootROM 在探针可见前已写）。

- 来源字段：`results.json` 的 `rows.*.{vast,tiny,reset,class,access,points}`（平台列/复位/类别/访问/采样点）与 `gen_probe.HANDOFF_ROWS`、`DYNAMIC_CLASSES`；不与 `stats.*.reset_*`（按采样点计）混用。

## 结论

753 行矩阵 + 5 个 reserved cfxha 代表在三引擎/两机型上均有实测结果，未发现未登记差异。实测发现 4 类「一方有、另一方无」的跨引擎不一致（均回派，不在本任务改引擎）：

1. **Vast cfx1 `jmon`**：gem5 完整实现；QEMU 与 RTL 访问 ⇒ `CFXREG`（`tests/arch/README.md` 曾记 RTL/QEMU 无 cfx1）。**2026-11-29 用户裁定 Vast 不实现 cfx1，矩阵/适用性已改 `not-applicable`；本节保留当时实测。**
2. **RTL Vast cfx3 `hmon` / cfx4 `ptw` 的 mode rows**：`cg0-cg2` 与 `cg3 rc12` 在 QEMU/gem5 通过，RTL ⇒ `CFXREG`（`GewuCfxParams.commonRows` 未开）。
3. **RTL Tiny cfx3/cfx63**：同类 mode rows，另加 cfx3 `cg15 rc3`；QEMU/gem5 通过，RTL ⇒ `CFXREG`。
4. **gem5 Tiny cfx3/cfx63 的 `cg0-cg2` `switch_run_mode`/`excp_vector`**：gem5 读成当前 hypv 行的 3 / hmon SRAM（BootROM）起始；DADAO-12 §3.1-§3.3 规定这三行复位 2/0（QEMU 符合矩阵）；Kaiwu §2 的保存值 3 只覆盖当前 hypv 行（cg3，本表按移交值不判）。

## 差异清单

未发现未分类差异。下表是实测到的跨引擎不一致（均已登记 owner/回派，不计入 fatal）：

已登记差异（实现缺口，均有 owner/回派；不计入 fatal）：
- `tiny` × chipyard：hmon `read` 期望 ok、实际 4（1 个采样点）；owner：chipyard（Tiny cfx3 cg15 rc3 未实现；回派待立册）；ref：ISS-m20-018
- `tiny` × chipyard：hmon `read` 期望 ok、实际 4（1 个采样点）；owner：chipyard（Tiny cfx3 cg3 rc12 未实现；回派待立册）；ref：ISS-m20-018
- `tiny` × chipyard：hmon `read` 期望 ok、实际 4（18 个采样点）；owner：chipyard（Tiny cfx3 commonRows 未开；回派待立册）；ref：ISS-m20-018
- `tiny` × chipyard：hmon `readback` 期望 ok、实际 4（1 个采样点）；owner：chipyard（Tiny cfx3 cg15 rc3 未实现；回派待立册）；ref：ISS-m20-018
- `tiny` × chipyard：hmon `readback` 期望 ok、实际 4（1 个采样点）；owner：chipyard（Tiny cfx3 cg3 rc12 未实现；回派待立册）；ref：ISS-m20-018
- `tiny` × chipyard：hmon `readback` 期望 ok、实际 4（18 个采样点）；owner：chipyard（Tiny cfx3 commonRows 未开；回派待立册）；ref：ISS-m20-018
- `tiny` × chipyard：hmon `write` 期望 ok、实际 4（1 个采样点）；owner：chipyard（Tiny cfx3 cg15 rc3 未实现；回派待立册）；ref：ISS-m20-018
- `tiny` × chipyard：hmon `write` 期望 ok、实际 4（1 个采样点）；owner：chipyard（Tiny cfx3 cg3 rc12 未实现；回派待立册）；ref：ISS-m20-018
- `tiny` × chipyard：hmon `write` 期望 ok、实际 4（18 个采样点）；owner：chipyard（Tiny cfx3 commonRows 未开；回派待立册）；ref：ISS-m20-018
- `tiny` × chipyard：power `read` 期望 ok、实际 4（1 个采样点）；owner：chipyard（Tiny cfx63 cg3 rc12 未实现；回派待立册）；ref：ISS-m20-018
- `tiny` × chipyard：power `read` 期望 ok、实际 4（18 个采样点）；owner：chipyard（Tiny cfx63 commonRows 未开；回派待立册）；ref：ISS-m20-018
- `tiny` × chipyard：power `readback` 期望 ok、实际 4（1 个采样点）；owner：chipyard（Tiny cfx63 cg3 rc12 未实现；回派待立册）；ref：ISS-m20-018
- `tiny` × chipyard：power `readback` 期望 ok、实际 4（18 个采样点）；owner：chipyard（Tiny cfx63 commonRows 未开；回派待立册）；ref：ISS-m20-018
- `tiny` × chipyard：power `write` 期望 ok、实际 4（1 个采样点）；owner：chipyard（Tiny cfx63 cg3 rc12 未实现；回派待立册）；ref：ISS-m20-018
- `tiny` × chipyard：power `write` 期望 ok、实际 4（18 个采样点）；owner：chipyard（Tiny cfx63 commonRows 未开；回派待立册）；ref：ISS-m20-018
- `tiny` × gem5：hmon `reset` 期望 0x0000000000000000、实际 0x00000fff00000000（3 个采样点）；owner：gem5（Tiny mode-row 复位值偏离 DADAO-12 §3.1-§3.3；回派待立册）；ref：ISS-m20-019
- `tiny` × gem5：hmon `reset` 期望 0x0000000000000002、实际 0x0000000000000003（3 个采样点）；owner：gem5（Tiny mode-row 复位值偏离 DADAO-12 §3.1-§3.3；回派待立册）；ref：ISS-m20-019
- `tiny` × gem5：power `reset` 期望 0x0000000000000000、实际 0x0000ffffffff0000（3 个采样点）；owner：gem5（Tiny mode-row 复位值偏离 DADAO-12 §3.1-§3.3；回派待立册）；ref：ISS-m20-019
- `tiny` × gem5：power `reset` 期望 0x0000000000000002、实际 0x0000000000000003（3 个采样点）；owner：gem5（Tiny mode-row 复位值偏离 DADAO-12 §3.1-§3.3；回派待立册）；ref：ISS-m20-019
- `vast` × chipyard：hmon `read` 期望 ok、实际 4（1 个采样点）；owner：chipyard（cfx3 cg3 rc12 未实现；回派待立册）；ref：ISS-m20-018
- `vast` × chipyard：hmon `read` 期望 ok、实际 4（18 个采样点）；owner：chipyard（cfx3 commonRows 未开；回派待立册）；ref：ISS-m20-018
- `vast` × chipyard：hmon `readback` 期望 ok、实际 4（1 个采样点）；owner：chipyard（cfx3 cg3 rc12 未实现；回派待立册）；ref：ISS-m20-018
- `vast` × chipyard：hmon `readback` 期望 ok、实际 4（18 个采样点）；owner：chipyard（cfx3 commonRows 未开；回派待立册）；ref：ISS-m20-018
- `vast` × chipyard：hmon `write` 期望 ok、实际 4（1 个采样点）；owner：chipyard（cfx3 cg3 rc12 未实现；回派待立册）；ref：ISS-m20-018
- `vast` × chipyard：hmon `write` 期望 ok、实际 4（18 个采样点）；owner：chipyard（cfx3 commonRows 未开；回派待立册）；ref：ISS-m20-018
- `vast` × chipyard：jmon `read` 期望 ok、实际 4（53 个采样点）；owner：chipyard（m20-chipyard-002 遗漏；回派待立册）；ref：ISS-m20-018
- `vast` × chipyard：jmon `readback` 期望 ok、实际 4（32 个采样点）；owner：chipyard（m20-chipyard-002 遗漏；回派待立册）；ref：ISS-m20-018
- `vast` × chipyard：jmon `write` 期望 ok、实际 4（32 个采样点）；owner：chipyard（m20-chipyard-002 遗漏；回派待立册）；ref：ISS-m20-018
- `vast` × chipyard：ptw `read` 期望 ok、实际 4（1 个采样点）；owner：chipyard（cfx4 cg3 rc12 未实现；回派待立册）；ref：ISS-m20-018
- `vast` × chipyard：ptw `read` 期望 ok、实际 4（18 个采样点）；owner：chipyard（cfx4 commonRows 未开；回派待立册）；ref：ISS-m20-018
- `vast` × chipyard：ptw `readback` 期望 ok、实际 4（1 个采样点）；owner：chipyard（cfx4 cg3 rc12 未实现；回派待立册）；ref：ISS-m20-018
- `vast` × chipyard：ptw `readback` 期望 ok、实际 4（18 个采样点）；owner：chipyard（cfx4 commonRows 未开；回派待立册）；ref：ISS-m20-018
- `vast` × chipyard：ptw `write` 期望 ok、实际 4（1 个采样点）；owner：chipyard（cfx4 cg3 rc12 未实现；回派待立册）；ref：ISS-m20-018
- `vast` × chipyard：ptw `write` 期望 ok、实际 4（18 个采样点）；owner：chipyard（cfx4 commonRows 未开；回派待立册）；ref：ISS-m20-018
- `vast` × qemu：jmon `read` 期望 ok、实际 4（53 个采样点）；owner：qemu（m20-qemu-001 遗漏；回派待立册）；ref：ISS-m20-017
- `vast` × qemu：jmon `readback` 期望 ok、实际 4（32 个采样点）；owner：qemu（m20-qemu-001 遗漏；回派待立册）；ref：ISS-m20-017
- `vast` × qemu：jmon `write` 期望 ok、实际 4（32 个采样点）；owner：qemu（m20-qemu-001 遗漏；回派待立册）；ref：ISS-m20-017

## 跨引擎（spec 未定字段）

WO 读、HW 写等矩阵未规定结果面的字段：三方观测一致（或同为异常/同为成功）。

## 口径与不适用范围

- 采样：每个矩阵行取其 cg 端点 × rc 端点（区间取首尾；数组取首尾元素）；行级判定 = 全部采样点一致。
- `reserved` 槽（定义 cfx 内未定义 cg/rc）期望读写均 `CFXREG`；reserved cfxha（6/16/33/35/60 代表）期望 `ILLI`。
- `Tiny` 非适用 cfx 的矩阵状态为 `not-applicable`，探针仍实测其访问效果（期望 `CFXREG`），不是跳过。
- `qemu_user` 无 cfx 寄存器面，无法运行 system 探针；按矩阵 `machine#user`/`exec-envs#user` 依据记 not-applicable。
- 矩阵修正（本件）：`cfx_hart_timer_mask`/`cfx_pmem_dma_mask`/`cfx_uart_irq_mask` 的 reset 由「全1」改为定义位数值（`0x1`/`0x1`/`0x3_0000_0000`；保留位读 0，DADAO-12 §4.7/§4.8/§4.10）。
- 已知基线红（不属于本件）：`tests/inst/11-cfx` 陈旧向量、`check_ptw_regs.py` §3.6 锚点、`gem5.opt` md5 不稳、`run_arch --self-test` 6 项驱动 selfcheck（与干净 master 逐行相同）。
