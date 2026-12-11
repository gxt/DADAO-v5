# m23-firmware-001: 建立 `firmware/` 并迁移 BootROM 代码与脚本

**模块**：firmware
**项目里程碑**：M23
**依赖**：`m22-testcases-001`（Tiny/Vast BootROM 构建）、`m22-fpga-001/002`（FPGA 镜像）
**可并行分片**：否（跨目录引用单点）
**预估**：3–6 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证

## 背景

用户 2026-12-11 裁定：仓库根目录建立 **`firmware/`**，把 **BootROM 相关的代码与脚本**都迁入。当前 BootROM 固件源码散在 `tests/ee-tiny/`、`tests/ee-vast/`（它们是执行环境目录，混有 benchmark/探针资产），构建脚本在 `tools/testcases/arch/`，内嵌一致性守卫在 `tools/testcases/lib/`，与“固件是被测产品代码、不是测试资产”不符。

## 目标

1. 新建 `firmware/`，布局：
   ```
   firmware/
     README.md                # 归属、构建入口、与 spec/Kaiwu §6.1/§6.2 的关系
     tiny/                    # Kaiwu-Tiny 8 KiB BootROM
       cfx_power_tiny.S  cfx_power_tiny.lds
       cfx_hmon_tiny.S   cfx_hmon_tiny.lds
     vast/                    # Kaiwu-Vast 64 KiB BootROM
       power_vast.S  power_vast.lds
       hmon_vast.S   hmon_vast.lds
       smon_vast.S   smon_vast.lds
     build/
       build_tiny_bootrom.py  build_step5_bootrom.py
     lib/
       bootrom_guard.py
   ```
   用 `git mv` 保留历史。
2. 更新全部活引用（禁改 `.tao/archive/**`）：
   - `Makefile` 的 `build-bootrom` 块（4 处 `--power-src/--hmon-src/--smon-src` 路径）与相关注释；
   - `tests/unit/gem5/check_tiny_hmon.py`（`TINY_FW`）；
   - `tests/unit/host/check_board_rearm.py`、`check_vast_smoke_app.py`、`check_tiny_power_handshake.py`；
   - `tools/qemu/k0_boot_probe.py`（`STEP5_DIR`）；
   - `tools/testcases/arch/min_rom_probe_integ007t.py`、`min_rom_probe_integ046t.py`；
   - `tools/testcases/check_tests_index.py`（`power_lds` 路径）；
   - `tools/testcases/lib/chipyard_engine.py`（`import bootrom_guard` 改为从新位置导入/按路径加载）；
   - `tests/ee-tiny/.manifests.toml`（删除已迁出的 4 个 `[files.*]` 条目）；
   - 文档/注释：`userland README` 无关；`fpga/README.md`、`tests/ee-vast/README.md`、`tests/shared/README.md`、`components/chipyard/README.md`、`tests/arch/*.md` 等处的路径引用（注释级，可保留语义但路径要指新位置）。
3. 脚本内部路径深度调整：三个脚本的 `REPO_ROOT`/`repo` 由 `parents[3]`/`os.path.dirname` 三层改为新位置（`firmware/build|lib` 距根 2 层）；`-I REPO_ROOT` 的汇编 include 根保持不变。
4. 不改固件行为：`.S`/`.lds` 内容逐字节不变（`git mv` 纯重命名），只改路径与导入。

## 验收标准（逐条贴真实 rc/输出）

1. `git status -uall` 文件集与完成区一致；`git diff -M --summary` 显示所有 `.S/.lds/.py` 均为 rename（相似度 100%），无内容改动（脚本内路径除外）。
2. `make build-bootrom` rc=0：产出 `bootrom_tiny.bin`（8 KiB）、`bootrom_step5.bin`、`bootrom_step5_inst.bin`、`bootrom_vast.bin`、`bootrom_vast_fpga.bin` 与对应 `.hex`；`--check-hex` 通过；`--compare` 两种 fault policy 差异符合预期。
3. `make check-tiny-hmon`（或对应 K6/Tiny hmon 门控）rc=0；`check_tests_index` rc=0（`power_vast.lds` 路径已更新）；`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-component-changelog` rc=0。
4. `git grep -n "tests/ee-tiny/cfx_power_tiny\|tests/ee-tiny/cfx_hmon_tiny\|tests/ee-vast/power_vast\|tests/ee-vast/hmon_vast\|tests/ee-vast/smon_vast\|tools/testcases/arch/build_.*bootrom\|tools/testcases/lib/bootrom_guard"`（排除 `.tao/archive/**`）在活文件 0 命中；历史任务书/ADR 豁免需逐条列出。
5. 注入：把 `Makefile` 的 `--power-src` 指回旧路径 ⇒ `build-bootrom` 失败；`cp`+md5 还原后回绿。
6. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改上述文件 + `firmware/**` + 本任务书；不改 `spec/`/`.tao/contracts/`、不改固件源码内容、不改内核/QEMU/gem5。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-firmware-001/`。
- 主工作树可能有并行 rootfs `--check-repro` 在跑：不要写 `.work/build/rootfs*`；`build-bootrom` 只写 `.dadao/tests/bootrom`。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` PASS=52 FAIL=0（rc=0；基线 `BASE=5235fe88b`，变更集 = `BASE..HEAD` ∪ 未提交）。10 个 `.S/.lds` 与 `BASE` 旧路径逐字节相同（100% rename）；`build-bootrom` rc=0（Tiny 8192 B + 四个 65536 B 镜像；Tiny md5 与 `expected.yaml` 一致；`--check-hex`/`--compare`/`--self-test` PASS）；`check-tiny-hmon` rc=0（304 checks）；`check-tests-index` rc=0（517 条，`--self-test` 亦 PASS）；`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-component-changelog` rc=0；`bootrom_guard` 对 Tiny/Vast 仿真器均 `ok=True`；3 个 host 单测 rc=0（27/27、17/17、8/8）。注入：`--power-src` 指回旧路径 ⇒ `build-bootrom` rc=2（llvm-mc: No such file），`cp`+md5 还原后 rc=0。复验三条 rc：绿跑 0 / 注入 2 / 还原 0。
**修改文件**：13 个 `git mv`（`firmware/tiny` 4、`firmware/vast` 6、`firmware/build` 2、`firmware/lib` 1）+ 新增 `firmware/README.md`；`Makefile`；`tests/unit/gem5/{check_tiny_hmon.py,tiny_hmon/{README.md,tiny_hmon.S,tiny_hmon_layout.inc}}`；`tests/unit/host/{check_board_rearm,check_tiny_power_handshake,check_vast_smoke_app}.py` + `vast_smoke_app.S`；`tools/qemu/k0_boot_probe.py`；`tools/testcases/{check_tests_index.py,lib/chipyard_engine.py,lib/machine_profile.py,arch/min_rom_probe_integ007t.py,arch/min_rom_probe_integ046t.py,arch/node_probe_prelude.py}`；`tests/ee-tiny/{.manifests.toml,run_inst_tiny.py,run_semi_close_elapsed_probe.py}`；`tests/ee-vast/README.md`；`tests/shared/README.md`；`tests/arch/{PLAN.md,cfx-coverage.md,cfx-coverage.tsv,vast-arch-inventory.md,common/platform.py,common/env-hmon/env.S,common/env-umon/env.S,hmon/hmon.body.S,hmon/hmon_rtl.S,ptw/ptw_carrier_tlb.py}`；`components/chipyard/README.md`；`tools/chipyard/excp/causeid.S`。
**验收结果**：`git diff -M --summary "$BASE"..HEAD`：10 个 `.S/.lds` 均 `(100%)`；3 个 `.py` 为 rename + 路径编辑（99%/98%/99%）。`git status -uall` 仅本任务文件集（另新增 `firmware/README.md`）。
**新发现/坑**：① `firmware/tiny/cfx_power_tiny.lds` 内注释仍写旧 builder 路径，但任务硬约束 `.lds` 逐字节不变 ⇒ 作为「字节冻结固件源」豁免。② `components/chipyard/changelog.md` 与 4 个具体 patch（`DadaoConfigs.scala.patch` + 3 个 `bootrom*.hex.patch`）的旧路径属历史记录/生成 hex 的 “Generated by” 注释，改它会动补丁 blob ⇒ 豁免，`run.sh` 按精确文件逐条列出。③ `check-manifests-guard` 基线红：HEAD 的 `.tao/knowledge/.manifests.toml` 未登记已跟踪的 `milestones-m24.md`，与本任务无关；该门控日志中 `tests/ee-tiny` 13 文件已通过。
**遗留问题**：`check-manifests-guard` 的 M24 台账登记归 M24 会话；未跑 `check-arch-smoke` 与 K0 全链（已做 import/`--help`、builder 全量与 `bootrom_guard` 直验）。

## 审阅记录

#### 第 1 轮 engineer 自审
逐行审查了 `firmware/build/*.py`、`firmware/lib/bootrom_guard.py`、`chipyard_engine.py`、各 `sys.path` 调用点、Makefile 路径块与 `.manifests.toml`。判决：可交验。findings 与处置：
- F1 builder `REPO_ROOT` 初版少一层 ⇒ `ModuleNotFoundError`：✅已修（3 层 dirname），`build-bootrom` rc=0。
- F2 `bootrom_guard` 的 `parents[3]`：✅已修（`parents[2]`），Tiny/Vast `verify()` 均 ok。
- F3 `chipyard_engine` 同目录导入失效：✅已修（`_REPO` 提前 + `firmware/lib` 入 `sys.path`），import 通过。
- F4 其余 guard 导入方（`run_inst_tiny`、`run_semi_close_elapsed_probe`、`platform.py`）会断：✅已修；`check-tests-index` 导入 `run_inst_tiny` 后 rc=0。
- F5 Makefile 路径与 4 处 `.lds` 引用：✅已修；注入红/还原绿。
- F6 `.manifests.toml` 删 4 条后集合一致性：✅已修；门控日志确认 13 文件无多无少。
- F7 全量活引用 grep：✅已修（注释/文档同步）；仅保留显式豁免项。
- F8 证据脚本注入阶段与默认段分离、还原用 `cp`+md5：✅已做；`run1`/`run2` 均 PASS=52。
- F9（reviewer F1）交付态基线：✅已修——脚本改 `BASE=$(git merge-base HEAD master)`（守卫 commit 存在/是 HEAD 祖先/题名含本任务），变更集显式并集 `BASE..HEAD`+staged+unstaged，byte-identity 用 `git show "$BASE":<old>`；第 4 段改 9 个精确文件豁免。复跑 `run3`/`run4`：绿跑 rc=0（PASS=52）、注入 rc=2、`cp`+md5 还原 rc=0。

#### 第 1 轮 reviewer 验收
判决：**Needs Revision** —— 唯一阻断是证据脚本 `run.sh` 的变更集口径在交付态恒红；固件迁移本体、全部门控与硬约束经我重跑均通过（下列已绿项无需返工）。
重跑记录（全部本人在任务 worktree 执行，退出码现场取）：
- `make build-bootrom` rc=0；`compare: PASS`、两处 `check-hex: … matches`、`self-test: PASS`（日志唯一 FAIL 行为 self-test 预期反例）；产物 Tiny `bootrom_tiny.bin`=8192 B，四个 `bootrom_step5{,_inst}`/`bootrom_vast{,_fpga}`=65536 B；Tiny md5 与 `tests/unit/gem5/tiny_hmon/expected.yaml` 的 `shared_bootrom_md5` 一致。
- `make check-tiny-hmon` rc=0（`check_tiny_hmon: PASS (304 checks, 64 records)`）；`check-tests-index` rc=0（517 条）、`check-tasks` rc=0、`check-knowledge-refs` rc=0、`check-dirs` rc=0、`check-component-changelog` rc=0（48 项）、`check-root-entries` rc=0。
- `make check-manifests-guard` rc=2，唯一 ERROR = `.tao/knowledge: 多出文件 milestones-m24.md`；临时检出 `5235fe88b` 后重跑同一脚本 rc=1、ERROR 逐字相同 ⇒ **确为基线红**；`.manifests.toml`/`milestones-m24.md` 两 blob 在 `5235fe88b` 与 `HEAD` 相同（`487a18cc…`/`f754211b…`），本任务 `.tao/` 只改本任务书 ⇒ 记 KNOWN-RED，登记归 M24 会话。`tests/ee-tiny` 段 13 文件通过，清单现 13 条 = 目录实有 13 文件（只删 4 条迁出项，无多无少）。
- 10 个 `.S/.lds` 与 `git show 5235fe88b:<old>` sha256 **10/10 SAME**（含 4 个 `.lds`）；`git diff -M --summary 5235fe88b` = 13 rename（10 个 100%、3 个脚本 99/98/99%），3 个脚本 diff 仅 `REPO_ROOT`/`sys.path`/`parents[n]`/注释路径。
- 独立注入（本人执行）：`Makefile` `--power-src` 改回 `tests/ee-tiny/…` ⇒ `make build-bootrom` **rc=2**（`llvm-mc: error: tests/ee-tiny/cfx_power_tiny.S: No such file or directory`）；`cp`+md5 还原（`58df77d188025c07a0f3f225115abc07` 前后相等）⇒ **rc=0** 回绿；复原后 `git status --porcelain -uall` 0 行。
- 消费者抽查：`Makefile` build-bootrom 的 12 条 `firmware/` 路径全存在；`check_tiny_hmon.py` `TINY_FW/BUILDER` → `firmware/{tiny,build}`（已由 `check-tiny-hmon` 实跑覆盖）；`chipyard_engine` import 成功且 `bootrom_guard.__file__` = `firmware/lib/bootrom_guard.py`、缺 sim 时 `verify()` ok=False。另 `check_vast_smoke_app` 8/8、`check_board_rearm` 17/17、`check_tiny_power_handshake` 27/27，与完成区一致。
- 文件集 48 = 13 rename + 新增 `firmware/README.md` + 34 修改（含本任务书），与完成区逐项对齐；`git ls-files | grep -c __pycache__` = 0（磁盘两处已 ignore）；无他会话文件（`components/chipyard/{changelog.md,WuqingRas.scala.patch}` 未入变更集）；活文件旧路径 grep 仅命中豁免 8 文件（历史任务书 2、本任务书 1、`changelog.md` 9 行、`patches/**` 3、字节冻结 `.lds` 1）⇒ 逐条成立，活文件 0 命中。
**阻断（改这一处即可复验）**：仓库根执行运行期证据目录内的 `run.sh review1` ⇒ **rc=1，PASS=39 FAIL=13**。根因：第 1 段取变更集用 `git diff -M --summary HEAD` + `git show HEAD:<old>`（裸工作树 diff，违反 `AGENTS.md §4`「变更集 = 未提交 ∪ `$BASE..HEAD`，禁裸 `git diff`」）；WIP `42ab7b8a1` 提交后 `HEAD` 已无旧路径 ⇒ 10 条 byte-identity 全报 `content drift`、3 条 rename 断言报缺失，完成区「run.sh PASS=52 FAIL=0」在验收态不可复现。改法：脚本内 `BASE=$(git merge-base HEAD master)`，把这两处 `HEAD` 换成 `"$BASE"`——按该口径我现场验过：`git diff -M --summary $BASE` 14 行 / 13 rename、`git show $BASE:<old>` 与新文件 `cmp` 10/10 相同 ⇒ 改后应 PASS=52 FAIL=0。
**次条（同改）**：第 4 段豁免写成 `^(\.tao/tasks/|…)` 目录级通配 ⇒ 改为点名那 3 个豁免文件路径（禁按类通配豁免）。
**记录笔误（不阻断）**：提交审计「13 rename + README + 34 修改 + 本任务书」= 49，实际 48（34 已含本任务书）。

#### 第 2 轮 reviewer 验收
判决：**Accepted** —— F1 已修，证据脚本在交付态可复现；迁移本体与第 1 轮已核项无变化，本轮复核返工面并全量重跑。
静态核（证据脚本）：`BASE=${BASE:-$(git merge-base HEAD master)}` + 三道守卫（`cat-file` 提交存在 / `merge-base --is-ancestor` / 题名含 `m23-firmware-001`）齐备；旧 blob 来源只剩 `git show "$BASE":<old>`（脚本内 `HEAD` 仅用于 merge-base、ancestor、`"$BASE"..HEAD` 变更集，非旧 blob 来源）；变更集 = `"$BASE"..HEAD` ∪ `--cached "$BASE"` ∪ 裸 worktree diff（`sort -u`）；第 4 段豁免为 **9 个精确文件**（历史任务书 2、本任务书 1、chipyard changelog 1、4 个具体 patch、字节冻结 `.lds` 1），`grep -v -F -f` 无目录通配。
三条 rc（本人在仓库根执行运行期证据目录内的 `run.sh review2`）：**绿跑 rc=0，PASS=52 FAIL=0**（首行 `BASE=5235fe88b…`；10/10 byte-identical、13 rename 在列、`0 unexpected live references`）；脚本内注入段 `build-bootrom` **rc=2**、还原 md5 `58df77d1…` 相等、restore **rc=0**。
独立注入（本人执行，不经脚本）：`--power-src` 改回旧路径 ⇒ `make build-bootrom` **rc=2**（`llvm-mc: error: tests/ee-tiny/cfx_power_tiny.S: No such file or directory`）；`cp`+md5 还原（`58df77d188025c07a0f3f225115abc07` 前后相等）⇒ **rc=0**；复原后 `git status --porcelain -uall` 仅本轮审阅记录。
BASE 反证：`BASE=HEAD` ⇒ **rc=1**（PASS=39 FAIL=13，由 byte-identity/rename 断言兜底；题名守卫不拦——HEAD 题名恰含任务号，已知边界，不产生假绿）；`BASE=8030f93a8`（M24 立 002..006）⇒ **rc=2** 题名守卫；`BASE=ba01761c2`（m22-testcases-006 合入）⇒ **rc=2** 题名守卫；`BASE=<不存在>` ⇒ rc=2；`BASE=<非祖先 a53114d5f>` ⇒ rc=2。
门控重跑：`build-bootrom` rc=0（8192 B + 四个 65536 B，`compare: PASS`、`self-test: PASS`）、`check-tiny-hmon` rc=0（304 checks）、`check-tests-index` rc=0（517 条）、`check-tasks` rc=0、`check-knowledge-refs` rc=0、`check-dirs` rc=0、`check-component-changelog` rc=0、`check-root-entries` rc=0；`check-manifests-guard` rc=2 仍为唯一 ERROR `milestones-m24.md`，两 blob 与 `5235fe88b` 一致且 `.tao/knowledge` 在 `5235fe88b..HEAD` 无改动 ⇒ 基线红、与本任务无关（KNOWN-RED 归 M24 会话）。
返工面核对：HEAD 仍 `c29e3767b`，工作树仅本任务书（完成区/自审更新 + 本审阅记录），迁移本体与 `Makefile`（md5 `58df77d1…`）未动，无 commit/push。
**更正第 1 轮记录笔误**：活文件旧路径命中为 **9 个文件**（`patches/**` 是 **4** 个而非 3），本轮已按 9 个精确豁免逐条复核成立。
遗留（不阻断）：`check-manifests-guard` KNOWN-RED 待 M24 登记；`check-arch-smoke` 与 K0 全链未跑（第 1 轮已记）。

#### 提交审计（architect）
- 档位：`WIP:`；提交号 `42ab7b8a1`（分支 `m23-firmware-001`，未 push）。
- 文件集对账：显式 staging 48 文件 = 13 rename（`git mv`：tiny 4 / vast 6 / build 2 / lib 1）+ 新增 `firmware/README.md` + 34 修改 + 本任务书；`git diff --cached --name-only` 与完成区「修改文件」逐项一致，无漏提/多提/越界；无 `__pycache__` 入暂存；未碰他会话的 `components/chipyard/{changelog.md,WuqingRas.scala.patch}`。
- rename 摘要：10 个 `.S/.lds` 均 `(100%)` 逐字节未变；3 个 `.py` 为 rename+路径编辑（99%/98%/99%）。
- 抽核：`make build-bootrom` rc=0（Tiny 8192 B、四个 Vast 65536 B；`--check-hex`/`--compare`/`--self-test` PASS）；`make check-tiny-hmon` rc=0（304 checks）；`check-tests-index`/`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-component-changelog`/`check-root-entries` 均 rc=0；`check-manifests-guard` rc=2 为基线红（`.tao/knowledge/.manifests.toml` 未登记 HEAD 已跟踪的 `milestones-m24.md`，与本任务无关），`tests/ee-tiny` 段 13 文件已通过——记 KNOWN-RED。
- 旧路径活文件 0 命中；豁免逐条：`.tao/tasks/fpga/m22-fpga-001-*`、`.tao/tasks/testcases/m22-testcases-001-*`（历史任务书）、本任务书 §4 自引用、`components/chipyard/changelog.md`（历史 changelog）、`components/chipyard/patches/**/*.patch`（生成注释，改即动补丁 blob）、`firmware/tiny/cfx_power_tiny.lds:9`（字节冻结 `.lds` 注释）。
