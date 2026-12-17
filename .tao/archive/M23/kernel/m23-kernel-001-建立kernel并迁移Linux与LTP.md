# m23-kernel-001: 建立 `kernel/` 并迁移内核/LTP 代码、测试与脚本

**模块**：kernel
**项目里程碑**：M23
**依赖**：`m23-firmware-001`（同类目录归位先例）、`m22-*` 内核/LTP 现状
**可并行分片**：否（跨目录引用单点）
**预估**：8–16 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证

## 背景

用户 2026-12-11 裁定：仓库根建立 **`kernel/`**，按 **1:1 镜像**迁入：

| 现路径 | 新路径 |
| --- | --- |
| `components/linux/` | `kernel/linux/`（patches/series/README/changelog/kernel-diff 文档） |
| `components/ltp/` | `kernel/ltp/`（patches/series/README/changelog） |
| `tests/unit/linux/` | `kernel/tests/unit/linux/` |
| `tools/linux/` | `kernel/tools/linux/` |

这会打破「所有上游组件都在 `components/`」的统一约定（`components/linux`、`components/ltp` 是 manifest 里的组件补丁树），因此必须同步更新 manifest、门控与文档；**不改补丁内容**（`git mv` 纯迁移）。

## 目标

1. 四个目录 `git mv` 到 `kernel/` 的 1:1 位置；新增 `kernel/README.md`（归属、构建入口、与 `spec/`/`contracts/` 的关系）。
2. **manifest**：`manifests/components.lock.toml` 的 linux/ltp 条目 `patch_dir`/`patch_series` 改指 `kernel/linux/...`、`kernel/ltp/...`；相关注释路径同步；`components/.manifests.toml` 从 `subdirs`/`subdir_owners` 删除 `linux`、`ltp`。
3. **门控与工具**（活文件，禁改 `.tao/archive/**`）：
   - `tools/infra/check_component_changelog.py`：扫描面加入 `kernel/linux`、`kernel/ltp`（或等价扩展）并更新自测注入；
   - `tools/infra/check_writer_guards.py`：`tools/linux/...` 三条登记与 `_read(...)` 路径；
   - `tools/infra/check_comment_refs.py`：`MACHINE_FILES`；
   - `tools/testcases/check_test_artifacts.py`：`suite_paths.py` 路径；
   - `tools/testcases/check_tests_index.py` 与 `tests/unit.yaml`：`tests/unit/linux/**` 的引用（若有）；
   - `tools/testcases/{longrace_matrix,longrace_sched}.py`：命令串里的 `tools/linux/...`；
   - `tools/qemu/*`、`tools/infra/musl_sigframe_probe.py` 等注释/路径引用。
4. **代码 import 与路径深度**：
   - `tools/linux/*` 内 `from tools.linux import ...` → 新包路径；`paths.py` 的 `parents[2]` → `parents[3]`；其它脚本的 `REPO_ROOT` 同步；
   - `tests/unit/linux/*.py` 的 `from tools.linux import ...` → `from kernel.tools.linux import ...`；`parents[3]` → `parents[5]`（或改为按 `kernel/` 根派生）；
   - `tests/ee-system/system_lib.py` 的 `from tools.linux import ...`；
   - `kernel/tools/linux/suite/*` 内互相 import 与 `tests/unit/linux/suite/...` 数据路径。
5. **Makefile**：所有 `tools/linux/...`、`tests/unit/linux/...`、`components/linux/...`、`components/ltp/...` 的目标/帮助/注释改指 `kernel/...`（含 `check-linux-k0..k6`、`linux-*`、`build-bootrom` 无关项、`check-config-pins`、suite/longrace 成员命令）。
6. **文档**：`docs/Process-07` 中 `tests/unit/linux`/`tools/linux`/`components/linux` 路径；`.tao/knowledge/MEMORY.md` 指针；`kernel/*/README.md` 内自指路径；`components/linux/README.md` 迁入后自指更新。
7. 不改变行为：补丁内容、测试判据、脚本逻辑除路径/导入外不变。

## 验收标准（逐条贴真实 rc/输出）

1. `git diff -M --summary` 显示 4 个目录内容为 rename（`.patch`/`.S`/`.yaml` 等 100%），脚本仅路径/导入改动；`git status` 文件集与完成区一致。
2. `python3 tools/infra/check_patch_tree.py`（共享源根）rc=0；`apply_series --component linux/ltp` 能按新 manifest 路径工作（`check-source-state` 或私有根抽验）。
3. `make check-config-pins` rc=0（它按 `components/linux/...` 解析 Kconfig，路径改后必须仍工作）；`make check-linux-k0` 与 `check-linux-k6` rc=0（至少各一个 K 门控）。
4. `make check`（L1）中与本迁移相关的门控全 0：`check-component-changelog`/`check-writer-guards`/`check-comment-refs`/`check-tests-index`/`check-test-artifacts`/`check-dirs`/`check-tasks`/`check-knowledge-refs`/`check-root-entries`；`check-manifests-guard` 若仍为 M24 台账基线红，记录 KNOWN-RED 并证明与本任务无关。
5. 活文件旧路径 0 命中：`components/linux`、`components/ltp`、`tests/unit/linux`、`tools/linux`（排除 `.tao/archive/**`、历史任务书/ADR/changelog 叙述、以及 `kernel/linux/patches/**` 内补丁正文——逐条列豁免）。
6. 注入：把 `Makefile` 某目标指回旧路径（或删 `kernel/tools/linux/paths.py`）⇒ 对应门控红；`cp`+md5 还原后回绿。
7. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改上述路径相关文件 + `kernel/**` + 本任务书；不改补丁内容、不改 `spec/`/`.tao/contracts/`、不改内核/QEMU/gem5 行为。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-kernel-001/`。
- 主工作树可能有他会话的在途修改（如 `components/chipyard/**`）：**不要动**；本任务只在自己的 worktree 内提交。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` PASS=35 FAIL=0（rc=0；`BASE=f943a0fdf`，一律按 `BASE`..HEAD/工作树的变更集口径派生，不假设工作树或未跟踪状态）。112 份 `.patch` 与 `BASE` 旧路径 `cmp` 逐字节相同（相似度均 100%），2 个 `series` 100%，184 个迁移文件全为 rename。`make check-linux-k0` 146/146 rc=0；`make check-linux-k6` 111/111 rc=0；`check-config-pins` rc=0（88 项）；`check-patch-tree` rc=0（13 sets/536 patches）；`--source-state` 的 linux/ltp 均 `count=1 clean=True content=OK`；`manifest-check` rc=0；`check-linux-toolchain`（含 `--report --check` 同源比对）rc=0；`check-component-changelog`（含 9 类注入 self-test）rc=0；`check-writer-guards` 35/35；`check-comment-refs`/`check-dirs`/`check-root-entries`/`check-tasks`/`check-knowledge-refs`/`check-tests-index`（517 条）/`check-test-artifacts` rc=0。LTP 新 manifest 路径抽验：私有源树 `apply_series --component ltp` → `1 applied`，重跑 `already applied`。
**修改文件**：184 rename（`components/linux`→`kernel/linux`、`components/ltp`→`kernel/ltp`、`tests/unit/linux`→`kernel/tests/unit/linux`、`tools/linux`→`kernel/tools/linux`）+ 新增 `kernel/README.md` + 30 修改：`Makefile`；`manifests/components.lock.toml`、`components/.manifests.toml`；`tools/infra/{check_component_changelog,check_comment_refs,check_writer_guards,writer_guard,musl_sigframe_probe}.py`、`tools/testcases/{check_test_artifacts,longrace_matrix,longrace_sched}.py`、`tools/qemu/check_syscall_abi.py`；`tests/ee-system/{system_lib.py,system_init.c}`、`tests/shared/init/init.c`；`userland/busybox/build.py`、`userland/images/minifs/make_initramfs.py`、`userland/images/rootfs/{README.md,boot.py,build_boot_kernel.py,build_rootfs.py,make_boot_initramfs.py}`、`userland/tests/check_userland.py`；`docs/{Process-07,Process-08}`、`docs/TestReports/M14-K0-toolchain-gaps.md`、`README.md`、`components/musl/README.md`、`.tao/knowledge/{MEMORY.md,discussing.md}`；另加本任务书（状态/完成区/审阅记录）。
**验收结果**：变更集（`git diff --name-status -M BASE`）= 216 项 = 184 R + 1 A（新增 `kernel/README.md`）+ 31 M（30 迁移相关 + 本任务书）；`--summary` 的 184 行 rename 与 `--name-status` 的 R 行数互证，create 仅 1 条（名称精确匹配）、delete 0；已提交 215 项，工作树另有本任务书 1 项（`git status -uall` = 1）。注入（独立 phase 目录，未复用默认段）：`Makefile` 目标指回旧路径 ⇒ `check-config-pins` rc=2；`parents[4]→parents[3]` ⇒ rc=2（`ModuleNotFoundError`）；两者 `cp`+md5 还原（md5 前后相等）后 rc=0。L1 `make -k check` 除 4 条非本任务红外全绿：`check-manifests-guard`（基线红，`HEAD` 版 `.tao/knowledge` 清单无 `milestones-m24.md` 条目，与本任务无关）、`check-milestones-fresh`（他人 worktree `m24-testcases-004` 台账在「待开始」）、`check-run-artifacts`（他人 `m24-testcases-00{1,2}` 日志命名）、`check-temp-dirs`（他人 4 个陈旧临时目录，mtime 均早于本会话）。
**新发现/坑**：① 纯 slash 字符串替换会漏 `from tests.unit.linux import ...`（dot 模块形）与 `Path(...) / "tests" / "unit" / "linux"`（分段 Path 形）；前者只在 `--inject`/部分探针触发，靠 `--help` 全量扫才暴露 ⇒ 迁移须同时处理三种形态。② `check_toolchain` 的人读报告与矩阵同源逐字比对（仅豁免「生成时间/机器指纹」两行）⇒ 路径改动必须同步改 `docs/TestReports/M14-K0-toolchain-gaps.md`，否则 L1 红。③ `check_comment_refs`/`check_component_changelog` 的扫描面按目录名固定，须显式加 `kernel`（否则覆盖面静默缩小）。④ `git diff -M --summary <pathspec>` 会丢 rename 配对，审计变更须用无 pathspec 的全量 `-M` diff。⑤ 证据脚本**不得**把「未跟踪 / 工作树状态」当不变量（WIP 提交即翻红）：一律按 `BASE` 的 `--summary`/`--name-status` 变更集派生。
**遗留问题**：无本任务遗留。上列 4 条 L1 红均属他人会话/基线状态。`check-linux-k5`/`check_k1`/`check_k2`（L2/L3 多镜像重建）未跑全量，已以全脚本 `--help` 导入 + `check-linux-k0`/`k6` 覆盖其消费的路径常量与导入。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行审查了 184 个 rename 的实际改动（49 个非 100% 文件的 diff 逐块过）、`Makefile` 路径块、两个 manifest、5 个 infra 门控、3 个 testcases 门控、`userland/**` 的 8 处导入、`tests/ee-system`、文档与新增 `kernel/README.md`。判决：可交验，无未修 finding。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 `from tests.unit.linux`（dot 模块形）漏改 | ✅已修 | 10 个探针/门控脚本改 `kernel.tests.unit.linux` | 全脚本 `--help`：0 失败（`suite_checks.py` 无 CLI 除外）；K0/K6 重跑绿 |
| F2 `Path(...) / "tools" / "linux"` 等分段 Path 漏改 | ✅已修 | 24 文件（含 `userland/**`、`tools/qemu`） | K0 146/146、K6 111/111 |
| F3 `check_config_pins.SCRIPTS_DIRS` 仍指旧目录 | ✅已修 | 改 `Path("kernel")/...` | 深度回退注入 ⇒ rc=2；还原 ⇒ rc=0 |
| F4 工具链人读报告与矩阵不同源 | ✅已修 | 同步报告 4 处路径行 | `--report --check` PASS |
| F5 `check_comment_refs` 扫描面丢 kernel | ✅已修 | `SCAN_ROOTS` 加 `kernel`、`MACHINE_FILES` 改新路径 | report rc=0 |
| F6 `check_component_changelog` 扫描面/自测 | ✅已修 | `SURFACES` 加 `kernel` + kernel changelog 注入 | `--self-test` PASS（9 类） |
| F7 新增 `kernel/README.md` 写了自己的旧路径 | ✅已修 | 改写措辞/新路径 | 未豁免旧路径命中 0 |
| F8 `writer_guard.py`/`userland/**` 的 `from tools.linux` 漏改 | ✅已修 | 8 文件改 `kernel.tools.linux` | `check-writer-guards` 35/35 |
| F9 证据脚本 S1 期望值与 series 断言口径错 | ✅已修 | 现场派生（`git ls-files kernel`）+ 精确匹配 | `run5` PASS=34 FAIL=0 |
| F10 L2 的 `check_k5/k1/k2` 未跑全量 | ⏸延后 | — | 需多镜像重建；以 `--help` 导入 + K0/K6 覆盖其路径常量与导入 |
| F11（reviewer 阻断）证据脚本 S1 把「`kernel/README.md` 未跟踪」当不变量，WIP 提交后恒红 | ✅已修 | S1 改按 `git diff -M --summary/--name-status "$BASE"` 派生：rename 与 R 行数互证、create 仅允许 `kernel/README.md`（名称精确匹配）、delete=0；补丁清单改从 `--name-status` 取，不再读 `git ls-files`/未跟踪状态 | `run7` PASS=35 FAIL=0 rc=0；两路注入仍 rc=2、`cp`+md5 还原后 rc=0 |

判决（第 2 轮返工）：S1 口径已改为变更集派生，交付态（HEAD `c076ace3d`）可复现；迁移本体未动。

#### 第 1 轮 reviewer 验收

**判决：Needs Revision**（唯一阻断 = 证据脚本重跑 2 项红；其余硬约束与验收项均由我独立复核通过）。

**重跑记录（我自己的输出 / 退出码）**
- 文件集：`git diff --name-status -M <BASE>` = 216 = 1 A + 31 M + 184 R（M 去掉本任务书 = 30，与完成区逐项相等）；`git diff -M --summary <BASE>`（无 pathspec）= 184 rename + 1 create；R100=135、RM=49；rename 去向 components→kernel 119 / tests→kernel/tests 50 / tools→kernel/tools 15；旧四目录已不存在。
- 逐字节：116 份 `.patch` + 2 份 `series` 全量 `git show <BASE>:<旧> | cmp - <新>` ⇒ 全部相同（覆盖「≥8 个含 .patch/.lds/.yaml」；`.lds`/`.yaml` 属 49 个 RM，其 diff 亦仅路径）。
- 非路径改动 = 0：216 项 diff 反向路径归一后比对 +/- 行多重集 ⇒ 36 文件纯路径、45 残差逐条归因（`parents[]` 深度 41 / 两门控扫描面加 `kernel` / manifest 删 linux,ltp / 本任务书与新增 README）。`parents[]` 按新目录**独立重算** `len(file.parent.parts)`：`kernel/**.py` 40 处全相等、0 失配。
- 门控（rc 全 0）：`make check-config-pins` 88 项；`make check-linux-k0` 146/146；`make check-linux-k6` 111/111；`check_patch_tree.py` 13 sets/536 patches；`--source-state linux`/`ltp` 均 count=1 clean=True content=OK；`make manifest-check` PASS；`check-component-changelog` 48 项；`check-writer-guards` 35/35；`check-comment-refs`、`check-tasks`、`check-knowledge-refs`、`check-tests-index` 517、`check-dirs`、`check-root-entries`、`check-test-artifacts`、`check-linux-boot-contract` 均 rc=0。
- 独立注入（`cp`+md5，非工程师自检）：① `Makefile` 的 `check-config-pins` 目标改回旧路径 ⇒ rc=2（No such file）；还原 md5 相等 ⇒ rc=0。② `kernel/tools/linux/paths.py` `parents[3]→parents[2]` ⇒ `check-linux-k0` rc=2（`kernel/manifests/components.lock.toml` 找不到）；还原 md5 相等 ⇒ rc=0（146/146）。
- 豁免 21 条：旧路径扫描命中 21 文件，与豁免清单 `diff` **完全相等**；全为精确文件路径、无通配无目录条目。构成 = 已验证任务书 8 + ADR 3 + changelog 5 + 补丁正文 3 + 契约 2（被豁免的 7 份他人任务书状态均「已验证」）。
- `make -k check`（`L1_EXIT=2`）仅 4 红，均与本任务无关：`check-manifests-guard`（`milestones-m24.md` 未登记，该文件 BASE 已在、本任务只改 MEMORY/discussing）；`check-milestones-fresh`（他人 `m21-testcases-008` 有 worktree 未入表）；`check-run-artifacts` 48 项全在他人会话 `m24-testcases-005` 日志目录；`check-temp-dirs` 5 项目录均非本任务。其余 L1 全绿。
- **快照对账**：验收前 `git status --porcelain -uall` = 0 行（HEAD `c076ace3d`）；验收后同样 0 行、HEAD 未变；`Makefile` md5 `b5ac91fe154d7e214250407e3c5d3399`、`kernel/tools/linux/paths.py` md5 `68460fc95aa7ff99390bc2d393b385df` 前后均等于 HEAD 版；与完成区「修改文件」逐项对账 = 30 修改 + 本任务书 + 184 rename + 1 新增，无多无少。

**阻断项（唯一）**：仓库根执行运行期证据目录内的 `run.sh`（参数 `rev1`）⇒ `PASS=32 FAIL=2`、`exit=1`：
- `[FAIL] S1 kernel/ 已跟踪文件全部为 rename | 期望=185 实际=184`
- `[FAIL] S1 无 create/delete 条目 | 期望=0 实际=1`

根因：`run.sh` 把「`kernel/README.md` 未跟踪」当不变量；architect 的 WIP 提交（21:22:45，晚于工程师 run5 的 21:14）已把它入库 ⇒ `git ls-files kernel`=185、summary 多出 1 条 create。状态不可逆，重试无法回绿。
**改法**：`run.sh` S1 改按 `git diff -M --summary <BASE>` 派生——create 只允许 `kernel/README.md` 这 1 条（期望 1 且行名匹配该文件），rename 数与 `git diff --name-status -M <BASE>` 的 R 行数互证；同时把完成区「184 行全 rename、无 create/delete」「`git status -uall` = 216 项」改写为变更集口径。预期：重跑 `run.sh` `rev2` ⇒ `PASS=34 FAIL=0`、`exit=0`。

**约束核验**：不 commit / 不 push ✓（HEAD 未变，我没有新提交）；未改补丁内容 ✓（116 份逐字节）；未改 `spec/`、`.tao/contracts/`、`contracts/` ✓（diff 为空）；未改内核/QEMU/gem5 行为 ✓（仅路径 / import / `parents[]` / 措辞）；改动范围 = 上述路径相关文件 + `kernel/**` + 本任务书 ✓；主工作树在途改动未动 ✓。

**Finding（不阻断，供裁定）**：`contracts/linux-boot.yaml` 的一致性注释仍写旧路径。已核实**不触发任何门控**——`check-comment-refs` 的 `NORMATIVE_ROOTS` 显式含 `contracts`、`.tao/contracts`（其 `--check` 输出 0 条 contracts 命中），`check-linux-boot-contract` 与 K0 K11 只读字段不读注释（rc=0），`check-knowledge-refs` 只查运行期引用悬空与小节互指（rc=0）。改它**不是** `spec/`/`.tao/contracts/` 语义或版本升级（纯注释指针、不动 ABI 值与 version），但 `contracts/` 不在本任务允许改动清单内，且同族 `.tao/contracts/contract-linux-boot.md` 的 `tools/linux/...` **迁移前即错径** ⇒ 建议另立小件两条一并改、并从豁免清单摘掉这 2 条；本任务不改，不阻断。

#### 第 2 轮 reviewer 验收

**判决：Accepted**（第 1 轮唯一阻断项已修复并由我独立复现；迁移本体未动，全部硬约束守住）。

**静态核（`run.sh` S1）**
- 已无 `git ls-files kernel`、无未跟踪/工作树状态假设（仅剩一句说明注释）；一律由 `git diff -M --summary/--name-status "$BASE"` 派生。
- create 断言 = 字面量 `1:kernel/README.md` 对 `$n_create:$create_names`（names 经 sort+paste，多一条或改名即不等）；delete 断言 = `0`。
- rename 互证实现正确（`grep -c '^ rename '` ↔ `awk '$1 ~ /^R/'`）；补丁清单从 `--name-status` 取、与 `find … -name '*.patch'` 两个独立来源互证；series 查 `R100` 且第三列精确匹配。

**绿跑（我执行）**：仓库根执行运行期证据目录内的 `run.sh`（参数 `rev3`）⇒ `PASS=35 FAIL=0`、`exit=0`；S1 七条全 PASS（rename 184=184、create `1:kernel/README.md`、delete 0、补丁 112=112、逐字节 112=112、R100=0、series=2）。

**注入（我自己执行，`cp`+md5，非工程师自检）**
- ① `Makefile` 的 `check-config-pins` 目标指回旧路径 ⇒ **rc=2**（No such file）；`md5sum -c` OK ⇒ rc=0（88 项）。
- ② `kernel/tests/unit/linux/check_config_pins.py` `parents[4]→parents[3]` ⇒ **rc=2**（`ModuleNotFoundError: No module named 'kernel'`）；`md5sum -c` OK ⇒ rc=0（88 项）。
- 脚本自带 S5 两路亦 red rc=2 / green rc=0、md5 前后相等。

**S1 可达 FAIL（我自己制造）**
- A `kernel/README.md` 改名 ⇒ **rc=1**，`[FAIL] S1 create 条目 | 期望=1:kernel/README.md 实际=0:`；`mv` 回 + md5 OK。
- B 给 `kernel/linux/patches/arch/dadao/Kconfig.debug.patch` 加 1 行 ⇒ **rc=1**，三条 FAIL（逐字节 112→111、R100 0→1、`check-patch-tree` rc=1）+ `drift:` 打印；`cp` 回 + md5 OK。
- 两者还原后重跑 ⇒ `PASS=35 FAIL=0`、`exit=0`。

**门控（我自己的重跑，rc 全 0）**：`check-config-pins` 88 · `check-linux-k0` 146/146 · `check-linux-k6` 111/111 · `check_patch_tree` 13 sets/536 · `--source-state linux|ltp` 均 count=1 clean=True content=OK · `manifest-check` PASS · `check-component-changelog` · `check-writer-guards` 35/35 · `check-comment-refs` · `check-tests-index` 517 · `check-dirs` · `check-tasks` · `check-knowledge-refs` · `check-root-entries` · `check-test-artifacts`。

**约束核验**：不 commit/push ✓（HEAD 仍 `c076ace3d`，我无新提交）；迁移本体未动 ✓（变更集仍 216 = 184 R + 1 A + 31 M，116 份 `.patch` 我再逐字节 `cmp` 全同，`Makefile`/`kernel/tools/linux/paths.py`/`check_config_pins.py` md5 与第 1 轮一致）；未改 `spec/`、`.tao/contracts/`、`contracts/` ✓；终态工作树仅本任务书 1 项 ✓。

**Finding（均不阻断）**
1. `run.sh` 第 41 行的 rename 互证两支同源于同一次 `git diff`（跨格式一致性检查，非独立证据）；建议改与「create=1 + delete=0 + 变更集总数」互证。该属性本轮另有 A/B 两条可达 FAIL 兜底，故不阻断。
2. `git diff "$BASE"` 看不见未跟踪文件 ⇒ create 断言只覆盖已入库/已入索引的新增（A 实测 `0:` 而非「改名后的名字」，仍 FAIL）；游离未跟踪文件靠完成区 `git status -uall` 口径兜底，建议收尾显式核这一项。
3. 完成区「已提交 215 项，工作树另有本任务书 1 项」实测为 **216 项已全部在 HEAD**（`git diff --name-status -M BASE HEAD` = 216，任务书 WIP 版已入库），工作树 1 项是同一文件的在途修改；数字笔误，按文档级记 finding。
4. 完成区「L1 4 红」的归因（`m24-testcases-004` / `m24-testcases-00{1,2}` / 4 个陈旧目录）与我第 1 轮实测（`m21-testcases-008` / `m24-testcases-005` / 5 个）不一致；红**条数** 4 与「均与本任务无关」的结论成立，具体条目属笔误/漂移。
5. 承接第 1 轮：`contracts/linux-boot.yaml` 旧路径注释仍待裁定（已实测不触发任何门控）。

#### 提交审计（architect）

**档位**：`WIP:`（任务状态=待验收，reviewer 尚未给出最终 Accepted）。

**文件集对账**：`git status -uall` = 216 项 = 135 R + 49 RM + 31 M + 1 untracked（`kernel/README.md`），与完成区「修改文件」逐项一致；`git diff -M --summary BASE`（不带 pathspec）= 184 行**全 rename**、无 create/delete；112 份组件 `.patch`（111 linux + 1 ltp）+ 2 `series` 100% 逐字节，另 4 份 kselftest `.patch` 亦 100%（含 `R100` 135 份）。

**非路径改动审计**：31 M + 49 RM 逐文件 diff 复核——仅路径/import/`parents[N]` 深度/文档措辞改动，**0 功能改动**。

**manifest**：`patch_dir`/`patch_series` 改指 `kernel/linux|ltp`；`components/.manifests.toml` 移除 linux/ltp（`subdirs` + `subdir_owners`）。✓

**旧路径豁免 21 条**（逐条核，无目录级通配）：历史任务书 8 + ADR 3 + changelog 5 + 补丁正文 3 + 契约成对 2；未豁免 **0 命中**。
- 契约成对 2：`contracts/linux-boot.yaml:5`（`tests/unit/linux/check_boot_contract.py` 旧径）与 `.tao/contracts/contract-linux-boot.md:13`（`tools/linux/check_boot_contract.py`，迁移前即错径）；均属「一致性由 X 校验」注释、非代码依赖，不改内容、不触发门控，按约束「不改 .tao/contracts/」+ 契约成对豁免。

**门控抽核 rc**（复用运行期证据 + 独立复跑快门控）：`check-config-pins` 88 项 rc=0；`check-component-changelog` 48 项 rc=0；`check-writer-guards` 35/35 rc=0；`check-comment-refs` rc=0（REPORT）；`check-tests-index` 517 rc=0；`check-dirs` rc=0；`check-root-entries` rc=0；`manifest-check` rc=0；`check-linux-k0` 146/146、`check-linux-k6` 111/111（运行期证据）。

**L1 `make -k check` 4 红**（均他人/M24 基线，逐条附证据）：`check-manifests-guard`（`.tao/knowledge/milestones-m24.md` 未在 files 登记）；`check-milestones-fresh`（`m24-testcases-004` 有 worktree 但台账在「待开始」）；`check-run-artifacts`（`m24-testcases-00{1,2,3}` 日志命名 518 项）；`check-temp-dirs`（`m23-final`/`timing-probe`/`m14-linux-005`/`m22-testcases-006-review` 4 陈旧目录，均非本任务）。与本迁移无关。

**提交**：`WIP: m23-kernel-001 建立 kernel/ 并迁移 Linux/LTP`（216 文件显式暂存，含 rename 与 `kernel/README.md`）。
