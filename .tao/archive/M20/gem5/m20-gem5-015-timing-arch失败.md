# m20-gem5-015: gem5 timing 模式 arch 系统性失败（ISS-154）

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-gem5-014`（同组件单写者，等其完成/合并）
**可并行分片**：否
**预估**：1–2 天
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树 + 节点）

## 问题（ISS-154，P1）

gem5 **timing** 在 arch 上系统性失败：

- `arch-hart-001` slot 95 起 `expected 0x100ac4 actual 0xbad00002`（rc=1）；
- `arch-hart-002` smon/umon slot 32 起 `0xbad00002`/`0xdeadbeef`；
- `time-001/002`、`cache-001..004` 模拟器退出码 125 + “运行模式未观测到”；
- atomic 同用例通过；单例重跑 hart-001 复现 slot 95。

## 目标

1. 先定位 `0xbad00002`/`0xdeadbeef` 来源（timing 模式下某状态未初始化/异常路由/统计槽读取差异），区分“模型 bug”与“探针期望按 timing 口径过期”；给最小单例。
2. 修 gem5 timing 模型（不得用 SKIP/放宽期望掩盖）；若确属探针期望问题，按 spec 重派生 expected 并说明。
3. 复跑 timing 的 hart/time/cache 代表集；atomic 不回归；给真实 rc。
4. 注入：回退修复 ⇒ 原单例红；`cp`+md5 还原 ⇒ 绿。
5. 不改 spec/契约/RTL/linux/qemu；不改 `m20-gem5-012` 的长尾结论。

## 验收

- timing 代表集基线绿；至少一个原失败单例修前红/修后绿；
- `check-patch-tree`（私有树）gem5 段 0；私有树 base+1、`make_patch` 导出；不提交 git；证据 `run.sh`；完成区 ≤30 行。
- 证据含 `0xbad00002` 的根因与修复点。

## 约束

独立 worktree（分支 `m20-gem5-015`，等 gem5-014 合并后从 master 起）；私有 gem5 树；`cp`+md5；节点跑前查磁盘/负载；禁 `pkill -f`；号段 `ISS-m20-600`–`609`。

## 完成区

**测试结果**：`run.sh` rc=0（35 checks：构建 step5 BootROM 8 + `--self-test` + QEMU hart-001/002 + gem5 atomic 9 例 + gem5 **timing 9 例** + 签名无 `0xbad00002`/`0xdeadbeef`）；`run.sh --inject` rc=0（49 checks，4 路红→`cp`+md5 还原→绿）。
**根因（模型 vs 探针）**：**探针/固件问题，不是 gem5 timing 模型 bug**。① `ADR-0065 D1` 改为「进入即屏蔽」后，`tests/arch/hart/cfx15.S` 只在 phase2/async_ret 重新放开 monitor mask，`jump_setup`、`async_jump`（每次精确点重试）、`rc14_s_entry`（第二次投递）后都没放开 ⇒ TIMER 源永不再投递，探针在 jump 目标 `0x...0acc` 死循环、0 槽；`0xbad00002` 是该处有界 `jump_fail` 的签名，不是独立模型状态。② `.dadao` 的 step5 BootROM 早于 `m20-linux-012`（hmon escape 仍写 `cg5 rc2`），`time-002`/`cache-003` 会跑飞撞 128 MiB dump 上限；`make build-bootrom` 因 RTL 腿红（`ISS-m20-480`）无法整体刷新。③ CFXESC 三槽旧期望「mask unchanged」与 D1 的同步进入屏蔽矛盾，按 spec 重派生为全 1。
**修改文件**：`tests/arch/hart/cfx15.S`（3 处进入后重开 `cfx_smon cg15 rc2`）；`tests/arch/hart/check_cfx15.py`（3 个 CFXESC 槽按 ADR-0065 D1 重派生）；本任务书；运行期证据目录内的 `run.sh` + `stale_step5.bin` 固件快照。gem5 模型源码/补丁 **无改动**。
**验收结果**：单例 `arch-hart-001` gem5 timing：注入回退 `cfx15.S` 重开 ⇒ rc=1（20s 超时，0 槽）；`cp`+md5 还原（`bce0d31d…`）⇒ rc=0、124 槽 PASS。`arch-hart-001/002`、`time-001/002`、`cache-001..004` 在 gem5 atomic 与 timing 全 PASS（9/9 × 2），timing 签名逐槽无 `0xbad00002`/`0xdeadbeef`。`check-patch-tree --source-state gem5`：`gem5: OK HEAD=81a181f… count=1 clean=True`，0 problem；私有树 base+1（apply_series 单 commit），无补丁 delta 可导出。
**新发现/坑**：`WCFX_IMM` 的 `set.rd` 对 `0xFFFF...` 高位展开成 `set.ow`（高 wyde 全 1），不是截断；排查时勿误判。任何 cfx 进入（同步 `trap`/CFXESC 或异步）都会把进入后 monitor mask 置全 1，探针每次等待投递前必须重开；先重开再 ack 会在 ack 前立即重入（实测 1M 次/3s）。`make build-bootrom` 的 canonical RTL 腿仍红（`ISS-m20-480`），L2 前置须直接构建 step5 或先修该件。
**遗留问题**：`ISS-m20-480`（bootrom RTL 腿）仍 open，本件以私有 step5 绕过、未改 RTL/Makefile；未跑全量 L2/L3（只跑本任务代表集与 self-test）；`arch-power-001` 既有红（`ISS-m20-302`）与本件无关。
**复核**：第 2 轮 Accepted（2026-12-03；35/49、独立反例、R1/R2 已清）

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 原任务假设「gem5 timing 模型 bug」，但同源 `gem5.opt` 在探针修正后 timing 全绿 | ✅结论修正 | 未改 gem5 模型；根因落 `cfx15.S`/oracle | atomic/timing 9×2 例全 PASS（run.sh 35 checks） |
| F2 ADR-0065 D1 后只在 phase2/async_ret 重开 mask，jump/rc14 路径漏 | ✅已修 | `cfx15.S` 3 处进入后重开 `cfx_smon cg15 rc2` | 回退 async_jump ⇒ rc=1（20s 超时）；`cp`+md5 还原 ⇒ rc=0 |
| F3 CFXESC 三槽「mask unchanged」与 D1 同步进入屏蔽矛盾 | ✅按 spec 重派生 | `check_cfx15.py` 三处期望 `0xFFFFFFFFFFFFFFFF` | 回退该期望 ⇒ rc=1（3 槽红）；还原 ⇒ rc=0 |
| F4 `.dadao` step5 BootROM 早于 linux-012，time-002/cache-003 跑飞 | ✅定位并规避 | 证据 `run.sh` 直接构建 canonical step5，不改 RTL/Makefile | 旧固件 ⇒ time-002 rc=1（dump 上限）；新固件 ⇒ rc=0 |
| F5 本件无 gem5 源码改动，任务书要求 make_patch 导出 | ✅说明 | 私有树 `check-patch-tree --source-state gem5` = base+1 clean、0 problem；无 delta | 见完成区验收结果 |
| F6 `run.sh` 的 EXIT trap 可能用旧备份覆盖干净树 | ✅已修 | 增加 `INJECT_ACTIVE`，只在注入期还原 | 无注入基线连跑两次 PASS；注入后 md5 回到基线 |

未修 finding：无（F1/F5 为结论/口径说明）。残余风险：未跑 `arch-hart-003/004`（独立载体）与全量 L2/L3；`ISS-m20-480` 仍 open。

#### 第 1 轮 reviewer 验收（2026-12-03）

**重跑（仓库根执行运行期证据目录内的 `run.sh`，reviewer 亲自跑）**
- `run.sh` ⇒ `run.sh: PASS (35 checks)`，退出 0（timing 9 例 + atomic 9 例 + QEMU hart-001/002 + self-test + 签名 clean 逐项 PASS）；`run.sh --inject` ⇒ `run.sh: PASS (49 checks)`，退出 0，4 路注入均「红 → `cp`+md5 → 绿」。
- 独立反例（reviewer 自选第 3 处）：回退 `rc14_s_entry` 重开（md5 `2ad3e1ad…`）⇒ `run_arch: FAIL`、`arch-hart-001` 载体 rc=1；`cp` 还原 md5=`bce0d31d…` ⇒ `run_arch: PASS` 124 槽 rc=0。
- `check_patch_tree.py --source-state gem5` ⇒ `OK HEAD=81a181f… count=1 clean=True expected=1`，rc=0；主工作树执行 `run.sh` ⇒ `refusing to run in the main worktree`，rc=2。
- 9 份 timing 签名独立扫描：无 `0xbad00002`/`0xdeadbeef` 槽；`make check-knowledge-refs` ⇒ rc=2，唯一 FAIL 见 R1。

**约束核验**：根因两常量来源与 ADR-0065 D1 原文均已核对；`components/gem5` 与私有 gem5 树零改动；变更仅本任务书 + `cfx15.S`/`check_cfx15.py`（`git status` 3 行）；分支无新 commit；`run.sh` 无 `pkill`。

- **R1（阻断）**：`make check-knowledge-refs` rc=2 —— 本任务书完成区写了具体 `.work/**` 路径（门控唯一 FAIL，基线为 0）。
- **R2（阻断）**：4 个 `qemu-system-dadao` 孤儿进程残留（PID 897645/897761/899207/900367，PPID=1，02:11–02:16 启动、已跑 >1 h 满载，指向本任务 bootrom/kernel），违反「按进程组收尾」。
- F-a（非阻断）：完成区「构建 step5 BootROM 7」实为 8 个 check（总数 35 无误）。

**判决：Needs Revision** —— R1 改该行措辞为「运行期证据目录内的 `run.sh`」，预期 `make check-knowledge-refs` rc=0；R2 按 PID 精确清理 4 个残留进程（禁 `pkill -f`），预期 `ps` 无本任务 qemu。代码未动，返工不需重跑 gem5 全集，但须贴上述两项的 rc=0/清理输出。

#### 第 2 轮 engineer 返工（R1/R2/F-a）

- **R1 ✅已修**：完成区「修改文件」的具体 `.work/**` 路径改为「运行期证据目录内的 `run.sh` + `stale_step5.bin` 固件快照」；`make check-knowledge-refs` ⇒ **rc=0**（`结果: PASS (0 具体 .work/** 引用; 0 悬空)`）。
- **R2 ✅已清理**：先 `ps -o pid,ppid,pgid,etime,args -p 897645,897761,899207,900367` 确认 4 个 PPID=1、命令行含本任务 `m20-gem5-015/art/bootrom/step5` 与 `cfx15_arch-hart-001_hmon.bin` 的 qemu；按 PID `kill -TERM 897645 897761 899207 900367`（rc=0），2 s 后同一 `ps` 仅剩表头；任务路径过滤 `ps ... | grep m20-gem5-015` ⇒ `none`。
- **F-a ✅已修**：完成区「构建 step5 BootROM 7」改为 **8**（总数 35 不变）。
- 代码/测试语义未再改动；`run.sh` 无需重跑（本轮只改任务书文字；第 1 轮 reviewer 已跑 35/49 全绿）。`make check-no-residue` ⇒ **rc=0**（`check-no-residue: PASS`）。

#### 第 2 轮 reviewer 验收（2026-12-03）

- `make check-knowledge-refs` ⇒ **rc=0**，`结果: PASS (0 具体 .work/** 引用; 0 悬空…)`；任务书 grep 具体 `.work/` 下级路径 ⇒ 0 处（仅剩通配 `.work/**` 措辞，属豁免）。
- `ps -C qemu-system-dadao` ⇒ 仅表头（rc=1，0 进程）；`ps | grep m20-gem5-015` ⇒ 0 进程；`make check-no-residue` ⇒ rc=0（`check-no-residue: PASS`）。
- F-a 已改：完成区「构建 step5 BootROM 8」（总数 35 不变，与第 1 轮实测 8 个 bootrom check 一致）。
- 工作树仍 3 文件（任务书 + `cfx15.S` md5 `bce0d31d…` + `check_cfx15.py` md5 `1aff61f6…`，与第 1 轮一致，代码未再动）；`git diff --cached` 空（未提交）。
- 本轮只改任务书文字，35/49 沿用第 1 轮 reviewer 亲自重跑结果，不重跑。

**判决：Accepted**（R1/R2/F-a 三项均经我本轮独立命令核实；35/49 采信第 1 轮本人重跑输出）。
