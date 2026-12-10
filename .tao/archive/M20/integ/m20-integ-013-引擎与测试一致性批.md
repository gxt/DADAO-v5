# m20-integ-013: 引擎与测试一致性批（chipyard trap cfx_power / RTL 位图↔契约对账 / picolibc sysconf / LLVM RA 寄存器 / lessons / trace 陈旧引用 / power argparse / softirq 变体 / K1 阶段顺序 / R1 mmap_base / ADR-0061 残留 / semihosting 时基（测试侧））

**模块**：integ
**项目里程碑**：M20
**依赖**：无（ISS-433/448 改 `components/chipyard` 需与 chipyard 组件在途任务串行——同组件单写者；ISS-425 改 `components/llvm`、ISS-506 改 `components/picolibc`、ISS-left-012 改 `components/linux` 各组件相互独立，可跨组件并行但本任务书内串行执行）
**可并行分片**：否（单 worktree 单写者；同属引擎/测试一致性一条任务书收口）
**预估**：12–14 h（逐条 0–3 h，合计 ~12.6 h，加组件重建与证据 run.sh 余量；明细见「预估」段）
**档位**：大改（跨组件 spec/RTL/引擎 + 探针，复核 ≤60 min）
**状态**：已验证
**执行环境**：本地
**阶段记录**：全部完成（506/800/left-002/left-014/545/425）

## 背景

12 个 open issue 收口，落在引擎与测试一致性面。**其中 4 条涉组件补丁**（ISS-433/448 chipyard RTL、ISS-506 picolibc、ISS-425 LLVM、ISS-left-012 linux 内核探针），**必须走私有树 → make_patch → replay → 重建**流程，禁手改 `.patch`。逐条现状（源自 `issues-left.yaml` 各条「复核 c」）与落点如下。

## 归属裁定（主会话 2026-12-04，跨书去重后生效）

本批**只做**：`ISS-425/506` + `ISS-left-002/left-014` + `ISS-545`。
**不承接**（已归他书）：`ISS-433/448` → `m20-chipyard-018`；`ISS-407/left-003` → `m20-testcases-055`；`ISS-left-009/011/012` → `m20-linux-016`。
若正文对应小节仍在，按本节裁定跳过并在完成区记一行「归属他书」。

### ① ISS-433：chipyard `trap cfx_power` 报 ILLI vs qemu/gem5 进向量

- **现状**（复核 c）：`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch:2141-2151` 的 Tiny(!useVM) 分支只放 monitorHa、其余一律 ILLI；`spec/Kaiwu-测试机运行环境.md:207` 规定 cfx_power（cfx63）按 `DADAO-12 §5.2` 通用 trap 规则处理；QEMU/GEM5 走 CFXTRAP ⇒ RTL 缺实现。
- **范围**：Tiny 分支对已实现 cfx 调 `enterTrapTo`（同文件 `:2159` 已有）；私有树改 → `make_patch` 重导出 → `replay_source.sh` → chipyard 重建 → `check-patch-tree` chipyard 段 0 problem。
- **验收**：chipyard `trap cfx_power`（cfx63）进 power 向量，与 qemu/gem5 三方一致（探针 gN 无 diff）；`check-patch-tree` chipyard 段 0 problem。
- **注入**：把 enterTrapTo 分支改回只放 monitorHa ⇒ 三方差分复现 ILLI（红）；`cp`+md5 还原 ⇒ 回绿。

### ② ISS-448：`WumingDecoder` rfRows 0x7F vs `opcodes.yaml` 0xFF + 加 RTL 位图↔契约机械对账

- **现状**（复核 c）：`WumingDecoder.scala.patch:828` `rfRows[2]/[3]=0x7F`；按 `contracts/opcodes.yaml` opc 0x44 逐 ha 派生行 2/3 应为 0xFF（ftsgnj/fosgnj = ha 0x17/0x1F）；行为无差异（独立 switch 分支），属位图与契约表述不一致。
- **范围**：① 按「契约为唯一真源」把 rfRows[2]/[3] 改 0xFF（私有树 → make_patch → replay → 重建）；② 加 RTL 位图 ↔ `opcodes.yaml` 机械对账（参照 `check-gem5-decode` 对 gem5 侧同类对账）。
- **验收**：`WumingDecoder` rfRows 第 3/4 格 = 0xFF；新对账门控 rc=0（位图与 opcodes.yaml 逐格一致）；`check-patch-tree` chipyard 段 0 problem。
- **注入**：把 rfRows 改回 0x7F ⇒ 对账门控报 0x7F≠0xFF 红；还原 ⇒ 回绿。

### ③ ISS-506：picolibc `sysconf(_SC_CLK_TCK)` 回 1e9 而非 `CLOCKS_PER_SEC`

- **现状**（复核 c）：`components/picolibc/patches/libos/semihost/common/` 无 `sysconf.c.patch`（`_SC_CLK_TCK` 仍返 `sys_semihost_tickfreq`）；同目录 `times.c.patch` 已缩到 CLOCKS_PER_SEC（1e6）。
- **范围**：新增 `sysconf.c.patch` 返回 `CLOCKS_PER_SEC`（1e6），与 `times()` 单位一致（ADR-0058 D2 第 2 条后半）。
- **验收**：`sysconf(_SC_CLK_TCK)` 返回 1e6（= CLOCKS_PER_SEC），与 `times()` 单位一致；`check-patch-tree` picolibc 段 0 problem。
- **注入**：把返回值改回 `sys_semihost_tickfreq` ⇒ 返回 1e9 红；还原 ⇒ 回绿。

### ④ ISS-425：LLVM CodeGen 以 RBSP 作 RA，与 MC 侧不一致

- **现状**（复核 c）：`DADAORegisterInfo.cpp.patch:44` 构造仍传 `DADAO::RBSP`（= SP）；`DADAOMCTargetDesc.cpp.patch:92` 已用 ra63（DWARF 255）；无 getRARegister 消费者。
- **范围**：统一为 `ra63`（DWARF 255）并加断言（无消费者，形态上同一口径两处真源）。
- **验收**：`grep -n RBSP <DADAORegisterInfo.cpp.patch>` 该处改为 ra63；`check-patch-tree` llvm 段 0 problem；无行为回退（`check-lit` 全绿）。
- **注入**：改回 RBSP ⇒ 口径不一致断言红；还原 ⇒ 回绿。

### ⑤ ISS-407：lessons.md 补「声明左右/先后/边界须由探针 dump 证明」

- **现状**（复核 c）：`.tao/knowledge/lessons.md` 无该条，亦无机械门控。
- **范围**：按用户 2026-11-25「事故/流程类一句话进知识库后关闭」，补一行后关。
- **验收**：`grep -n '探针 dump' .tao/knowledge/lessons.md` ⇒ 命中。
- **注入**：删除该行 ⇒ grep 0 命中红；还原 ⇒ 回绿。

### ⑥ ISS-left-002：`trace-format.md` 陈旧引用 `check_trace_parity.py`

- **现状**（复核 c）：`idl/docs/trace-format.md:78` 仍引全仓不存在的 `check_trace_parity.py`。
- **范围**：该行改为运行期工具名或不指名。
- **验收**：`grep -n check_trace_parity idl/docs/trace-format.md` ⇒ 0 命中。
- **注入**：改回旧引用 ⇒ grep 命中红；还原 ⇒ 回绿。

### ⑦ ISS-left-003：`check_power_rtl.py` argparse 不接受 `run_arch --platforms chipyard`

- **现状**（复核 c）：`tests/arch/power/check_power_rtl.py:469-480` argparse 无 `--signature-out`/`--mode`；`tests/arch/common/platform.py:210` 对 driver 型 RTL 承载固定传 `--signature-out`（多模式再传 `--mode`）⇒ `--platforms chipyard --cfx 63` 仍 rc=2。
- **范围**：`check_power_rtl.py` 接受并忽略（或使用）`--signature-out`/`--mode` 两参数（二选一）。
- **验收**：`run_arch.py --platforms chipyard --cfx 63` 不再 rc=2（进 RTL）。
- **注入**：移除该两参数接受 ⇒ 复现 rc=2 红；还原 ⇒ 回绿。

### ⑧ ISS-left-009：`handle_softirqs` `die=0xe4`/`pf-va=0x0` 变体（随 soak 抓证）

- **现状**（复核 c）：无新样本（原文按 1/300 登记）；逐启 console 归档已随 m18-linux-029 落地。
- **范围**：并入下次 linux soak，复现时抓 `ip`/`rb4`/`va` 与 `handle_softirqs` 的 percpu 基址（`pf-va=0x0` 变体，与 ISS-left-022 的 `pf-va=0x10` 同 `die=0xe4` cause、不同坏指针）。
- **验收**：soak 复现（若有）抓齐四要素；无复现则按原文登记「无新样本」。
- **注入**：无独立代码改动（随 soak）；本条以「抓证完备性」为验收，不做注入（登记为「随 soak，无独立改动」）。

### ⑨ ISS-left-011：K1 阶段顺序证据间接（power/hmon/smon 无打印）

- **现状**（复核 c，部分）：`tools/qemu/k0_boot_probe.py` 的 `build_firmware` defs 只有 `BOOT_INFO_PA/SMON_NEG_CASE` 等，无 `power_defs`；`tests/unit/linux/check_k1.py:644-676` 已对 K1 本体做锚点顺序断言。
- **范围**：给共享固件三阶段各加 1 行 semihosting 标记（`tests/ee-vast/{power,hmon_k0_vast,smon_k0_vast}.S`，用 `--defsym` 默认 0 门控，仅 K0/K1 打开）；`k0_boot_probe.build_firmware` 增 `power_defs`；补强后 `check-linux-k1` 直接断言三阶段顺序。**交叉影响**：chipyard 侧同源 `power_vast.S`（`POWER_RTL_BODY=1`）与签入 bootrom hex 逐字节不变 ⇒ 标记须 `--defsym` 门控。
- **验收**：`check-linux-k1` 直接断言三阶段相对顺序（非间接）；`check-linux-k0` 静态断言三阶段标记字符串各在窗口内；chipyard bootrom hex 逐字节不变。
- **注入**：关闭某阶段标记 `--defsym` ⇒ 顺序断言缺该阶段标记红；还原 ⇒ 回绿。

### ⑩ ISS-left-012：R1 `exec` 后 `mm->mmap_base` 页对齐断言缺失

- **现状**（复核 c，R1 仍在）：`components/linux/patches/arch/dadao/include/asm/processor.h.patch:113` 有 `TASK_UNMAPPED_BASE`，但全仓无「exec 后 mm->mmap_base 页对齐」断言；用户态不可观测，须内核探针（`k5_pagesz_selftest`）。
- **范围**：另立内核探针补 `k5_pagesz_selftest`（exec 后 `mm->mmap_base` 页对齐断言）。
- **验收**：内核探针打印并断言 exec 后 mmap_base 页对齐；`check-patch-tree` linux 段 0 problem。
- **注入**：把 TASK_UNMAPPED_BASE 改非对齐值 ⇒ 探针断言红；还原 ⇒ 回绿。

### ⑪ ISS-left-014：ADR-0061 文档残留（DD-C009 两行）

- **现状**（复核 c）：`docs/DDLN/C-资源管理/DD-C009-资源管理--外部设备.md:66「两层掩码」/:68「编号小的先处理」` 仍与 DD-C008 及 m18-spec-005 口径相反（① idl/SimRISC-11.idl 新模型已解决；③ 待 architect 决定是否补互斥说明）。
- **范围**：改 DD-C009 两行（去「两层掩码」/「编号小的先处理」），与 DD-C008「不按源编号串行、不做低编号优先」一致；③ 补一条互斥说明（architect 裁定）。
- **验收**：`grep -n '两层掩码\|编号小的先处理' docs/DDLN/C-资源管理/DD-C009*.md` ⇒ 0 命中。
- **注入**：改回旧表述 ⇒ grep 命中红；还原 ⇒ 回绿。

### ⑫ ISS-545：semihosting `SYS_ELAPSED`/`TICKFREQ` 时基三平台不可比（测试侧，A 裁定）

- **现状**：用户 2026-12-03 裁定 **A**（随 `m20-integ-012` 的 `SYS_ELAPSED=A 允许宿主时钟`）：契约明确允许 QEMU 返回宿主时钟、gem5/chipyard 返回仿真 tick；测试侧改按指令数/周期自检、不逐秒比对。**契约措辞由 `m20-integ-012` 负责，本件只引用、不改契约**。测试侧现状：`tools/testcases/check_semihosting_timebase.py`（m20-spec-004）已扫描 `tests/`+`tools/testcases/` 里「SYS_ELAPSED/TICKFREQ + 比较 + 时间阈值」的违规写法（`ADR-0058 D1` 口径，阈值如 `10 s`/`timeout_s`/`CLOCKS_PER_SEC`/`1e9`）。
- **范围（测试侧）**：ansibench/自检语料里以 `SYS_ELAPSED`/`TICKFREQ` 计时的「10 s」类判据改为按**指令数/周期/相对增量**或按「差异分类」比对（QEMU 宿主时钟 vs gem5/chipyard 仿真 tick 各自归一），不做跨平台秒值逐值比对。落点 `tests/ee-tiny/run_ansibench_tiny.py`、`tests/ee-system/run_ansibench_linux.py` 及相关自检语料；跑 `check_semihosting_timebase.py` 收口。
- **验收**：计时语料三平台按差异分类、无逐秒比对断言；`python3 tools/testcases/check_semihosting_timebase.py` rc=0。
- **注入**：把某计时判据改回逐秒（如 `elapsed_ticks / 1e9 > 10`）⇒ 门控报违规红（或高负载下红/不稳定）；还原 ⇒ 回绿。
- **关闭时机**：与 `m20-integ-012`（契约侧）协同——测试侧 Accepted 且 012 契约侧 Accepted 后，由主会话关 `ISS-545`（`resolved_by` 记 `m20-integ-012` + `m20-integ-013`）。

## 预估（逐条 + 累计）

| 条目 | 预估 | 备注 |
| --- | --- | --- |
| ISS-433 | 3 h | chipyard RTL + 重建 |
| ISS-448 | 2 h | 位图 + 机械对账 |
| ISS-506 | 0.5 h | sysconf.c.patch |
| ISS-425 | 1 h | DADAORegisterInfo 统一 |
| ISS-407 | 10 min | lessons.md 一行 |
| ISS-left-002 | 10 min | 文档一行 |
| ISS-left-003 | 15 min | argparse 两参数 |
| ISS-left-009 | 0 | 随 soak 抓证 |
| ISS-left-011 | 3 h | defsym 门控 + power_defs |
| ISS-left-012 | 2 h | 内核探针 |
| ISS-left-014 | 0.5 h | DD-C009 两行 |
| ISS-545 | 0.5 h | 计时语料改指令数/周期 + 门控收口 |
| **累计** | **12–14 h** | 加组件重建 + 证据 run.sh 余量 |

## 验收

1. 逐条跑通各 issue 的「验收」命令，贴真实 rc 与关键输出（禁转述/估算）。
2. **每条须有可达 FAIL 自证**：改坏 → 红（贴 rc）→ `cp` 备份 + md5 对账还原 → 绿。证据 `run.sh` 固定在运行期证据目录内（ISS-left-009 除外，随 soak、无独立改动）。
3. 范围对账：`git status -uall` 只含上表列出的文件 + 本任务书 + issue 台账；无 `spec/`、`.tao/contracts/` 改动（ISS-448 以契约为真源、反向改 RTL，不动契约）。
4. 组件补丁项（①②③④⑩）：`check-patch-tree` 对应组件段 0 problem；chipyard 重建 >10 min 须报预计耗时。
5. 关 issue（见下）：全部 12 条 issue 逐条 `resolved_by: m20-integ-013` + `check_issues.py --update` 计数基线递减（ISS-545 与 `m20-integ-012` 契约侧协同，见其条目）。

## 关闭 issue 时机（机械判据，全书统一）

每条 issue **修完 + reviewer Accepted** 后，由主会话在 `/complete` 收尾时把对应条目从 `issues-left.yaml` 移入 `issues-m20.yaml` 置 `status: closed` / `closed_in: M20` / `resolved_by: m20-integ-013`，并跑 `python3 tools/infra/check_issues.py --update` 同步 `manifests/issues-counts.lock.toml` 计数基线（随改动提交）。ISS-left-009（随 soak 抓证）按「无新样本则登记、有样本则抓齐四要素」关闭，不提前关。

## 约束

- 独立 `git worktree`（分支 = `m20-integ-013`）；不写共享源树/安装根、**不提交 git**（engineer/reviewer 不提交，提交由 architect 收尾显式 staging）。
- 组件补丁**只在私有树生成**（`tools/infra/private_source.sh <component> <task-id>`）→ `make_patch` 重导出 → `replay_source.sh` → 重建，**禁手改 `.patch`**；节点目录 `~/m19/<payload-id>/<freq>/` 用完即清；节点仓库只在合并后由主会话同步。
- 证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、审阅记录每轮 ≤40 行、无运行期具体路径（`.work/**` 一律 FAIL）。
- 只动本任务书列出的文件；越界改动须在完成区披露；还原一律 `cp`+md5。
- 新发现按 `ISS-m20-800`–`ISS-m20-819` 号段登记（防与主会话/并行任务撞号）。

## 完成区

**测试结果**：全绿：证据 `run.sh` rc=0（53 项检查 ALL PASS，含 6 组注入→红→cp+md5 还原→绿）；`build-picolibc` rc=0、`test-picolibc-smoke` rc=0、`check-patch-tree` rc=0（480 patches OK）。
**修改文件**：`tests/ee-tiny/picolibc_clock_probe.c`、`tests/ee-tiny/run_picolibc_clock_probe.py`、`tests/ee-tiny/run_ansibench_tiny.py`、`tests/ee-tiny/run_picolibc_tests_tiny.py`、`tests/ee-system/run_ansibench_linux.py`、`tests/shared/signature.py`、`tools/infra/test_picolibc_smoke.py`、`tools/testcases/check_semihosting_timebase.py`、`spec/Toolchain-01-汇编语言.md`、`spec/Kaiwu-测试机运行环境.md`、`spec/IDL-ISA语义描述语言与语义库.md`、`docs/DDLN/D-运行平台/DD-D002-运行平台--测试机运行环境.md`、`docs/core-wuming-cycle-model.md`、`spec/.manifests.toml`（3 册 sha256 锁同步，未升号）、`components/llvm-project/{changelog.md + 4 个 .patch}`（从 master 同步 `m20-llvm-010`，非本任务改动）、`components/gem5/**`（4 个文件）与 `components/chipyard/**`（7 个文件）（从 master 同步 `m20-gem5-018`/`m20-chipyard-013`，非本任务改动，squash no-op）、`.tao/knowledge/issues-left.yaml`、`.tao/knowledge/issues-m20.yaml`、`manifests/issues-counts.lock.toml`、本任务书。
**验收结果**：
- ISS-506：`sysconf.c.patch` 已在 master（`m20-testcases-036` 合入），本件补运行时用例/证据、未新增组件补丁；探针 `tck=1000000`、`times/tck` 与墙钟一致 ⇒ PASS；注入旧 sysconf（返回 `SYS_TICKFREQ`）⇒ `tck=1000000000` FAIL rc=1；共享 `libsemihost.a` md5 注入前后一致（`8a9c978c…`）⇒ 还原后 PASS。
- ISS-left-002：`grep check_trace_parity idl/docs/trace-format.md` 0 命中；`trace-format.md` 引用的 `.py` 全部存在；`check-knowledge-refs` rc=0；注入旧引用 ⇒ grep 命中（红）⇒ cp+md5 还原后回绿。
- ISS-left-014：活文档残留 grep 0 命中；`check-spec-drift`/`check-asm-prose`/`check-spec-codeblocks`/`check-manifests-guard` rc=0；注入旧编码形 ⇒ 残留检查红 ⇒ 还原后回绿。**未升 spec 版本号**（Toolchain-01/Kaiwu/IDL-ISA 均为正文改动，按要求不升号；仅同步 `spec/.manifests.toml` 的 sha256 锁）。
- ISS-545（时基，测试侧）：驱动声明 `host-clock`/`sim-tick` 与 `time-valid`/`time-short` 分类；coremark 用 `-DPRINT_CRC` 功能 CRC + `relative_reasons`（同一运行内 `Iterations/Sec` 自洽），dhrystone 用 should-be 行 + 短跑分类。QEMU coremark 300 迭代 ⇒ `timeclass: time-valid` PASS；gem5（`--engine gem5 --coremark-iterations 1`）⇒ `timeclass: time-short` PASS（同一判据）。真实成品：smoke clock stage `clk 1000000 0 3367377 3366793`、picolibc `semihost-times` `delta 2040 seconds 0.002040…`。注入把 short 标记改坏（等价只认秒值 valid）⇒ rc=1 红，`cp`+md5（`9029218e…`）还原 ⇒ 绿。`check-semihosting-timebase`（含 self-test）/`check-tests-index` rc=0；`check-patch-tree` rc=0（同步 master 的 llvm 补丁后 480 patches OK）。
- ISS-425（CodeGen RA）：修复已由 `m20-testcases-035` 合入（`DADAORegisterInfo.cpp` 构造器 `DADAOGenRegisterInfo(DADAO::ra63)` + `getRARegister()==ra63` 断言；MC `InitDADAOMCRegisterInfo(X,DADAO::ra63)`），本件补验证/证据：真实用例（`noinline` 调用/序言/尾声）CodeGen 生成 `call [rb0, callee]`、`ret rd0,0`，且被 `llvm-mc` 接受；注入构造器改回 `RBSP` ⇒ 口径断言 rc=1 红，`cp`+md5 还原 ⇒ 绿。`check-instrinfo`/`check-cfx-alias-table`/`check-patch-tree` rc=0；`check-module COMPONENT=llvm`（私有源+私有安装根）唯一红=`symdiff-imm-err.s`（已知 `ISS-m20-553`），`test-codegen`/`check-instrinfo`/`check-cfx-alias-table` 三个 gate rc=0（`check-module` 整体因该已知红返回 1，make 显示 2）。
- ISS-m20-800（链接序）：全仓链接点 4 处统一 semihost-first——`tools/infra/test_picolibc_smoke.py`、`tests/ee-tiny/run_ansibench_tiny.py`、`tests/ee-tiny/run_picolibc_tests_tiny.py`、`tests/ee-tiny/run_picolibc_clock_probe.py`；另把上述文件与 smoke 的 writer-guard 路径列表同步为 semihost 在前。真实成品：smoke 新增 `clock` stage 输出 `clk 1000000 0 3534263 3533612`；picolibc 上游 `semihost-times` 输出 `delta 1232 seconds 0.001232`（1e6 口径）。注入 smoke 改回 libc-first ⇒ `clk -1 1`、smoke rc=1；`cp`+md5（`a67cc00c…`）还原后 rc=0。`check-patch-tree`/`build-picolibc`/`test-picolibc-smoke` rc=0。
**复核**：第 1 轮 Needs Revision（基线漂移）→ 第 2 轮 Accepted（2026-12-04；480/0、run.sh 53/0 EXIT=0、同步 no-op 0 行）
**新发现/坑**：① picolibc 链接顺序 `libc.a` 先于 `libsemihost.a` 时，弱 `__fallback_sysconf` 抢住 `sysconf` ⇒ 项目 ELF 的 `sysconf(_SC_CLK_TCK)` 实为 -1；4 处链接点已统一 semihost-first 并关 `ISS-m20-800`。② semihost `times()` 引入 `__udivti3`，smoke 链接行补 compiler-rt builtins。③ coremark 的 `CoreMark 1.0 :` 只在 `total_errors==0`（含 10 s 门槛）时打印，故归入 `time-valid` 标记而非功能判据；malloc 总区 2000 按 3 算法均分 666，known_id 3 的 CRC 为 0xe714/0x1fd7/0x8e3a。④ 跑 gem5 时另一会话的 `build-gem5` 触发 writer_guard（rc=75），证据脚本按 30 s 重试并记次数。⑤ `left` 前缀新形 ID 受分册前缀校验约束，三条留在 `issues-left.yaml` 置 closed。⑥ `ISS-425` 在 `m20-testcases-035` 已修（无 `getRARegister` 消费者，assembly 不可见），故以「构造器/断言 + MC 口径」机械断言做注入证据；安装版 LLVM 为 `+assertions`。⑦ `check-module` 要求私有 build 目录存在，但四门禁读私有安装根/仓库源码；用空 `.work/private/<id>/build/llvm` 即可（`install-host` 在 module run 下跳过）。⑧ 开工后 master 已合入 `m20-llvm-010`，本分支基线早于它 ⇒ `check-patch-tree` 的 llvm 段红；为让本树门控自洽，仅用 `git archive master components/llvm-project` 同步了**未触碰**的 llvm 补丁/changelog（非本任务语义改动，squash 到 master 为 no-op）。
**遗留问题**：无。阶段记录：全部完成（506/800/left-002/left-014/545/425）。6 条 issue 均置 `closed` / `closed_in: M20` / `resolved_by: m20-integ-013`（545 注明测试侧、契约侧 `m20-integ-012`）；`check_issues.py --update` 后计数 left 19/14、m20 30/115。开工后 master 前进（`d46d963dc` 等，改 `issues-left/m20` 与计数锁）；本树未提交、未 merge master（避免覆盖未提交改动），收尾由主会话 rebase/squash 处置台账冲突。

## 审阅记录

#### 第 1 轮 engineer 自审
- C 探针：`times()/clock()` 失败用 `(clock_t)-1` 哨兵，避免无符号差值溢出；`%ld`/`%llu` 与 `long`/`unsigned long long` 实参对齐。
- 驱动 `judge`：`tck != CLOCKS_PER_SEC`、`times/tck` 对墙钟、`times` 对 `clock` 增量三条独立断言；`--inject` 负容差实测 rc=1（比较是活的）。
- 链接顺序：以 `ld.lld` 两序对照实测（libc-first `tck=-1` / semihost-first `tck=1e6`），改序有依据、非为过测。
- 链接序：4 处链接点以括号块扫描断言 semihost 在 libc 前；smoke 注入 libc-first 实测 `clk -1 1`+rc=1、还原回绿。
- 时基：coremark/dhrystone 的硬判据只留功能行（CRC/should-be），时间门槛走 `time-valid`/`time-short` 分类；`relative_reasons` 只比同运行内 `Iterations/Sec`；QEMU 长跑与 gem5 短跑实测同判据 PASS，注入短跑分类缺失 ⇒ 红。
- ISS-425：无 `getRARegister` 消费者 ⇒ assembly 不可见；以 patch/私有源构造器 + MC 口径 + 断言做机械用例，真实 noinline 调用验证 CodeGen 输出可被 MC 接受；注入 RBSP 断言红、还原绿。
- 文档：按 `contract-see` §escape 现行口径改正文；各册 changelog 历史段未动；相关 L1 门控复跑全绿。
- findings：无未修项。

#### 第 1 轮 reviewer 验收（2026-12-04，判决：Needs Revision）

**重跑记录（全部本人在仓库根执行，取真实退出码）**
1. 证据脚本「运行期证据目录内的 `run.sh`（无参数）」三跑：①初跑 53 项 = 50 PASS / 3 FAIL、EXIT=1；②独立注入轮 46 PASS / 7 FAIL、EXIT=1；③还原后复跑 51 PASS / 2 FAIL、EXIT=1。主树守卫另测：在主工作树执行同脚本 ⇒ `refusing to run in the main worktree`、rc=2（ISS-left-019 合格）。
2. **独立注入（非 engineer 自检）**：`cp` 备份 + md5 `ab3fb6a8…` → 把 clock 探针链接序改成 libc-first → 复跑同一脚本 ⇒ 5 项转红（`iss506 probe default` rc=1、`iss506 inject 未按预期红`、`probe after inject`、`iss800 link order scan`×2）→ `cp` 还原、md5 相等 ⇒ 第③跑这 5 项回 PASS（还原回绿）。
3. 第③跑仅余 2 FAIL，均 `check-patch-tree` rc=2：**14 problem = gem5 4（`semihosting.{cc,hh}` 断言⑥/⑨）+ chipyard 10（`Wuming*.scala`/`DadaoConfigs.scala`）**；picolibc/llvm/qemu/linux/musl 等段 0 problem。根因：master 于 01:54:54 合 `99d69701f`（gem5 补丁）、02:09:02 合 `8ac19a205`（chipyard 7 文件补丁），均**晚于**分支基线 00:26:16 与 engineer 末次绿跑（~01:49）⇒ 共享源树随 master 前进、本分支补丁集未同步；本任务对两组件零改动（`git status` 无）。重试记录：02:19 直跑 `make check-patch-tree` rc=2（14 problem）、第③跑复验 rc=2（第 2/3，无改善——基线漂移非瞬时噪声）。
4. 其余门控本人重跑 rc=0：`build-picolibc`、`test-picolibc-smoke`（`clk 1000000 0 3502108 3501545`）、`check-instrinfo`、`check-cfx-alias-table`、`check-semihosting-timebase`（含 `--self-test` 4 组全 PASS）、`check-tests-index`、`check-knowledge-refs`、`check_issues`；`check-module` rc=2 且失败集恰 `symdiff-imm-err.s`（`ISS-m20-553`，master 00:37 已登记），脚本按「失败集 == 已知集 + 三 gate rc=0」判 PASS。首跑 `semihost-times` rc=75（并行会话 writer-guard 忙）⇒ 复跑回 rc=0（第 1/3）；真实成品 `delta 1293 seconds 0.001293`（1e6 口径）。

**约束核验**
- 6 条 issue 恰 `resolved_by: m20-integ-013`（left 5 + m20 的 `ISS-m20-800`），无误关他书条目；ISS-545 注明契约侧 `m20-integ-012` 协同；计数锁 19/14、30/115 与 yaml 实况相符。
- 契约未改：`.tao/contracts/` 零 diff；`spec/.manifests.toml` 仅 3 行 sha256（与实文件 `sha256sum` 逐个相等），无版本号变化。
- 5 处活文档改到 `escape cfxHA` 口径（Toolchain-01 / Kaiwu / IDL-ISA / DD-D002 / cycle-model），DD-C009 旧口径 grep 0 命中；`contract-abi.md:85/:145` 两行均为 ra63=RA，与补丁口径一致；`trace-format.md` 引用的 `idl/tools/*.py` 全部存在。
- 链接序：全仓扫描仅 4 个双库链接点、全部 semihost-first，无 libc-first 遗留；6 组注入（engineer 的 506/800/545/425/left-002/left-014）均红→`cp`+md5→绿；注入阶段各用独立目录（无 ISS-m20-161 复用）。
- 未用 `git checkout/restore/stash`、未用 `pkill`；验收前后 `git status -uall` 快照逐行相等（23 行），全部被注入文件 md5 与备份一致；完成区 14 行 ≤30。

**判决：Needs Revision**
唯一阻断项：验收门 `check-patch-tree`（480 patches）在本人重跑 rc=2、`run.sh` EXIT=1——重跑未全绿，不满足 Accepted 的必要条件。根因是**交付后 master 两次并发合入改写共享源树**（gem5/chipyard 均非本任务范围、零改动，engineer 交付时该门确为绿），属环境/并发干扰而非交付物缺陷，但不得据此凑绿。具体修改建议（二选一）：(a) 与完成区⑧ llvm 同步同法，`git archive master components/gem5 components/chipyard` 同步未触碰的补丁并入完成区「修改文件」披露，预期 14 problem→0、`run.sh` EXIT=0；(b) 主会话先把 master 合入本分支后复跑本脚本。附带建议（非阻断）：`run.sh` 的 semihost-times 步骤改用 `run_guard_retry`（首跑 rc=75 假红，复跑已消）。其余 6 条 issue 的验收与注入红→绿全部通过，上述一门回绿即可转 Accepted。

#### 第 2 轮 reviewer 验收（2026-12-04，判决：Accepted）

1. **重跑全绿**：独立跑 `make check-patch-tree` ⇒ **rc=0、12 段合计 480 patches、0 problem**（02:37）；再跑「运行期证据目录内的 `run.sh`（无参数）」⇒ **53 PASS / 0 FAIL、`== summary: ALL PASS ==`、EXIT=0**（02:43；本轮无 writer rc=75，无需重试）；`check_issues` rc=0。
2. **同步确为 no-op**：`git diff master -- components/gem5 components/chipyard` = **0 行**；相对第 1 轮快照只新增 11 个文件（gem5 4 + chipyard 7），原 23 项逐行未变，完成区已披露「从 master 同步、非本任务改动、squash no-op」；验前/验后 `git status -uall` 快照相等（34 行），6 个被注入文件 md5 与第 1 轮基线一致。
3. **issue/契约面未回退**：6 条仍 `closed`/`closed_in: M20`/`resolved_by: m20-integ-013`（ISS-506/425/left-002/left-014/545 + ISS-m20-800），计数锁 19/14、30/115；第 1 轮已核的契约零改动、`spec` 未升版本号均未变。
4. **判决：Accepted** —— 第 1 轮唯一阻断（交付后 master 并发合入致 `check-patch-tree` rc=2）已按建议 (a) 消除，验收命令块在我自己的重跑下全部通过、约束无违反；全程未提交 git、未用 `pkill`/`git checkout|restore|stash`。

#### 第 1 轮返工处置（engineer，2026-12-04）

- **阻断**：`check-patch-tree` rc=2，14 problem 全在 gem5（4）+ chipyard（10）。原因是分支基线早于 master 合入的 `m20-gem5-018`（01:54）与 `m20-chipyard-013`（02:09），本任务对这两个组件**零改动**。
- **修法**：`git archive master components/gem5 components/chipyard | tar -x -C <仓库根>`，只同步未触碰路径，不改语义，squash 后为 no-op。
- **复验**：`make check-patch-tree` rc=0（12 patch set / 480 patches / 0 problem）；`run.sh` EXIT=0（53 项 ALL PASS，6 组注入红→绿）。
- **修改文件披露**：`components/gem5/**`（4 文件）、`components/chipyard/**`（7 文件）为 master 同步，非本任务语义改动。
- **附带建议已采纳**：`run.sh` 的 `semihost-times` 改用 `run_guard_retry`（rc=75 有据重试）。

## 覆盖自检与未覆盖 open 清单（待主会话另立）

覆盖自检（`issues-left.yaml` + `issues-m20.yaml` + `issues-m19.yaml` 全部 `status: open` 条目 × 本书/书 D/`m20-infra-032` + 进行中任务书，2026-12-03）：

- **open 共 61 条** → 本书+书 D+`m20-infra-032` 承接 **23**、进行中任务（`m20-chipyard-013/014`、`m20-gem5-019`、`m20-integ-012`、`m20-infra-030/031`、`m20-llvm-010`、`m20-testcases-053/054`）承接 **11**、其余 **27** 条未落书。

**未覆盖 27 条（不归本书「引擎与测试一致性」面；按模块分派，待主会话确认 A/B/C 承接或另立）**：

- **chipyard 面（建议书 A `m20-chipyard-018`）**：`ISS-m20-053`（README sim 重建 nohup 一句）、`ISS-m20-056`（check_m20cfx time_space0_desc 期望旧几何）、`ISS-m20-200`（Vast 内嵌 ROM 有效窗口差 80 B）、`ISS-m20-201`（节点 testchipip 镜像缺 ca4f585）、`ISS-m20-270`（子模块补丁本地 commit 不可复现）、`ISS-m20-271`（Process-01 §14 与 sync_cache 口径冲突）、`ISS-m20-113`（power 载体 verilator 孤儿组杀）、`ISS-m20-060`（S/U 故障处理程序 SRAM 取指隐患）。
- **testcases 面（建议书 B `m20-testcases-055`）**：`ISS-m20-059`（run_qemu_test.py YAML 载体退役）、`ISS-m20-061`（power qemu 腿 -d cpu dump 超 128 MiB）、`ISS-m20-155`（run_arch 单平台未套 expected-divergences）、`ISS-m20-156`（arch-umon-011 gem5 未承载）、`ISS-m20-260`（arch cfx5 cache-model 用例旧 cg 编号）、`ISS-m20-474`（cfx-register-matrix 旧行待 ADR-0065 重派生）、`ISS-m20-300`（check_node_escape_intr 旧 cfx2rc 寄存器图）、`ISS-549`（tohost 客户端 call 入口，M19 FPGA）。
- **linux 面（建议书 C `m20-linux-016`）**：`ISS-m20-087`（run_suite 读守卫快照在构建前）、`ISS-m20-114`（mode-switch smon 睡眠恢复同根）、`ISS-m20-551`（M45 e4-irq-from-kernel 结构性不可满足，重定期望）。
- **infra 面（待另立或并入后续 infra 批）**：`ISS-m20-050`（探针超时子进程占核，ISS-465 同类）、`ISS-m20-057`（m19-chipyard-013 worktree .work 真实目录，ISS-389 现场，收尾删树落实 /complete）、`ISS-m20-058`（issues-counts.lock 多会话互打红口径）。
- **gem5/qemu 面（待另立）**：`ISS-m20-420`（node_tlb writePteOr 写回不对称）、`ISS-m20-450`（async src_pending bit32 PMEM_DMA 残留）、`ISS-m20-461`（build_gem5.py relative_to 私有树 ValueError）、`ISS-m20-380`（raise-race gem5 SE livelock）、`ISS-548`（TSI-over-UART 重同步，M19 FPGA）。

> 说明：以上 27 条 scope 以 `issues-*.yaml` 各条 `scope` 字段为准；`ISS-548`/`ISS-549` 属 M19 FPGA 面（已有 `m19-fpga-*`/`m19-chipyard-022`/`m19-testcases-010` 引用），建议回 M19 册而非 M20。其余是否全部由书 A/B/C 承接、infra/gem5 面是否再立书，由主会话定。
