# m20-testcases-025: S2 异步跨切面（进入-ack-返回/同界多源/mask-pending）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-024`（同改 `tests/arch.yaml` + `tests/arch/{hart,pmem}/`，串行）
**可并行分片**：否（同改 `tests/arch.yaml` 与 `arch/hart`/`arch/pmem`；与 S1/S3 串行）
**预估**：3–5 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

`riscv-arch-test` 移植清单 S2：异步中断面。`arch-hart-001/002`（cfx15 TIMER）、
`arch-pmem-001/002`（cfx32 DMA）已覆盖进入-ack-返回、同界多源、mask/pending 的**单源矩阵**
（boundary ✓）。本件只补**跨切面**，先盘点再定条目，不重测矩阵、不与
`m20-integ-001/002` 的 cfx/cg/rc 矩阵重复。

## 目标

1. **盘点**（完成区）：`arch-hart-*`/`arch-pmem-*` 已覆盖的进入/ack/返回/同界多源/mask/pending
   各维度；明确跨切面缺口。
2. **补跨切面用例**（候选，按盘点定、不设总数上限）：
   - 进入-ack-返回跨模式：异步在 user/supv 进入（`cfx_hart cg15 rc14` 上限）、ack 后 `escape cfx_hart`
     返回被中断现场（`rc2` = 已提交指令后的 `rb0`，不重放）。
   - 同界多源跨源：TIMER + PMEM_DMA 同一指令边界合并进入，`async_src_frame` = 位并集、`excp_async_num +1`。
   - mask/pending 跨模式：源 `cg16 rc16` mask + 当前模式 monitor `cg15 rc3` 双掩码求值、
     pending 只在 ack（W1C）清、进入不清。
   - 判据派生自 `spec/DADAO-12 §5.4`（源身份/mask/pending/ack/同界多源/精确点/进入步骤/返回），
     禁按平台输出反推。
3. 新增 case 落 `tests/arch/{hart,pmem}/` 载体 + `expected.yaml` + `tests/arch.yaml`（编号顺延）。

## 约束

独立 worktree（分支 = `m20-testcases-025`）；不提交 git；不改 `spec/`/契约/引擎源码/Makefile；
证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径；还原一律 `cp`+md5。

## 验收

1. 期望值现场派生（spec §5.4 逐项），可 `--selfcheck`/`--self-test` 双向核对；每条断言有可达 FAIL。
2. `run.sh`：三平台逐槽全绿；注入反例（改 `async_src_frame` 位并集期望）⇒ FAIL，`cp`+md5 还原回绿。
3. `check-tests-index` rc=0；完成区给「盘点结论 + 新增 case 列表 + 与矩阵/`arch-hart|pmem-*` 不重复说明」。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待填）
