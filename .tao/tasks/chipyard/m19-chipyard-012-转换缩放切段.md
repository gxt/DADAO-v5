# m19-chipyard-012: FP 转换/缩放的切段（替代 MCP），移出 rf 写数据锥

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-010`、`m19-chipyard-011`
**可并行分片**：否
**预估**：8–16 h
**档位**：大改
**状态**：待开始

## 背景（011 的 SoC 级 what-if 数据）

`m19-chipyard-011` 把端口变体接进 `DigitalTop` 实测：

- A（3R2W，基线）：WNS **−26.874**、LUT 96067；worst 36.7 ns，dominant cells = **`fcsr_cone` 161 + `fp_scale_round` 137** + `decode_gewu` 20
- B（3R1W）：−25.318、LUT 93546（−2521）；worst 35.1，fcsr_cone 35
- C（2R2W）：−27.704（更差）、LUT 91863
- D（2R1W）：−25.628、LUT 87296（−8771）；worst 35.3，fcsr_cone 157 + write_sel

结论：降端口只能换来 **1.2–1.6 ns**，真正的锥是 **FCSR 逻辑 + FP 缩放/舍入（`fp_scale_round`）**——也就是 `m19-chipyard-010` 用 MCP 处理的那批转换/缩放逻辑。`opt_design` 把它们内联进 `rf/fcsr` 的写数据路径，MCP 锚在原实例上，副本逃逸，于是仍按单拍计时（requirement 10 ns）。

## 目标

1. 把转换/缩放族（`INToRecFN`/`RecFNToIN`/`F2F`/`sclb` 及 FCSR 舍入/标志更新）从 **MCP** 改为 **切段**（2–4 级，按实测每级 ≤8 ns），让它们不再以整块组合逻辑落在 rf 写数据锥上。
2. 若 FCSR 的舍入/标志逻辑本身就在写路径上，同样切段或把它移出写路径（在 done 拍单独更新）。
3. 保留 `m19-chipyard-010` 的功能语义（转换结果、舍入方向、NaN/溢出/标志），只改实现方式与周期。
4. 复测 50/100 MHz；若 100 MHz 仍不过，给出剩余锥（预期转向 `decode_gewu`/写选择）与缺口。
5. 端口方案（B 或 D）留作本任务之后的独立一步，不与本任务混做。

## 验收（逐条贴真实 rc）

1. 功能等价：改前（010 后）RTL 钉 oracle；转换族全特殊值 × 4 舍入方向逐值相等；`check_fpcvt` 不再回归。
2. 周期：转换族新周期（2 → 2+N）逐条记录；`add/sub/mul` 7、`fma` 10、`div` 28/57 不回归。
3. **可达 FAIL ≥2 路**：① 少一级 ⇒ 周期断言红；② 舍入/NaN 改错 ⇒ 功能红；`cp`+md5+`touch` 还原重建回绿。
4. 综合：50/100 MHz 两档并测；**100 MHz WNS ≥ 0** 为通过；否则给剩余路径与缺口。
5. 证据：100 MHz 必须有 `FLOW_OK` + `vivado.EXIT=0`（不接受截断日志）；节点孤儿进程清零。
6. `check-patch-tree`（干净私有树）chipyard 段 0、`--source-state` OK；不改 spec/契约；版本未升；不接板。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用 `tools/infra/private_source.sh chipyard m19-chipyard-012` 的私有树，共享树只读；综合派 `server207/208`、`zzx-NF5280`（两档并行），跑完清临时目录并核对无残留 Vivado；完成区不写具体 `.work/**` 路径。
