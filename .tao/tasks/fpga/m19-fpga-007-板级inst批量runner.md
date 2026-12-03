# m19-fpga-007: 板级 `tests/inst` 批量 runner（先子集，后全量）

**模块**：fpga
**项目里程碑**：M19
**依赖**：`m19-fpga-005`（放核握手 + tohost 客户端）、`m19-fpga-006`（板级链路与端到端）
**可并行分片**：否
**预估**：4–8 h
**档位**：中改
**状态**：待开始
**派发条件**：`m19-fpga-005` 合入后
**边界**：本任务写 runner 与子集验证；**全量 274 例**是否跑由主会话/用户按子集结果决定

## 背景

`m19-fpga-005` 给了板上跑 inst 测试的两个前提：`cfx_power` 轮询 `VERSION`/`MAILBOX` 放核、guest 侧 `tohost` semihosting（`-defsym DADAO_SEMIHOST_TOHOST=1`）。`dadao_tsi_host` 已支持 `--load=<elf>@<offset>`（写 payload + 写握手 + 放核）、`--read`、`--trace`，退出码传播 guest `SYS_EXIT`。

但**目前没有真板 runner**：`tests/unit/host/check_board_inst_exit.py` 是「IDL 仿真里模拟板子 + MockHost」，不是走 UART-TSI 的真板路径。要批量跑 `tests/inst` 还缺一层驱动。

## 目标

1. 新增板级 runner（建议 `tests/unit/host/board_inst_run.py`）：
   - 对给定 `.S` 用例：用既有构建路径编译出 ELF（带 `-defsym DADAO_SEMIHOST_TOHOST=1`），并按 `m19-fpga-006` 的装载约定调用 `dadao_tsi_host --load=<elf>@0x2000`
   - 收集：guest 退出码、`SIGNATURE`（SRAM `+0x1000`，长度由用例声明或从 sim 侧推得）、控制台字节
   - 与 **sim oracle**（同一 ELF 在 chipyard/IDL 上的签名）逐字节比对
2. **子集验证**（先做，规模 10–20 例，覆盖类别）：访存 `ld.o/st.o`、分支、异常（`fence_ciii_cfx`/`undi_reserved`）、`fence`/`swym`、`ldm/stm`、`cs`、FP（`ftadd`/`ftdiv`）、`mul`、`lr/sc`。
3. **失败处置**：单例失败时区分「用例失败」与「链路失步」（`ISS-548`：失步只能重烧）；runner 要有 `--reburn-cmd` 或提示，但**不自行无限重试**（沿用 3 次上限）。
4. 给出一份子集结果表：用例 / 退出码 / 签名一致 / 耗时；并据此给出「全量 274 例预计耗时与失败率」的估计（供用户决定是否全量）。

## 验收（逐条贴真实输出）

1. runner 在真板上跑通 ≥10 例，全部「退出码 + 签名」与 sim 一致（贴每例输出）。
2. 至少 2 例属于不同类别（含一条异常类），证明覆盖不是同质。
3. **可达 FAIL ≥2**：① 把某例期望签名改一字节 ⇒ 该例红；② 故意用错波特率 ⇒ 该例判为「链路失步」而非「用例失败」（两类失败可区分）。
4. 单例耗时与总耗时实测；给出全量估计。
5. 不改 RTL/spec/契约；不改 chipyard 补丁；不升版本号；不提交 git。
6. 烧录/复位按 `Process-07 §5d`：远程可自动，上下电须用户在場；自动重烧 ≤3 次。
7. 完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；板级操作只在烧录机 `fire` 上做，载荷按 §5d（`~/fpga/<任务>-<尝试>-<日期>/`）。
