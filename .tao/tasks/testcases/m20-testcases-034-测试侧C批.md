# m20-testcases-034: 测试侧 C 批（arch 载体/探针收口 + RTL 待裁定项）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-029`（已验证）、`m20-testcases-032`（已验证，env-smon/umon 迁 0.8.1）、`m20-testcases-033`（清除旧入口，**待验收/合入**）
**可并行分片**：否（同写 `tests/arch/**`，与 `m20-testcases-033` 串行）
**预估**：10–11 h（测试侧 8 条合计 ~17 h × 0.6 ≈ 10 h；另 4 条「待裁定只交定位/方案」各 ~1 h 共 +4 h → 合计 14 h；见逐条说明）
**档位**：大改（跨 tests/arch 多子目录 + 引擎侧定位，复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（主控机；`run_arch` 派 qemu/gem5 本机 + chipyard 模拟）

## 背景

`m20-integ-007` 可自动处理项中属「测试侧」的一批，主体在 `tests/arch/**` 与 `tests/unit/linux/**`、`docs/**`。**本批与 `m20-testcases-033` 同写 `tests/arch/**`，必须在 033 合入 master 后开工**（或在其私有树基础上承接，避免重复改同一 .lds/.S）。凡确认需改 RTL（chipyard 面）的条目，**只交定位与方案、不实现**，落「待裁定」（RTL 归 M19 当前窗口）。

## 接口规范（逐条）

**测试侧（可实现，8 条）**

| id | 现码证据（file:line） | 要改 | 验收命令 |
| --- | --- | --- | --- |
| ISS-left-014 | `docs/DDLN/C-资源管理/DD-C009-资源管理--外部设备.md:66`「两层掩码」、`:68`「编号小的先处理」与 DD-C008:83 矛盾 | 改 DD-C009 两行（③互斥说明待 architect） | `grep -n '两层掩码\|编号小' docs/DDLN/C-资源管理/DD-C009-*.md` ⇒ 无旧口径 |
| ISS-left-024 | `tests/unit/linux/check_k6.py:427` 只应用 CONFIG_PINS+K6_SHELL_LINE，无 CONFIG_INITRAMFS_SOURCE；`tools/linux/make_ldso_image.py:832-845` 可照抄 | check_k6 build_kernel 显式写 `CONFIG_INITRAMFS_SOURCE=…/initramfs.cpio` | `make check-linux-k6` 不再静默启动错误 /init；`grep -n CONFIG_INITRAMFS_SOURCE tests/unit/linux/check_k6.py` 命中 |
| ISS-left-003 | `tests/arch/power/check_power_rtl.py:469-480` argparse 无 --signature-out/--mode；`tests/arch/common/platform.py:210` 对 RTL 承载固定传 --signature-out | 接受并忽略两参数 | `run_arch --platforms chipyard --cfx 63`（power）不再 rc=2 |
| ISS-m20-035 | 现场 `arch-ptw-002 --mode umon --platforms qemu` 载体 rc=1（TIMEOUT）；smon 已绿（049/032） | 定位 umon 下 ptw 载体取指/权限面，再补用例或登记 GAP | `run_arch --mode umon`（ptw）rc=0 或登记 GAP（贴 run.log） |
| ISS-m20-038 | 现场 `--filter regression/malloc-brk-fail` ⇒ static PASS、dynamic FAIL（`malloc-brk-fail.c:73`）；原文「两档均 FAIL」已过时 | 定位 dynamic 下 mallocng reclaim_gaps 捐赠与 TESTCASES-100t 补丁预算 | dynamic 档该例 PASS 或登记 KNOWN-RED（贴 run.log） |
| ISS-m20-043 | 现场 `arch-hart-001 --platforms qemu` FAIL（模拟器超时 10 s、0 槽），与原文 cause=0x80 不同 | 定位 10 s 超时（qemu 未退出/载体卡住），再判探针期望/异常路由 | 定位结论 + 探针期望修正或引擎归因（贴 run.log） |
| ISS-m20-044 | 现场 `arch-pmem-001 --platforms qemu` FAIL：slot 31..41 actual=0xdeadbeef | 按现 spec 重派生 expected（每源 pending/mask/ack），再判引擎缺口 | 重派生后 qemu 腿 rc=0 或明确登记引擎缺口（贴 run.log） |

**RTL/组件面（只交定位与方案，落「待裁定」，不实现）**

| id | 现码证据（file:line） | 只交：定位与方案 | 说明 |
| --- | --- | --- | --- |
| ISS-433 | `components/chipyard/patches/.../WumingCore.scala.patch:2141-2151` Tiny(!useVM) 只放 monitorHa、其余 ILLI；spec/Kaiwu:207 规定 cfx_power 按通用 trap | Tiny 分支对 implemented cfx 走 enterTrapTo（:2159 已有） | RTL 面，归 M19；本批只写定位+diff 方案，标题标 `**待裁**` |
| ISS-448 | `WumingDecoder.scala.patch:828` rfRows[2]/[3]=0x7F，应按 opcodes.yaml opc 0x44 派生为 0xFF（ftsgnj/fosgnj） | 改 0xFF + 加 RTL 位图↔opcodes 机械对账方案 | RTL 位图，归 M19；本批只写方案 |
| ISS-m20-005 | runner 半已由 m20-integ-006 落地（platform.py:341/run_arch.py:560/idl_four_way.py:428）；余 chipyard 签名 dump flush 竞争窗口 | 定位 chipyard 签名 dump flush，随 RTL 面处理 | RTL 面；本批只写定位+方案 |
| ISS-m20-045 | 现场 qemu/gem5 的 cache/time/umon-011 × smon/umon 全 PASS，仅 chipyard 腿待定位（原文 400 s 超时） | 收窄为 chipyard 腿超时定位（随 verilator 面） | RTL 面；本批只写定位+方案 |
| ISS-left-012 | `components/linux/patches/.../processor.h.patch:113` 有 TASK_UNMAPPED_BASE，无「exec 后 mm->mmap_base 页对齐」断言；用户态不可观测，须内核探针 | 另立 linux 组件任务补 k5_pagesz_selftest | 组件（linux）面，不属本批可实现；本批只登记「待裁定」 |

## 协作与写者

- **与 `m20-testcases-033` 串行**：033 改 `tests/arch/{hart,pmem,ptw}/**` 与 `tools/chipyard/**`、`tools/integ/cfx3/**`，本批同写 `tests/arch/**` ⇒ 等 033 合入 master 后开工。
- **与 `m20-integ-009`（B 批）串行**：B 批 462/465/m20-050 落点涉 `tests/arch/common/**`，本批也写 tests/arch ⇒ 二选一先完成，勿并行。
- RTL 面 5 条（433/448/m20-005/m20-045/left-012）不改 RTL/组件，只交定位+方案，不产生与 M19 chipyard 会话的写者冲突。

## 验收标准

1. 测试侧 8 条逐条跑通上表「验收命令」，贴真实 rc；每条有可达 FAIL 自证（改坏 → 红 → `cp`+md5 还原 → 绿），证据 `run.sh`。
2. RTL/组件面 5 条：任务书「待裁定」段写清定位结论 + 方案 + 依据（file:line），**不得改 components/**（RTL/linux 补丁）**。
3. 范围对账：`git status -uall` 只含 tests/arch、tests/unit/linux、docs/DDLN、tools/chipyard/cfx 的受控文件 + 任务书；无 `components/**` 改动。
4. 收尾跑 `run_arch --self-test`、`check-tests-index`、`check-knowledge-refs` rc=0。

## 追加条目（主会话 2026-11-30）

- **`ISS-m20-056`**：`tools/chipyard/cfx/check_m20cfx.py` 26/27，`time_space0_desc` 期望 0、实际 `0x3`。根因：`m20-chipyard-004` 给 `cfx_time` 加了 8 KiB SRAM ⇒ `cg6` 空间块 desc 变成「exists+SRAM」。**按 `spec/Kaiwu §1.1` + `contract-see §3` 重派生期望（不要按 RTL 实测抄）**，并核对同族其它 `*_desc` 槽；判据：`check_m20cfx` 27/27。

## 约束

独立 worktree（分支 = `m20-testcases-034`）；不提交 git；还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径；**新发现只能用预留号段 `ISS-m20-060`–`ISS-m20-069`（本件专用，按出现顺序取用；不得越段、不得与其它任务撞号）**。

## 待裁定（RTL/组件面：只交定位与方案；本件未改 `components/**`）

- **ISS-433（chipyard RTL，归 M19）**：`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch:2137-2148` 的 Tiny `if (!params.useVM)` 只放 `cfxHa === monitorHa`，其余 ILLI；通用分支 `:2150-2159` 已是 reserved→ILLI / 未实现→CFXREG / denied→CFXPERM / else `enterTrapTo`。`spec/Kaiwu-测试机运行环境.md:207` 要求 `cfx_power` 走 §5.2 通用 trap。方案：Tiny 分支改用通用路由（Tiny 强制 hypv；`cfx_power` 的 hypv 向量 = BootROM 起始，power stub 须按 CFXTRAP 处理，否则 `trap cfx_power` 会回到复位点）。验收：Tiny 上 `trap cfx_power, immu18<0x3FF00` 进 cfx_power 而非 ILLI；预估 3 h（含重建）。
- **ISS-448（chipyard RTL 位图，归 M19）**：`WumingDecoder.scala.patch:827-828` `rfRows = (0x4B,0x4B,0x7F,0x7F,0xC3,0xC3,0xFF,0xFF)`；opc `0x44` 的 `ha 0x17/0x1F`（ftsgnj/fosgnj）在 `contracts/opcodes.yaml` 是 row2/3 col7，且 row2/3 的 8 列全有定义 ⇒ 两格应为 `0xFF`。行为无差异（有独立 `ha` 分支）。方案：改 `0xFF` + 加 RTL 位图↔opcodes 机械对账（仿 `check-gem5-decode`：解析 Seq 与 yaml 双向比对），入 `make check`；预估 0.5 h + 2 h。
- **ISS-m20-005（chipyard 签名 flush，归 M19）**：runner 半已落地（`platform.py:341`/`run_arch.py:560`/`idl_four_way.py:428`）；余 `WumingSemi.cc.patch:810-841`：`+semiout` 只在 `wuming_semi_init` 里 `fopen("wb")`，`initialised` 之前的写走 stdout（→ 0 字节文件 + rc=0）；仅按写/`step_exit_block:697-699` flush，无 `setvbuf`/`fclose`/atexit。方案：静态期解析 `+semiout`（或写前未 init ⇒ fail-closed）+ `_IONBF` + atexit flush/close + harness 核对文件长度=期望槽数；预估 4 h。
- **ISS-m20-045（chipyard S/U 腿超时，归 M19）**：qemu 侧 6 例（cache/time/umon-011 × smon/umon）本机实测全绿；chipyard 腿 400 s 超时。入口 `tests/arch/common/platform.py:_run_chipyard`；超时/上限见 `tests/arch/cache/check_cache_rtl.py:63`（240 s）、`tests/arch/time/check_time_rtl.py:69`（200 s）、`+max-cycles`。S/U 进入链依赖 `common/env-*` 的 `trap cfx_umon/cfx_smon` + 掩码/deleg；RTL 上 cfx4 无 `<mode>` 行（DIV-09）会先 `CFXPERM`，失败路径可能不落地向量（与 035 同类）。方案：有 Vast sim 后 `--mode smon --case arch-cache-001 --timeout 900` + `+verbose`，取最后 `WumingSemi`/`WumingCore` 事件定位；预估 4 h（含 RTL）。
- **ISS-left-012（linux 组件，另立任务）**：`components/linux/patches/arch/dadao/include/asm/processor.h.patch:113` 有 `TASK_UNMAPPED_BASE`，全仓无「exec 后 `mm->mmap_base` 页对齐」断言（用户态不可观测）。方案：`components/linux` 加 `k5_pagesz_selftest` 打印 exec 后 `mmap_base` 并断言页对齐，接 `check_k5`；需 replay+重建；预估 2 h。
- 说明：派单消息提到的 `ISS-left-011`（BootROM 三阶段 semihosting 标记）不在本任务书可实现项内（本件按任务书做 `ISS-left-003`）；要做需另立 ~3 h 任务（`k0_boot_probe.build_firmware` 增 `power_defs` + defsym 门控标记）。

## 完成区

**测试结果**：证据 `run.sh`：PASS=26 FAIL=0（新增 smon 源位反例 `ptw-smon-src`：src_bits=0 → arch-ptw-010 smon 红、还原绿；arch 注入红/绿分名落盘）；`make check-linux-k6` 83/83 rc=0（S 组 15/15，含新项）；`make -k check` rc=2：仅 `check-run-artifacts`（14 项均为并行任务 035 的运行期日志命名）与 `check-temp-dirs`（4 个非本任务的陈旧临时目录）两项外部红。
**修改文件**：`docs/DDLN/C-资源管理/DD-C009-资源管理--外部设备.md`、`tests/arch/hart/cfx15.S`、`tests/arch/pmem/pmem_dma.S`、`tests/arch/power/check_power_rtl.py`、`tests/arch/ptw/ptw_carrier_tlb.py`、`tests/arch/ptw/README.md`、`tests/unit/linux/check_k6.py`、`tools/chipyard/cfx/check_m20cfx.py`、`tools/chipyard/cfx/m20cfx.S`、`.tao/knowledge/issues-m20.yaml`、`manifests/issues-counts.lock.toml`、本任务书。
**验收结果**：
- ISS-left-014：`grep '两层掩码\|编号小'` 无命中；注入旧文案→红→`cp`+md5→绿。
- ISS-left-024：`grep CONFIG_INITRAMFS_SOURCE` 命中 build_kernel 与 S 组断言；`make check-linux-k6` 83/83（`镜像 rootfs = K6 的 initramfs.cpio` PASS）。
- ISS-left-003：fake-sim 下 `--signature-out … --mode hmon` rc=1（argparse 已接受，载体判据失败）；`--mode smon` rc=2 +「只有 hmon」；注入去掉 `--signature-out`→rc=2 unrecognized→红。
- ISS-m20-035：ptw 20 例 × qemu hmon/smon/umon 全 PASS（原 umon 0/20 TIMEOUT）；注入去掉 L1[1..3] 的 U 位→umon 红→还原绿。
- ISS-m20-043：arch-hart-001 hmon PASS（原 10 s/0 槽）；注入 cfx_hart deleg 回退→红→还原绿。
- ISS-m20-044：arch-pmem-001/002 × 三模式 PASS；注入 deleg 回退（slot31=0xbad00001）→红→还原绿。
- ISS-m20-056：`--self-test` slot6=0x3、`judge`(spec 派生流)=0；注入 `time_space0=0`→judge 红→还原绿。
- ISS-m20-038：static PASS、dynamic FAIL（`:73`）——见遗留 KNOWN-RED。
**新发现/坑**：① ptw 的 smon 腿原 12/20 亦红（body/故障处理程序在 cfx_hmon SRAM，异常进入后源 cfx 变 0/2 ⇒ `CFXPERM` 死循环），与 035 同根，本件 `_mode_prelude` 一并修好 ptw（smon 清 src 位 0/2、umon 清 0）；cache/time 等其它 S/U 载体仍有同类隐患，记 `ISS-m20-060`（open，建议下沉 `common/env-*`）；② power qemu 腿基线红：`-d cpu` dump 134,916,594 B > 128 MiB 上限（记 `ISS-m20-061`，未修）；③ 本机有 chipyard Vast sim（在场）：`check_m20cfx` 用 WumingVastConfig Verilator 实跑 27/27 PASS（`time_space0_desc` expected=0x3 actual=0x3，期望按 spec 派生非抄 RTL）；④ `make -k check` 的两处红均为外部（035 日志命名、非本任务陈旧临时目录）。
**遗留问题**：见「待裁定」5 条（433/448/m20-005/m20-045/left-012，只定位+方案，未改 components）；ISS-m20-038 登记 KNOWN-RED（定位：`-strace` 在 setrlimit 后无 brk/mmap，10000 由已映射组服务；prime 预算非单调 5/7/9 pass、6/8/10/12 fail，非内核 brk/RLIMIT）；`ISS-m20-061` power qemu 基线红；`ISS-m20-060` 的同类隐患；`ISS-left-011` 不在本任务书；L2 `check-modules` 未跑（与 035 并行窗口，按 `AGENTS.md §4` 串行要求留给 `/complete`）。

## 审阅记录

#### 第 1 轮 engineer 自审
逐行审查：deleg 位算（`0x7CC7 & ~0x80 = 0x7C47`；源位 7 = cg7）；`_mode_prelude` 的 `0x7FFF…F7 & ~src_bits`（umon 0x…F6 / smon 0x…F2）与 cfx_hmon M0/M2/M3 行；ptw `ENV_COPY_OCTAS=0` 必须配 `ENV_TLB_INVALIDATE=1`（否则旧 TLB 让 L1[1] 的 U 位不生效，实测 N=0 时仍红）；k6 的 `k6_initramfs_source()` 与 `run_suite.restore_default_initramfs()` 同口径；056 的 `parse_vast_sram_spaces` 要求 `N / <name>` 单元；power 非 hmon 显式 rc=2（不静默按 hmon）。
| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| evidence 的 `arch` 既 report 又被当谓词，红/绿计数失真 | ✅已修 | 拆 `arch_run`/`arch`/`arch_ok` | `run.sh` PASS=25 FAIL=0 |
| 056 `judge` 抽函数后 main 仍返回 0/1 | ✅已修 | `main → judge(want, raw)` | `--self-test` rc=0、合成流 PASS/FAIL 两路 |
| 其它 S/U 载体（cache/time）的失败处理程序同类不可取指隐患 | ⏸延后 | 未改（超出本件；`common/env-*` 下沉） | 记 `ISS-m20-060` |
| `parse_vast_sram_spaces` 也命中 Tiny 表 hmon 行 | ❌不修 | 只用于 time，无影响 | 单测 slot6=0x3 |

#### 第 1 轮 reviewer 验收

**重跑（我本人执行，仓库根跑运行期证据目录内的 `run.sh`）**：主工作树执行 ⇒ `refusing to run in the main worktree` rc=2（仓库根护栏有效）；任务树执行 ⇒ `evidence: PASS=25 FAIL=0`、`RC=0`（共跑 3 次同结论）。三条门控另单跑：`run_arch --self-test` rc=0、`check_tests_index` rc=0、`check_knowledge_refs` rc=0。

**重点四条（贴我自己的输出）**：
- `ISS-m20-035`：`run_arch --platforms qemu --mode umon --cfx 4 --case arch-ptw-002` ⇒ `PASS qemu arch-ptw-002 rc=0`；另整套 `--mode hmon/smon/umon --cfx 4` 三次均 `RC=0`、`run_arch: PASS（20 case × 1 平台）`、FAIL 行 0 ⇒「20 例 × 三模式全 20/20」为真。三处修复（L1[1..3] HSJU=0xF、`_mode_prelude` 清 cfx_hmon 源位、`ENV_TLB_INVALIDATE=1`+`ENV_COPY_OCTAS=0`）全在 `tests/arch/ptw/ptw_carrier_tlb.py`，未动引擎。
- `ISS-m20-043`：`arch-hart-001` hmon `rc=0`（124 槽）；改动只有 `tests/arch/hart/cfx15.S`（补 `cfx_smon cg2 rc15` supv 兜底向量、deleg `0x7CC7→0x7C47` 放开 bit7=cg7、`cfx2rd cg4→cg7`），**未改任何 expected**。
- `ISS-m20-044`：`arch-pmem-001` hmon `rc=0`（48 槽）、`arch-pmem-002` smon/umon `rc=0`；改动只有 `pmem_dma.S` 一行 deleg 放开 cg7（根因「cg7 未委派」）。
- `ISS-m20-056`：用在场的 WumingVastConfig Verilator 仿真器实跑 ⇒ `RC=0`、`check_m20cfx: PASS (27 slots)`、`time_space0_desc expected=0x3 actual=0x3`；期望由 `parse_vast_sram_spaces` 读 `spec/Kaiwu §1.1`「`time SRAM` … `62 / time`」+ `contract-see §3`（bit0=exists / bit1=SRAM）派生，非按 RTL 实测抄。

**独立注入（我做的，非 engineer 自检；`cp` 备份 → md5 → 改 → 跑 → `cp` 还原 → md5 相等）**：
① `_mode_prelude` smon `src_bits` 改 `0` ⇒ `run.sh` **仍 PASS=25 FAIL=0**，但整套 `--mode smon --cfx 4` ⇒ `RC=1`、`run_arch: FAIL（12 项）`（与完成区「原 12/20 亦红」一致）；还原后三套 20/20 全绿。
② `_mode_prelude` umon 的 `for idx in (1,2,3)` 改 `()` ⇒ `RED_RC=1`（`FAIL qemu arch-ptw-002 载体 rc=1`），还原 md5 `3e2e1a6b…` ⇒ `GREEN_RC=0`。
还原后重跑 `run.sh` ⇒ `PASS=25 FAIL=0`、`RC=0`；`git status -uall` 与开工快照逐行相同、9 个改动文件 md5 全等、`HEAD` 仍为派单 commit（未提交）。

**其它门控**：`make -k check` `RC=2`，仅 `check-run-artifacts`（14 problem，**逐条核全为并行任务 035 的运行期日志名**）与 `check-temp-dirs`（4 项，**全为 m20-integ-007/008/009 的陈旧 review/probe 目录**）⇒ 外部红，非本件引入。`make check-linux-k6` `RC=0`、`83/83`、`S 15/15`、`[PASS] S 镜像 rootfs = K6 的 initramfs.cpio`。`grep '两层掩码|编号小'` rc=1 无命中；`CONFIG_INITRAMFS_SOURCE` 3 处命中。`git status -uall` 仅 10 文件、**`components/**` 零改动**；RTL 5 条只在「待裁定」段写 file:line+方案+预估。新号 060/061 在 060–069 内、全仓无撞号。`ISS-m20-038` strace 原始输出在场：`prlimit64(RLIMIT_DATA,{rlim_cur=0})` 后**无 brk/mmap** 直接 `write` 成功，dynamic 运行日志 `FAIL … :73`。

**findings（登记/文档级，不阻断，交 architect 收尾）**：① `run.sh` 的 arch 代表集每模式只 1 例（`arch-ptw-002`），smon 源位修复在 25 项内**无反例路径**（我注入 `src_bits=0` 仍全绿，须跑整套才见 12 FAIL）⇒ ptw 代表集建议改整套 20 例；② 三条 arch 注入的红/绿两次运行写同一日志名，红支输出被绿支覆盖 ⇒ 红支原始输出未留档，建议红/绿分名；③ 完成区③「本机无 chipyard Vast sim、27/27 实跑待 M19」与事实不符（sim 在场且我已实跑 27/27 PASS）；④ 完成区红项计数与实测不符：`check-run-artifacts` 写 7 实为 14、`check-temp-dirs` 写 3 实为 4（归因我已逐条核对成立）；⑤ 验收标准 3 文件清单未随追加条目补 `tools/chipyard/cfx/*`；⑥ `ISS-m20-060/061` 未落 `.tao/knowledge/issues-m20.yaml`（现止于 059），`ISS-m20-038` 条目未补本次 strace 定位结论。

**判决：Accepted**——四条重点与全部验收命令在我自己的重跑下全部通过、约束无违反；上述 6 条为登记/文档级，不改代码与门控。

#### 第 1 轮 architect 收尾（提交 + 文件集审核）

- **档位**：正常提交（reviewer 判决 Accepted）。
- **处置 6 条 finding**：
  - F⑥：`.tao/knowledge/issues-m20.yaml` 登记 `ISS-m20-060`/`ISS-m20-061`（`status: open`，标题 = 现象 + 现码证据 + 建议落点）；`check_issues --update` 刷新 `manifests/issues-counts.lock.toml`（m20 open 19→21、total 81→83）。
  - F③：完成区③改「本机有 chipyard Vast sim（在场），`check_m20cfx` 实跑 27/27 PASS」。
  - F④：完成区红项计数按实测改 7→14、3→4（归因保留）。
  - F①：`run.sh` 补 smon 源位反例 `inject-ptw-smon-src`（`src_bits=0` → arch-ptw-010 smon 红 rc=1 / 还原绿 rc=0），重跑 `evidence: PASS=26 FAIL=0`、`rc=0`。
  - F②：`inject`/`arch_run` 引入 `INJECT_PHASE`，arch 注入红/绿分名落盘（`.red.log`/`.green.log` 均留档，红支 FAIL 原文不再被覆盖）。
  - F⑤：验收标准 3 补 `tools/chipyard/cfx`。
- **文件集对账**：`git diff --cached --name-only` = 12 文件 = 完成区「修改文件」11 项 + 本任务书，逐项一致；**无 `components/**` 改动、无越界、无多提/漏提**。
- **未 push**（`push` 归主会话 `/complete`）。
