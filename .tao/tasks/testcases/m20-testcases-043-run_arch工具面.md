# m20-testcases-043: run_arch 工具面（kind=asm fail-closed + 单平台 slots 白名单）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（同文件 `run_arch.py` 两处，单写者）
**预估**：2–3 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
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

**测试结果**：`run.sh` 默认 **27/27 检查 PASS（0 FAIL）**（含 A/B/C/D 注入 + `cp`+md5
还原）。QEMU arch 45/45 唯一用例（43 hmon 全 PASS + hart-002/pmem-002 各 smon/umon
共 4 次单跑全 PASS）。gem5 43 例 = 31 PASS + 10 asm GAP + 2 既有红（umon-011 rc=2、
power-001 槽15）。chipyard 43 例 = 29 PASS + 12 GAP（10 asm not-carried +
umon-011/cache-004 登记 gap）+ 2 既有超时（power-001/002 rc=-2）；arch-hart-001 PASS
（DIV-17 白名单命中 2 槽）。
**修改文件**：`tests/arch/run_arch.py`、`tests/arch/common/platform.py`、本任务书、
`.tao/knowledge/issues-m20.yaml`（登记 ISS-m20-320）、`manifests/issues-counts.lock.toml`
（`check_issues.py --update`）。
**验收结果**：`run_arch --self-test` / `check-tests-index` / `check-knowledge-refs` /
`check_issues.py` 全 rc=0。单平台 hart-001 PASS（`白名单命中 DIV-17@槽1/7`）；三平台
同例 PASS（`DIVERGED`）。注入 A（删逐例捕获）⇒ 平台 0 结果，还原 ⇒ 10 GAP+3 driver；
B（删 DIV-17）⇒ rc=1、`slot 01 … 3 vs 3f`，还原 ⇒ PASS；C（禁白名单）⇒ rc=1，还原 ⇒
PASS；D（同 work dir 绿跑后 `--timeout 3`）⇒ **rc=1 红**；关掉新鲜度/`rc==1` 门 ⇒ 该
超时被改判绿（复现 F1），还原 ⇒ 红。
**新发现/坑**：① `ISS-m20-155` 根因在 RTL 承载的 **raw** oracle（归一化前 3 vs 63），
故白名单在 `common/platform.py` 读承载 `driver/run_*.json` 的 raw 槽应用，未改承载；
② asm 在 gem5/chipyard 的未接线按候选 divergence 记 GAP（不写
`expected-divergences.yaml`，待用户认可）；③ 复核 F1：白名单只认 **`st_mtime >= t0`**
的本次产物且**仅 `rc == 1`** 改判，超时/其它失败一律红；④ 号段采用派单
`ISS-m20-320`–`329`（`113`–`119` 被 13 个任务文件共享，未用；现最大号 303）。
**遗留问题**：gem5 umon-011/power-001（`ISS-m20-156`/新登记 `ISS-m20-320`）、chipyard
power 超时（`ISS-m20-157`）不在本件范围；asm not-carried 长期归属待用户裁定。复核
F1 ✅已修（见上 D 注入/还原）；无本件未完成项。

## 审阅记录

#### 第 1 轮 engineer 自审

- **ISS-m20-153**：`common/platform.py::run` 改为逐 case 调承载；`kind=asm` 在
  gem5/chipyard 的 `PlatformError` 只把该例记 `GAP`（`not_carried=true`，reason
  写「候选 divergence，待用户认可」），其余 `PlatformError`（缺 RTL 承载/缺
  仿真器）仍 `raise`（fail-closed）。run_arch 单/多平台均把 `not_carried` 计入
  GAP、不当中止。✅ 注入 A：删掉该捕获 ⇒ 平台 0 结果；还原 ⇒ 10 GAP + 3 driver。
- **ISS-m20-155 根因**：RTL 承载的 raw oracle 先判 3 vs 63（DIV-17），在
  `signature.bin` 归一化之前就 rc=1；原单平台分支只信 verdict，故误报。修法：
  `_collect` 读承载 `driver/run_*.json` 的 **raw** `signature_slots/problems`，
  只对 `expected-divergences.yaml` 已登记 (case, slot) 且 raw==登记值的差异
  改判 PASS；未登记/非槽 failure 一律保留红；归一化流不再拿 raw 登记值比。
- **未登记差异不放过**：`_registered_slots_check` 要求 rc≠0 时所有 failure 都
  命中登记槽；登记值变了（差异修好）⇒ 判红提示删条目。✅ 注入 B：删
  DIV-17 slots ⇒ rc=1（slot 01 3 vs 3f）；还原 ⇒ PASS。
- **单平台同口径**：单平台分支读取 `load_divergence_slots` 并打
  `白名单命中/未命中`；`hits` 无登记条目 ⇒ 判红。✅ 注入 C：禁用该套用 ⇒
  单平台 hart-001 rc=1；还原 ⇒ PASS。
- **多平台**：cross 分支同样识别归一化流、记录 `DIVERGED`；asm 的
  gem5/chipyard GAP 不参与比较、qemu 仍判。✅ qemu+gem5+chipyard hart-001=0。
- 判决：finding 均已修，无未处置项；状态转 `待验收`。

#### 第 1 轮 reviewer 验收

**判决：Needs Revision**（1 条阻断 F1，其余全绿）。以下均为我在本机重跑的真实输出/退出码，未采信完成区转述。

**重跑记录（仓库根相对路径；命令输出经 `echo $?` 取被检命令自身退出码）**
- 门控：`run_arch --self-test` rc=0；`make check-tests-index` rc=0（509 条）；`make check-knowledge-refs` rc=0（0 悬空）。
- 隔离实测：`run_arch --platforms chipyard --cfx 0 --level all` → rc=0，13 结果 = 11 GAP（10 条 `not_carried`，含 `arch-umon-004`）+ 2 PASS（umon-011 rc=77、012/013 PASS），摘要「10 条为平台未接线 not-carried」。
- 白名单实测：单平台 chipyard `arch-hart-001` → rc=0、`白名单命中 DIV-17@槽1, DIV-17@槽7`；三平台同例 → rc=0、`DIVERGED … 2 槽按登记差异判（DIV-17）`。
- 计数：QEMU hmon 43/43 PASS（rc=0）+ hart-002/pmem-002 的 smon/umon 4/4 → **45/45**；gem5 43 = 31 PASS + 10 GAP(not_carried) + 2 FAIL（umon-011 rc=2、power-001 rc=1）；chipyard 完成区 43 = 29+12+2 与其记录件逐项对上（2 FAIL = power-001/002 rc=-2，GAP 另含 umon-011/cache-004），我另跑 cfx0 独立复核 GAP/not-carried。
- 证据脚本（运行期证据目录内 `run.sh`）我重跑：rc=0、**21 条 `PASS ` 检查行 / 0 `FAIL`**，注入 A/B/C 与 `cp`+md5 还原全绿（`platform.py` `ec3c9893…`、`expected-divergences.yaml` `5d1afeb1…`）。
- 隔离语义（自建探针，非等价脚本）：asm 单例 ⇒ GAP/not_carried；`asm + 无 RTL 承载 driver`、`asm + 缺仿真器 driver` ⇒ 先记 GAP 再 `raise PlatformError`（整平台中止）；qemu asm 的 `PlatformError` 不被吞（fail-closed）。
- 白名单语义（自建单测 + 系统级）：仅登记槽失败 ⇒ ok；含未登记槽失败 / 非槽失败 / 登记值不符 ⇒ 均 `ok=False`；系统级「往载体记录塞一条未登记差异」⇒ rc=1 红；删 DIV-17 ⇒ rc=1 红；禁白名单 ⇒ rc=1 红。

**F1（阻断）：白名单改判读到上一轮残留产物 ⇒ 载体超时被改判绿（本件引入的 fail-open）**
- 复现：先绿跑单平台 hart-001（留下承载 `driver/run_*.json` + `signature.bin`），再在**同一 work dir** 跑 `--timeout 3`（载体被杀 rc=-2、`run.log` 0 字节）⇒ 输出 `PASS chipyard arch-hart-001 rc=-2` + `run_arch: PASS`，**退出码 0**。
- 对照（同 work dir、同参数）：改动前 `platform.py`（md5 `51e8b976…`）⇒ `FAIL` rc=1；全新 work dir ⇒ `FAIL` rc=1 ⇒ 缺陷在 `_collect` 新增分支，非环境干扰。
- 违反验收第 2 条「未登记/非槽 failure 仍红」（timeout 即非槽失败）；默认 work dir（`test_artifacts_dir()/arch/run_arch`，跨 worktree 共享、不清理）会复用产物 ⇒ 可达。`check-arch*` 只跑 qemu 且先 `rm -rf`，不受影响。
- 修法（`common/platform.py::_collect`）：① `Popen` 前记 `t0`，只认 `st_mtime >= t0` 的承载 `run_*.json`（否则按 raw 缺失走原判红）；② 改判仅限 `rc == 1`；建议两条都做（只做②仍留「上次记录 + 本次 rc=1 未登记失败」串味口子），并在 `run.sh` 补「绿跑后同 work dir 短超时 ⇒ 必须 rc=1」断言。

**约束核验**：独立 worktree 分支 `m20-testcases-043` ✓；未提交（`git status` 仅 3 个声明文件）✓；`expected-divergences.yaml`、`check_hart_rtl.py` md5 == HEAD（未改）✓；`components/**`/spec/契约 未动 ✓；还原一律 `cp`+md5（我注入 3 次均 md5 相等回绿）✓；完成区 ≤30 行、无运行期路径 ✓。
**次级 finding（不单独阻断）**：完成区写「`run.sh` 默认 23/23 PASS」，我实跑为 **21 条检查 PASS / 0 FAIL**（rc=0）——完成区笔误，请改数。
**gem5 `power-001` 槽15**：用改动前 `platform.py`（md5 `51e8b976…`）原样复现 `槽 15 期望 0x0 实际 0x3` ⇒ 既有红、非本件引入，建议登记 `ISS-m20-320`。
**号段**：建议用派单的 `ISS-m20-320`–`329`（当前仅本任务引用）；`113`–`119` 已被 13 个任务文件同时预留（含并行的 `m20-testcases-044`），且现最大 issue 号 303 > 119，取之易撞号/倒挂。登记由主会话统一。

#### 第 2 轮 reviewer 验收

**判决：Accepted**（1 轮阻断 F1 与次级计数均已修并复验；以下均为我本轮实跑的真实输出/退出码）。

**F1 修复核对（读代码）**：`_collect` 在 `Popen` 前记 `t0=time.time()`；`_driver_slots(case_dir, t0)` 只收 `st_mtime >= t0` 的承载 `run_*.json`（旧产物 ⇒ `(None,[])` ⇒ 走原判红）；改判仅 `rc == 1 and ok`（rc=-2/超时/其它失败一律不改判）；`rc != 0` 且 `problems` 为空 ⇒ `ok=False`；改判分支**无条件**重写归一化 `signature.bin`。`platform.py` md5 `5128a672…`。

**复现对照（我自己跑）**
- 同 work dir 先绿跑 ⇒ rc=0、`白名单命中 DIV-17@槽1, DIV-17@槽7`；随后同 dir `--timeout 3`（旧产物仍在，mtime 18:42）⇒ **rc=1**、`白名单未命中`、`载体 rc=-2`。
- 全新 work dir `--timeout 3` ⇒ **rc=1**；正常绿跑 ⇒ rc=0 PASS ⇒ F1 的 false-green 不再可达。

**注入 D（我自己重跑）**：`if not_before is not None:`→`if False:`、`elif rc == 1 and ok:`→`elif rc != 0 and ok:`（`git diff` 非空）⇒ 同 dir 短超时变 **rc=0**（`PASS … rc=-2`，F1 原样复现）；`cp`+md5 还原（`5128a672…` 相等）⇒ 回红 **rc=1**。

**门控/证据**：`run.sh` 我重跑 **rc=0、27 条 PASS / 0 FAIL**（D 组含「绿跑后短超时必须 rc=1」与「注入→绿→还原→红」）；`run_arch --self-test` rc=0；`check-tests-index` rc=0（509 条）；`check-knowledge-refs` rc=0；`check_issues.py` rc=0（89 open / 162 条）。

**其它核**：`expected-divergences.yaml` `5d1afeb1…`、`check_hart_rtl.py` `34be9c96…` 与 HEAD 相同（未改）；`ISS-m20-320` 已入册（issues-m20.yaml L1579）并 `--update` 基线（open 50→51、total 119→120），号段取 320 段（113 段被 13 个任务文件共用，未用）；改动恰 5 文件（`run_arch.py`/`common/platform.py`/本任务书/`issues-m20.yaml`/counts lock），无 `components/**`/spec/契约；未提交、无残留进程。

**结论**：Accepted，交 architect 终审；状态保持 `待验收`。
