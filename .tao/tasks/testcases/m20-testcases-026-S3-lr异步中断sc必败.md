# m20-testcases-026: S3 lr 后异步中断进入 ⇒ sc 必败不写内存

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-025`（同改 `tests/arch.yaml` + `arch/hart` 或 `arch/pmem`，串行）
**可并行分片**：否（同改 `tests/arch.yaml`；异步源载体与 S2 共享 `arch/{hart,pmem}/`）
**预估**：3–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

`spec/SimRISC-12 §1`「保留机制」：`lr` 置保留标记后，「异常**或中断**进入」是清除事件，
`lr` 与 `sc` 之间执行过异常处理程序 ⇒ `sc` 必败、不写内存。同步四路径（MALIGN/CFXMEM/ILLI/trap）
**已由 `m16-testcases-003` 覆盖**（`tests/inst/12-misc/sc.b.nn_orrr_rd.S` 点 22–25，期望全 1）。
本件只补**异步中断进入**路径（cfx15 TIMER 或 cfx32 PMEM_DMA），不重复同步四路径。

## 目标

1. 新增 arch case：`lr.b/.w/.t/.o`（选一宽度即可，覆盖「中断进入清除」语义）→ 触发异步中断
   （`cfx15` timer cmp 到期，或 `cfx32` DMA 完成）→ 异步 handler 只 ack + `escape cfx_hart` 返回
   → `sc` **必败（rdHB=1）且不写内存**。
2. 断言：`sc` 返回非 0、目标数据单元保持初值（失败不写）、异步 `excp_async_num +1`、
   返回点 = 已提交指令后的 `rb0`（不重放被中断的 `sc`）。判据派生自 `spec/SimRISC-12 §1` +
   `spec/DADAO-12 §5.4`（异步进入/返回），禁按平台输出反推。
3. 新增 case 落 `tests/arch/{hart,pmem}/` 载体 + `expected.yaml` + `tests/arch.yaml`（编号顺延）；
   与 `arch-hart-*`/`arch-pmem-*` 及 S2 的异步机制不重复（本件只挂「lr→异步→sc」语义）。

## 约束

独立 worktree（分支 = `m20-testcases-026`）；不提交 git；不改 `spec/`/契约/引擎源码/Makefile；
不改 `tests/inst/12-misc/sc.*`（同步四路径已冻结）；证据脚本 = 运行期证据目录内 `run.sh`；
完成区 ≤30 行、无运行期路径；还原一律 `cp`+md5。

## 验收

1. 期望值现场派生（`SimRISC-12 §1` 清除事件 + `§5.4` 返回精确点），可 `--selfcheck` 双向核对；
   每条断言有可达 FAIL。
2. `run.sh`：三平台逐槽全绿；注入反例（把 `sc` 期望改成 0=成功）⇒ FAIL，`cp`+md5 还原回绿。
3. `check-tests-index` rc=0；完成区说明「与 `sc.b.nn_orrr_rd.S` 点 22–25（同步四路径）不重复、
   与 S2/`arch-hart|pmem-*` 矩阵不重复」。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待填）
