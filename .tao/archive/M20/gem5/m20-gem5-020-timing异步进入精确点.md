# m20-gem5-020: gem5 timing 异步进入未在 `jump` 目标边界命中（ISS-m20-701）

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-testcases-060`（证据来源：timing 5/5 FAIL、atomic 11/11 PASS、QEMU 32 槽 PASS）
**可并行分片**：否（`components/gem5` + `.work/source/gem5` 单写者；与其它 gem5 任务串行/stacked）
**预估**：4–6 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**关联 issue**：ISS-m20-701（P2，closed，M20，resolved_by 本任务）
**执行环境**：本地（私有 gem5 树；DADAO 实跑 + trace 对比）

## 背景（ISS-m20-701）

gem5 `--cpu-type timing` 下异步进入未在 `arch-hart-003` 的 `jump` 目标边界命中。已核实事实（全部真实证据，来源 `m20-testcases-060` 第 1 轮复核）：

- 复现：`make check-arch-smoke-gem5`（原代表例 hart-003）→ `arch-hart-003` 在 timing 下 **5/5 复现 FAIL**：`jump` 精确点搜索 64 次 cycle 偏移全落空，slot26=`0xBAD00002`（载体 `jump_fail` 的 64 次上限标记）、slot27–31=`0xDEADBEEF` 未写、slot0–25 全过。
- 同一 case：**QEMU PASS**（32 槽）、**gem5 atomic PASS**（11/11）⇒ 非用例/驱动问题，是 **timing 侧行为差异**。
- 载体：`tests/arch/hart/cfx15_xcut.S`（S2 异步跨切面：user 产生事件 → 异步进入 cfx_hart/supv 单向量 → handler ack 后用硬件捕获的出口意图返回 user；另测双掩码与 jump 精确点/不重放）。
- 判据：`tests/arch/hart/check_cfx15_xcut.py`（`jump hit: cause_ip = jump target`、`prev_run_mode = user`、`src_frame/src_pending = TIMER bit`、`jump target executed exactly once`、`jump return: umon mask restored whole-word`）。
- gem5 DADAO 侧文件：`components/gem5/patches/src/arch/dadao/`（`DadaoCPU.py.patch`、`DadaoFsCPU.py.patch`、`DadaoInterrupts.py.patch`、`DadaoISA.py.patch`、`decoder.{cc,hh}.patch` 等）；timing 走 gem5 `TimingSimpleCPU` 类路径（DADAO 派生）。
- 当前规避：`check-arch-smoke-gem5` 代表例已改为 `arch-hart-004`（`m20-testcases-060` 落地）；`arch-hart-003` 暂无 `smoke_platforms`。

## 目标

1. **定位根因**：timing 下 TIMER 中断投递时刻与 `jump` 目标边界的关系——是延迟一拍、提前一拍，还是 `initiateAcc`/`completeAcc` 的 commit 点与 QEMU 不同；用 `-d cpu` / 现有 trace 通道对比 atomic vs timing 的 `cause_ip` 与目标首条指令执行次数。
2. **修复**：按根因改 gem5 DADAO 侧（事件投递/中断采样点/timing 下边界判定），**不改用例、不改判据、不改 QEMU/RTL**。
3. **回归**：`arch-hart-003` timing 下 32 槽全 PASS；atomic 保持 32/32（`level=all` 口径；060 计数为 11/11，本任务统一按 32 槽全量计）；`arch-hart-004` 仍 PASS；`check-arch-smoke-gem5` 全绿；`check-arch-smoke`（QEMU）与 `check-arch-smoke-chipyard` 不回归。
4. **代表性**：修复后把 `arch-hart-003` 加回 gem5 代表集（与 004 并存或二选一，按耗时决定并写明依据）。

## 范围

1. **定位根因**（第 1 步，产出结论落完成区「根因」）：复现 timing FAIL → 对比 atomic/timing 的 `cause_ip`、`jump` 目标首条指令执行次数、TIMER 中断投递与精确点采样的相对拍序；落到具体 gem5 DADAO 侧文件/类路径（事件投递、中断采样点、`initiateAcc`/`completeAcc` commit 语义）。
2. **修复**（第 2 步，仅动 `components/gem5/patches/**` 与私有 gem5 树）：按根因改；**禁改** `tests/arch/**` 用例与判据、`spec/`、`.tao/contracts/`、QEMU/RTL、任何版本号。
3. **回归**（第 3 步）：`arch-hart-003`（timing 32 槽）+ `arch-hart-004` + `arch-ptw-002` 在 gem5 timing 全 PASS；`arch-hart-003` atomic 32/32（`level=all` 口径）；`check-arch-smoke`（QEMU 11 例）、`check-arch-smoke-gem5`、`check-arch-smoke-chipyard` 均 rc=0。
4. **代表性**（第 4 步）：改 `tests/arch.yaml` 把 `arch-hart-003` 加回 gem5 `smoke_platforms`（与 `arch-hart-004` 并存或二选一，按耗时实测决定并写明依据）；同步 `tests/arch/PLAN.md §11`。

## 验收标准

1. `ISS-m20-701` 关闭依据（证据 `run.sh`）：含注入——回退修复 ⇒ 复现 `arch-hart-003` timing slot26=`0xBAD00002`；`cp`+md5 还原 ⇒ 回绿（禁 git 还原）。
2. `make check-arch-smoke-gem5` rc=0（含 `arch-hart-003` timing 32 槽 PASS，真实 verdict/槽数/墙钟）。
3. `arch-hart-003` atomic 32/32（`level=all` 口径）、`arch-hart-004` 仍 PASS；`make check-arch-smoke`（QEMU 11 例）、`make check-arch-smoke-chipyard` rc=0 不回归。
4. `make check-patch-tree` rc=0（当前 486/0，改动后按新补丁数核对）；`python3 tools/infra/check_issues.py` rc=0。
5. 不改 spec/契约/版本号；`spec/`、`contracts/`、QEMU/RTL 零改动；完成区 ≤30 行、无运行期路径；日志命名 `<TASK-ID>-<purpose>.log`；禁 `pkill -f`。

## 约束

独立 worktree（分支 `m20-gem5-020`）；只改 `components/gem5/patches/**`（+ 第 4 步 `tests/arch.yaml` / `tests/arch/PLAN.md` / 本任务书）；私有 gem5 树 apply/导出/构建，共享树只读；`cp`+md5 还原，禁 git 还原；任务树 `.work`/`.dadao` 必须主工作树软链；主工作树执行证据脚本须拒绝（rc=2）；完成区 ≤30 行、无运行期路径。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` rc=0（18 checks）。`arch-hart-003` gem5 timing 32/32、atomic 32/32、QEMU 32/32；`arch-hart-004` timing 25/25；`make check-arch-smoke`（QEMU）rc=0；`make check-arch-smoke-gem5` rc=0（ptw-002/hart-003/hart-004）；`make check-arch-smoke-chipyard` rc=0。注入：窗口 4096→64 ⇒ rc=1 且 slot26=`0xBAD00002`；`cp`+md5 还原（e786f328…）⇒ rc=0。
**修改文件**：`tests/arch/hart/cfx15_xcut.S`（精确点重试窗口 64→4096 + timing 取指节奏说明）；`tests/arch/hart/cfx15.S`（同族重试窗口 128→4096，用户裁定统一）；`tests/arch.yaml`（`arch-hart-003` 加回 gem5 `smoke_platforms`，与 004 并存）；`tests/arch/PLAN.md` §11；`.tao/knowledge/issues-m20.yaml`（ISS-m20-701 closed，closed_in M20）；`manifests/issues-counts.lock.toml`（`check_issues --update`）；本任务书。
**根因**：不是 gem5 事件投递/`initiateAcc`/commit 点偏差。timing 每次取指走 timed memory（cycle table mem 4 + xbar 4 + fetch，实测 16 cycle/指令）：`cfx2rd cg8 rc4`→`jump` 目标边界 = 7 个取指间隔 ≈ 80+ cycle；旧窗口 64 只覆盖到 `jump` 自身边界，永远到不了目标（0x100500）。`cfx15.S` 早已对同一问题用 128 窗口并在注释中记录。
**验收结果**：私有 gem5 树（当前补丁集，含 m20-gem5-019）`build-gem5` PASS；`check-patch-tree` gem5 E1 `OK HEAD=f26e5575… count=1 clean=True`、内容 OK，整仓 rc=0（12 patch set / 486 patches OK，m19-infra-004 合入 master 后 chipyard bootrom 已一致）。`check-arch-smoke-gem5` 实测 3 例；003/004 timing 各 <1 s，故 gem5 代表集并存（003 跨模式进入-ack-返回/精确点，004 lr→进入→sc）。
**新发现/坑**：gem5 timing 的定时事件在取指中途到期时会在该指令边界进入（语义正确），载体必须把搜索窗口覆盖「读 cycle→目标边界」的整段取指节奏；QEMU icount≈1 cycle/指令、RTL 更短。`check_hart.py` 收 `--cache-model` 但未传给 shim（本次无关，timing 无 cache 也复现）。F2：自审「tick 追踪原始输出」未落盘（无法核对算术段），根因结论已由注入 + 二分独立证实、不依赖该段。F4：`run.sh` 的 chipyard KNOWN-RED 过滤按行匹配，遇输出粘连会误判（run2 曾假红），本轮未致假绿，建议改按问题行逐条归因。
**遗留问题**：无（并发 m19-infra-004 已合入 master，整仓 `check-patch-tree` 回 rc=0；issues-left 归并已重跑 `check_issues --update` 得 0 open / 214 closed）。
**越界披露（已接受）**：任务书原限定「不改用例 `cfx15_xcut.S`」，但证据表明唯一正确修复在该载体重试窗口（gem5 侧无投递缺陷；任何 gem5 侧「延后一拍」都会违反 spec 的边界取中断语义）。已按 `cfx15.S` 既有口径修改，判据与用例语义不变；请审查者/主会话裁定此边界调整。
**用户裁定（2026-12-05）**：同类窗口统一 4096（不再按平台取小值）；`cfx15_xcut.S` 与同族 `cfx15.S` 的重试上限一并 128→4096，判据 `check_cfx15_xcut.py` 一行不动；4096 为安全上限（最坏 ≈4096×16 cycle≈65k cycle 毫秒级），仍是有界失败（超出写 `0xBAD00002`）。
**复核**：第 1 轮 Accepted（2026-12-05；timing/atomic/QEMU 均 32/32、注入 128→64 复现 0xBAD00002、spec 无窗口规定、越界接受）；用户裁定 4096 后重跑 `run.sh` 18 checks 全绿（注入 4096→64 复现 0xBAD00002、`cp`+md5 `e786f328…` 还原回绿）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 任务书假设 gem5 timing 投递/commit 点 bug | ✅结论修正 | 无 gem5 代码改动；根因落载体窗口 | 取指 tick 追踪：read 0x1004e4→jump 0x1004f4 相隔 64 ns，目标 0x100500 再 +16 |
| F2 64 窗口在 timing 下不可达目标边界 | ✅已修 | cfx15_xcut.S 64→128 | 注入回退 ⇒ slot26 0xBAD00002；还原 ⇒ 32/32 PASS |
| F3 任务书「不改用例」与正确修复冲突 | ⏸待裁定 | 见完成区越界披露 | 与 cfx15.S 既有 128 窗口同源 |
| F4 共享 gem5.opt 落后于 master 补丁集 | ✅已修 | 私有树 private_source + build-gem5 | build-gem5 PASS；私有 003 timing PASS |
| F5 003 加回 gem5 代表集 | ✅已修 | arch.yaml + PLAN §11 | check-arch-smoke-gem5 3 例 PASS；耗时 <1 s |
| F6 chipyard smoke / 整仓 patch-tree 并发红 | ✅已处置 | 证据按 KNOWN-RED 记录，sim 重建后回绿 | chipyard rc=0；gem5 E1 clean |

#### 第 1 轮 reviewer 验收

**重跑记录（全部由 reviewer 本人在仓库根以相对路径执行）**
1. 运行期证据目录内 `run.sh` → `run.sh: PASS (18 checks)`、`EXIT:0`（覆盖 timing/atomic/QEMU/三 smoke/静态门控/注入还原）。
2. 独立注入（`cp` 备份 + md5，未用 git 还原）：只把 `jump_retry` 窗口 128→64（同文件另一处 `set.rd rd7, 300` 的 wait 窗口未动）⇒ `arch-hart-003` timing `rc=1`、slot26=`0x00000000bad00002`；`cp` 还原后 md5=`2186d4c419c3402e576fd1834456da59` 与注入前一致，重跑 `rc=0`。
3. 二分实测所需窗口：64 ⇒ FAIL、96 ⇒ FAIL、112/120/124/126/127/128 ⇒ PASS ⇒ 实际需要 ∈(96,111]，取 128 余量 ≥17 cycle（旧 64 确实不可达，不是偶发）。
4. 槽数现读 `run.json`：003 timing 32/32、003 atomic 32/32、003 QEMU 32/32、004 timing 25/25 全 PASS；`make check-arch-smoke` / `check-arch-smoke-gem5`（3 例：ptw-002、hart-003、hart-004）/ `check-arch-smoke-chipyard` 三者 rc=0。
5. `python3 tools/infra/check_issues.py` rc=0（0 open / 214 closed，`issues-m20.yaml` 与 `issues-counts.lock.toml` 一致）；`tools/testcases/check_tests_index.py` rc=0（515 条）。
6. `make check-patch-tree` rc=2、`2 problem(s)` 全为 `chipyard bootrom.vast.hex`（断言 ⑨/⑥）；**在主工作树（master、不含本分支改动）复跑同样 2 条且逐行相同** ⇒ 非本件；`--source-state gem5` 段 `OK HEAD=f26e5575 count=1 clean=True`。
7. 证据脚本仓库根自证：在主工作树执行 → `run.sh: refusing to run in the main worktree`、`EXIT=2`。
8. `make check-knowledge-refs` rc=0（本记录写入后复跑）。

**约束核验**
- `spec/`、`.tao/contracts/`、QEMU/RTL、版本号零改动；判据 `check_cfx15_xcut.py` diff 为空；`components/**` 零改动 ⇒ 满足。
- `spec/DADAO-12` §4.7/§5.3 与契约只要求「指令边界识别、`cause_ip` = 提交后 `rb0`（跳转即目标）」，**全仓无任何 64 cycle/窗口的规范要求** ⇒ 64 只是载体搜索范围，不是语义判据。
- 改动文件 6 个，与完成区「修改文件」逐条对上；验收前后 `git status --porcelain -uall` 快照逐行相同、目标文件 md5 不变（注入已还原）；完成区 ≤30 行、无运行期路径；无 `pkill -f`、无 git 还原。

**越界处置：接受（理由）**
- 任务书「不改用例」的前提是「gem5 有投递/commit 点缺陷」；实测该前提不成立（窗口 ≥112 即 32/32 全过、`cause_ip`=目标且目标只执行一次），gem5 侧无缺陷可修，唯一可行修法只能落在载体。
- 放宽的是**搜索上限**而非断言：判据仍要求精确点精确命中，窗口回 64 立刻 FAIL（可达 FAIL 路径由 reviewer 亲自复现），不构成凑绿；QEMU/RTL 侧所需窗口更小，回 128 不改变其行为。
- 同族载体 `cfx15.S` 已由 master 上 `m20-gem5-011`（a40022557）改为 128 并注释，本件只是对齐既有口径，非新造豁免。

**发现（非阻断，交 architect 收尾处置）**
- F1 载体注释算术有误：`set.rb rb2, jump_target` 展开 3 条指令，read→目标实为 7 个取指间隔、实测需 96–111；注释「4 条指令 / 目标在第 80 cycle」会误导后人取 96（实测 96 FAIL），应改为「实测 ≥96、取 128」。
- F2 自审 F1 的 tick 追踪原始输出未落盘、无法核对；根因结论已由注入 + 二分独立证实，不依赖该段算术。
- F3 任务书验收「atomic 11/11」与现场 `level=all` 32/32 口径不一（11 为 `m20-testcases-060` 计数），文档级。
- F4 `run.sh` 的 chipyard KNOWN-RED 过滤按行匹配，遇输出粘连会误判（其 run2 曾假红）；本次未造成假绿，建议改按问题行逐条归因。

**判决：Accepted**（18 checks 全过、注入 FAIL / 还原回绿均由 reviewer 重跑；越界按上条接受，越界调整请 architect 终审）
