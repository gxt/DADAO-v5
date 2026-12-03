# m20-infra-034: writer_guard 构建树粒度收口（run 路径按 build root 派生）

**模块**：infra
**项目里程碑**：M20
**依赖**：m20-infra-032
**可并行分片**：是（单区域 `tools/infra/writer_guard.py` + `tools/infra/check_writer_guards.py` + `docs/Process-07` + issue 台账，同组件同门控，本身不可再拆，但可与其它不相交组件任务并行）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

`ISS-m20-552`（P3，2026-12-04 由 `m20-infra-032` 第 1 轮复核留的口子）：032 只把「构建树粒度」落到**入口自登记**（`make_defconfig/vmlinux/initramfs` 按 `writer_guard.component_of(linux_paths.linux_build_dir())` 派生，私有根 → `None` 不登记）；但 Makefile 目标级 `WRITER_TARGET_COMPONENTS` 仍写死 `linux`（`linux-defconfig:linux linux-vmlinux:linux linux-initramfs:linux`），故 `make linux-* DADAO_LINUX_BUILD=<私有>` 仍经 `writer-wrapped` → `writer_guard.py run --component linux` 注册 `linux` 组件 ⇒ 与共享根活跃写者**假冲突**（过度互斥、不写坏树）。032 验收 5 明令不改 Makefile，故未在 032 返工。

**处置方向（032 复核已定，最小修法）**：在 `writer_guard.py` 的 `run` 路径（`cmd_run`）按 build root 派生组件——**改「组件」而非「target 表」**，保持 Makefile 与 `WRITER_TARGET_COMPONENTS` 完全不动（仍满足 032 验收 5「无 Makefile 改动」）。

## 范围（逐条）

### 1. `writer_guard.py::cmd_run`（`run` 路径）按 build root 派生 `linux` 组件

- 当 `--component` 含 `linux` 时，用**实际构建根**派生（与三入口同口径：共享根 `.work/build/linux` → `"linux"`；`DADAO_LINUX_BUILD` 私有根 → `component_of` 返回 `None`）。
- 派生结果为 `None` ⇒ **该组件不登记**（不 `begin`，私有根可与共享写者并行）；仍正常运行目标命令（`subprocess.run(cmd, env=env, close_fds=False)` 不变）。
- 非 `linux` 组件（llvm/qemu/gem5/bootrom/sysroot/busybox）行为**完全不变**。
- `DADAO_LINUX_BUILD` 由用户/`private_source.sh` 传入 make 环境，`cmd_run` 内 `os.environ` 可见（Makefile `export DADAO_WRITER_STATE_DIR` 已示范 env 传递到重入 make 与子进程）。
- 实现方式由 engineer 定（惰性 `import tools.linux.paths` 读 `linux_build_dir()` 再 `component_of(...)`，或就地读 `DADAO_LINUX_BUILD` + `COMPONENTS["linux"]` 根派生），但须：**不引入 writer_guard ↔ linux 的硬耦合破坏其通用性**（惰性 import / 本地 try-import，`--help`/`--self-test` 无 linux 依赖仍可独立运行）；`--self-test` 与 `check_writer_guards` 的 W1–W5、S1–S5 不回归。

### 2. `check_writer_guards.py` 增 **S6**（机械断言，现场派生）

- 断言 `writer_guard.py` 的 `run`/`cmd_run` 路径对 `linux` 组件**现场按 build root 派生**（源码含派生逻辑：读 `DADAO_LINUX_BUILD` 或对 build root 调 `component_of(`），而非无条件透传 `--component linux`。
- 可达 FAIL 注入：把 `cmd_run` 派生逻辑改回「`linux` 无条件登记」⇒ S6 红（rc=1）；`cp`+md5 还原 ⇒ 回绿。
- 并入 `static_checks`（与 S4/S5 同挂法，`_locked-check` 已含 `check-writer-guards`）。

### 3. 测试（真实两条并行 + 共享根 fail-closed + 注入）

- **并行**：共享活跃写者在跑时（直接 `writer_guard.py run --component linux --target holder -- …sleep`，持 `linux` 记录但**不持 gate.lock**），`make linux-* DADAO_LINUX_BUILD=<私有>` **不被拒**（rc ≠ 75），第二条真实并行跑完（私有根构建 rc 0）。
- **共享根 fail-closed 不变**：共享活跃写者在跑时，`make linux-*`（无私有根）第二者仍 rc=75 + `REFUSED` 诊断。
- **注入**：把 `cmd_run` 派生改回写死 `linux` ⇒ 私有根下 `make linux-* DADAO_LINUX_BUILD=<私有>` 复现假冲突（rc=75）；`cp`+md5 还原 ⇒ 回绿。
- 证据脚本 = 运行期证据目录内固定名 `run.sh`（真实 rc + 输出）；日志命名 `<TASK-ID>-<purpose>.log`（如 `m20-infra-034-parallel.log`）。

### 4. 文档 + 不动项

- `docs/Process-07`（「入口自登记」段附近）补一句：`make` 目标级 `WRITER_TARGET_COMPONENTS` 的 `linux` 组件在 `writer_guard.py run` 路径按实际 build root 派生（私有 `DADAO_LINUX_BUILD` ⇒ 不登记、可并行），与入口自登记同口径。
- **不改 Makefile**（`WRITER_TARGET_COMPONENTS` 仍写死 `linux`，语义由 `writer_guard.py run` 在登记前按 build root 收窄）；不改 `spec/`、`.tao/contracts/`；不升版本号。

### 5. 关 issue

- `ISS-m20-552`：`status` → `closed`、`closed_in: M20`、`resolved_by: m20-infra-034`；`python3 tools/infra/check_issues.py --update` 同步 `manifests/issues-counts.lock.toml` 计数基线。

## 验收

1. `make linux-* DADAO_LINUX_BUILD=<私有>` 与共享活跃写者**可并行**：真实两条同时跑，第二条不被拒（rc ≠ 75），私有根构建 rc 0。
2. 共享根仍 **fail-closed**：共享活跃写者在跑时，`make linux-*`（无私有根）第二者 rc=75 + `REFUSED` 诊断（共享根行为不变）。
3. `check-writer-guards` 增 S6（现场派生断言）；注入写死 `linux` ⇒ S6 红（rc=1），`cp`+md5 还原 ⇒ 回绿；`make check-writer-guards` 全绿（含新增 S6，PASS 数现场派生）。
4. `check-patch-tree` rc=0、`check_issues` rc=0（`ISS-m20-552` = closed/M20/m20-infra-034，issues 计数基线递减）。
5. `git diff` 逐行核对：仅 `tools/infra/writer_guard.py` + `tools/infra/check_writer_guards.py` + `docs/Process-07-门控分层规范.md` + `.tao/knowledge/issues-m20.yaml` + `manifests/issues-counts.lock.toml`（+ 任务书自身）；**无 Makefile 改动**（`Makefile` md5 全程不变）。

## 约束

- 独立 worktree（分支 `m20-infra-034`）；不写共享源树/安装根；不提交 git（由 architect 收尾显式 staging 提交）。
- 证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、审阅记录每轮 ≤40 行、无运行期具体路径（`.work/**` 一律 FAIL）。
- 只动本任务书列出的文件；越界改动须在完成区披露。
- 复用 `writer_guard.component_of`/`register_writer`/`begin`，不新造登记机制；`run` 路径改动向后兼容（`--self-test` 与 W1–W5、S1–S5 不回归）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

按轮次追加，每次返工新增一轮，避免多轮记录混杂。

#### 第 1 轮 engineer 自审
（工程师自审 subagent 的意见、问题、判决及 finding 处置）

#### 第 1 轮 reviewer 验收
（审查者独立验证的重跑记录、约束核验、判决；Needs Revision 返工后，下一轮标 `第 2 轮`）
