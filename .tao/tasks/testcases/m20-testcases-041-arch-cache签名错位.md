# m20-testcases-041: arch-cache-003/004 签名错位（expected.yaml 重派生）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无（本册为 gem5 timing 册 `m20-gem5-011` 的前置：签名期望先落地，timing 才有可信基线）
**可并行分片**：否（cache-003/004 同源，共用 `expected.yaml` 派生路径）
**预估**：3–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

arch 的 `cache` 载体签名与期望逐槽错位，qemu 与 gem5 atomic 均复现（run.log 与记录件 md5 相同 ⇒ 确定性、非并发抖动）。本册重派生期望，使 qemu/gem5/chipyard 三平台判定一致。**不写任何豁免**：若派生后确存在平台间真实差异，只能记「候选」并交由用户书面认可后再进 `expected-divergences.yaml`（见约束）。

## 范围（逐个失败例）

1. `ISS-m20-151` `arch-cache-003`：期望与实际按槽互换，自槽 1 起逐槽错位（槽 8 期望 `0x7b148246` 实际 `0x4`、槽 9 期望 `0x4` 实际 `0x1010f8`）；qemu + gem5 atomic 复现。现码证据：`tests/arch/cache/expected.yaml` 与当前 cache 行为漂移。
2. `ISS-m20-152` `arch-cache-004`：自槽 10 起（槽 10 期望 `0x4` 实际 `0x10118c`、槽 11 期望 `0x7b148246` 实际 `0x4`）；与 151 同源。现码证据：同上 `expected.yaml`。

## 验收

1. `arch-cache-003`、`arch-cache-004` 在 **qemu**（system，vast/tiny）与 **gem5 atomic** 上 PASS；chipyard 腿若在现有平台可跑则同步核验，不可跑则写明原因（不得静默省略）。
2. 期望按 **spec/契约 + 现 cache 行为** 重派生，逐槽列「槽号 → 期望值 → 来源（spec 章节/行为实测）」；禁从实现反推后直接抄入，须注明每条槽值的推导依据。
3. 若派生后仍有平台间真实差异（如 chipyard 腿值不同），只记「候选 divergence」：候选清单（槽号 + 各平台实测值 + 判据）写入任务书「完成区·遗留问题」，**不写** `expected-divergences.yaml`；待用户书面认可后另立任务落地。
4. 注入：改坏一个期望槽值 ⇒ 该例必红；`cp`+md5 还原后回绿（贴真实 rc）。
5. 范围对账：`git status -uall` 只含 `tests/arch/cache/expected.yaml`（或其派生器）与本任务书。

## 约束

独立 worktree（分支 `m20-testcases-041`）；不提交 git；不改 `spec/`/`.tao/contracts/`/引擎/RTL；还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`；新 issue 用预留号段 `ISS-m20-113`–`ISS-m20-119`（本件专用）。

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
