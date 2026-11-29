# m20-testcases-024: S1 异常连续/嵌套进入专门用例

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-023`（同改 `tests/arch.yaml`，串行）
**可并行分片**：否（同改 `tests/arch.yaml` + `tests/arch/{umon,ptw}/`；与 S2/S3 串行）
**预估**：3–5 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

`riscv-arch-test` 移植清单（`.tao/knowledge/m20-riscv-arch-test-porting.md` S1）：
同步 cause/ip/info、返回精确、**连续/嵌套进入**。现覆盖：`11-cfx/escape` 37 点、`trap` 15 点、
`arch-umon-010`、`arch-ptw-*`、`arch-power-*`；**「monitor 处理中再次同步异常」「嵌套异常帧的
现场保存/恢复」未见专门用例**。本件先盘点 `arch-umon-*`/`arch-ptw-*` 已覆盖程度，只补缺。

## 目标

1. **盘点**（落任务书完成区，不新建文档）：`arch-umon-*`（含 `cfx02_regs`/`mode_entry` 的
   `excp_prev_*` 断言）、`arch-ptw-*`（010/011 的 PTWFAULT 路由）已覆盖的单次进入/返回精确
   程度；明确「连续/嵌套」缺口。
2. **补专门用例**（只补缺，不与 `m20-integ-001/002` 的 cfx/cg/rc 矩阵重复）：
   - 连续进入：monitor 处理中再次触发同步异常（如 hmon handler 内再 `CFXMEM`/`MALIGN`/`ILLI`），
     断言两次帧的 `excp_cause_ip`/`excp_cause_id`/`excp_prev_run_mode`/`excp_prev_cfx_code` 各次正确、`trap_num`/`excp_sync_num` 计数。
   - 嵌套进入：monitor 处理中触发 PTWFAULT（页表缺失/权限）或 CFXMEM，断言 `excp_prev_*` 链、
     返回精确（`escape` 逐层回、`excp_cause_ip` 精确）、无帧丢失。
   - 判据派生自 `spec/DADAO-12 §5.2/§5.3`（进入/退出步骤、`excp_prev_*`/`excp_cause_ip` 语义），
     禁按平台输出反推。
3. 新增 case 落 `tests/arch/{umon,ptw}/` 载体 + `expected.yaml` + `tests/arch.yaml`（`arch-*` 编号顺延）。

## 约束

独立 worktree（分支 = `m20-testcases-024`）；不提交 git；不改 `spec/`/契约/引擎源码/Makefile；
证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径；还原一律 `cp`+md5。

## 验收

1. 期望值现场派生（spec §5.2/§5.3 逐项），可 `--selfcheck`/`--self-test` 双向核对；每条断言有可达 FAIL。
2. `run.sh`：三平台逐槽全绿；注入反例（改某次帧的 `excp_prev_run_mode` 期望）⇒ FAIL，`cp`+md5 还原回绿。
3. `check-tests-index` rc=0；完成区给「盘点结论（已覆盖 X / 缺口 Y）+ 新增 case 列表 + 与矩阵不重复说明」。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待填）
