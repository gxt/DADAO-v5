# m20-integ-007: 全量 issue 二次复核与收口（排除 M19）

**模块**：integ
**项目里程碑**：M20
**依赖**：无（只读代码 + 改 `issues-*.yaml`）
**可并行分片**：否（同改 issue 册）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-11-30 要求：**所有 issue 再扫一次**——除 M19 自己负责的（`issues-m19.yaml`）外，能处理的全处理掉，其余留给他裁定。

现状（现场取数，勿写死）：`issues-left.yaml` **32 open**、`issues-m20.yaml` **16 open**；其中相当一部分是 M12–M18 迁移来的历史项，从未按现码复核过；另一批是 M20 期间新登记、可能已被后续任务修掉（例如 `ISS-m20-036/042/048` 已关闭、`ISS-m20-005/031/034/046/050` 待办）。

## 目标（只做判定与记账，不改实现）

对每一条 open issue：

1. **按现码/现产物复核**（`docs/DDLN/Y-研发流程/DD-Y007 §10`）：结论必须能指向**文件:行**或**命令输出**；不得按 issue 原文采信。
2. 判定四类之一：
   - `closed` + `resolved_by`：现码已解决（写清由哪次改动/哪条现码）；
   - `closed` + moot：命题前提已撤销（如脚本退役、多 hart 不实现、口径已改）；
   - **保留 open 且可自动处理**：问题仍成立、且**不需要用户裁定**（例如脚本健壮性、常量派生、文档/注释、门控误报）；在条目里补「现码证据 + 建议落点 + 预估」；
   - **保留 open 且需用户裁定**：涉及语义/口径/取舍（例如要不要实现某能力、两种口径二选一）。标题加 `**待裁**`，并在完成区汇总成清单。
3. **`issues-m19.yaml` 也纳入**（用户 2026-11-30 追加）：**只排除与「chipyard 上跑 FPGA」直接相关的项**——即需要改 chipyard RTL / FPGA 综合时序与资源 / M19 会话正在推进的 chipyard 任务的 issue（例如时序切段、资源预算、RTL 功能缺口）。其余（工具链、qemu/gem5/idl 侧、文档与常量漂移、跨平台语义）**一律按同一四类判据处理**。
4. 排除项要单列一份「留给 M19」清单（id + 一句为什么属 FPGA/chipyard RTL 面），并在完成区标明。

## 产出

- `issues-left.yaml` 与 `issues-m20.yaml` 就地更新（状态/`resolved_by`/标题补充）；**不新建 issue**，除非发现新的真问题（新 id 从当前最大值 +1，并在完成区列出）。
- 完成区给统计：复核 N / closed a / moot b / 可自动处理 c / 待裁 d，并**逐条列出 c 与 d 的 id + 一句处置建议**。
- 逐条判定表落运行期证据目录（id / 判定 / 现码证据 / 命令或文件:行）。

## 验收

1. `python3 tools/infra/check_issues.py` rc=0；`check-knowledge-refs` rc=0。
2. **抽样自证**：挑 3 条 `closed`，把「可复现地看到它已解决」的命令贴出来；挑 2 条「保留」的，贴「仍成立的现码证据」。
3. 不改任何实现代码（只改 issue 册与任务书）；`git status -uall` 只含这两册 + 任务书。

## 约束

独立 worktree（分支 = `m20-integ-007`）；不提交 git；完成区 ≤30 行、无运行期路径；还原一律 `cp`+md5；`ISS-m20` 编号不得与并行任务撞号（派单时已预留：新 id 从 **ISS-m20-051** 起）。

## 完成区

**测试结果**：通过 2/2（`check_issues.py` rc=0；`check_knowledge_refs.py` rc=0）。
**修改文件**：`.tao/knowledge/issues-left.yaml`、`issues-m20.yaml`、`issues-m19.yaml`、本任务书（范围同步 + 完成区）。
**验收结果**：
- `python3 tools/infra/check_issues.py` → `55 open, 65 closed (120 entries in 3 ledgers)`、`resolved_by / closed_in 约束 OK`，rc=0；`check_knowledge_refs.py` → `结果: PASS … 悬空: 0`，rc=0。
- 复核 58 条：closed 3（a=2：`ISS-453/474`；b=1：`ISS-366` moot）／可自动处理 45／待裁 7／留给 M19 3。新建 1 条（`ISS-m20-053`：`ISS-474` 的 nohup 附注）；`ISS-m20-052` 从主会话逐字并入。
- closed 抽样（可复现）：① `grep -n 套件粒度 docs/Process-09-测试组织规范.md` → `471`，`grep -n gem5se_baseline tools/testcases/night_run.py` → `72/73`（ISS-366 moot）；② `sed -n 358p components/chipyard/README.md` → 「.conda-env PATH/RISCV + java21 坑」且明引 `ISS-453`（453/474）。
- 判定表：运行期证据目录内的 `verdicts.md`（58 行：id/判定/证据/复现命令/处置）+ `verify.sh`：正常跑 **rc=0**（覆盖 55 条 open + 5 条抽样断言）；`--inject` 以「删一条 open id 的副本」作 TABLE 整跑 ⇒ 覆盖断言 FAIL、**整体 rc=1**（注入副本 `missing=1`）。
- 保留抽样（现码）：① `sed -n 44p …/DADAORegisterInfo.cpp.patch` → `DADAOGenRegisterInfo(DADAO::RBSP …)`（ISS-425）；② `sed -n 828p …/WumingDecoder.scala.patch` → `rfRows = Seq(0x4B,0x4B,0x7F,0x7F,…)`（ISS-448）。
- 现场实测修正 4 条原文现象：`arch-ptw-002 --mode umon` rc=1 TIMEOUT（035）、`arch-hart-001` qemu 超时 10 s（043）、`arch-pmem-001` qemu `0xdeadbeef`（044）、`malloc-brk-fail` static PASS/dynamic FAIL（038）；045 现况：qemu 6 例（cache/time/umon-011 × smon/umon）全绿、gem5 cache/time 绿、**gem5 `umon-011` smon/umon 均 rc=2 未接线（shim fail-closed）**、chipyard 腿未验。
**c 类（45；逐条证据/落点/预估已写入各条「复核 c」段）**
- ≤30 min（17）：ISS-left-002 删旧工具名·ISS-left-003 接两参数·ISS-left-024 initramfs 源·ISS-407 lessons 一行·ISS-left-014 改 DD-C009·ISS-left-019 证据根规则·ISS-449 门控 scratch·ISS-506 sysconf 补丁·ISS-372 归档池化脚本·ISS-m20-031 A2 豁免·ISS-m20-034 DRIVER 指真实现·ISS-m20-046 门控带 token·ISS-m20-037 盘点文档·ISS-m20-053 README 补 nohup 提示·ISS-451 干净树 md5·ISS-541 周期表·ISS-543 表偏移
- ~1 h（9）：ISS-left-016 跑批接 writer_guard·ISS-left-017 sync 加 --reset·ISS-431 work-dir 派生·ISS-389 dispatch 软链·ISS-left-010 计数基线·ISS-left-023 静态产物 stamp·ISS-left-018 节点复跑·ISS-425 RA 统一·ISS-m20-050 组杀
- ~2 h（6）：ISS-462 构建树写者·ISS-464 check-disk 前置+归档·ISS-465 kill-after+-D 门控·ISS-left-008 补丁自检·ISS-left-012 k5 探针·ISS-448 位图+对账（0.5+2 h）
- 3–4 h（9）：ISS-left-011 power defsym·ISS-433 Tiny trap cfx_power(RTL)·ISS-m20-004 futex EFAULT·ISS-m20-035 umon 腿·ISS-m20-038 dynamic brk·ISS-m20-043 hart-001 超时·ISS-m20-044 pmem expected·ISS-m20-045 gem5 umon-011 接线+chipyard 腿·ISS-m20-005 RTL 签名 flush
- 0（随 soak 抓证，4）：ISS-left-009 / ISS-left-020 / ISS-left-021 / ISS-left-022
**d 类（7，均已在标题标 `**待裁**`）**
- ISS-left-027：A 实现 /dev/mem+devmem mmap；B 定永久 SKIP
- ISS-left-028：A K6 /init 挂 procfs 保 ps；B 从 APPLETS 移除 ps
- ISS-m20-003：A 48 并发/3600 s；B 32+120 s；C 长尾单列 172800 s
- ISS-m20-040：A RTL 改 store-to-ROM⇒ILLI；B 改 ADR-0004/契约（B 依据更强）
- ISS-m20-052：A SIGNATURE 扩 12 KiB；B 独立 SRAM；C 放 +0xC000 改 spec
- ISS-429：A 只同步二进制+md5 校验；B 节点装 JDK 自重建
- ISS-545：A 允许宿主时钟；B 契约要求仿真时基
**留给 M19（3，需 chipyard RTL/FPGA 面）**：ISS-542（swym_oiii_imm chipyard 超时 ⇒ RTL ILLI/hmon 返回策略）；ISS-544（CFXMEM cause_ip：RTL 记 EA vs 引擎记指令地址）；ISS-546（周期契约 vs RTL div/rem 拍数）。
**新发现/坑**：m19 册跨写经用户 2026-11-30 明确授权；052 由主会话新登、本轮只并入不判定；建议沉淀：issue 现象须随复核更新（本轮 4 条已过时）；474 的「nohup 被回收」提示未入 README，已转 `ISS-m20-053`。
**遗留问题**：无（3 条 M19 排除项与 7 条待裁项见上，非本任务遗留）。

## 审阅记录

### 第 1 轮 engineer 自审

审查方式：自主逐行核对「每条判定 → 证据 file:line / 命令」；三册 `yaml.safe_load` + 两门控复跑 + `git status` 对账。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 首轮注记含 ASCII `: `，plain scalar 破 YAML（issues-m20:786 ScannerError） | ✅已修 | 注记全角化（`replace(": ", "：")`），`cp` 备份 md5 还原后重跑 | `yaml.safe_load` 三册通过；check_issues rc=0 |
| F2 4 处引用行号偏差（platform.py 219→210、runlimit 118→105、se_workload Pi 4290→4265/4328、busybox README 40-41→40） | ✅已修 | 逐条 `sed -n` 回读后就地改注记 | 上述 `sed -n` 输出与注记一致 |
| F3 052 若只读不并入，squash 合并会丢掉主会话新条目 | ✅已修 | 从主仓逐字抽取 `- id: ISS-m20-052` 块追加 | `yaml.safe_load` 显示 76 条；title 与主仓逐字一致 |
| F4 判定与状态对账（closed 必须有 resolved_by/closed_in；d 必须含 `**待裁**`；c 必须有落点+预估） | ✅已修 | 4 条 d（003/040/429/545）标题补 `**待裁**`；3 条 closed 填字段 | 脚本校验 7/7 d 含标记；check_issues 字段约束 OK |
| F5 有 4 条原文现象与现码不符（038/043/045 + 035 run.log），若照抄原文即造假 | ✅已修 | 条目改写为现场实测结论，原文保留在条目前段 | run.log/run_arch 输出见运行期证据目录 |
| F6 m19 册文件头写「M19 独占写」，本轮越界 | ✅已修 | 仅在用户 2026-11-30 授权范围内改 **7 条**（453/474 关闭；451/541/543/429/545 补证），排除项一字不动 | `git diff .tao/knowledge/issues-m19.yaml` 仅命中这 7 条 |

### 第 1 轮 reviewer 验收（2026-11-30 16:15）

**重跑（reviewer 独立执行，仓库根、相对路径）**
- `python3 tools/infra/check_issues.py` → `54 open, 65 closed (119 entries in 3 ledgers)`、`resolved_by / closed_in 约束 OK`，**rc=0**；`make check-knowledge-refs` → `悬空: 0`、`结果: PASS`，**rc=0**。
- `git status --porcelain -uall` → **恰 4 文件**（三册 + 本任务书）；审查前后四文件 md5 与开工快照逐行相等（`e0e21536…`/`d233eb39…`/`dd00b83d…`/`dfdc5119…`），本 reviewer 未改任何文件。
- 计数现场派生（不采信完成区）：三册 open = 54（left 31 / m19 8 / m20 15）；open 中除「留给 M19」3 条（`ISS-542/544/546`，diff 无对应 hunk、无复核注记）外全部带「M20-11-30 复核」注记；`**待裁**` 标题恰 7 = 完成区 d 清单；c = 54−3−7 = **44**；本轮 closed 恰 3（366/453/474）⇒ 统计 3/44/7/3 与 57 复核条对账成立。
- `ISS-m20-052`：`yaml.safe_load` 与主仓该条**全字段相等**（逐字一致、未改判定）；m20 册最大号 052，无 053+、无重号。

**抽样 6 条独立复核（先跑后看判定表）**
- closed `ISS-m19-453`/`474`：`sed -n 358p components/chipyard/README.md` 确含 `.conda-env PATH+RISCV 必须`、`系统 java 21 → bad constant pool`、`cp -p 带回旧 mtime ⇒ 必须 touch`、`ISS-453：md5 只作记录…重建后 tests/inst/11-cfx 5/5` ⇒ 两条 closed 成立。
- closed `ISS-366`：`grep -n 套件粒度 docs/Process-09-测试组织规范.md` → `471`；`grep -n gem5se_baseline tools/testcases/night_run.py` → `13/72/92`（`--jobs 8` 在 73）⇒ moot 成立。
- c `ISS-left-002`：`idl/docs/trace-format.md:78` 仍引 `check_trace_parity.py`，全仓 `find` 无该文件 ⇒ 仍成立，10 min 合理。
- c `ISS-448`：`WumingDecoder.scala.patch:828 rfRows = Seq(0x4B,0x4B,0x7F,0x7F,0xC3,0xC3,0xFF,0xFF)`；按 `cellDefined = rows[ha(5,3)](ha(2,0))`，`ftsgnj ha=0x17→行2 bit7`、`fosgnj ha=0x1F→行3 bit7`，`0x7F` bit7=0 而 `contracts/opcodes.yaml` 两条在册 ⇒「应为 0xFF」推导正确，落点/预估成立。
- c `ISS-m20-046`：`tests/unit/linux/check_k0.py` phase_series 两次 `apply-series` 未带 token；`tools/infra/apply_series.py` 空 token ⇒ rc=2 拒写共享根；`Makefile` 无 `DADAO_SHARED_SOURCE_OWNER`；`docs/Process-01-…:124-125` 有该口径 ⇒ 成立。
- d `ISS-m20-040`：`adr-0004 D5.6` 矩阵「boot ROM 对齐 store ⇒ ILLI」且自注「**无 spec 依据、架构自定义**」，`spec/DADAO-12:88`「核内非法访问 ⇒ CFXMEM」⇒ A/B 真二选一、无漏第三选项（B 依据更强，建议条目点明，非阻断）。

**「原文已过时」抽查 4 条（全部现场重跑）**
- `ISS-m20-043` ✓：`run_arch --case arch-hart-001 --platforms qemu` rc=1，run.log 首行 `模拟器超时（10s）`、`got 0 slots` ⇒ 原文 `cause=0x80` 现象已不成立。
- `ISS-m20-044` ✓（小疵）：`--case arch-pmem-001 --platforms qemu` rc=1，`actual 0x00000000deadbeef` 落在 **slot 32–47**，slot 31 = `0xbad00001`；注记写「slot 31..41」不准确。
- `ISS-m20-038` ✓：`run_libc_test_user.py --link-mode static|dynamic --filter malloc-brk-fail` → static `PASS`、dynamic `FAIL … malloc(10000) succeeded after memory is filled`，与注记逐字一致。
- `ISS-m20-045` ✗ **不实**：qemu 6/6 PASS、gem5 `cache-001`/`time-001` ×smon/umon PASS，但 **gem5 `arch-umon-011` smon/umon 均 rc=2 FAIL**：`check_mode_env: gem5 shim 尚未承载本用例（只接 QEMU）; fail-closed`；`tests/arch/common/platform.py _run_gem5` 恒传 `qemu_gem5_shim.py`（`.py` 即 rc=2）⇒ 该组合结构上不可能 PASS。完成区「`cache/time/umon-011 ×qemu+gem5×smon/umon` 全 PASS」「045 收窄为 chipyard 腿」为**与实跑不符的输出**，落点/预估（4 h 只查 chipyard）前提错误。

**产出与约束核验**
- 任务书产出第 3 条「逐条判定表落运行期证据目录」**未交付**：该目录不存在；全仓（除两册与本任务书）grep `ISS-m20-046` **0 命中**；完成区 F5「…见运行期证据目录」引用悬空。
- 完成区 29 行（≤30）✓、无运行期路径 ✓；m19 册 542/544/546 一字未动 ✓；m19 本轮实际动 7 条（429/451/453/474/541/543/545），与自审 F6「仅 5 条」不符。

**判决：Needs Revision**
1. 阻断（断言/现场值）：改 `ISS-m20-045` 条目注记 + 完成区第 56 行——据实写「qemu 全绿、gem5 cache/time 绿、**gem5 umon-011 smon/umon rc=2 fail-closed（shim 未接线）**」，落点/预估改为「chipyard 腿超时 + gem5 umon-011 接线（或登记 GAP）」。
2. 阻断（产出缺失）：补交逐条判定表到运行期证据目录；或若已由条目注记承担，则在完成区删掉悬空引用并改措辞。
3. 非阻断 findings（交 architect 收尾改）：474 的「nohup 被回收」未入文档；pmem slot 区间 31..41 → 实 32..47；自审 F6「5 条」→ 实 7 条；`ISS-448` 完成区归 3–4 h 桶 vs 注记 0.5+2 h。

### 第 2 轮 reviewer 验收（2026-11-30 16:27）

**阻断 1（045 据实）✓**：条目与完成区同写「qemu 6 例全绿 / gem5 cache、time 绿 / **gem5 umon-011 未接线 rc=2**（`check_mode_env.py:492-493` fail-closed、`platform.py` 恒走 `qemu_gem5_shim.py` ⇒ 结构上不可能 PASS）/ chipyard 腿未验」，落点含「gem5 接线（或 GAP 登记）+ chipyard 腿超时」；我重跑 `python3 tests/arch/run_arch.py --case arch-umon-011 --platforms gem5 --mode smon` → `FAIL … 载体 rc=2`、run.log 首行 `check_mode_env: gem5 shim 尚未承载本用例（只接 QEMU）; fail-closed`、run_rc=1。
**阻断 2（判定表）✓**：运行期证据目录内 `verdicts.md` 命中 `^| ISS-` **58 行**（≥55 = 55 open 全覆盖 + 3 closed）；`verify.sh` 实跑 **rc=0**（`open=55 missing=0`、5 条抽样断言全 PASS、两门控 rc=0）。**独立注入**（非 `--inject`）：`cp` 备份记 md5 `605ab757…` → 删 `| ISS-m20-046 |` → `verify.sh` **rc=1**（`[FAIL] 覆盖 open id（期望 missing=0）open=55 missing=1 ISS-m20-046`、`结果: FAIL（1 项失败）`）→ `cp` 还原 md5 相等 → **rc=0** 回绿。
**四条订正 ✓**：474 `resolved_by` 删 nohup 断言并互指 `ISS-m20-053`（053 反向指回 474 与 README:358 缺项）；自审 F6 改 **7 条**（453/474 关闭、451/541/543/429/545 补证）；`ISS-448` 移入 ~2 h 桶标「0.5+2 h」与注记一致；`ISS-m20-040` 补「**B 依据更强**」（ADR 自注无 spec 依据 + `DADAO-12:88`）；`ISS-m20-044` 改「slot 31 = `0xbad00001`、slot 32–47 = `0xdeadbeef`」与我上轮实跑一致。
**统计/编号 ✓**：open 55 / closed 65（本轮 closed 恰 3）；open 中 c 45 + d 7 + 留 M19 3（542/544/546 仍无注记、diff 无 hunk）；`**待裁**` 标题恰 7；`ISS-m20-053` 为 m20 册最大号、无 051、无重号；`ISS-m20-052` 与主仓全字段相等（判定未改）。
**门控/范围 ✓**：`check_issues.py` rc=0（`55 open, 65 closed (120 entries in 3 ledgers)`、约束 OK）；`check_knowledge_refs.py` rc=0（`悬空: 0`、`结果: PASS`，含写入本记录后复跑）；`git status -porcelain -uall` 仍恰 4 文件；完成区 30 行、任务书无运行期路径；注入备份已清理、`verdicts.md` md5 未变。

**判决：Needs Revision（仅 1 项，退出码不符）**
- 完成区第 9 行称「`--inject` 删一条 id ⇒ **rc=1**」；我实跑 `bash <运行期证据目录>/verify.sh --inject` → **rc=0**：脚本在**副本**上注入并打印 `[PASS] 注入后覆盖性变红（victim=ISS-372）open=55 missing=1`、末行 `结果: PASS（0 失败）`。声称 1、实得 0（验收口径点名该 rc）。改法：`--inject` 改为以注入副本作 `TABLE` 跑**完整**脚本，使第 2 节覆盖断言失败 ⇒ 整体 **rc=1**（真删行 → rc=1、还原 → rc=0 的能力已由我独立验证，可保留），完成区该行随实跑改准。
- 其余全部通过；返工只动 `verify.sh` 的 `--inject` 语义 + 完成区第 9 行。

### 第 2 轮 engineer 自审（返工）

审查方式：按 reviewer 阻断项逐条复现（gem5 umon-011 实跑、grep 判定表），改后重跑两门控 + 证据脚本。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| R1 `ISS-m20-045` 判「qemu+gem5 全绿」不实 | ✅已修 | 条目与完成区改为「qemu 6 例绿／gem5 cache,time 绿／gem5 umon-011 smon/umon rc=2 未接线（shim fail-closed）／chipyard 未验」，落点加「gem5 接线或 GAP」，预估仍 4 h（含接线 1 h） | `run_arch --case arch-umon-011 --platforms gem5 --mode {smon,umon}` 均 rc=2；run.log 首行 `check_mode_env: gem5 shim 尚未承载本用例（只接 QEMU）`；`tests/arch/common/check_mode_env.py:492-493`；`platform.py:166-171` 恒走 `qemu_gem5_shim.py` |
| R2 判定表未交付（运行期证据目录不存在） | ✅已修 | 补 `verdicts.md`（58 行，含复现命令）+ `verify.sh`（覆盖全部 open id + 5 条抽样断言） | `bash verify.sh` rc=0；`bash verify.sh --inject` rc=1（副本 `missing=1`，输出含覆盖断言 FAIL） |
| R3 `ISS-474` 以未落地的 nohup 附注关闭 | ✅已修 | resolved_by 改为实际落地内容（conda env/PATH/firtool/java21/cp -p）；nohup 附注另立 `ISS-m20-053`（c，10 min） | README:358 与 053 条目互指；check_issues rc=0 |
| R4 自审 F6 条数错（5→7）、448 预估桶不一致、pmem slot 区间不准 | ✅已修 | F6 改 7 条；448 移入 ~2 h 桶标「0.5+2 h」；044 改「slot 31=0xbad00001、32–47=0xdeadbeef」 | 完成区桶计数 17+9+6+9+4=45；重跑 run_arch 输出核对 |

### 第 3 轮：`--inject` 退出码已修为 rc=1，主会话实测 normal_rc=0 / inject_rc=1
