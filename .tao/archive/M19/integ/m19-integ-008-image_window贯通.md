# m19-integ-008: `image_window` 200 KiB 贯通（profile/qemu/gem5/构建器）

**模块**：integ
**项目里程碑**：M19
**依赖**：`m19-spec-010`（spec 值）
**可并行分片**：否（跨 qemu/gem5/tools，逐个）
**预估**：2–3 h
**档位**：大改（跨 qemu/gem5/chipyard/板级）
**状态**：已验证
**派发条件**：spec-010 合入后（避免同时改两处口径）

## 背景

`image_window` 的唯一真源是机器 profile（`tests/ee-tiny/runtime.yaml` / `tools/testcases/lib/machine_profile.py`），派生到：QEMU（`DADAO_TINY_IMAGE_WINDOW`）、gem5（`DadaoFsWorkload.image_window`）、构建器（`tools/testcases/lib/build_test_binary.py`）。spec-010 把值从 0x2_0000 改为 **0x3_2000**，本任务把实现/工具链贯通。

## 目标

1. `tests/ee-tiny/runtime.yaml`：`image_window: 0x3_2000`。
2. QEMU：`DADAO_TINY_IMAGE_WINDOW`（及注释 `ENTRY + 128 KiB`）改 200 KiB；`load_window_size` 生效。
3. gem5：确认 `image_window` 由 profile 生成（不写死）；若写死同步。
4. `build_test_binary.py` / `machine_profile.py` 的值随 profile；检查是否有硬编码 0x20000。
5. 装载器**拒绝**超过窗口的镜像：QEMU/gem5 已有检查（保持）；chipyard/板级**新增**检查（`board_app_run.py`/`board_inst_run.py` 或 `tools/testcases/lib/build_test_binary.py`）——超窗即报错，不静默跑（`ISS-m19-006`）。
6. picolibc 7 例（145–197 KB）在 QEMU/gem5 上装载通过并可运行（FP 结果另行由 `m20-testcases-061` 定性）。

## 验收（贴真实 rc/输出）

1. 7 例在 QEMU/gem5 不再 `outside the window`（给 rc/输出首行）。
2. 超窗注入（造一个 >0x32000 的镜像）⇒ QEMU/gem5/chipyard/板级装载器均**拒绝**（可达 FAIL）。
3. 回归：`trap_semihosting`、arch 4 例、inst 代表集不变；`check-idl 275/275`。
4. 补丁以 master 为 base 重导出；`check-patch-tree`/`--source-state`/`changelog`/`index-blobs` rc=0。
5. 不改 RTL/spec 正文；不升版本号；不提交 git；完成区 ≤25 行。

## 约束

独立 `git worktree`；qemu → gem5 → tools 逐个落地；与 `m19-chipyard-030`（sim 收敛）不冲突（不同文件）。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-05）

- **F1** `chipyard_engine.run` 最初按 sim 文件名含 `Tiny` 判定是否做窗口预检，重命名/节点路径会漏检。**处置：✅已修**。改为读 ELF `e_entry`，等于 Tiny entry（`0xffff_ff00_2000`）才预检；Vast 模式 SRAM ELF 自动跳过。复验：`run()` 对超窗 ELF 在启动仿真前抛 `ImageWindowError`，7 例 Tiny ELF 均 `entry=0xffffff002000`。
- **F2** 板级检查若在 `board_app_run.py`/`board_inst_run.py` 各写一份会漂移。**处置：✅已修（设计）**。放在两者共用的 `board_common.stage`，上传前拒绝；`board_app_run.py --selftest` 44/44 PASS。
- **F3** 证据脚本最初只用复制出的旧 `fs.py` 作 gem5 反例，缺同目录 `se.py` 导致 `ModuleNotFoundError`（C5 假红）。**处置：✅已修**。证据资产补 `se.py`；旧配置复跑 rc=125 且报 `outside the Tiny image window`。
- **F4** 证据 F2/F7 用命令替换直接取 `$?`，grep 计数假绿。**处置：✅已修**。先落变量再单独取 grep rc；现输出 `50/50 镜像通过`、`check_four_way: 275/275`。
- **F5** `tests/ee-tiny/tests_{inst,freestanding}_tiny.lds` 仍把窗口钉在 `0x20000`，与 profile 真源不一致。**处置：✅已修**。断言/注释同步 `0x32000`/200 KiB；`check-tests-index`（profile↔lds）PASS。
- **F6** gem5 只改 SimObject 参数默认值 + `fs.py` 显式值，未重建 `gem5.opt`。**处置：⏸不改**。`fs.py` 显式传 `image_window`，运行时不受二进制内默认值影响；参数默认值由下次 `build-gem5` 生成。证据用现有 `gem5.opt` + 新 `fs.py` 实跑 7 例 rc=0。

### 第 1 轮 reviewer 验收（2026-12-05）

**重跑记录**（均为我自己的真实输出；命令在任务树仓库根、相对路径执行）
- 主树拒绝：在主工作树执行运行期证据目录内的 `run.sh` ⇒ `run.sh: refusing to run in the main worktree`，EXIT=2 ✅
- 基线：仓库根执行运行期证据目录内的 `run.sh` ⇒ `PASS 71 / FAIL 0`、`== summary: FAILS=0 ==`，EXIT=0（与完成区 71/71 相符）
- 独立注入（reviewer 设计，非 engineer 自检）：`tests/ee-tiny/runtime.yaml` 的 `image_window: 0x3_2000 → 0x2_0000`（注入前 cp 备份 + md5 `9a69d9caf7206f968d4e931ac08ff974`）⇒ 同一脚本重跑 `FAIL A1 profile 0x32000 … actual=1 rc=1`、`FAIL D1 … rc=1`、`FAIL E1 … rc=1`、`== summary: FAILS=7 ==`，EXIT=1；`cp` 还原后 md5 复等（同上），回绿重跑 `PASS 71 / FAIL 0`，EXIT=0 ✅
- 门控（我重跑）：`--source-state qemu/gem5` ⇒ `content=OK clean=True` EXIT=0；`check-patch-tree`（任务私有源根）⇒ `12 patch set(s), 486 patches OK` EXIT=0；`check-component-changelog` EXIT=0；`check-index-blobs` EXIT=0（365 new / 121 mod）；`check-tests-index` EXIT=0（515 条，profile↔lds 一致）
- `board_app_run.py --selftest` ⇒ `SELFTEST: PASS=44 FAIL=0`，但 `FakeBoard` 无 `stage` 方法 ⇒ 该自审未覆盖新检查（见阻断①）

**口径核验（对 spec/合同，不从实现反推）**：spec Kaiwu「ENTRY / raw 基址 / image window」= `image_window 0x3_2000`、窗口 `+0x2000..+0x33FFF`、`+0x34000..+0x37FFF` 堆、`+0x38000` `guard_lo` 保留、超窗由装载器显式拒绝；`contracts/` 无 `image_window` 条目。四处实现同一口径：QEMU 私有源 `cpu.h` `DADAO_TINY_IMAGE_WINDOW 0x32000ULL /* ENTRY .. +0x33FFF */`；gem5 `fs.py` tiny 档 `0x3_2000` 且 `image_window=g["image_window"]` 显式传参（`gem5.opt` 未重建不影响运行，F6 成立）；chipyard `check_image_window` 与板级 `IMAGE_WINDOW` 均读 `machine_profile`（`runtime.yaml 0x3_2000`）。超窗反例两条路径真实：QEMU 超窗 ELF ⇒ `outside the loadable windows` + rc=1、gem5 同 ELF rc=125，另有旧窗口 qemu/fs.py 红对照拒收同一 ELF；板级 204801 B 与 chipyard 超窗 ELF 各自拒绝。

**变更集**：`git status` ∪ `merge-base(master,HEAD)..HEAD` = 15 项，与完成区「修改文件」14 项 + 本任务书逐条对齐；`merge-base == HEAD`（无提交、无 stash）；无 `spec/`、无 RTL/fpga、无版本号文件改动。

**阻断**
1. **板级检查放错层（代码行为回归）**：`board_common.Board.stage` 无条件 `check_image_size(local)`，而 `board_app_run.py:746-753`、`board_inst_run.py:346-351` 先 stage 的是 host 工具与 bitstream。实测 `check_image_size(dadao_tsi_host)` 抛 `SetupError: 2336952 bytes exceeds the 0x32000-byte Tiny image window … refusing to load`（2.3 MB ≫ 204800 B）⇒ 两条板级 runner 在上传第一步即退出；`--selftest` 走 `FakeBoard`（无 `stage`）故 44/44 掩盖了回归。修法：只对应用镜像（`case.image` / `payload`）做窗口检查（`stage(..., check_window=True)` 或独立 `stage_image`），host/bit/tcl/zero 不检查；并补一条覆盖 `stage(host_bin)` 的可达 FAIL。
2. **`make check-knowledge-refs` EXIT=2**：本任务书完成区「测试结果」行两处具体 `.work/**` 引用（ISS-352「具体 `.work/**` 引用一律不可复现」），主树同门控 EXIT=0 PASS ⇒ 属本任务完成区措辞。改写为「仓库根执行运行期证据目录内的 `run.sh`」「运行期证据日志」。

**非阻断记录**：① `make check-milestones-fresh` 本树 EXIT=2（`m20-testcases-062` 有 worktree 未入「进行中」）——该 worktree 11:18 由并行会话建、其台账行已在 master，本树分支未 rebase；主树同门控 PASS ⇒ 并发/分支陈旧，非本交付物。② `make check-patch-tree`（默认共享源根）本树 12 problem、私有源根 0 problem、主树 0 problem ⇒ 未合入前共享源树仍为 master 态，预期。③ `components/chipyard/README.md:38` 仍写 `image_window = 128 KiB`（陈旧文档，不在变更集）；任务书第 8 行「档位：小改」与派单「大改」不一致。④ 证据脚本 F2 把 `50/50` 写死（现场 `representative.txt` 恰 50 条），建议由 `IDS` 现场派生；F7 `275/275` 为任务书验收值可留。

**判决：Needs Revision**（阻断 1 = 板级代码行为回归；阻断 2 = `check-knowledge-refs` 红）。已核验：文件内容、spec 口径、变更集、六项门控、注入→FAIL→还原→回绿；采信未实跑：板级 FPGA 与 chipyard RTL 真机/仿真（按证据脚本与函数级复现采信）。

### 第 2 轮 engineer 自审（2026-12-05 返工）

- **R1（阻断①）`Board.stage` 对 host 工具/bit 也做窗口检查**：✅已修。`stage(..., *, check_window=False)` 默认不检查，只有 `board_app_run` 的 `case.image` 与 `board_inst_run` 的 `payload` 传 `True`；host/bit/tcl/zero 不检查。`board_app_run --selftest` 新增真实 `Board.stage` 断言（替换 `_remote_md5`/`subprocess.run`，不走 ssh）：2,336,952 B host 工具与 0x1000 payload 通过、0x32001 payload 拒绝；注入旧无条件检查（`if True:`）⇒ `PASS=45 FAIL=1`（`stage: host tool…` 红、rc=1），cp+md5 `9a88d6…` 还原 ⇒ `PASS=46 FAIL=0`；证据脚本 E7–E12 固化。
- **R2（阻断②）`check-knowledge-refs` 红**：✅已修。完成区「测试结果」改为「仓库根执行运行期证据目录内的 `run.sh`」+「证据脚本与 `run.log` 同目录」；本树 `check_knowledge_refs.py` PASS（0 具体 `.work` 引用）。
- **R3 F2 写死 `50/50`**：✅已修。由 `IDS` 现场派生 `nid/nid 镜像通过`。
- **R4 档位**：✅改为「大改（跨 qemu/gem5/chipyard/板级）」。
- **R5 chipyard README 128 KiB**：✅改该行为 200 KiB / `[entry, +0x34000)`；RTL `WumingLoadMem` 窗口表仍为整 SRAM（不改 RTL）。
- **R6 证据重跑**：✅基线 77/77、`FAILS=0`；注入红/还原绿见 E7–E12；主工作树执行 `run.sh` rc=2。

### 第 2 轮 reviewer 验收（2026-12-05）

**重跑记录**（我的真实输出；命令在任务树仓库根、相对路径执行）
- 主树拒绝：主工作树执行运行期证据目录内的 `run.sh` ⇒ `run.sh: refusing to run in the main worktree`，EXIT=2 ✅
- 基线：仓库根执行运行期证据目录内的 `run.sh` ⇒ `PASS 77 / FAIL 0`、`== summary: FAILS=0 ==`，EXIT=0（与完成区 77/77 相符）
- 独立注入（我设计，非 engineer 自检）：`board_common.py` 的 `stage(..., check_window: bool = False)` 默认值改 `True`（即改回无条件检查；注入前 cp 备份 + md5 `9a88d64319fed4e89b6e3b36026d38ef`）⇒ 同一脚本 `FAIL E7 selftest PASS=46 FAIL=0 rc=1`、`FAIL E12 restored selftest green rc=1`、`== summary: FAILS=2 ==`，EXIT=1（脚本自身 E8–E11 注入/还原照常 PASS，注入态 md5 `d47f1d67…`）；`cp` 还原后 md5 复等 ⇒ 回绿 `PASS 77 / FAIL 0`，EXIT=0 ✅；还原后 grep `injection|if True` 零命中
- stage 独立验证（我自写脚本，不走 selftest）：真实 host 工具 2,336,952 B 默认 `stage` ⇒ `OK`（不被拒）；`check_window=True` 下 0x32000 ⇒ `OK`、0x32001 ⇒ `SetupError: 204801 bytes exceeds the 0x32000-byte … refusing to load`；0x32001 不传参 ⇒ `OK`（默认不检查）；`check_image_size` 边界 0x32000→204800、0x32001→SetupError
- 调用点全仓 grep：`stage(` 共 13 处 —— `board_app_run` 的 `case.image`(794) 与 selftest payload/over(659/665)、`board_inst_run` 的 `payload`(166) 传 `check_window=True`；host/bit/tcl/zero(787-792、346-351、658) 不传 ⇒ 无误拒、无漏拒；全仓仅这两个 runner 引 `board_common.Board`
- 门控（我重跑）：`check-patch-tree`（任务私有源根）`12 patch set(s), 486 patches OK` EXIT=0；`--source-state qemu/gem5` `content=OK clean=True` EXIT=0；`check-component-changelog` EXIT=0；`check-index-blobs` EXIT=0；`check-tests-index` EXIT=0（515 条）；`check-knowledge-refs` EXIT=0（0 具体 `.work` 引用 ⇒ 阻断②已消）；`check-milestones-fresh` 本树 EXIT=2（M19 PASS，M20 仅 `m20-testcases-062` 并行 worktree 未入表）⇒ 主树同门控 EXIT=0 PASS

**范围**：变更集 = `git status` ∪ `(merge-base master HEAD)..HEAD` = 18 项（`merge-base == HEAD`、无提交、无 stash），与完成区「修改文件」17 项 + 本任务书逐条对齐；新增 `board_app_run.py`/`board_inst_run.py`/`board_common.py`/`chipyard README`/`tiny_hmon.lds` 全在窗口语义内，无越界、无漏改；README `image_window = 200 KiB`、`[0xffff_ff00_2000, 0xffff_ff03_4000)` = `[entry, entry+0x32000)` = SRAM 偏移 `+0x2000..+0x33FFF`（即 `[entry, +0x34000)`）与 spec 一致；未改 spec 正文/RTL、未升版本号、未提交 git；现行值处 grep 无 128 KiB/`0x2_0000` 残留，仅 `tests/inst/README.md:59` 为 m19-testcases-002 历史陈述（不改）。

**非阻断**：① selftest 新增用例的临时目录复用既有 `tmp_root`（属他任务 ID 的目录），建议改本任务临时目录；② 证据脚本 E7 把 `PASS=46` 写死（selftest 断言数），建议现场派生（F2 已改由 `IDS` 派生 `nid/nid`）；③ 本树 `check-milestones-fresh` 红仅因 062 并行 worktree，非本交付物。

**判决：Accepted**（阻断①② 在我自己的重跑下均已消除：stage 边界/豁免独立验证通过、证据基线 77/0、注入→红 2 项 rc=1→还原回绿 77/0、主树 rc=2、六项门控 + knowledge-refs 全核过）。采信未实跑：板级 FPGA 与 chipyard RTL 真机/仿真、`build-qemu` 构建日志。

## 完成区

**测试结果**：通过 77/77 项断言（仓库根执行运行期证据目录内的 `run.sh`，`FAILS=0`；证据脚本与 `run.log` 同目录）。
**修改文件**：`tests/ee-tiny/{runtime.yaml,run_ansibench_tiny.py,tests_inst_tiny.lds,tests_freestanding_tiny.lds}`、`tests/unit/gem5/tiny_hmon/{expected.yaml,tiny_hmon.lds}`、`tests/unit/host/{board_common.py,board_app_run.py,board_inst_run.py}`、`tools/testcases/lib/chipyard_engine.py`、`components/qemu/patches/target/dadao/{cpu.h,cpu.c}.patch`、`components/qemu/changelog.md`、`components/gem5/patches/configs/dadao/fs.py.patch`、`components/gem5/patches/src/arch/dadao/DadaoFsWorkload.py.patch`、`components/gem5/changelog.md`、`components/chipyard/README.md`。
**验收结果**：
- profile `0x3_2000`；QEMU `DADAO_TINY_IMAGE_WINDOW=0x32000`、gem5 tiny `0x3_2000`；7 例 QEMU/gem5 rc=0（test-sin `max ulp 1`/`PASSED`）。
- 超窗：QEMU ELF/raw rc=1、gem5 rc=125、chipyard `ImageWindowError`、board `SetupError`；旧窗口 qemu/fs.py 反例均拒绝。
- 板级：`stage(...)` 默认不检查，仅 `case.image`/`payload` 传 `check_window=True`；`--selftest` 46/46，真实 `Board.stage` 覆盖 2,336,952 B host 工具通过；注入旧无条件检查 ⇒ `PASS=45 FAIL=1`/rc=1，cp+md5 `9a88d6…` 还原 ⇒ 46/46。
- 回归：inst 代表集 50/50（含 `trap_semihosting.S` PASS）、arch 4 例 qemu/gem5 md5 == 基线、`check-idl 275/275`。
- 门控：`check-patch-tree`（486）、`--source-state qemu/gem5 content=OK`、`check-component-changelog`、`check-index-blobs`、`check-tests-index`、`check-knowledge-refs`、主树 `check-milestones-fresh` 全 rc=0；本树 milestones-fresh 因 062 worktree 红（非本交付物）。
- 主工作树执行同一 `run.sh` rc=2 拒绝；QEMU 私有构建 `build-qemu: PASS`；gem5 未重建（`fs.py` 显式传参）。
**新发现/坑**：窗口检查只属用例 payload，host/bit/tcl/zero 必须豁免；`FakeBoard` 无 `stage`，自测须用真实 `Board` + 替换 `_remote_md5`/`subprocess.run`。
**遗留问题**：无（仅前述 062 worktree 导致的并发门控红，主树 rc=0）。未改 RTL/spec 正文、未升版本号、未提交 git、主树零写入。
