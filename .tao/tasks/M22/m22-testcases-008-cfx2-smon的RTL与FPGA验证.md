# m22-testcases-008: cfx2 smon 的 RTL/FPGA 验证（S 态进入链）

**模块**：testcases
**项目里程碑**：M22
**依赖**：`m22-testcases-006`（cfx4 ptw 已验证：页表/PTW）、`m22-testcases-003`（cfx3 hmon 进入链已验证）
**可并行分片**：否（板级单板 + 用例单写者）
**预估**：8–16 h
**档位**：大改（S 态进入链 + 板级，复核 ≤60 min）
**状态**：已验证
**派发条件**：无（用户 2026-12-14：可与 007/009 并行）

## 背景

- **并行口径（用户 2026-12-14）**：与 `m22-testcases-007`、`009` 并行；板级共用 `fire`，靠 `.dadao/board.lock` 串行，不得绕过 `Board` 锁。

按 M22「逐个 cfx」，cfx0/cfx2 是仅剩的 Vast monitor cfx（cfx61 跳过）。`cfx2 smon` 是 **S 模式 monitor**，也是 U 态（cfx0 umon）的前置：启动链 `hmon → smon → 应用`，smon 建首张页表、开 PTW 后交给 U。

现状：
- RTL 已实现（cfxha 2）：`cg0–cg3` supv 模式行、`cg4/5/6/8` 共享面、64 KiB smon SRAM（入口 `base+0x2000`、栈 16 KiB）、S 态向量、`cg15 rc3` 异步源掩码。
- `tdd/arch` 没有 `arch-smon-*` 专属用例（盘点 G3；只有进入路径间接覆盖）；`board_cfx_run` 目前只 hypv。
- `cfx4 ptw` 已验证（页表/TLB/PTWFAULT）；`cfx3 hmon` 已验证（hmon→power/应用）。

## 目标

1. **cfx2 对账**：按 `DADAO-12 §4.3` 与 `Kaiwu §1.1/§6.2`（smon 64 KiB SRAM、入口 `+0x2000`、栈、向量）核对 RTL 寄存器面/模式行/共享面。
2. **RTL 用例**：新增 `arch-smon-*`（寄存器面/模式行/共享面/向量），登记 `tdd/arch.yaml` 与 `rtl-coverage.yaml`；`run_arch --cfx 2 --platforms qemu,chipyard` 逐槽一致。
3. **板级 S 态进入链**：在 `tdd/unit/host/board_cfx_run.py` 加 smon case：
   - 从 hmon 进入 smon（`trap cfx_smon`/`escape` 路径，按 `sdd/spec/Kaiwu §6.2`）；
   - smon 建页表、写 PTBR、`ptw_enable=1`（复用 cfx4 的页表播种/DMA）；
   - 在 S 态访问 smon 寄存器面/向量/共享面；
   - 签名与仿真逐字节（或关系判据）。
4. **可达 FAIL ≥2 路**：① smon 入口/SRAM 布局错 ⇒ 红；② 模式行/共享面寄存器语义错 ⇒ 红；`cp`+md5 还原后绿。
5. **注册表回归**：power/hmon/time/hart/ddr/ptw 回归 PASS；`--list`/`--selftest` 覆盖。

## 验收（逐条贴真实 rc/输出）

1. RTL：`run_arch --cfx 2 --platforms qemu,chipyard` rc=0；`arch-smon-*` 两平台签名逐字节；关键槽（模式行/共享面/向量）贴值。
2. 板上：`tdd/unit/host/board_cfx_run.py --case arch-smon-*`（新 attempt）rc=0；贴 `PROGRAM OK`、`EXITBLOCK`、S 态签名；hmon→smon 进入/返回 trace。
3. 注册表回归与 `--list`/`--selftest`。
4. 可达 FAIL ≥2 路（见目标 4）；注入/还原 `cp`+md5。
5. 门控：`check-arch-self-test`、`check-tests-index`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0；`check-patch-tree` 分支落后/基线红按主树 master 对照说明。
6. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-testcases-008`；补丁只 `make_patch`。
- 板级按 `Process-07 §5d`：`fire:~/fpga/m22-testcases-008-<n>-<日期>/`、最小载荷、`--max-reburn` ≤3；烧录/JTAG 可远程自动，上下电/拔插/复位须用户确认。
- 不改 spec/ADR；不依赖 `+loadmem`（板上 DMA/核 store 播种页表）。
- 完成区不写具体运行期路径。

## 待裁定

- 板级 S 态进入用「hmon 固件 `trap cfx_smon`」还是「hmon 内直接 `escape`/jump」；默认按 `sdd/spec/Kaiwu §6.2` 的 power→hmon→smon 路径。
- S 态探针的入口/结果槽（smon SRAM `+0x2000`、`EXIT_BLOCK`/签名区）；若与现有 hmon 探针冲突，先写待裁定。

## 完成区

**测试结果**：默认段 37/37 PASS、rc=0（运行期证据目录内 `run.sh`）：RTL `run_arch --cfx 2 --platforms qemu,chipyard` rc=0（2 case × 2 平台逐槽一致：`arch-smon-001` 34 槽 272 B md5 `b575bb3b…`、`arch-smon-002` 11 槽 88 B md5 `c57c1890…`）；`verify_smon.py rtl/trace` PASS（smon 窗口 `cfx_smon` 访问 40/40、47/47 全 supv，hmon 配置全 hypv，`escape cfx_smon` 返回 hmon 窗口）；board selftest/list/build 与 registry/pw/smon sim-preflight PASS；板上 11/11 例 PASS（11/11 重烧 `PROGRAM OK`）；全部门控 rc=0（见验收结果）。注入段 14/14 PASS、rc=0：I1（栈顶改 `SMON_BASE+0x8000`，槽 1 红）、I2（`MODE_PAT` 翻转 1 位，槽 20 红），`cp -p`+md5（`78ab1298…`）还原后均回绿。
**修改文件**：新增 `tdd/arch/smon/{README.md,check_smon.py,check_smon_rtl.py,expected.yaml,rtl-coverage.yaml,smon.body.S,smon_oracle.py,smon_probe.inc,smon_rtl.S,smon_rtl.lds}`；改 `tdd/arch.yaml`、`tdd/arch/modes.yaml`、`tdd/arch/README.md`、`tdd/unit/host/board_cfx_run.py`、`tdd/ee-vast/ddr_vast.S`（同步 master 修复版，md5 `2f278f3c2a056ba8b0cde11ddc421a2`）、本任务书。未改 spec/契约/组件补丁/RTL，未提交 git。
**验收结果**：① cfx2 对账（`DADAO-12 §4.3/§3.1–3.8/§4.5/§4.8` + `Kaiwu §1.1`）：RTL 已具备 `cg0–cg2` 模式行（`switch_run_mode=2`、四类 mask 初值 `0xFFFF_FFFF_FFFF_FFF7`、向量低 2 位清零）、`cg4` 入口帧/`cg5` 出口意图、`cg6` 块 0=64 KiB SRAM（`start=0x3ff_0000_0000,size=0x10000,attr=R|W|X`，块 1/15 空）、`cg7` N=2 scratch、`cg15 rc2` 全 1/`rc3` 保留；S 入口 `0x0bff_0000_2000`、栈顶 `0x0bff_0001_0000`；无 RTL 缺口（未改 RTL/无需自建 bit）。关键槽：`entry_ip=0xbff00002000, stack_top=0xbff00010000, cfx_id=0x2, space0_size=0x10000, frame_cause_id=0x1, frame_cause_info=0x7f080000, run_mode=0x2, supv_mask_reset=0xfffffffffffffff7, async_mask_rw=0x1e2d3c4b5a697800, vector_install=0xbff00002800, dma_status=0x2, ptbr_readback=0x10000, ptw_enable=0x1, va_rw_magic=0x1122334455667788`；002：`cg15_rc3=0x4`、7×`0x4`、`cg3=0x80`、`cfx_id_after=0x2`。② 板上（50 MHz）：使用 m22-chipyard-019 最终 Gewu 重整 50 MHz bit（payload `e7a67c38f2e2`，9,011,120 B，md5 `8d4fa419832b7e6ab10a428236313ae7`，核组 WNS +0.249/0 fails）；`tdd/ee-vast/ddr_vast.S` 已同步 master/007 修复版（D-cache clean/invalidate）；fire 新 attempt 2/2026-12-15（Board 锁，attempts 全=1）：`arch-smon-001` PASS 272 B md5 `b575bb3b…`、`arch-smon-002` PASS 88 B md5 `c57c1890…`、`arch-ddr-001` PASS 96 B md5 `81cb65d3…`，三例均 `EXITBLOCK 00000000000200260000000000000000` 且与仿真/oracle 逐字节一致；power/hmon/time/hart/ptw 回归亦全 PASS；11/11 `PROGRAM OK`；smon payload md5 本地=远端（`18a45c8f…`/`8450e535…`）。③ 门控：`check-arch-self-test`（等价 `run_arch --self-test`）、`check-tests-index`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks`、`check-manifests-guard`、`check-index-blobs`、`check-component-changelog`、`check-comment-refs`、`check-task-number-refs` 全 rc=0；`check-patch-tree` 本分支 rc=2 / main rc=0、`check-source-state` 本分支 rc=1 / main rc=0，均 KNOWN-RED branch-lag（components 0 改动、HEAD 为 master 祖先）。
**新发现/坑**：① QEMU `cfx_pmem` DMA 完成按虚拟时间异步，窄 `-dfilter` 下 `dma_status` 轮询不加 `swym` 会先超时（加 `swym 4095` 后两平台一致）；② `trap cfx_smon`（hypv 入口）后向 hypv 的 `escape` 触发 CFXESC（不可升权），返回 hmon 窗口须写 `cg5 rc0=supv`；③ `check-arch-self-test` Makefile 目标已不存在，等价校验为 `run_arch --self-test`；④ 新 RTL 上 `arch-ddr-001` 须配套 master/007 的 `ddr_vast.S`（D-cache clean/invalidate），旧 007 过渡 bit 下槽 8 的失败已随 master `2e8186b4d` 与 019 bit 消除。
**遗留问题**：① `arch-smon-*` 的 U 态（umon）链由 009 承接；本任务无未完成项。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-14）

逐行审查：`smon_oracle.py`（spec/契约派生、槽序、defsyms）、`smon_probe.inc`（共享 position-independent S 探针 + handler + escape 返回）、`smon.body.S`/`smon_rtl.S`/`smon_rtl.lds`（hmon→smon 链、权限、拷贝窗口 ASSERT）、`check_smon.py`/`check_smon_rtl.py`（模式/槽/trace 判据与 selfcheck）、`board_cfx_run.py` 注册项与校验、证据脚本与注入还原。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 `smon_probe.inc` 头注仍称探针自己收尾（与 escape 返回 bootstrap 不符） | ✅已修 | 更新头注说明 TBOARD 收尾在 carrier | 两平台 selfcheck/实跑 PASS |
| F2 插入 cg4/cg5 槽后探针槽号注释偏移 | ✅已修 | 更新槽号注释为 16–33 | `verify_smon.py rtl` 34 槽逐槽一致 |
| F3 `check_smon_rtl.py --selfcheck` 未校验 `rtl-coverage.yaml` | ✅已修 | 增加双向核对（case/verdict=signature） | selfcheck 新增 PASS |
| F4 `smon_rtl.lds` 未校验探针/handler 拷贝窗口 | ✅已修 | 增加 `smon_rtl.lds` ASSERT（≤0x800/≤0x400） | board `--build-only` rc=0 |
| F5 板上返回路径初版直接 `escape cfx_smon` 到 hypv 触发 CFXESC（不可升权） | ✅已修 | 出口意图 `cg5 rc0=supv`、`rc1=cfx_hmon`；QEMU/RTL 双向一致 | RTL trace：`escape target` 落 hmon 窗口、两平台 34/11 槽一致 |
| F6 007 过渡 bit 上 `arch-ddr-001` 槽 8 失败 | ✅已修 | 同步 master/007 修复版 `tdd/ee-vast/ddr_vast.S`（D-cache clean/invalidate）；改用 m22-chipyard-019 最终 50 MHz bit | `arch-ddr-001` PASS（96 B md5 `81cb65d3…`）；11/11 板上用例 PASS |

**判决**：F1–F6 全部已修并在最终 bit 上复验；无未处置 finding，标「待验收」。

### 第 2 轮 reviewer 验收（2026-12-14）

**亲跑（仓库根，真实退出码）**：① `SKIP_BOARD=1` 执行运行期证据目录内 `run.sh` ⇒ `RC=0`、34 项全 PASS：RTL `run_arch --cfx 2 --platforms qemu,chipyard`（001 272 B / 002 88 B，两平台 md5 同）、`verify_smon rtl|trace`（setup_hypv=11、supv 40/40 与 47/47、escape 回 hmon 窗口）、board `--selftest/--list`、`--build-only` 1624 B/860 B ≤ 0xA000、registry/ptw/smon 三路 sim-preflight、11 门控 + `check-patch-tree` rc=0（547 patches OK，非 KNOWN-RED）+ `--source-state` 全 OK。② `run.sh --inject` ⇒ `RC=0`、14/14：I1 md5 `78ab1298→03ee334a` 红 `slot 1 stack_top got=0xbff00008000 want=0xbff00010000`、还原回绿；I2 md5 `→f2b6a8af` 红 `slot 20 got=0xf1e2d3c4b5a6901 want=0xf1e2d3c4b5a6900`、还原回绿。③ **独立注入**（reviewer 自选第 3 路，非 I1/I2）：`smon_probe.inc` 向量写 `VEC_WRITE→SMON_HND`，`cp -p` 备份 + md5 `78ab1298→7759ee5f`，`--sim-preflight arch-smon-001` rc=1 且 `simfile` 报 `slot 27 vector_align got=0xbff00002800 want=0xbff00002000`；`cp -p` 还原 md5 相等后 rc=0（`slots=34`）。④ `check_task_number_refs --root .` rc=0；验收前后 `git status --porcelain -uall` 快照逐行相同、`smon_probe.inc` 还原 md5 一致、无 `*.preinject` 残留。

**对账/用例**：`smon_oracle.py` 从 spec/contracts 现场派生（非反推）：入口 `0xbff00002000`、栈顶 `0xbff00010000`、cg6 块 0 `start=0x3ff00000000/size=0x10000/attr=0x7`、块 1/15 空、`mask_reset=0xfffffffffffffff7`、`trap_word=0x7f080000`（opc `0x7f000000`|`2<<18`）、`CFXREG=4`/`CFXPERM=0x80`、cg0/cg1/cg2 `switch_run_mode=2`、`cg15 rc3` 保留 ⇒ 与 `DADAO-12 §3.1–3.8/§4.3/§4.5/§4.8`、`Kaiwu §1.1/§6.2`、`contract-see` 逐条对上；`arch-smon-001` 34 槽、`arch-smon-002` 11 槽两平台逐槽一致，关键槽与完成区所贴值逐位相同；`arch.yaml`/`modes.yaml`/`rtl-coverage.yaml` 登记齐、`expected.yaml` 与派生双向核对。

**板级**：注册/`--selftest`/`--list`/payload 构建/sim-preflight 全 PASS（链路就绪）；007 当前 RTL 50 MHz bit **尚未落盘**（证据目录 `vivado/50` 为空，payload `612e1dd850fa` 仅见于 007 构建日志），fire 上 3 次 attempt 的 `PROGRAM OK` 属旧 bit ⇒ **不采信、不作通过**。结论：**逻辑部分通过、板级待补**——待 007 bit 后按未设 `SKIP_BOARD` 重跑同一 `run.sh`（含 11 例板上回归与 S 态签名/trace），按用户 2026-12-14 口径不纠结 WNS。

**findings（文档级，不阻断）**：① `tdd/arch/smon/rtl-coverage.yaml` 槽数注记写「29 槽」，实为 34（登记注释、非门控判据）⇒ 收尾顺手改；② `check-arch-self-test` 目标已不在 Makefile，证据脚本以 `run_arch.py --self-test` 等价替代（完成区已披露）。

**合并顺序建议（007/008/009 同改 `tdd/unit/host/board_cfx_run.py`）**：三者均在 REGISTRY 插入项、`registry covers …` 集合行、selftest 新增 expect 处同位改 ⇒ 必冲突。先合 **007**（含 chipyard 补丁 `dmaSrc/dmaDst` 位宽改动 ⇒ 需 `replay_source` + 重建 + 单例冒烟，008/009 的 RTL 证据随后按新 sim 复跑一次），再 **008**，后 **009**；每次合并手工归并 `registry covers` 集合行（终值须含 smon+pmem+umon）并重跑 `board_cfx_run --selftest` + `run_arch.py --self-test`。`tdd/arch.yaml`/`modes.yaml`/`arch/README.md` 仅本任务改，无冲突。

**判决**：**Accepted（逻辑/RTL/注入/回归/门控部分）；板级列为待补条件**，不以旧 bit 计通过。

### 第 3 轮 reviewer 验收（2026-12-15，板级待补条件复核）

**板级（亲核）**：bit md5 `8d4fa419832b7e6ab10a428236313ae7`、9,011,120 B = `m22-chipyard-019` 最终 50 MHz bit；fire attempt `2-2026-12-15` 的 11 个烧录日志全 `PROGRAM OK`（11/11），板上 11/11 PASS 且 attempts 全=1；`arch-smon-001` 272 B md5 `b575bb3b…`、`arch-smon-002` 88 B md5 `c57c1890…` 与 QEMU/chipyard **三方逐字节相同**；`arch-ddr-001` 96 B md5 `81cb65d3…`，槽值含 `0x44 / 0x2 / 0x40000000`（= `PA_START_OF_NON_DDR`）；三例 `EXITBLOCK 00000000000200260000000000000000`；smon payload 本地=远端（`18a45c8f…` / `8450e535…`）。

**`tdd/ee-vast/ddr_vast.S`**：工作树 md5 `2f278f3bc2a056ba8b0cde11ddc421a2` 与 master blob **完全相同**（D-cache clean/invalidate 修复版）✓。

**亲跑**：默认段 summary **37 PASS / 0 FAIL**；`run_arch.py --self-test` rc=0、`board_cfx_run.py --selftest` rc=0、`check-tests-index`/`check-dirs`/`check-no-residue`/`check-manifests-guard` rc=0；`run.sh --inject` 本轮重跑 **RC=0、14/14**（I1 红 slot 1、I2 红 slot 20 → `cp` 还原 md5 `78ab1298…` → 绿），探针 md5 复原一致、无 `*.preinject` 残留。

**KNOWN-RED 核对**：`check-patch-tree` 本分支 rc=2（28 条全为 assertion⑥「patch 不复现 worktree」＝分支落后）、main rc=0（547 patches OK）；`--source-state` 本分支 rc=1（仅 chipyard content FAIL）、main rc=0；`HEAD` 为 master 祖先 rc=0、components/`.manifests` 改动 0 ⇒ 符合任务验收「分支落后 + 主树对照」。

**变更集对账**：16 个文件（10 新增 `tdd/arch/smon/` + 5 修改 + 本任务书）与完成区「修改文件」逐项一致；未改 `sdd/`、`components/`、`.manifests`；未提交 git。

**合并注意事项（与 master 的 007/019 相交）**：`tdd/unit/host/board_cfx_run.py` 两侧同位改（常量块、`REGISTRY` 插入、`_defsyms` 分发、`registry covers …` 集合行）⇒ **必冲突**，须手工并集（集合终值含 `pmem+smon`，009 再加 `umon`）并重跑 `board_cfx_run --selftest` + `run_arch.py --self-test`；`tdd/ee-vast/ddr_vast.S` 两侧同改且内容相同 ⇒ 自动合干净；`tdd/arch.yaml`、`tdd/arch/modes.yaml`、`tdd/arch/README.md` master 未动 ⇒ 无冲突。另：共享 chipyard 仿真器二进制为 12-11 构建，共享源树已于 12-15 07:41 随 007 合入重放到 master 补丁集 ⇒ chipyard 腿构建落后当前源；板级（019 最终 bit）与 QEMU/仿真三方逐字节一致故结论不受影响，建议合入后按「replay + rebuild + 单例冒烟」复跑一次 `run_arch --cfx 2`。

**判决**：**板上待补条件关闭；整体 Accepted**（逻辑 / RTL / 板级 / 注入 / 回归 / 门控）。
