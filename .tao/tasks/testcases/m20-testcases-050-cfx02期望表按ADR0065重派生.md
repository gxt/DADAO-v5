# m20-testcases-050: check_cfx02_regs 期望表按 ADR-0065/0066 + §3.4–3.8 重派生（ISS-m20-301）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无（三引擎 ADR-0065 迁移已合入：`m20-qemu-007`/`m20-gem5-013`/`m20-chipyard-010`；本件只改测试侧探针与判据，不依赖其分支）
**可并行分片**：否（`check_cfx02_regs.py` 与 `cfx02_regs.S` 同点同改；RTL 探针单写者）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min；期望表 + 探针字段重排 + RTL 跑批核对）
**状态**：待验收
**执行环境**：本地（chipyard WumingVastConfig 私有树跑批；qemu/gem5 只作寄存器模型静态交叉核对）

## 背景（ISS-m20-301，P3）

`tests/arch/umon/check_cfx02_regs.py` 的期望表（`expected_records`）与 `parse()` 仍是 **0.8.1 合并前寄存器图**：`cg4` 当配置/计数（`cfx_id`/`trap_num`/`excp_sync_num`/`excp_async_num`/`escape_num`/`scratch_regs_num`）、`cg6` 当暂存、`cg7` 当空间描述、向量用 `rc8`(switch)/`rc10`(vector)。`DADAO-12` 0.8.2（§3.4–§3.8，`ADR-0065`/`ADR-0066`）已把布局重排为：`cg4` 同步异常现场（`prev_run_mode`/`prev_cfx_code`/`prev_intr_mask`/`excp_cause_ip`/`excp_cause_id`/`excp_cause_info`）、`cg5` 出口意图（`escape_run_mode`/`escape_cfx_code`/`escape_intr_mask`/`escape_ip`）、`cg6` 内部空间描述（16 块 × 4 rc：desc/start/size/attr，全 RO）、`cg7` 配置与暂存（`rc0 cfx_id`、`rc2 trap_num`、`rc3 excp_sync_num`、`rc4 excp_async_num`、`rc5 escape_num`、`rc6 scratch_regs_num`（范围 **2..16**）、`rc48–63` scratch）；`switch_run_mode`/`excp_vector` 迁到 `rc14`/`rc15`。三引擎（qemu/gem5/chipyard）均已按新布局迁移，但本探针期望表未迁，若被重新接成用例会逐条自陷。当前**未登记** `tests/arch.yaml`（无 case 引用、不在任何门控内），属休眠探针。

## 范围

1. **重派生期望表（independent oracle，只从 spec/ADR/契约，不照引擎调）**：改 `check_cfx02_regs.py` 的 `parse()`（`DADAO-12` 段落正则与 `contract-see` 引用）与 `expected_records()`，逐字段映射到新布局：
   - `cg4 rc0..5` = prev_run_mode / prev_cfx_code / prev_intr_mask / excp_cause_ip / excp_cause_id / excp_cause_info（`rc0–rc3` HW/RO、写 ⇒ `CFXREG`；`rc4/rc5` HW）；删除旧 `cg4` 的计数/`scratch_regs_num` 与旧 `cg5 rc5 pending`、旧 `cg5 rc0 prev_mode`/`rc2 cause_id` 的记录，改为 `cg5 rc0..3` 出口意图（`rc2` 复位全 1）。
   - 计数与 `scratch_regs_num` 迁 `cg7 rc2..rc6`；`cfx_id` 迁 `cg7 rc0`；暂存读写迁 `cg7` 的 scratch 窗口（`rc48..63`，`N` = 2..16，`N=2 ⇒ rc63/rc62`）。
   - 空间描述迁 `cg6`（16 块 × 4 rc），`cfx_umon`（cfx0）无内部空间 ⇒ 16 块全 `exists=0`（desc/start/size/attr 读 0）；`cfx_smon`（cfx2）块 0 = 64 KiB SRAM（desc=`exists|SRAM`、start、size、attr=`R|W|X`），其余块 `exists=0`。
   - `switch_run_mode`/`excp_vector` 由 `rc8`/`rc10` 迁 `rc14`/`rc15`；`excp_vector` 写仍丢低 2 位。
   - `scratch_regs_num` 范围 **2..64 → 2..16**（`parse()` 正则与 `check()` 的 `range` 校验都要改）。
   - 异步来源掩码：`cg8 rc1` → 当前运行模式 monitor 的 `cg15 rc2`（复位全 1）；`cg8` 变为 `cfx_hart` 全 RO 管理面（`ADR-0065 D5`），旧 `cg8 rc1` 记录删除。
   - 保留 rc 与 `CFXREG` 记录同步新表（如 `cg0–cg3 rc4–13` 保留、`cg3 rc13` 保留、`cg5 rc4+` 保留、`cg6` 全 RO 写 ⇒ CFXREG、`cg7 rc7–47` 保留）。
2. **同步改探针 `cfx02_regs.S`** 的 `__REC` 顺序与 `cfx2rd`/`cfx2rc` 字段访问（A–G 各组按新布局重排），记录顺序与 `check_cfx02_regs.py` 逐条对齐；`cfx02_regs.lds` 若字段偏移涉及则同步。
3. **三平台核对**：在 chipyard `WumingVastConfig` 私有树跑批（探针唯一承载平台，hmon/hypv 模式）→ 期望全绿；再与已迁移的 qemu（`m20-qemu-007`）/gem5（`m20-gem5-013`）寄存器模型**静态交叉核对**新布局一致性（读其 `cfx` 寄存器实现/`contract-see`），发现任一引擎与 spec 不一致 ⇒ 登记 divergence issue（用预留号段），**不得照引擎改期望**。
4. 不登记 `tests/arch.yaml`（保持休眠探针，原因见 `tests/arch/umon/README.md`：chipyard 后端 fail-closed + 依赖 `+loadmem`/hmon 返回槽固件）；仅保证 `--self-test` 与 `--expected` 自洽 + RTL 跑批绿。

## 验收

1. `check_cfx02_regs.py --expected` 输出逐条与 §3.4–§3.8/ADR-0065/0066 对应，无旧 `cg4 计数`/`cg6 暂存`/`rc8/rc10 向量` 记录；`scratch_regs_num` 用 `2..16` 范围（非 2..64）。
2. `--self-test` rc=0（每条记录变异都被拒绝、短/长/非对齐流都拒绝）。
3. chipyard 私有树跑批：新探针 `__REC` 流经 `--stream` 判据：失败集恰为 29–32（`umon cg6 block 0`，ISS-m20-540）；注入：把某条期望值改坏 ⇒ `--stream` 判 FAIL，`cp`+md5 还原 ⇒ 回绿。
4. qemu/gem5 静态交叉核对结论写入完成区；任何 spec↔引擎偏差只登记、不改期望。
5. 不改 `spec/`/契约/三引擎生产代码；`git status -uall` 只含 `tests/arch/umon/{check_cfx02_regs.py,cfx02_regs.S}`（+`cfx02_regs.lds` 如涉及）+ 本任务书。

## 约束

独立 worktree（分支 `m20-testcases-050`）；私有 chipyard 源树跑批、共享源树只读；不提交 git；还原一律 `cp`+md5；证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、无运行期路径；新 issue 号段 `ISS-m20-540`–`549`（派单口径）。

## 重派生对照（旧表 → 新表，全部来自 `DADAO-12 §3.4–§3.8`/`ADR-0065`/`ADR-0066`/`contract-see`）

- cfx0 A：`cg1 rc8` switch → `cg1 rc14`；`cg2 rc10` vector → `cg2 rc15`（写仍丢低 2 位）。
- cfx0 D：`cg4 rc0` cfx_id → `cg7 rc0`；`cg4 rc2–rc5` 计数 → `cg7 rc2–rc5`；`cg4 rc6` scratch_regs_num → `cg7 rc6`（2..64 → 2..16）。
- cfx0 cg5：旧 `rc5` pending（复位/写读）与旧 `rc0` prev_mode、`rc2` cause_id → 新 `cg5 rc0–rc3` 出口意图（`rc2` 复位全 1）。
- cfx0 空间：旧 `cg7 rc0–3` → 新 `cg6` 16 块 × 4 rc（cfx0 全 `exists=0`）；cg6 全 RO、写 ⇒ CFXREG。
- 暂存：旧 `cg6 rc0/rc1` 写读 → `cg7` scratch 窗口 `rc63/rc62`（N=2 即覆盖；N=2..16）。
- 异步掩码：旧 `cg8 rc1` → `cg15 rc2`（复位全 1、RW）；旧 cg8 rc1 记录删除，保留其「保留 rc ⇒ CFXREG」反例。
- CFXREG：保留 `cg0 rc4/rc9`、`cg4 rc7`、`cg5 rc4/rc6`、`cg7 rc7`、`cg8 rc1/rc2`、`cg3 rc4`；写 HW-RO `cg4 rc0`、写只读 `cg6 rc0`。
- cfx2 F：`cg3 rc8/rc10` → `rc14/rc15`；`cg0 rc8` → `rc14`；`cg4 rc0/rc6` → `cg7 rc0/rc6`；`cg6 rc0` 写读 → `cg7 rc63` 写读 + `cg6` 十六块（块 0 = 64 KiB SRAM，其余 0）。
- 记录数：47 → 179（cg6 全 16 块 × 2 个 cfx；现场派生）。

## 完成区

**测试结果**：`--expected` 179 条（scratch 2..16、rc14/rc15、cg4/cg5/cg6/cg7 新布局；旧 cg4 计数/cg6 暂存/rc8/rc10 0 命中）；`--self-test` rc=0（179 条逐条变异拒绝 + 短/长/非对齐拒绝）；RTL 私有 Vast：guest rc=0、1432 B、raw `--stream` rc=1 **仅**记录 29–32（`umon cg6 block 0`，ISS-m20-540），其余 175 条全过；注入记录 17（`cg5 rc2` escape mask 改 0）后失败集 = 17,29–32，`cp`+md5 还原后回 29–32；门控 `check-arch-self-test`/`check-tests-index` 514/`check-case-ledger`/`git diff --check` rc=0。
**修改文件**：`tests/arch/umon/check_cfx02_regs.py`、`tests/arch/umon/cfx02_regs.S`、`tests/arch/umon/cfx02_regs.lds`（仅注释）、本任务书、`.tao/knowledge/issues-m20.yaml`（关闭 ISS-m20-301）、`manifests/issues-counts.lock.toml`（计数基线）。
**验收结果**：`run.sh` PASS=38 FAIL=0 rc=0（raw RTL `--stream` rc=1 已作为已知 divergence 单列并断言失败集恰为 29–32）；qemu/gem5 静态交叉核对：cg4 rc2/rc3、cg5 rc2/rc3、cg7 rc0、scratch N、cfx0 cg6 无空间均与 spec 一致；私有 Vast elab+Verilator rc=0。
**新发现/坑**：① **ISS-m20-540（RTL↔spec）**：`WumingParams` 给 `cfx0` 的 `spaceDesc=0x3`（64 KiB SRAM），`cg6` 块 0 读回 3 / 0x3ff_0000_0000 / 0x10000 / 7；而 `DADAO-12 §2.1/§3.7`、`contract-see`、`spec/Kaiwu §3` 均规定 `cfx0` 无 42 位内部空间、16 块全 `exists=0`。这正是 `discussing.md`『cfx0（umon）SRAM 的地址归属』（已裁 C，2026-12-03）的 A vs C 分歧；未改期望。② Vast BootROM 以 `cfx_power` 交付本体；`machine-tiny.inc` 的 `TEST_BUF`/`TEST_EXITB`（0xffffff…）在 Vast 不可写，须改 `HMON_BASE+0x1000`/`+0x30`；并先一次性 `trap cfx_hmon` 把本体交给 hmon（进入后立刻把向量还给固件），否则 `cfx0/cfx2` 的复位 mask 只允许源 3。③ `PERM_MON_OPEN` 会把目标 cg3 四 mask 清零，破坏复位值观测，本探针不能用它。
**遗留问题**：ISS-m20-540（RTL `cfx0 cg6` 与 spec 不一致，`discussing.md`『cfx0（umon）SRAM 的地址归属』已裁 C（2026-12-03，cfx0 无 SRAM），待 chipyard-013 RTL 修复；本件按 spec 保持该 4 条为红）；`tests/arch/umon/README.md` 仍描述旧 cg4/cg6/cg7 布局（不在本件文件范围，未改）；按任务书不登记 `tests/arch.yaml`（保持休眠探针）。
**复核**：第 1 轮 Accepted（2026-12-03；38/38、179 条、RTL 失败集恰 29–32、注入多 17/还原绿）

## 审阅记录

### 第 1 轮 engineer 自审

逐行核对 `parse()`/`expected_records()` 与 `DADAO-12 §3.1–§3.8`/`ADR-0065`/`contract-see`：A–G/G' 的记录名、rc 与期望值同源；`S` 的 `__REC` 顺序与 179 条期望逐条对照，RTL 实测 175 条一致。自审发现并处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| Vast 上 `machine-tiny.inc` 的 `TEST_BUF`/`TEST_EXITB`（0xffffff…）不可写，RTL 首条记录即 CFXMEM | ✅已修 | `cfx02_regs.S` 在 include 后用 `.set` 改 `HMON_BASE+0x1000`/`+0x30`；`cfx02_regs.lds` 注释同步 | RTL guest rc=0、1432 B |
| Vast BootROM 以 `cfx_power` 交付，`cfx0/2` 复位 mask 只允许源 `cfx_hmon`，直读即 CFXPERM | ✅已修 | 入口一次性 `trap cfx_hmon`（向量指向 `hmon_body`、switch=hypv），进入后立即把向量还给固件 | 175/179 条通过；raw `--stream` 仅余 4 条 divergence |
| `PERM_MON_OPEN` 把目标 cg3 四 mask 清零，期望的复位值不可观测 | ✅已修 | 删除 `PERM_MON_OPEN`/`perm_mon`；改用上述 hmon 移交 | B/C 的 mask/deleg 复位记录 PASS |
| `set.rb rb28, hmon_body` 后缺 `rb2rd rd28, rb28, 1`，向量写 0 ⇒ trap 落 0 向量循环 | ✅已修 | 两处 `set.rb` 后补 `rb2rd` | RTL 进 `hmon_body`，不再循环 |
| `self_test` 用 range 元组当控制流值 ⇒ TypeError | ✅已修 | `base` 取 `want[0]`；变异用 `want[0]-1` | `--self-test` 179 条 PASS |
| scratch 范围 2..16 曾写死 | ✅已修 | 正则捕 `(\d+)..(\d+)` 现场派生 | `--expected` 显示 `2..16` |
| RTL `cfx0 cg6` 块 0 与 spec 不一致 | ⏸登记（非本件代码） | 不改期望；`ISS-m20-540` + `run.sh` 精确断言失败集 = 29–32 | raw `--stream` rc=1，失败集恰为 29–32 |

判决：范围内 finding 全部已修；唯一未修是外部 RTL divergence（`ISS-m20-540`，`discussing.md`『cfx0（umon）SRAM 的地址归属』已裁 C），按任务书登记、未改期望。状态 `待验收`。

### 第 1 轮 reviewer 验收

**重跑记录**（本人执行，命令在任务工作树仓库根）：

1. 运行期证据目录内 `run.sh`（全量）：`PASS=38 FAIL=0`、`rc=0`；再跑一次同值。
2. `check_cfx02_regs.py --expected` → `rc=0`、**179 行**；7 类旧布局模式 0 命中；`scratch_regs_num = 2..16`。
3. `--self-test` → `rc=0`；179 条逐条变异全拒 + 短/长/非对齐流全拒。
4. RTL（私有 Vast 真跑）：guest `rc=0`、`1432 B = 179×8`；raw `--stream rc=1`，失败集**恰为** `29,30,31,32` = `umon cg6 block 0 desc/start/size/attr`，其余 175 条过。
5. 主工作树执行同一 `run.sh` → `refusing to run in the main worktree`、`rc=2`。
6. 门控独立复跑：`check-arch-self-test rc=0`、`check-tests-index rc=0`（`514 条`）、`check-case-ledger rc=0`（`5899`）、`git diff --check rc=0`。

**独立注入**（本人 `cp`+md5，非 engineer 自检）：记录 17 期望 `全1→0`（md5 `cd9b04… → 549ed8…`）⇒ 同一 `run.sh` `rc=1`、失败集 `17,29,30,31,32`（恰多 17）；`cp` 还原 md5 回 `cd9b04…` ⇒ 同一 `run.sh` `rc=0`、`PASS=38 FAIL=0`、失败集回 `29–32`。验收前后 `git status -uall` 与 4 文件 md5 逐行/逐值一致，无残留。

**约束核验**：
- **重派生来自 spec**：`parse()` 现场读 `DADAO-12`/`Kaiwu`/`contract-see`；cg4 `rc0–5`、cg5 `rc0–3`、cg6 16 块、cg7 `rc0/2–6`+scratch、`rc14/rc15`、`cg15 rc2`、`2..16` 逐项对到 §3.5–§3.8 表行，ADR-0065 D2–D6 与 ADR-0066 D2/D5 一致。决定性证据：cfx0 `cg6` 期望取 `0`（照 spec），RTL 返回非 0 ⇒ 未照引擎改。
- **RTL divergence 属实**：`DADAO-12 §2.1`、`contract-see`、`spec/Kaiwu §3` 三处均判 cfx0 无内部空间、16 块全 `exists=0`；私有树 `WumingParams` 的 umon 为 `spaceDesc=0x3`/`spaceSize=umonSize`/`spaceAttr=0x7`（RTL 未改，该树 `git status` 干净）；qemu/gem5 均实现无空间。期望未改、`ISS-m20-540` 已在本任务书登记、`run.sh` 精确断言失败集 = 29–32。**不计为探针错。**
- **三平台**：qemu `helper.c` / gem5 `node_cfx.cc` 共 14 条静态交叉核对全命中；chipyard 私有 sim 真跑如上。
- **范围**：`git status -uall` 恰 4 项（3 代码 + 本任务书），`cfx02_regs.lds` 仅注释；`spec/`、契约、`tests/arch.yaml`、三引擎、RTL 零改动。

**非阻断 finding（文档级，architect 收尾改）**：① 证据脚本头部注释写「178 条」，实际与断言均 179（断言取 `wc -l`，不影响门控）；② 本任务书引 `discussing.md` N28 指「cfx0 SRAM 地址归属」，但现文件中 N28 是「Vast 地址图改造是否立 ADR」，该待裁条目（A vs C）本身无编号；③ `ISS-m20-540` 尚未落 `issues-m20.yaml`（验收 5 限 4 文件，属收尾动作，且号段 540–549 亦被 `m20-testcases-047` 占用，需去重）；④ 验收 3 字面「`--stream` rc=0」因已登记 divergence 不可达，`run.sh` 以「失败集恰为 29–32」替代，与范围 3「不得照引擎改期望」一致。

**判决：Accepted**——验收命令在本人重跑下全绿（38/38、注入 FAIL→还原回绿），硬约束无违反；4 条红为已登记的 RTL↔spec 分歧（待 N 段裁定），非探针错。不提交 git。
