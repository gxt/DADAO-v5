# m20-gem5-011: gem5 timing arch 系统性失败 + umon-011 承载

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-testcases-041`（签名期望先落地，timing 才有可信基线）
**可并行分片**：否（gem5 组件单写者；timing 与 shim 同引擎串行）
**预估**：1–2 天
**档位**：大改（复核 ≤60 min）
**状态**：已验证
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

## 裁定记录（2026-12-01 22:35）

1. **已裁定（用户）：接受** `tests/arch/hart/cfx15.S` 的 64→128。性质是 **timing 同步窗口**（从读 cycle 到 jump 目标边界的重试上限），**不是签名期望值**；不改任何判据/期望，只让窗口覆盖 gem5 timing 的取指开销（13 cycle/指令 × 本段 6 条 ≈ 91），失败仍由 `jump_fail` 的 `0xBAD00002` 有界报错。已写入「修改文件」与「新发现」。
2. **已裁定（用户）：`cfx0` cg6 返 0 正确**。`cfx0` 无 42 位内部空间；umon 64 KiB 是 Kaiwu 内存窗口保留区，不是 cfx0 SRAM。`m20-spec-006` 将把 `machine.yaml` 的 `cfx_sram` 中 `umon` 移除并写明；本件与 spec-006 对齐，不写 `expected-divergences.yaml`。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` rc=0（57 checks：3 静态门控 + 36 用例 + 18 原子/timing 签名逐字节一致）；`run.sh --inject` rc=0（73 checks：shim / cycle-table / cfx0 / 数据路径 4 路注入红→`cp`+md5 还原→回绿）。多平台 `--platforms qemu,gem5`（timing）6/6 PASS（umon-011 三模式、cache-001、hart-001、time-001）。gem5 arch hmon 全量回归仅 `arch-power-001` 槽 15 红（既有 `ISS-m20-302` 待裁定；atomic/timing 同红，非本件）。
**修改文件**：
- `components/gem5/patches/src/arch/dadao/node_cfx.cc.patch`：cfx0 cg6 归「无内部空间」（`spec/Kaiwu §1`；与 QEMU/现行 oracle 的 0 一致）。
- `components/gem5/patches/src/arch/dadao/node_tlb.cc.patch`：caches on 时 PTE 读走 D-cache functional，软件刚写的 PTE 对 walk 可见。
- `components/gem5/patches/src/arch/dadao/inst.cc.patch`：timing+caches 的 PA-RAM 数据访存经 CPU data port 原子穿过 L1；SRAM/ROM 仍 functional（保 boot 取指可见）。
- `components/gem5/patches/src/cpu/simple/timing.hh.patch`（新增）：TimingSimpleCPU 忽略 atomic snoop（单 hart、无 LLSC 状态）。
- `components/gem5/series`：登记新补丁。
- `tests/arch/common/platform.py`：gem5 环境传绝对 `DADAO_WUMING_CYCLE_TABLE`（修 time/cache 的 rc=125）。
- `tests/arch/common/check_mode_env.py`：`arch-umon-011` 经 shim 承载（去 `.py` fail-closed）。
- `tests/arch/hart/cfx15.S`：精确点重试窗口 64→128（**timing 同步窗口，不是签名期望值；用户 2026-12-01 已裁定接受；不放宽任何断言**）。
**验收结果**：必需用例（hart-001/002、time-001/002、cache-001..004、umon-011）在 gem5 atomic 与 timing 逐槽 PASS（36/36），签名逐字节一致（18/18）；`arch-umon-011` 三模式 × 两 CPU PASS（非 GAP）。`run_arch --self-test` rc=0、`check-tests-index` rc=0（509 条）、`check-knowledge-refs` rc=0。证据脚本记录的私有 `gem5.opt` md5 为 `f2b33f03edac2c83eccf14854d51f392`（不依赖共享安装根）。gem5 补丁集在干净 base 上 `apply_series` 108/108 通过，四个改动文件 md5 与私有树逐字节一致。
**新发现/坑**：
- timing 的 cycle table 缺省是相对路径；驱动以 work-dir 为 cwd ⇒ 不设绝对 `DADAO_WUMING_CYCLE_TABLE` 时 fs.py rc=2、shim 映射 125（原 `ISS-m20-154` 的 time/cache 现象）。
- timing 数据访问是 functional 的；cfx5 的 dirty-line 语义要求数据穿过 L1。只对 PA-RAM 走原子 cache，SRAM/ROM 仍 functional，否则 boot 写 SRAM 落入 D-cache 脏行、hmon 取指看到旧码而挂死。
- 软件写 PTE 后 PTW 以 physProxy 读内存看不到 D-cache 脏行 ⇒ U 模式首取指 PTWFAULT；PTE 读须走 D-cache functional。
- `cfx15.S` 的 64 次精确点重试是 QEMU/RTL 假设；gem5 timing 取指 13 cycle/指令，本段约 91。该值是**重试上限/同步窗口**（不是签名期望），128 仍由 `jump_fail` 的 `0xBAD00002` 有界失败；用户 2026-12-01 裁定接受。
**遗留问题**：
- 协调：`m20-testcases-025` 正在改 `tests/arch/hart/{check_cfx15.py,check_hart.py,expected.yaml}` 并新增 `cfx15_xcut.S`，**未改** `cfx15.S`、`tests/arch/common/**`；与 `check_mode_env.py` 无同文件冲突。若 025 的 `cfx15_xcut.S` 复制精确点重试，须同样用 ≥128 才过 gem5 timing。
- `arch-power-001` 槽 15 仍红（既有 `ISS-m20-302`，非本件引入）。
- `cfx0 cg6` 已与 `m20-spec-006` 对齐（该件从 `machine.yaml` 的 `cfx_sram` 移除 `umon`）；本件未写 `expected-divergences.yaml`。
- PTW A/D 写回绕过 D-cache（与新 cache-aware 读不对称，可能被脏行 write-back 覆盖、自愈）登记 `ISS-m20-420`（P3，gem5，open；随下一次 cache 一致性任务收口）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 time/cache timing rc=125（cycle table 相对路径） | ✅已修 | `platform.py` 传绝对 `DADAO_WUMING_CYCLE_TABLE` | 注入删该行 ⇒ time-001 rc=1；`cp`+md5 还原 ⇒ rc=0 |
| F2 hart-001/002 timing slot 95 `0xbad00002`（精确点同步窗口 64） | ✅已修 | `cfx15.S` 64→128（窗口，非期望） | 64 次实测红、128 次 PASS；未放宽断言 |
| F3 umon-011 gem5 未接线（`.py` fail-closed） | ✅已修 | `check_mode_env._engine_cmd` + 去拒绝 | 注入回退 ⇒ umon rc=1；还原 ⇒ rc=0；三模式 PASS |
| F4 timing+caches 的 cfx5 dirty-line 不可观测 | ✅已修 | `inst.cc` PA-RAM 数据经 L1 原子访问 + `timing.hh` atomic snoop no-op | 注入强制 functional ⇒ cache-001 rc=1；还原 ⇒ rc=0 |
| F5 软件写 PTE 对 PTW 不可见（U 模式首取指 PTWFAULT） | ✅已修 | `node_tlb.cc` PTE 读走 D-cache functional | cache-001/002 umon timing PASS；全量回归 |
| F6 cfx0 cg6 与 QEMU/oracle 不一致（umon-011 槽 4..7） | ✅已修 | `node_cfx.cc` cfx0 无内部空间 | 注入回退 ⇒ umon rc=1；`cp`+md5 还原 ⇒ rc=0 |
| F7 全量回归中的 power-001 槽 15 | ❌不修 | 无 | 既有 `ISS-m20-302` 待裁定；atomic/timing 同红，非本件 |
| F8 hart 载体改动超出任务书文件清单 | ✅已裁定 | 用户 2026-12-01 接受同步窗口改动 | 不改则 F2 无法 PASS；已确认未放宽断言 |
| F9 补丁导出可复现 | ✅已修 | `series` + 4 patch | 干净 base `apply_series` 108/108；四文件 md5 与私有树相同 |

未修 finding：F7（既有红，非本件）。F8 已由用户裁定接受。

#### 第 1 轮 reviewer 验收（2026-12-01 22:36–23:50）

**重跑（reviewer 亲自执行；命令在仓库根，证据取运行期证据目录内的 `run.sh`，输出落 reviewer 侧运行期目录）**
1. `run.sh` ⇒ `run.sh: PASS（57 checks）` rc=0：atomic 18 + timing 18 = 36 用例 rc=0；签名逐字节一致 18/18；内含 `run_arch --self-test`、`check-tests-index`（509 条）、`check-knowledge-refs` 均 rc=0。
2. `run.sh --inject` ⇒ `run.sh: PASS（73 checks）` rc=0：4 路注入各出红（`expected=1 actual=1`：shim / cycle-table / cfx0 / 数据路径），各路 `cp`+md5 还原 md5 全等、还原后回绿；`gem5.opt` md5 `f2b33f03…` 与完成区一致。
3. 多平台 `run_arch --platforms qemu,gem5` 6 组合（umon-011 × hmon/smon/umon、cache-001、hart-001、time-001）全 rc=0（6/6）。
4. `DADAO_SOURCE_ROOT=<>` 私有源树 `make -s check-patch-tree` ⇒ rc=0：`gem5: 108 patch(es)`、`12 patch set(s), 471 patches OK`、0 problem。
5. 主工作树执行同一 `run.sh` ⇒ `refusing to run in the main worktree` rc=2（仓库根判据有效）。
6. `check-tests-index` 两边亲跑：本分支 509 / master 511。

**独立注入（reviewer 自己改被测产物 → 重跑同一 `run.sh` → `cp`+md5 还原）**
- 路 shim：`check_mode_env.py` 注入 fail-closed ⇒ rc=1，6 行红 = umon-011 atomic/timing × 3 模式；还原 md5 与注入前相等。
- 路 cycle-table：删 `platform.py` 的绝对 `DADAO_WUMING_CYCLE_TABLE` ⇒ rc=1，30 行红（全部 timing 腿 + 15 项签名不一致，atomic 腿绿，归因清晰）；还原 md5 相等。
- 还原后回绿：`run.sh` rc=0（57 checks）。快照对账：9 个改动文件 md5 与开工前快照逐字节相同、`git status --porcelain -uall` 与快照逐行相同；engineer 证据文件未被写入。

**约束核验**
- 根因①：`platform.py` 传绝对 cycle table；fs.py 缺省读相对 `$DADAO_WUMING_CYCLE_TABLE`（现码确认），注入即红 ⇒ 成立。
- 根因②：`cfx15.S` 仅 64→128（5+/1-），失败仍 `jump_fail` → `0xBAD00002` 有界，未放宽断言；按 2026-12-01 裁定接受（timing 同步窗口，非签名期望）。
- 根因③：新增 `timing.hh.patch` = 6 行注释 + 1 行 `recvAtomicSnoop` override，位于 `TimingSimpleCPU::DcachePort`，与 `atomic.hh` AtomicCPUPort「忽略而非 panic」同语义 ⇒ 最小、只影响 timing。
- 根因④：`node_tlb.cc` PTE 读经 CPU data port functional（脏行可见）、无 D-cache 时回退 physProxy；与 spec「PTE 在 pmem、PTW 以 PA 直读」相容。
- `expected-divergences.yaml` 未改未写（md5 与 master 相同 `5d1afeb1…`）；umon-011 期望槽值未变（仅注释）。
- 范围：4 个 gem5 补丁 + `series` + `platform.py` + `check_mode_env.py` + `cfx15.S` + 本任务书（+ 新增 `timing.hh.patch`）；无 `spec/`/契约/RTL/qemu 改动（`git status` 逐条对账）。
- 既有红：`arch-power-001` 槽 15 = `ISS-m20-302`（spec 冲突待裁定，`m20-testcases-042` 已记），非本件。

**发现（不阻断，交 architect 收尾）**
1. 完成区/遗留三处把 power-001 槽 15 写作 `ISS-m20-061`（应为 `ISS-m20-302`；061 是 qemu dump 超限、062 是已关 K6 件）——文档级笔误。
2. `writePteOr` 写回仍走 physProxy 绕过 D-cache，与新 cache-aware 读不对称：PTW 写的 A/D 位可能被同脏行 write-back 覆盖（自愈、现用例不可观测）——建议登记遗留。
3. 合前 rebase 到最新 master，并重跑 `check-tests-index`（509→511）与 `run.sh`。

**判决：Accepted** —— 验收命令块在 reviewer 自己重跑下全绿、四根因读补丁核实、约束无违反；上列 3 条为非阻断 finding（第 1 条按文档级小错处置）。
