# m20-infra-032: linux 构建树写者登记（入口自登记 + 按构建树粒度）

**模块**：infra
**项目里程碑**：M20
**依赖**：无（复用 `tools/infra/writer_guard.py::register_writer`，源自 `m20-integ-009`；无前置任务）
**可并行分片**：否（单区域 `tools/linux/make_{defconfig,vmlinux,initramfs}.py` + `tools/infra/writer_guard.py` + `tools/infra/check_writer_guards.py` + `docs/Process-0x` + issue 台账，同组件同门控，不可并行）
**预估**：2 h（用户 2026-12-03 定；ISS-462 复核建议落点同）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
