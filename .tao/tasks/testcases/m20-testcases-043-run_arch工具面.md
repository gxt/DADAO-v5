# m20-testcases-043: run_arch 工具面（kind=asm fail-closed + 单平台 slots 白名单）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（同文件 `run_arch.py` 两处，单写者）
**预估**：2–3 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

`run_arch.py` 驱动两处缺陷：① case 集合含 `kind=asm` 时 gem5/chipyard 在首个 asm 处整平台中止，把 35 个 driver 用例连带漏跑；② 单平台模式未套 `expected-divergences.yaml` 的 `slots` 白名单，把已登记的平台差异误报 FAIL。

## 范围（逐个失败例）

1. `ISS-m20-153`：`run_arch.py` 平台级 fail-closed——case 集合含任一 `kind=asm` 时，gem5/chipyard 在首个 asm（`arch-umon-001`）处整平台中止（WALL≈0.13 s、examples=1、0 条 driver 结果），35 个 driver 用例被漏跑；10 条 asm（umon-001..010）在 gem5/chipyard 均未接线。现码证据：`tests/arch/run_arch.py` 平台级中止路径。
2. `ISS-m20-155`：`run_arch.py` 单平台模式未套用 `expected-divergences.yaml` 的 `slots` 白名单——chipyard `arch-hart-001` 槽 1/7 期望 3 实测 63 正是 DIV-17 登记值，单平台模式仍判 FAIL（误报）；多平台模式才套用。现码证据：`tests/arch/run_arch.py` 单平台判分路径 + `expected-divergences.yaml` DIV-17。

## 验收

1. `ISS-m20-153`：case 集合含 `kind=asm` 时不再整平台中止——改为按 case 捕获平台级 SKIP（记「该平台未接线」而非中止），35 个 driver 用例全部照常跑出结果；10 条 asm 在 gem5/chipyard 的未接线状态显式呈现（SKIP/not-applicable），不吞其它用例。若判定某 asm 确属「该平台不适用」，只记「候选 divergence」，不写 `expected-divergences.yaml`（待用户认可）。
2. `ISS-m20-155`：单平台模式与多平台模式同口径套用 `slots` 白名单，chipyard `arch-hart-001` 槽 1/7 按 DIV-17 判（不再误报 FAIL）。
3. 注入：① 移除平台级 SKIP 捕获 ⇒ asm 集合下整平台中止（红）；② 单平台模式去掉白名单套用 ⇒ hart-001 槽 1/7 误报（红）；各自 `cp`+md5 还原回绿（贴真实 rc）。
4. 范围对账：改动仅限 `tests/arch/run_arch.py`（及必要的公共判分函数）与本任务书。

## 约束

独立 worktree（分支 `m20-testcases-043`）；不提交 git；不改 `spec/`/契约/引擎/RTL；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`；新 issue 用预留号段 `ISS-m20-113`–`119`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
