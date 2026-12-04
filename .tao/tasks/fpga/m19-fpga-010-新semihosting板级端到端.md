# m19-fpga-010: 新 semihosting（经 hmon）bitstream 重建 + 板级端到端验证

**模块**：fpga
**项目里程碑**：M19
**依赖**：`m19-chipyard-024`（RTL/BootROM）、`m19-testcases-015`（`trap_semihosting` 用例）、`m19-fpga-011`（板级 app runner）
**可并行分片**：否（板子独占；综合走节点）
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**派发条件**：024/015 合入 master 后

## 背景

`m19-chipyard-024` 把 FPGA 形态的 semihosting 改成「`trap cfx_hmon, 0x3FFxx` → hmon 判 `0x3FF` → 经 `tohost` 与宿主通信 → `escape` 回 `trap+4`」，`m19-testcases-015` 新增了专测该通路的用例。两者目前只在 hostless 探针与仿真验证过，**没有在真板 bitstream 上跑过**。本任务负责重建 bitstream 并做板级端到端。

## 目标

1. 用 024 的 RTL + BootROM 重建 **50 MHz** bitstream（`EXIT=0` + `FLOW_OK`）；记录 WNS（024 预期约 +0.309）。
2. 板上跑 `trap_semihosting`（5 槽）：`cfx_hmon` 进 hmon、返回 `trap+4`、`rd8`/`rd16`/`rb16` 语义与四方仿真 oracle 逐字节一致。
3. 板上回归抽样（≥10 例 inst，含 `trap_ciii_cfx`、`st.o_rrii_rb`、`call_iiii_ra`），确认 024 未破坏普通 trap 与 tohost 通路。
4. 若 100 MHz bitstream 可用（`chipyard-023` 仍差 3.455 ns，不满足则跳过并说明），可加跑同一组用例。

## 验收（逐条贴真实 rc/输出）

1. bitstream 构建：`EXIT=0`、`FLOW_OK`、WNS 记录；bitstream md5。
2. `trap_semihosting` 板上 PASS（exit 0、槽数 5、console/sig == QEMU oracle md5）；给逐槽值。
3. 抽样回归逐例 PASS/FAIL 分类，与 QEMU oracle 对照；DESYNC 自动重烧 ≤3 次并留现场。
4. **可达 FAIL**：改一槽期望一字节 ⇒ 判 FAIL；还原回绿。
5. 板级按 §5d（最小载荷、`md5sum -c`、用完即清）；上下电/拔插须用户在场。
6. 不改 RTL/spec；不升版本号；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；板子独占；综合用节点（载荷私有树，用完即清）。
