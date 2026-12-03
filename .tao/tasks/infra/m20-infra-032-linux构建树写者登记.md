# m20-infra-032: linux 构建树写者登记（入口自登记 + 按构建树粒度）

**模块**：infra
**项目里程碑**：M20
**依赖**：无（复用 `tools/infra/writer_guard.py::register_writer`，源自 `m20-integ-009`；无前置任务）
**可并行分片**：否（单区域 `tools/linux/make_{defconfig,vmlinux,initramfs}.py` + `tools/infra/writer_guard.py` + `tools/infra/check_writer_guards.py` + `docs/Process-0x` + issue 台账，同组件同门控，不可并行）
**预估**：2 h（用户 2026-12-03 定；ISS-462 复核建议落点同）
**档位**：中改（复核 ≤40 min）
**状态**：待验收
**执行环境**：本地

## 背景

`ISS-462`（P2，2026-12-03 用户定「能修全修」）：「同组件单写者」按组件划分不够，实际冲突发生在**共享 linux 构建树** `.work/build/linux`（症状 `make_defconfig … did not survive olddefconfig`、K1 镜像混入他人 `CONFIG_DADAO_K2_SELFTEST_UNKNOWN=y`）。`Makefile:137-144` 已把 `linux-defconfig/linux-vmlinux/linux-initramfs` 纳入 `WRITER_TARGET_COMPONENTS`（Makefile 目标级护栏），但探针/脚本**直调**写共享构建树的路径不经过 Makefile 包装。

**现状（`m20-integ-009`，2026-11-30 已落地一部分）**：`tools/infra/writer_guard.py` 已新增 `register_writer(component, target)`（rc 75 fail-closed，拒绝外来 live writer），并已接线到：

- `make_defconfig.py::apply_config_lines()`（L247）、`make_defconfig.py::main()`（L312）；
- `make_vmlinux.py::main()`（L231）。

**仍未覆盖的缺口（本任务补）**：

1. `make_initramfs.py` 写 `.work/build/linux/initramfs/`（`linux_initramfs_dir()`）与 `manifest.json`，**未自登记**，却被 `tests/unit/linux/check_k0.py`/`check_k6.py`/`memras_probe.py`、`tests/ee-system/system_lib.py`、`tools/linux/make_ldso_image.py`、`tools/linux/suite/make_image.py` 等直调（`import make_initramfs`）。
2. **按构建树粒度未实现**：现有三处 `register_writer("linux", …)` 硬编码 `"linux"` 组件，无视 `DADAO_LINUX_BUILD`（`paths.py::linux_build_dir()` 的私有重放覆盖，`private_source.sh` 导出）。私有 build root 的写者仍登记 `"linux"` ⇒ 与共享根**假冲突**（本应可并行）。
3. `check_writer_guards.py`（L1）只有 S1–S4 + W1–W5，**无 S5**：不机械断言「`make_*.py` 入口仍自登记」，接线会悄悄腐烂。
4. 无并发 `make_defconfig` 测试；文档未补「构建树写者由入口自登记」；`ISS-462` 未关。

## 范围（逐条）

### 1. 入口自登记补全（复用 register_writer）

- 核实 `make_defconfig.py`（`apply_config_lines` + `main`）、`make_vmlinux.py`（`main`）已自登记（现状核实，不重写）。
- **补 `make_initramfs.py`**：在其写 initramfs staging 的入口（`main()` 或等价写点）加 `writer_guard.register_writer(…)`，覆盖所有写 `.work/build/linux/initramfs/` 的直调路径。

### 2. 按构建树粒度登记（核心）

- 把硬编码 `"linux"` 改为**从实际 build root 派生**：`writer_guard.component_of(linux_paths.linux_build_dir())`（`.work/build/linux` → `"linux"`；`DADAO_LINUX_BUILD` 私有根 → `None`）。
- `None`（私有/其它 build root）⇒ **不登记**（不同 build root 可并行）；`"linux"`（共享根）⇒ 登记，外来 live writer 时 `register_writer` 已 fail-closed（rc 75 + stderr REFUSED，即「rc=2 或明确报错」口径）。
- 三入口（defconfig/vmlinux/initramfs）统一此派生逻辑；`register_writer` 需支持「component 为 `None` 时跳过登记」，或调用方在 `None` 时跳过（二者取一，向后兼容：`--self-test` 与 `check_writer_guards.py` W1–W5 不回归）。

### 3. 机械断言 S5（check_writer_guards.py）

- 加 S5：断言 `tools/linux/make_defconfig.py`、`make_vmlinux.py`、`make_initramfs.py` 仍各含 `writer_guard.register_writer(`（或统一入口调用点）；任一口径缺失 ⇒ FAIL。并入 `_locked-check`（同 S4 挂法）。

### 4. 测试（并发 + 串行 + 注入）

- 两个进程同时走 `make_defconfig`（一个经 `make linux-defconfig`、一个经探针直调 `apply_config_lines`）⇒ 第二个被拒 rc 75 且可诊断（stderr 点名 writer/pid/target），不写坏 `.config`。
- 串行（无 live writer）时正常通过。
- 注入：临时去掉登记调用 ⇒ 复现互踩（两个写者并行写共享 `.config`）或门控红；`cp`+md5 还原 ⇒ 回绿。

### 5. 文档 + 不动项

- `docs/Process-07`（或 Process-01）补一句「构建树写者由入口自登记（make_defconfig/make_vmlinux/make_initramfs），不经 Makefile 包装的直调同样受护栏」。
- 不改 `GATE_LOCKED_TARGETS` / `WRITER_TARGET_COMPONENTS`（Makefile 目标级护栏行为不变）；不改 `spec/`、`.tao/contracts/`；不升版本号。

### 6. 关 issue

- `ISS-462`：`status` → `closed`、`closed_in: M20`、`resolved_by: m20-infra-032`，`python3 tools/infra/check_issues.py --update` 同步 `manifests/issues-counts.lock.toml` 计数基线。

## 验收

1. 三入口（`make_defconfig.py`/`make_vmlinux.py`/`make_initramfs.py`）均自登记（`grep register_writer` 命中），且从 build root 派生组件（非硬编码 `"linux"`）；`DADAO_LINUX_BUILD` 私有根时不登记、共享根时登记。
2. `check_writer_guards.py` S5 断言在 master 基线全绿；注入去掉某入口登记 ⇒ S5 红（可达 FAIL），`cp`+md5 还原 ⇒ 回绿。
3. 并发测试：两进程同时 `make_defconfig` ⇒ 第二个 rc 75 + REFUSED 诊断；串行 rc 0；注入去掉登记 ⇒ 复现互踩/门控红；还原 ⇒ 回绿（真实 rc + 输出贴 `run.sh`）。
4. `make check-writer-guards`（L1 门控）全绿；`make check` 相关门控无回归（`GATE_LOCKED_TARGETS` 行为不变）。
5. `git diff` 逐行核对：仅 `tools/linux/make_{defconfig,vmlinux,initramfs}.py` + `tools/infra/writer_guard.py` + `tools/infra/check_writer_guards.py` + `docs/Process-0x` + `.tao/knowledge/issues-left.yaml` + `manifests/issues-counts.lock.toml`；无 Makefile 改动。
6. `ISS-462` closed，`resolved_by: m20-infra-032`，issues 计数基线递减。

## 约束

- 独立 worktree（分支 `m20-infra-032`）；不写共享源树/安装根、不提交 git（由 architect 收尾显式 staging 提交）。
- 证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、审阅记录每轮 ≤40 行、无运行期具体路径（`.work/**` 一律 FAIL）。
- 只动本任务书列出的文件；越界改动须在完成区披露。
- 复用 `writer_guard.register_writer`，不新造登记机制；`register_writer` 改动向后兼容（`--self-test` 与 `check_writer_guards.py` W1–W5 不回归）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh`：36/36 PASS（rc=0，含注入红/还原绿）；`make check-writer-guards` 30/30 PASS（rc=0）；`make check` L1 rc=0；`check_issues.py` rc=0。
**修改文件**：`tools/infra/writer_guard.py`、`tools/infra/check_writer_guards.py`、`tools/linux/make_defconfig.py`、`tools/linux/make_vmlinux.py`、`tools/linux/make_initramfs.py`、`docs/Process-07-门控分层规范.md`、`.tao/knowledge/issues-left.yaml`、`manifests/issues-counts.lock.toml`（无 Makefile 改动）。
**验收结果**：① `make_initramfs` 直调共享根（有活跃写者）⇒ rc 75、stderr `REFUSED` 点名 target/pid，共享 `.config` md5 不变；② 同一写者活跃下 `DADAO_LINUX_BUILD` 私有根真实构建 rc 0（不登记、可并行）；③ `make linux-defconfig` 先经 Makefile 注册，直调 `make_defconfig.py` 第二者 rc 75 `REFUSED`；④ 无写者时探针自登记且不被拒（串行）；⑤ 注入删 `make_initramfs` 登记 ⇒ `check_writer_guards` S5a 红（rc=1），`cp`+md5 还原 ⇒ 回绿；注入删 `make_defconfig` 登记 ⇒ 探针绕过护栏（不再 rc 75），还原后复现 rc 75。三入口组件均由 `component_of(linux_build_dir())` 派生（共享=`linux`，私有=None）。
**新发现/坑**：`Makefile` 的 `WRITER_TARGET_COMPONENTS` 目标级登记仍写死 `linux`，故 `make linux-* DADAO_LINUX_BUILD=<私有>` 仍会与共享根假冲突（任务明确禁改 Makefile；本次只保证入口直调/探针/私有根并行）。`make check` 首轮红为他人台账 R1 与陈旧临时目录，merge master + 清空该空目录后回绿，非本任务回归。
**遗留**：已登记 `ISS-m20-552`（`writer_guard.run` 按 build root 派生，不动 Makefile）
**复核**：第 1 轮 Accepted（2026-12-04；30/30、run.sh 36/36、独立注入硬编码 ⇒ S5b/S5c 红/还原绿）

## 审阅记录

#### 第 1 轮 engineer 自审

自主逐行审查 `register_writer`、三入口调用点、S5 与证据脚本；findings 与处置：

- F1（✅已修）证据脚本的 holder 与「共享根直调」未传 `DADAO_WRITER_STATE_DIR`，会写真实 registry。两处调用加测试状态目录；复验 phase 2/3 绿、真实 registry 无残留。
- F2（✅已修）证据脚本 grep 模式用双引号包住含反引号的期望串 ⇒ 触发命令替换（误跑一次 `make defconfig`）。改为单引号字面量匹配；复验 phase 6 绿、共享 `.config` md5 前后一致。
- F3（✅已修）并发用例先起 holder，使 make-side 也被入口拒绝，无法证明「Makefile 先登记再跑叶子」。重排：holder 只用于 initramfs 私有根并行；并发段先 make-side（桩 make 睡眠）再探针；注入段复用 make-side 活记录。复验 phase 5/6 绿（make-side rc=2 且日志命中 FAIL 行；探针 rc=75 点名 pid/target）。
- F4（✅已修，设计）`register_writer(None)` 静默会令「为何没登记」不可诊断。改为返回 `[]` 并向 stderr 打「not a shared guarded tree … parallel-safe」；phase 4 断言该提示存在且构建 rc=0。
- F5（✅已修）S5 仅断言 `register_writer(` 存在仍允许写死组件名。增 S5b（必须含 `component_of(`）与 S5c（禁 `register_writer("linux"`）；`make check-writer-guards` 30/30，注入后 S5a 红。
- F6（❌不修）Makefile 目标级对私有 build root 仍登记 `linux`。任务明确禁改 Makefile / `WRITER_TARGET_COMPONENTS`；完成区「新发现」与文档已披露入口级边界。

逻辑/兼容性：`register_writer` 仅把首参放宽为 `str | None`，`make` 侧 `begin` 路径不变；三入口同进程二次调用（`main`→`apply_config_lines`）走既有 nested 分支，无重复记录。未发现新的未测边界。

#### 第 1 轮 reviewer 验收

**重跑（仓库根，2026-12-04 00:02–00:17，reviewer 亲自执行，不采信完成区转述）**

- `python3 tools/infra/writer_guard.py --self-test` → **rc=0（9/9 PASS）**；`python3 tools/infra/check_writer_guards.py` → **rc=0，`30/30 PASS`**（S5a/S5b/S5c 均 `entries=3 (live count)` 现场计数）；`make check-writer-guards` → **rc=0，30/30 PASS**。
- 运行期证据目录内 `run.sh` → **rc=0，`checks=36 failures=0` / `EVIDENCE PASS`**：共享根直调 `rc=75`+`REFUSED` 点名 holder pid/target；同写者活跃下私有根 `rc=0` 且 manifest 落盘；并发第二者 `rc=75` 点名 make-side pid；串行自登记不被拒；注入后 `S5a` 红 rc=1 → 还原 30/30；共享 `.config` md5 前后同值。主工作树执行同脚本 → **rc=2**（`refusing to run in the main worktree`），仓库根判据实测有效。
- **reviewer 独立注入**（非 engineer 自检）：`tools/linux/make_vmlinux.py` 组件改回硬编码 `"linux"` → `check_writer_guards` **rc=1**（`S5b`/`S5c` FAIL，28/30）、同 `run.sh` **rc=1**（`check-writer-guards baseline rc` FAIL×2、`EVIDENCE FAIL`）；`cp`+md5 还原（`4a8092fd…` 与注入前逐字节相同）→ 门控 **30/30 rc=0**、`run.sh` **rc=0 / 36-36**。
- 五项门控全 **rc=0**：`check-knowledge-refs`、`check-manifests-guard`、`check-private-dirs`、`check-tasks`、`check_issues`（`60 open, 127 closed`；现场重数 `issues-left.yaml` = **27 open / 6 closed** = lock 值；`ISS-462` = `closed`/`M20`/`m20-infra-032`）；另 `check-temp-dirs`、`check-no-residue` rc=0，无未跟踪残留。
- **`make check`（L1）三次重跑均 rc=2，根因全为「分支落后 master」的外部变更、非本件**（变更集 9 文件不含 musl/补丁集/台账）：① 00:03 `check-musl-freshness` 4 项红——他人 00:03:57 正在重建 musl，主工作树复跑 **rc=0**；②③ 00:08 / 00:11 `check-patch-tree: musl 3 problem`——master 已合 `m20-infra-030`（改 `components/musl/patches/*`）而本分支未合，主工作树 `check-patch-tree` **rc=0（479 patches OK）**；分支 `check_milestones_fresh` **rc=1** = `R1 … m20-infra-033`（master `8374603e5` 已移入进行中，主工作树 rc=0）。三者均与本件无关，收尾合并 master 后须复跑。

**约束核验**：独立 worktree / 分支 `m20-infra-032`、代码未提交；变更集 = 9 文件 = 完成区披露 8 项 + 任务书自身（惯例不自列），无 Makefile / `spec/` / `.tao/contracts/` 改动（`Makefile` md5 全程 `19b7e219…` 不变）；三入口均以 `writer_guard.component_of(linux_paths.linux_build_dir())` 派生、私有根 → `None` 不登记（phase 4 实测 `rc=0`）；复用 `register_writer`（仅放宽 `str | None`），`--self-test` 与 W1–W5 无回归；证据脚本固定名 `run.sh` 落运行期证据目录；注入前后 `git status` 与 9 个交付文件 md5 逐项相同（任务书除外，本记录由 reviewer 写入）；全程未用 `git checkout/restore/stash`、未 `pkill`、未越出仓库根。

**范围判定（关键项）**：**不属本任务缺口** —— 任务书范围 5「不动项」明令不改 `WRITER_TARGET_COMPONENTS`、验收 5 要求「无 Makefile 改动」，背景已把 Makefile 目标级护栏记为既有覆盖、把缺口限定在三入口；engineer F6 如实披露，未越界。残留（`make linux-* DADAO_LINUX_BUILD=<私有>` 仍登记 `linux` ⇒ 与共享根假冲突，方向为过度互斥、不写坏树）判为**设计层遗留，提请 architect 定夺**：若认为 ISS-462「构建树粒度」须覆盖 make 侧，最小修法是在 `writer_guard.py` 的 `run` 路径按 build root 派生（**不动 Makefile、不改 `WRITER_TARGET_COMPONENTS`**，仍满足验收 5），可另立小任务或回开一轮。

**判决：Accepted**。非阻断 finding 2 条：A) `make check` 现场红 = 分支落后 master（musl 补丁集 + R1 `m20-infra-033`），收尾合 master 后复跑；B) `run.sh` 两处 grep 把 `entries=3` 写死（新增 `WRITER_ENTRIES` 会误红；方向保守、不弱化门控），建议改现场计数。
