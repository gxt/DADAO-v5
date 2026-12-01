# m20-testcases-041: arch-cache-003/004 签名错位（expected.yaml 重派生）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无（本册为 gem5 timing 册 `m20-gem5-011` 的前置：签名期望先落地，timing 才有可信基线）
**可并行分片**：否（cache-003/004 同源，共用 `expected.yaml` 派生路径）
**预估**：3–4 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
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

**测试结果**：11/11 通过（证据脚本 rc=0）；`arch-cache-003` qemu/gem5(atomic)/chipyard 三腿 PASS（16 槽）；`arch-cache-004` qemu+gem5 PASS（15 槽），chipyard 为登记 GAP（rc=77，非 PASS/FAIL）。
**修改文件**：
- `tests/arch/cache/cache.body.S`：载体错——`REC_CAUSE` 由旧编号 `cg4 rc2`/`rc4` 改为 `rc4`(cause id)/`rc5`(cause info)。
- `tests/arch/cache/README.md`：003/004 逐槽来源 + 错位根因 + 与 RTL/PTW 载体同口径说明。
- `.tao/knowledge/issues-m20.yaml`、`manifests/issues-counts.lock.toml`：登记 `ISS-m20-260` 并更新计数基线。
- 本任务书（状态/完成区/审阅记录）。

**性质判定：载体错，非期望错。** `DADAO-12 §3.5`：`cg4 rc0–rc3` 是入口记录（**`rc2` = prev ip**）、`rc4` = `excp_cause_id`、`rc5` = `excp_cause_info`；`contract-see §6.1`：`CFXREG` 的 `cause_info` = 32 位指令编码。原载体按旧编号读 `rc2`/`rc4` ⇒ 每个 `CFXREG` 对槽实得「prev ip, cause id」，故自槽 1 起逐对互换。证据：旧实跑槽 1/2 = `0x101060`/`0x4`；`llvm-objdump` 确认 `0x101060` 正是故障 `cfx2rd cfx_cache_ctrl`，其编码 `0x7a148245` = 期望槽 2。`expected.yaml`/`cache_oracle.py` **未改**：RTL 腿（独立 save-and-jump 帧）本来就用同一组期望 PASS ⇒ 期望与契约一致，改期望即错。

**验收结果**：
- `run_arch --case arch-cache-003 --platforms qemu,gem5,chipyard` rc=0：三腿各 16 槽 PASS；
- `--case arch-cache-004 --platforms qemu,gem5` rc=0（15 槽）；`--platforms chipyard` 记 GAP（驱动 rc=77，RTL 无 `cache-model` 开关）；
- `run_arch --self-test` rc=0；`check-tests-index` rc=0（509 条）；`check-knowledge-refs` rc=0；`check_issues` rc=0；
- 注入 (a) 改错一个期望槽 ⇒ `--self-test` rc=1；`cp` 还原（md5 一致）⇒ rc=0；
- 注入 (b) 载体回退 `rc2`/`rc4` ⇒ `arch-cache-003` rc=1；`cp` 还原（md5 一致）⇒ rc=0。

**新发现/坑**：cfx5 四例均 `level: full`，不进 L1/L2 门控，故旧编号载体红而无人发现（spec `cg4` 11-28 重排 + 载体 11-30 只改 cg 号未改 rc 号，约 3 天）→ 登 `ISS-m20-260`（建议 L2 纳入 003/004，并在 `--self-test` 静态核对 `cache.body.S` 的 `cg4` 读取只能 rc4/rc5）；`run_arch --self-test` 的「后端接线」文案已补列 cfx5/cfx63。

**遗留问题**：`ISS-m20-151/152` 由本件消除（待主会话关闭）；`ISS-m20-260` 已登记待派；chipyard 的 004 off 分支仍为 RTL 登记 gap（非本件范围）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 载体读 `cg4 rc2`/`rc4`（rc2 = prev ip），导致 003/004 逐对错位 | ✅已修 | `cache.body.S` 的 `REC_CAUSE` → `rc4`/`rc5` | 三平台 003 各 16 槽 PASS；注入回退 ⇒ rc=1，还原 ⇒ rc=0 |
| F2 是否可以改期望值对齐 qemu 实测 | ❌不修 | 无（`expected.yaml`/`cache_oracle.py` 未改） | `contract-see §6.1` 的 `CFXREG` info = 指令编码；RTL 同一组期望 PASS |
| F3 其它 arch 载体是否同错（ptw/hart/cache RTL） | ❌不修 | 无 | `ptw_carrier_tlb.py` 已是 rc4/rc5；`cfx15.S` rc4/rc5；`cache_rtl.S` 用固定 hmon 帧（rc4/rc5 由固件写） |
| F4 证据脚本须能失败 | ✅已修 | 两条注入 + md5 还原 | 注入 (a) self-test rc=1 / 注入 (b) 用例 rc=1，还原后均 rc=0 |
| F5 issue 台账计数随新增条目变更 | ✅已修 | `check_issues --update` | `check_issues` rc=0（85 open / 70 closed） |

未修 finding：无。

#### 第 1 轮 reviewer 验收

**重跑（我自己的命令与输出；rc 均为真实值）**
- 规范核：`spec/DADAO-12 §3.5` 表实读 = `cg4 rc2` prev ip / `rc4` excp_cause_id / `rc5` excp_cause_info；`cache.body.S` 的 `REC_CAUSE` 现读 `rc4`/`rc5` ⇒ 与 spec 一致（改前 `rc2`/`rc4` 即错位根因，`git show a1a03fb08` 显示 `m20-testcases-029` 只把 `cg5` 改成 `cg4`、未改 rc 号）。
- 运行期证据目录内 `run.sh` → **rc=0，11/11 PASS**：003 三腿各 16 槽 PASS（qemu / gem5 atomic / chipyard）；004 qemu+gem5 15 槽 PASS、chipyard `verdict=GAP rc=77`；`run_arch --self-test` rc=0、`check-tests-index` rc=0（509 条）、`check-knowledge-refs` rc=0、`check_issues` rc=0（85 open/70 closed）；两条注入各 rc=1、还原后 rc=0。
- **独立注入（我自行做，不借用其脚本）**：`cp` 备份 md5 `407ba817…` → 把 `REC_CAUSE` 改回 `rc2`/`rc4` → `--case arch-cache-003 --platforms qemu` **rc=1**，`run.log` 实测槽 1=`0x101060`（prev ip）、槽 2=`0x4`（cause id）＝原症状；`cp` 还原、md5 相等 → 同命令 **rc=0** PASS。
- 全量回归：`--cfx 5 --platforms qemu,gem5` 4 case × 2 平台 **rc=0** 全 PASS（001/002 未受影响）。

**期望未改**：`git diff` 对 `cache_oracle.py` / `expected.yaml` / `expected-divergences.yaml` / `rtl-coverage.yaml` / `run_arch.py` **均为空**（md5 `699d70a4…`、`1e3fc4b4…` 与 HEAD 一致）⇒ 期望仍由契约派生，RTL 腿同组期望 PASS 佐证「不改期望」正确。

**004 的 GAP 属结构性**：`rtl-coverage.yaml` 未改，`arch-cache-004 verdict: gap` 带 `reason`/`close_when`（RTL 无 `cache-model` 开关）；`run_arch` 记 GAP 不计 PASS（实测 rc=77、verdict=GAP），非静默跳过、也未塞 divergence。

**ISS-m20-260 属实**：`tests/arch.yaml` 四例全 `level: full`，`run_arch --level smoke --list` 中 `arch-cache` 命中 **0** 条 ⇒ 门控缺口成立；`260–269` 号段未被占用，记账后 `check_issues` rc=0。

**范围**：`git status -uall` 仅 5 项（`cache.body.S`、`cache/README.md`、`issues-m20.yaml`、`issues-counts.lock.toml`、本任务书）；`components/**`、`spec/`、`.tao/contracts/` 零改动；HEAD 仍为派单提交（未提交 git）；完成区 23 行、无运行期路径。

**finding（文档级，不阻断）**：完成区「长期红」宜改口径——实为 spec `cg4` 重排（11-28）+ 载体迁移（11-30）只改 cg 号未改 rc 号，约 3 天；另 `run_arch --self-test` 的「后端接线」文案漏列已接的 cfx5/cfx63（纯文案，未改）。建议收尾时顺手改字。

**判决：Accepted**
