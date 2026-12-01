# m20-testcases-027: tests/arch + tests/inst 迁移到 ADR-0065 布局

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-spec-008`/`m20-spec-009`（已合入）；QEMU/gem5/chipyard 的实现迁移（并行/后续）
**可并行分片**：否（`tests/arch`/`arch.yaml`/签名同源，串行）
**预估**：2–4 天
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

`ADR-0065` 把 cfx 现场寄存器重排（cg4 rc2 mask / rc3 cause ip；cg5 rc2 mask / rc3 ip；monitor `cg15 rc2` mask；`cfx_hart cg15` rc2/rc3；`cfx_hart cg8` rc0/1/3/4/5），并规定进入即屏蔽。`m20-spec-008`/`009` 已改规范与契约；**测试侧仍是旧布局**：

- `run_arch --self-test` 现有 4 项红：`check_mode_env.py`、`check_hart.py`、`check_pmem_dma.py`、`check_time.py`（驱动/oracle 仍按旧 rc/cg 读字段）；
- `tests/arch` 的签名/expected/carriers 大量按旧布局；
- `tests/inst/11-cfx` 的 register alias 用例、`case-ledger` 需随契约/别名更新复核。

## 阶段 A（本件先做，不依赖引擎）

1. 修 4 个驱动的 `--selfcheck`：`arch/common/check_mode_env.py`、`arch/hart/check_hart.py`、`arch/pmem/check_pmem_dma.py`、`arch/time/check_time.py`；按 **ADR-0065** 的字段位置/名称读 `cg4 rc2/rc3`、`cg5 rc2/rc3`、monitor `cg15 rc2`、`cfx_hart cg15 rc2/rc3`、`cfx_hart cg8 rc0/1/3/4/5`。
2. 同步 `expected.yaml`/oracle 中的字段名/位置（只按规范派生，不按平台输出反推）。
3. 让 `python3 tests/arch/run_arch.py --self-test` **rc=0**；`check-tests-index`、`check-knowledge-refs` rc=0。
4. 不要求三平台实跑通过（引擎迁移未合入）；不修改 `tests/arch` 之外的代码。

## 阶段 B（引擎迁移合入后）

5. 按新布局重跑 `arch-umon/smon/hmon/ptw/hart/pmem/power/time/cache` 的代表集，重生成 `expected.yaml` 签名（用 `--selfcheck`/驱动派生，不手改）。
6. `tests/inst/11-cfx` 的 alias 用例与 `tests/case-ledger.tsv` 复核；`tests/inst` 全量 smoke。
7. 三平台（qemu/gem5/chipyard）逐槽一致；RTL 需 `m20-chipyard-010` 完成。

## 验收

- 阶段 A：`run_arch --self-test` rc=0（4 项由 FAIL 转 PASS），`check-tests-index`/`check-knowledge-refs` rc=0；
- 阶段 B：代表集三平台全绿；`run.sh` 证据；`check-tests-index`/`--selfcheck` rc=0；无按平台反推的期望。
- 不改 spec/契约/引擎/RTL；不弱化断言（禁止把失败写成 GAP 除非有 spec 依据并登记）。

## 约束

- 独立 worktree（分支 `m20-testcases-027`）；不提交 git；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。
- 阶段 A 完成即回报；阶段 B 等引擎合入后续派。
- 号段 `ISS-m20-470`–`479`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待填）
