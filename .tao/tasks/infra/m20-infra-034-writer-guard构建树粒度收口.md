# m20-infra-034: writer_guard 构建树粒度收口（run 路径按 build root 派生）

**模块**：infra
**项目里程碑**：M20
**依赖**：m20-infra-032
**可并行分片**：是（单区域 `tools/infra/writer_guard.py` + `tools/infra/check_writer_guards.py` + `docs/Process-07` + issue 台账，同组件同门控，本身不可再拆，但可与其它不相交组件任务并行）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：待验收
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
- **注入**：把 `cmd_run` 派生改回写死 `linux` ⇒ 私有根下 `make linux-* DADAO_LINUX_BUILD=<私有>` 复现假冲突——make 层实测 **rc=0**（`run` 路径 `begin()` 对并发写者只 WARN 并登记 `linux.<pid>.json`、不拒绝）；rc=75 假冲突只在**读方/直调入口**出现（证据 phase 4 第三方 `check --component linux` rc=75）。`cp`+md5 还原 ⇒ 回绿。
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

**测试结果**：证据 `run.sh`（运行期证据目录内）：`checks=52 failures=0` rc=0；`make check-writer-guards` 35/35 PASS rc=0（S6a/S6b/S6c、S1c 均现场计数）；`writer_guard.py --self-test` 9/9 rc=0；`make check-patch-tree` rc=0（"12 patch set(s), 480 patches OK"）；`check_issues.py` rc=0（12 open / 181 closed）。
**修改文件**：`tools/infra/writer_guard.py`、`tools/infra/check_writer_guards.py`、`docs/Process-07-门控分层规范.md`、`.tao/knowledge/issues-m20.yaml`、`manifests/issues-counts.lock.toml`、本任务书（`Makefile` md5 `b93b1684…` 全程不变，无 `spec/`、`.tao/contracts/` 改动）。
**验收结果**：① 共享 holder（`writer_guard.py run --component linux --target holder`，不持 `gate.lock`）活跃时，`make linux-initramfs DADAO_LINUX_BUILD=<私有>` rc=0、日志含「not registering a writer for 'linux'」、无 REFUSED、私有 manifest 落盘；② 同一 holder 下共享根直调 `make_initramfs.py` rc=75 + REFUSED 点名 target/pid，`make linux-initramfs` rc=2（make 把子进程 75 映射为 2）+ REFUSED，共享 initramfs manifest md5 前后同值；③ 确定性并行（stub make 私有根构建在飞）：第三方 `check --component linux` rc=0，注入无条件登记 ⇒ rc=75 假冲突复现；④ S6 注入：无条件登记 ⇒ S6b 红（gate rc=1）；写死组件 ⇒ S6a 红；清单列不存在文件 ⇒ S1c 红；均 `cp`+md5 还原后 35/35 回绿（md5 逐次对账）。
**新发现/坑**：① `make` 把 recipe 子进程的 rc=75 一律映射为 **2**，故「共享根 make 第二者 rc=75」在 make 层实测是 `rc=2 + REFUSED`；只有直调入口才是 rc=75 —— 证据两种都验。② 顺带修复（主会话追加）：`m20-chipyard-018`（`fd56e7ac9`）删掉 `tools/qemu/semantics_gate.py` 的 YAML 执行块（现仅 `--form-check` 静态读，不读受护栏二进制），条目录仍留着 ⇒ 主树 L1 该项红；已删该条目（S1 现场派生 `entries=16`）并加防漂移断言 `S1c`（清单里列的文件必须存在，删文件不删条目 ⇒ 红，已注入验证）。③ 私有根时 `run` 完全不碰 registry（`begin` 跳过），registry 不可用也不再阻塞私有构建。
**遗留问题**：无（`ISS-m20-552` = closed/M20/m20-infra-034；S1 基线红已在 ② 修掉，非 KNOWN-RED）。
**复核**：第 1 轮 Accepted（2026-12-04；52/0、独立注入无条件登记 ⇒ 13 FAIL/还原绿、35/35）

## 审阅记录

#### 第 1 轮 engineer 自审

自主逐行审查 `cmd_run`、S6/S1c、证据脚本；findings 与处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 空组件仍调 `begin`（建 state 目录 + 清全局 stale），与任务书「None ⇒ 不 begin」不符 | ✅已修 | `comps` 为空时跳过 `begin`，`paths=[]` 只影响 `end()`（空操作） | gate 35/35；证据 phase 3/4 私有构建 rc=0 且 status 无新记录 |
| F2 S6a 用整段 `cmd_run` 文本判定，注释里的 `component_of()` 就能满足 ⇒ 写死组件时误绿 | ✅已修 | 去注释后判定（`line.split("#")[0]`） | 注入 B（`derived="linux"`）⇒ S6a 红、gate rc=1；还原 ⇒ 绿 |
| F3 证据脚本编辑时把 `"$rc"` 与下一条 `grep` 拼成一行 ⇒ phase 2 rc 断言假红（`actual=75grep`） | ✅已修 | 拆行 | 重跑 phase 2 全 PASS |
| F4 主树 L1 `check-writer-guards` 红（S1：`semantics_gate.py` 条目录残留，根因 `m20-chipyard-018`） | ✅已修 | 删条目 + 新增 S1c 存在性断言（`READER_ENTRIES+WRITER_ENTRIES`） | `entries=16`；注入不存在的条目录 ⇒ S1c 红；还原 ⇒ 35/35 |
| F5 证据 phase 3→4 之间 holder 记录清除未等待，存在 75 的竞态 | ✅已修 | 加 `wait_gone` + 断言 | 重跑全 PASS（连续两次） |
| F6 `derived` 只接受 `"linux"`（其它 component_of 结果也跳过登记） | ❌不修 | — | 私有/异位根都不得登记 `linux`；共享树是唯一应登记处，语义正确 |

逻辑/兼容性：`run` 对非 `linux` 组件零改动（`comps` 不变、无额外 import）；`--help`/`--self-test` 不触 `tools.linux`（惰性 import + 失败回退共享组件，fail-closed）；`make` 与 `WRITER_TARGET_COMPONENTS` 未动。

#### 第 1 轮 reviewer 验收

**重跑记录**（审查者本人在本任务 worktree 仓库根执行，非采信完成区）：
- `bash 运行期证据目录内的 run.sh` 独立重跑 3 次：基线 `checks=52 failures=0` rc=0；**reviewer 独立注入**「无条件登记」（改被测 `writer_guard.py` 后重跑同一脚本）⇒ `checks=52 failures=13` **rc=1**，红项含 `check-writer-guards baseline rc expect=0 actual=1`、`S6b green at baseline expect=0 actual=1`、`in-flight clean: private build claims no linux writer expect=0 actual=75`、`check-writer-guards final rc expect=0 actual=1`；`cp`+md5 还原（`9e7f5782…` 逐次对账）后再跑 ⇒ `checks=52 failures=0` rc=0。
- `make check-writer-guards`：**35/35 PASS** rc=0（`S1 entries=16 (live count)`、`S1c lists=16+3 missing=0`、`S6a cmd_run code lines=47 derivation=True`、`S6b rc=0 skip-msg=True refused=False`、`S6c rc=0`）；`writer_guard.py --self-test` **9/9**；`make check-patch-tree` rc=0「12 patch set(s), 480 patches OK」；`python3 tools/infra/check_issues.py` **rc=0**（12 open / 181 closed）。
- 仓库根判据：**主工作树**执行 `run.sh` ⇒ rc=2「refusing to run in the main worktree」，实测拒绝有效。
- 行为实测（脚本日志原文）：共享根直调 rc=75 `REFUSED: a writer is active for linux … target=holder`；共享根 `make linux-initramfs` **rc=2**（make 重映射）+ REFUSED；私有根 `make linux-initramfs DADAO_LINUX_BUILD=<私有>` **rc=0**、日志 `component_of -> None; not registering a writer for 'linux'`、无 REFUSED、`make_initramfs: PASS`、私有 manifest 落盘、registry 仅 1 条（holder）；共享 manifest md5 前后同值 `65fc5f89…`。
- 脚本内注入可达性（本审查者重跑观测）：A 无条件登记 ⇒ S6b 红 + 第三方 `check --component linux` rc=75 假冲突；B 写死 `linux` ⇒ S6a 红；C 清单列不存在文件 ⇒ S1c 红；三次 `cp`+md5 还原后回绿。

**约束核验**：变更集恰 6 文件（与完成区一致），`Makefile` md5 `b93b1684…` = HEAD = master、无 `spec/`/`.tao/contracts/` 改动；`READER_ENTRIES` 删 `semantics_gate.py` 有据（该文件现仅 `--form-check`、无 `start_guard/finish_guard` 调用，非凑绿）；惰性 import 在 `cmd_run` 内、`except (Exception, SystemExit)` 回退登记 `linux` fail-closed、`--help/--self-test` 无 `tools.linux` 依赖；非 `linux` 组件零改动；私有根不调 `begin`；任务书无运行期具体路径；验收前后 `git status -uall` 快照与 6 文件 md5 逐行对账一致（含注入还原后），未提交 git。

**发现（不阻断，文档级）**：任务书 §3 写「注入写死 `linux` ⇒ 私有根 `make linux-*` 复现假冲突（rc=75）」，实测 make 层 **rc=0**——`run` 路径的 `begin()` 对并发写者只 WARN 并登记 `linux.<pid>.json`、不拒绝；rc=75 假冲突出现在**读方/直调入口**（证据脚本 phase 4 第三方 `check` rc=75，已验）。完成区 ③ 表述与实测一致，仅任务书 §3 措辞需 architect 收尾订正。

**判决：Accepted**——52/0（两轮）+ 注入判红（13 FAIL, rc=1）+ 35/35 + 9/9 + 480/0 + `check_issues` rc=0 全部为审查者亲自重跑的真实输出与退出码。
