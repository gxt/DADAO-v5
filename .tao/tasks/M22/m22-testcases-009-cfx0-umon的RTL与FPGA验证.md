# m22-testcases-009: cfx0 umon 的 RTL/FPGA 验证（U 态进入链）

**模块**：testcases
**项目里程碑**：M22
**依赖**：`m22-testcases-008`（cfx2 smon 的板级 S 态进入链，可与本件并行，用户 2026-12-14）、`m22-testcases-006`（已验证：cfx4 ptw/页表）
**可并行分片**：否（板级单板 + 用例单写者）
**预估**：8–16 h
**档位**：大改（U 态进入链 + 板级，复核 ≤60 min）
**状态**：已验证
**派发条件**：无（用户 2026-12-14：与 007/008 并行；板级共用 `fire` 靠 `.dadao/board.lock` 串行）

## 背景

- **并行口径（用户 2026-12-14）**：与 `007/008` 并行；板级共用 `fire` 靠 `.dadao/board.lock` 串行；U 态链的语义仍按 hmon→smon→umon，若 smon 链尚未合入则先在 RTL/QEMU 侧验证、板上等 bit/链就绪。

`cfx0 umon` 是 **U（user）模式 monitor**，是 Vast 最后一个未板级验证的 cfx（cfx61 跳过）。启动链 `hmon → smon → umon`：smon 建首张页表、开 PTW 后进入 U；U 态测试载体落在 **umon 保留区**（`0x03ff_0000_0000`，内存窗口顶部 **VA**，经页表映射，不是核内 SRAM）。

现状：
- RTL 已实现（cfxha 0）：`cg0–cg3` user 模式行、`cg4/5/6/8` 共享面、`cg15 rc3` 本模式异步源掩码。
- `tdd/arch/umon/` 已有 `arch-umon-*`（部分 S/U 腿记 GAP）；板级 `board_cfx_run` 目前只 hypv。
- U 态栈 16 MiB + MemRAS 64 KiB（Vast，`sdd/spec/Kaiwu`）；U 态入口 VA 与页表由 smon 建立。

## 目标

1. **cfx0 对账**：按 `DADAO-12 §4.1` 与 `Kaiwu §1.1/§6.2` 核对 RTL 寄存器面/模式行/共享面/`cg15 rc3` 掩码。
2. **RTL 用例**：补 `arch-umon-*` 的 S/U 腿缺口（盘点 G5：`arch-umon-011` 的 S/U RTL gap）；`run_arch --cfx 0 --platforms qemu,chipyard` 逐槽一致。
3. **板级 U 态进入链**：在 `tdd/unit/host/board_cfx_run.py` 加 umon case：
   - `hmon → smon → umon`（复用 `m22-testcases-008` 的 S 态链）；
   - smon 建页表、PTBR/`ptw_enable`；U 态入口/载体落 umon 保留区 VA；
   - U 态访问 cfx0 寄存器面/模式行/掩码；签名与仿真逐字节（或关系判据）。
4. **可达 FAIL ≥2 路**：① umon 入口 VA/页表映射错 ⇒ 红；② user 模式行/掩码语义错 ⇒ 红；`cp`+md5 还原后绿。
5. **注册表回归**：power/hmon/time/hart/ddr/ptw/smon 回归 PASS；`--list`/`--selftest` 覆盖。

## 验收（逐条贴真实 rc/输出）

1. RTL：`run_arch --cfx 0 --platforms qemu,chipyard` rc=0；`arch-umon-*` 两平台签名逐字节；关键槽（user 模式行/共享面/掩码）贴值。
2. 板上：`tdd/unit/host/board_cfx_run.py --case arch-umon-*`（新 attempt）rc=0；贴 `PROGRAM OK`、`EXITBLOCK`、U 态签名；hmon→smon→umon 进入/返回 trace。
3. 注册表回归与 `--list`/`--selftest`。
4. 可达 FAIL ≥2 路（见目标 4）；注入/还原 `cp`+md5。
5. 门控：`check-arch-self-test`、`check-tests-index`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0；`check-patch-tree` 分支落后/基线红按主树 master 对照说明。
6. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-testcases-009`；补丁只 `make_patch`。
- 板级按 `Process-07 §5d`：`fire:~/fpga/m22-testcases-009-<n>-<日期>/`、最小载荷、`--max-reburn` ≤3；烧录/JTAG 可远程自动，上下电/拔插/复位须用户确认。
- 不改 spec/ADR；不依赖 `+loadmem`（板上 DMA/核 store 播种页表）。
- 完成区不写具体运行期路径。

## 待裁定

- U 态入口/载体：umon 保留区 `0x03ff_0000_0000` 的哪一段、栈/结果槽布局；默认沿用 `sdd/spec/Kaiwu` 的 64 KiB 偏移布局。
- U 态 `MemRAS`/`ra0` 处理：默认按 spec（U 态栈 16 MiB + MemRAS 64 KiB），若板上不可用则写待裁定。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认段 **39/39 PASS、rc=0**（含 RTL/QEMU 三模式、`regress-cfx02` 179 记录、payload/preflight、板上新 attempt、门控），注入段 **11/11 PASS、rc=0**。`run_arch --cfx 0 --platforms qemu,chipyard` hmon 13 例×2 平台 PASS（10 条既有 M5 asm 在 chipyard 为 not-carried GAP）、smon/umon 各 2 例×2 平台 PASS；`arch-umon-011` 20 槽、`012` 16 槽、`013` 10 槽逐字节一致。最终 50 MHz bit 复跑（2026-12-15 新 attempt 5；手动 attempt 4 同）：**`arch-umon-vast-001` PASS attempts=1，`EXITBLOCK 00000000000200260000000000000000`，签名 144 B/18 槽 md5 `4e886e1fc2e3d38be561b66957919209` 与 oracle 逐字节一致；`arch-ddr-001` PASS attempts=1，同 `EXITBLOCK`，签名 96 B md5 `81cb65d3bbe687a68e33b475401c60b5`**；`hmon→smon→umon→smon` trace 核实（mode 集合 `{3,2,0}`）。可达 FAIL 两路（I1 槽5红、I2 槽0红）`cp`+md5 还原后回绿。
**修改文件**：新增 `tdd/arch/umon/{check_mode_env_rtl.py,umon_mode_regs_rtl.S,umon_mode_regs_rtl.lds,umon_rtl.S,umon_rtl.lds,umon_oracle.py}`；改 `tdd/arch/common/check_mode_env.py`、`tdd/arch/umon/{umon_mode_regs.body.S,expected.yaml,rtl-coverage.yaml,gen_fence_rtl.py,check_fence_rtl.py,check_umon_rtl.py}`、`tdd/unit/host/board_cfx_run.py`、`tdd/ee-vast/ddr_vast.S`（同步 master 007 修复版）、本任务书。未改 spec/contracts/hdl/chipyard；未提交 git；证据脚本另含运行期目录内 `verify_umon.py`。
**验收结果**：① 对账：`DADAO-12`/`Kaiwu` 的 cfx0 面 RTL/QEMU 一致（cg6 16 块全 0、cg0–cg3 模式行、cg4–cg7 共享面、cg15 rc2 异步掩码；背景「cg15 rc3/cg8」按 spec 校正），umon 保留区 `0x03ff_0000_0000` 为 VA 经 PTW（L2 64 KiB 页→PA `0x2000_0000`，U 载体 `+0x2000`、签名 `+0x1000`），U 栈 16 MiB + MemRAS 64 KiB 实测读写；② 最终 bit 来源/绑定：m22-chipyard-019 产出的当前 Gewu 重整（015–018）50 MHz bit（同 019 证据目录），md5 `8d4fa419832b7e6ab10a428236313ae7`、9,011,120 B、payload `e7a67c38f2e2`、EXIT=0/FLOW_OK freq=50；时序 50 MHz 核组（mmcm_clkout0）WNS +0.249/0 failing，整体 timing_summary WNS −0.090/TNS −0.196/4 failing（MIG/AXI 组，不设门限）；按用户裁定板上通过即接受 50 MHz；③ ddr 修复来自 master `m22-testcases-007` 合入版 `tdd/ee-vast/ddr_vast.S`（D-cache `clean`/`invalidate` 区间维护，新增 cfx_cache 权限放行），同步后 `arch-ddr-001` 在新 bit 上 PASS；④ 门控 `check-arch-self-test`/`check-tests-index`(517)/`check-dirs`/`check-no-residue`/`check-knowledge-refs`/`check-tasks`/`check-manifests-guard`/`check-index-blobs`/`check-component-changelog`/`check-task-number-refs` 全 rc=0；`check-patch-tree` 因主树已前进为本分支落后 KNOWN-RED（本分支 rc=2、主树 rc=0、本任务改 0 组件文件，脚本按 branch-lag 判定），`--source-state chipyard` 主树 content=OK、分支同因落后（`run.sh` 内登记判定）；⑤ `cfx02_regs` 已纳入 `run.sh` 的 `regress-cfx02`（179 记录/1432 B PASS），新增注释节号改为分册名写法。
**新发现/坑**：① 新 RTL bit 上 `arch-ddr-001` 原先槽 8–10 全 0 的根因是 DMA 绕过 D-cache 与 CPU 脏行/旧行不一致，007 以 `ddr_vast.S` 增加 `cfx_cache` D 侧 clean/invalidate 后修复；② `arch-ddr-001` 旧失败现象已在 2026-12-15 历史 attempt 保留；③ QEMU/gem5 仍将 `0x03ff_0000_0000` 作 SRAM carve-out（不经 PTW），与 spec/RTL 不一致（主会话转 backlog）；④ chipyard D-cache 下 U 载体须由 `cfx_pmem` DMA 播到 PA，S 态 VA store 不可见；⑤ 50 MHz 核组 WNS +0.249/0 failing，整体 MIG/AXI 路径组略负（−0.090），按用户口径不纠结 WNS。
**遗留问题**：① `m22-testcases-008` 的 smon 共享链/`arch-smon-*` 未合入，cfx2 专属回归与板级共享 smon 链待 008；② QEMU/gem5 umon carve-out 口径差异转 backlog；③ U 探针仅验证栈/MemRAS 区间读写，未写 `ra0.MRPTR/RACNT`（测试约定按需启用）；④ 本分支落后 master（015–019 重整已入主树），合前按主会话要求 rebase，板级证据绑定 019 bit `e7a67c38f2e2`。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-14）

**逐行审查**：`umon_mode_regs.body.S`、`check_mode_env_rtl.py`、`umon_mode_regs_rtl.S`、`umon_rtl.S`、`gen_fence_rtl.py`/`check_fence_rtl.py`、`check_umon_rtl.py`、`board_cfx_run.py`、`umon_oracle.py` 逐行核对；重点核跨平台槽取值来源、权限/模式切换、页表映射与 U 态执行、DMA 缓存可见性、注入可达 FAIL 与还原、无任务号/运行期路径。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| `arch-umon-011` 槽 2 原读 `cg4 rc0`（prev_run_mode，trap 进入 U 后为 2）误当 cfx_id | ✅已修 | 改读 `cg7 rc0`（DADAO-12 §3.8）并更正注释 | QEMU/RTL 三模式 20 槽一致、`rtl-key-slots` PASS |
| `umon_rtl.S` H 阶段 DMA 目标为页基址 PA `0x2000_0000`，U 入口 `+0x2000` 取到零指令 ⇒ ILLI | ✅已修 | DMA 目标改为 `UMON_PA + 0x2000` | chipyard sim-preflight 18 槽 PASS |
| `umon_mode_regs_rtl.S` S/U 分支未设 `rb6=tail`，body 退出跳飞 | ✅已修 | 所有模式统一设 `rb6=tail` | smon/umon RTL 腿 PASS |
| `umon_rtl.S` user 行 `ROW_MASKS` 覆写 `cg0 rc2`，槽6 非复位值 | ✅已修 | 改为只写 rc0/rc1/rc3，保留 rc2 复位值 | 板上与 sim 18 槽一致 |
| U 载体经 S 态 D-cache store 拷到 umon VA 对 U 取指不可见 | ✅已修 | 改由 H 阶段 pmem SRAM + DMA 播到 PA，S 态仍经 PTW 写映射见证字 | sim-preflight 槽0..13/17 全 OK |
| `check_mode_env_rtl.py --selfcheck` 写共享运行期目录留产物 | ✅已修 | 改用 `tempfile.TemporaryDirectory()` | `run_arch --self-test`/gate rc=0 |
| 注释槽位/寄存器名陈旧（cg6→cg7） | ✅已修 | 更新 body/docstring 槽说明 | `py_compile` + selfcheck PASS |
| reviewer：`cfx02_regs` 未纳入 `run.sh`，注释节号写法不合规 | ✅已修 | `verify_umon.py` 增 `cfx02` 子命令并接入 `run.sh` 的 `regress-cfx02`；清除新增注释/文档中的 `§数字` | `regress-cfx02` 179 记录 PASS；门控 rc=0 |
| 新 50 MHz bit 复跑：`arch-ddr-001` 回归失败（槽8–10 全 0） | ✅已修（同步 007 修复） | 同步 master `m22-testcases-007` 合入版 `ddr_vast.S`（D-cache clean/invalidate + cfx_cache 权限）；在最终 019 bit（`e7a67c38f2e2`）复跑 | 默认段 `run.sh` 39/39 PASS、rc=0；`arch-ddr-001` 板上 PASS attempts=1 |

**判决**：finding 全部已修或按用户口径处置，标「待验收」。

### 第 1 轮 reviewer 验收（2026-12-14）

**重跑（本人执行，逐条真实 rc）**
1. `SKIP_BOARD=1` 跑运行期证据目录内 `run.sh`：**33 PASS / 0 FAIL、EXIT=0**——`run_arch --cfx 0` hmon/smon/umon 三模式×qemu,chipyard 全 rc=0、跨平台签名 7 例、key-slots 10 项、`regress-qemu`、payload/preflight/trace、9 门控 + `check-patch-tree` 0 problem + `--source-state` content=OK。
2. 跑 `run.sh --inject`：**13 PASS、EXIT=0**（I1 mask 1 位⇒槽5 红、I2 入口 VA `+0x3000`⇒槽0 红，`cp`+md5 `014e1109…` 还原回绿）。
3. 签名对账（本人 md5 比对）：arch-umon-011=160 B/20 槽、012=128 B/16 槽、013=80 B/10 槽；qemu==chipyard **SAME** 且 == `expected.yaml` 派生期望 **MATCH**；板上 18 槽对 `umon_oracle` 0 problem；payload md5 `d1e7e909…` 本地=远端。
4. `cfx02_regs` 按既有探针流程重跑（汇编→链接→RTL 仿真→`--stream`）⇒ `PASS (179 records, 1432 bytes)` rc=0；`--self-test` rc=0。
5. 板级记录只读核对：两个 attempt 远端 bit md5 均 `c05ea658…`、`PROGRAM OK` 4/4、`EXITBLOCK 00000000000200260000000000000000`、attempts=1，与完成区一致。
6. 主工作树执行同脚本 ⇒ `refusing to run in the main worktree` rc=2（仓库根判据有效）。
7. 快照对账：`git status` 15 项与验收前逐行一致、staged=0、HEAD 未动；`check_task_number_refs` rc=0；未改 `sdd/spec`、`sdd/contracts`。

**bit 绑定（阻断项）**
8. 板级 bit 构建于 12-11 13:49（md5 `c05ea658…`、WNS +0.177），而 m22-chipyard-007/008/009/010/011 与 m21-chipyard-040/041/042/047/048 合入于 12-13 01:50→12-14 19:35 ⇒ 该 bit 绑**重构前旧 RTL**；按用户 2026-12-14 口径（板上 PASS 即接受、不纠结 WNS，但 bit 必须绑当前 RTL）**板级证据对当前 RTL 无效**。
9. 板级部分退回：待 007 当前 RTL 的新 50 MHz bit 就绪后复跑 `run.sh`（含板上；新 bit WNS 为负亦可接受）；engineer 已在远端轮询该 bit。

**独立注入（第 3 路，reviewer 自选点）**
10. I3 改 `umon_rtl.S` 的 PTBR 写值 `PT_L1_PA`→`0x20000`（`cp` 备份+md5 `014e1109…`）⇒ 全量 `run.sh` **EXIT=1**、`FAIL board-sim-preflight-umon rc=1 (want 0)`（`exit=None bytes=0 want=144`）+ `FAIL board-chain-trace`、`SUMMARY: default FAILED`；`cp` 还原 md5 相等 ⇒ 再跑全量 `run.sh` **EXIT=0（33 PASS）**。
11. 首选点 `U_MRAS_LAST` 地址偏移判为**不可达**（写读同址值不变，全量仍 EXIT=0）⇒ 已换点复验；该点不可作注入点。

**非阻断 finding**
12. F1 完成区「`cfx02_regs` 179 记录 PASS」不在默认段 38 项内，`run.sh` 现无此步骤、仅留一份无 PASS 行的孤立日志 ⇒ 补进脚本或改口径。
13. F2 QEMU/gem5 把 `0x03ff_0000_0000` 当 SRAM carve-out 属实（qemu helper 补丁原文）且已在完成区登记，但未落 backlog ⇒ 收尾转任务。
14. F3 新增注释用 `DADAO-12 §3.1` 类节号（AGENTS「注释与出处」要求写分册名）⇒ 随返工顺手改。
15. F4 完成区「修改文件」15 项与 `git status` 逐项一致；未提交、未改 sdd/。

**合并风险**
16. 007/008/009 同改 `board_cfx_run.py` 四处（源常量、REGISTRY、`_defsyms`、selftest `registry covers`+集合字面量）⇒ 必然文本冲突，且 selftest 集合是**语义并集**（9 cfx = 既有 6 + pmem + smon + umon），后合者须手工并集；`tdd/arch.yaml`/`modes.yaml` 仅 008 改、`tdd/arch/umon/*` 仅 009 改，无冲突。
17. 建议顺序 **008 → 009 → 007**，每件合前 rebase（master 已前进 6 commit，均 docs/台账）；另 m22-chipyard-015–019（Gewu 重整）已立 ⇒ 009 板级复跑排在 007 新 bit 之后、015–019 合入之前，否则需再复跑。

**判决**：**Needs Revision**——逻辑/用例/对账/注入/门控已按 §2 两条路核过（快检查全量重跑；板级长跑证据做输入绑定+日志核对+独立注入），但**板级 bit 未绑当前 RTL**，板级部分退回待补；补件 = 当前 RTL 新 bit 的 `run.sh` 全量复跑（含板上）rc=0。

### 第 2 轮 reviewer 验收（2026-12-15，阻断复核）

**重跑（本人执行）**
1. `SKIP_BOARD=1` 跑运行期证据目录内 `run.sh`：**33 PASS / 0 FAIL、EXIT=0**（= 默认段 39 项减 6 项板上）；`run.sh --inject`：**11 PASS、EXIT=0**，还原后 `umon_rtl.S` md5 `11108f49…` 与注入前一致。
2. **bit 绑定**：本地 bit md5 `8d4fa419…` == `m22-chipyard-019` 证据同名 bit（05:37 生成，9,011,120 B）== 板上 attempt-4/5 目录的 bit；`md5.txt` 与 `EXIT=0` 一致；旧 bit `c05ea658…`（12-11）与当日 attempt-1/2 的 `e6f8e1f7…` 均未被最终证据复用（脚本 `BIT` 已改指本任务证据目录，新增 `board-bit-binding` 检查在位）。
3. **板级证据**：最终 attempt（07:47–07:48，`PROGRAM OK` 2/2）umon **144 B/18 槽** md5 `4e886e1f…`、ddr **96 B/12 槽** md5 `81cb65d3…`（槽8=0x44、槽9=0x2、槽10=0x4000_0000），两例 `EXITBLOCK 00000000000200260000000000000000`、attempts=1；本地=远端 payload：umon `d1e7e909…`、ddr `1c245e0b…`（同步 007 `ddr_vast.S` 后的版本）。
4. `tdd/ee-vast/ddr_vast.S` 与 master **逐字节相同**（`git diff --quiet master` rc=0）⇒ 合并时该文件无任务侧净改动，可弃。
5. `cfx02_regs` 已纳入 `run.sh` 默认段：`regress-cfx02 rc=0`、`PASS (179 records, 1432 bytes)` ⇒ 第 1 轮 F1 关闭；两路注入仍红（槽5 / 槽0）→还原回绿。
6. 门控：9 门控 rc=0；`check-patch-tree`/`--source-state` 走**分支落后**分支判 PASS（条件 = 主树 rc=0 + 任务改 0 个组件文件 + HEAD 是 master 祖先），与任务书「分支落后按主树 master 对照」一致、非凑绿；主树日志 `13 patch set(s), 547 patches OK`、0 problem。
7. 快照对账：`git status` **16 项**（原 15 + `tdd/ee-vast/ddr_vast.S`）、staged=0、HEAD 未动、`umon_rtl.S` md5 未变。

**残留绑定差（非阻断，登记）**
8. 019 payload 暂存 03:30、bit 05:37；007 于 **07:41** 才把 `GewuFile.scala.patch`（`dmaSrc/dmaDst` 56→64 位）合入 master ⇒ 该 bit **不含**这一处 RTL 改动（bit 内 `GewuFile.sv` 为 `reg [55:0] dmaSrc`，master 已 `dataBits`）；03:30 后 master 上改 `hdl/` 的提交**仅 007 一个**，两例用例地址 < 2^56 且引擎按 42/56 位掩码 ⇒ **行为等价**，判非阻断；最终 bit 归已派单的 `m22-chipyard-020`。
9. 口径里的 payload `e7a67c38f2e2` 是 **019 构建暂存 payload**（019 `stage.log` 原文），非本任务板上 payload；板上为 `d1e7e909…`（umon）/`1c245e0b…`（ddr）。

**合并注意事项**
10. master 已含 **007**（07:41）与 **019**（07:49）、**未含 008**；`board_cfx_run.py` 007 侧已入（pmem），008（smon）与 009（umon）待合 ⇒ selftest `registry covers` 集合取并集 9 cfx（…+pmem+smon+umon），REGISTRY/`_defsyms` 同址插入按并集手工解冲突（第 1 轮「007 最后合」的顺序建议作废）；`tdd/arch/umon/*` 仅 009 改、`tdd/arch.yaml`/`modes.yaml` 仅 008 改，无冲突；合前 rebase。

**判决**：**Accepted**（板级阻断关闭）——bit 已绑 019 最终 RTL、板上签名/EXITBLOCK/attempt/旧 bit 未复用全核过，逻辑/用例/注入/门控复跑全绿；bit−master 残留差为单处行为等价的宽度改动，登记为非阻断 finding，最终 bit 由 020 收口。
