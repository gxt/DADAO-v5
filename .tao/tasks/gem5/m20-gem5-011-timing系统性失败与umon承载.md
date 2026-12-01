# m20-gem5-011: gem5 timing arch 系统性失败 + umon-011 承载

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-testcases-041`（签名期望先落地，timing 才有可信基线）
**可并行分片**：否（gem5 组件单写者；timing 与 shim 同引擎串行）
**预估**：1–2 天
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（gem5 源树 + arch 三方载体；重跑在节点）

## 背景

gem5 **timing** 在 arch 上系统性失败（atomic 同用例通过），且 `arch-umon-011` 在 gem5 上显式未承载（shim fail-closed）。本册定位 timing 模型在 arch 载体的承载缺口并补齐 umon-011 接线。

## 范围（逐个失败例）

1. `ISS-m20-154`【P1】gem5 **timing** 系统性失败：hart-001 slot 95 起 `expected 0x100ac4 actual 0xbad00002`（rc=1）、hart-002 smon/umon slot 32 起 `0xbad00002`/`0xdeadbeef`、time-001/002 与 cache-001..004 `模拟器退出码 125` + `运行模式未观测到`；atomic 同用例通过。现码证据：gem5 timing CPU 在 arch 载体的模式/签名路径。
2. `ISS-m20-156` `arch-umon-011` 在 gem5 上显式未承载：`check_mode_env: gem5 shim 尚未承载本用例（只接 QEMU）; fail-closed`（rc=2），atomic/timing 均如此。现码证据：`tests/arch/common/check_mode_env.py:492-493` + `platform.py` 对 gem5 恒走 `qemu_gem5_shim.py`。

## 验收

1. `ISS-m20-154`：gem5 timing 在 hart-001/002、time-001/002、cache-001..004 上与 atomic 同判 PASS（或定位并修复 timing 承载缺口后 PASS）；逐槽比对无 `0xbad00002`/`0xdeadbeef` 错误签名。
2. `ISS-m20-156`：`arch-umon-011` 在 gem5（atomic 与 timing）上接线承载并 PASS；若判定该组合结构上不可承载，只记「候选 divergence」，不写 `expected-divergences.yaml`（待用户书面认可）。
3. 注入：改坏 timing 签名路径（或回退 shim 接线）⇒ 对应例红；`cp`+md5 还原 ⇒ 回绿（贴真实 rc）。
4. 范围对账：改动仅限 `components/gem5/patches/**`（timing/shim 相关）与 `tests/arch/common/**`（shim 接线，如需）与本任务书；合入时按 Process-01 对 gem5 `replay_source.sh` 并重建。

## 约束

独立 worktree（分支 `m20-gem5-011`）；不提交 git；不改 `spec/`/契约/其它引擎/RTL；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`；新 issue 用预留号段 `ISS-m20-113`–`119`；节点重跑前查 `make check-disk` 与负载。

## 阻塞记录（2026-12-01 15:33，未开工）

按派单要求先查并行 gem5 写者，**发现 2 个未合入的并行写者**，停手上报：

- `m20-qemu-005`：`components/gem5/patches/src/arch/dadao/semihosting.cc.patch` 工作树改动（mtime 12-01 15:21，md5 `a93757bc…` ≠ master `584a29d5…`），任务书状态 `待开始` ⇒ 在跑。
- `m20-spec-005`：`components/gem5/patches/src/arch/dadao/{fs_tlb.cc,node_tlb.cc}.patch` + `components/gem5/changelog.md` 工作树改动（mtime 12-01 09:48，md5 均 ≠ master），任务书状态 `待开始`。

两者均未合入 `master`（master `2b03d9f51`），且当前无 gem5 `scons`/`install-host` 进程。按「同一组件同一时刻一个写者」，未做任何写/构建/装/跑。待两者合入或明确串行口径后再开工。

只读初判（未运行）：`0xbad00002` 是 arch 用例自身的自检失败码（`tests/arch/hart/cfx15.S:740` 等 `set.rd rd5, 0xBAD00002`），不是签名期望口径问题；`time/cache` 的 `rc=125 + 运行模式未观测到` 属早期中止，倾向 timing 模型承载缺口，仍需逐槽复现确认。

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
