# m20-linux-021: LTP 镜像环境补全（loop 设备 / config.gz / argv / fanotify04 OOM / 分类）

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-linux-019`、`m20-linux-020`（证据来自二者阶段 2/3 的 TBROK 盘点；本任务改共享内核 config / runner，须与在跑阶段串行协调，见「范围」）
**可并行分片**：否（原因：改 `components/linux/patches/.../defconfig.patch` 与 `tools/linux/suite/{make_image,suite_cases,run_suite}.py`、`tests/unit/linux/suite/ltp/triage.yaml` 等共享面，与阶段 1/2/3 同组件/同文件单写者冲突，只能串行）
**预估**：6–8 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：主控机构建内核 + 镜像（`JOBS=32`；qemu system `-M kaiwu-vast`）；修复前/后对比跑批可本地或节点 `--skip-build`（节点用空闲者，`remote.py status` 查空闲、`sync_node_artifacts.sh` 对齐产物）

## 背景

阶段 2/3（`m20-linux-019`/`020`）实测结论：**LTP PASS 率偏低的主因是测试镜像环境缺口，不是内核 bug**。阶段 3 的 128 例实跑 `PASS 11 / TCONF 98 / TBROK 19`，其 TBROK 三大根因与阶段 2 的 231 个 TBROK 同源（阶段 2 计数为机械盘点值）：

- `Failed to acquire device`（阶段 2 计 **85** 条）：LTP `tst_device` 要 `open(/dev/loop-control)` + `LOOP_CTL_GET_FREE` 拿一块 loop 设备，当前镜像无 loop 设备节点、内核 `BLK_DEV_LOOP` 亦 off；
- `Cannot parse kernel .config`（阶段 2 计 **60** 条）：LTP `tst_kconfig` 读 `/proc/config.gz`（或 `/boot/config`）解析内核配置，当前两者皆无；
- `Test killed(timeout?)`（阶段 2 计 **15** 条）：超时被杀，多为环境依赖超时。
- 另有「镜像不可承载 184」（install tree / datafiles / argv / shell 依赖，**本任务不覆盖**，属后续任务）；`supervisor` 不转发 per-case argv（`inventory-stage3.md §9`，见范围 3）。

`fanotify04` 在 1 GiB guest 下触发 `Kernel panic: System is deadlocked on memory`（OOM 无 killable 进程），一次毁掉同 shard 后续 38 例（全 MISSING）→ 已登记 `ISS-m20-700`（open，落点即本任务）。

## 范围

1. **镜像补 loop 设备**：`make_image.py` 的 DEVICES 表补 `/dev/loop-control`（char 10:237）+ 若干 `/dev/loopN`（block 7:0…7:7 或按需）；内核 `defconfig.patch` 补 `CONFIG_BLK_DEV_LOOP=y`（+ `CONFIG_BLK_DEV_LOOP_MIN_COUNT`）。**不要求能真实挂载文件系统**，先满足 LTP `tst_device` 的 acquire 路径（`open` + `LOOP_CTL_GET_FREE` / `LOOP_SET_FD` 前的设备获取）。
2. **`/proc/config.gz`**：首选内核 `CONFIG_IKCONFIG=y` + `CONFIG_IKCONFIG_PROC=y`（`defconfig.patch`，与运行内核天然一致）；若 `IKCONFIG` 体积/语义有副作用，备选「镜像内提供与内核一致的 config 文件」——但必须保证与运行内核一致（判据见验收 5），否则 `tst_kconfig` 误判。二选一，工程师先说明选择与理由。
3. **supervisor argv 转发**（如可行）：`suite_init.c` 已支持 `/cases` 行的 `<argv...>`，但 `Case` schema（`suite_cases.py`）无 `argv` 字段、`make_image.cases_file_text()` 只写 `{id} {timeout} {user} {image_path}`、候选派生（`build_ltp.py`）不解析 runtest 的 argv。补法：`Case` 加 `argv` 字段 → `cases_file_text` 写全 → 候选派生把 `runtest/<子集>` 的带参 tag（`open01_02`、`-v`、`-n/-f` 等）解析进 `argv`。**若改动侵入性过大 / 与在跑阶段冲突，则明确记录「不转发 argv」并把受影响用例（`fs_perms_simple`/`fcntl-locktests`/`math` 的 `float_*`/`dio` 带参 tag/`tracing` 的 `pt_test`）归 `SUITE_ENV`**（见 `inventory-stage3.md §9`）。
4. **`fanotify04` OOM**：评估提高 guest 内存（1→2 GiB）或对该例设限；给出实测（panic 消失 / 仍复现）。注意 Vast PA RAM 为 1 GiB（`MEMORY.md`），提高 guest 内存须先核 QEMU `-m` 覆盖是否对 `kaiwu-vast` 机型生效（还是机型 RAM 固定）；不可覆盖则改走「对该例设限」（单独 shard 隔离、或记录依据后跳过/降级）。实测后**关闭 `ISS-m20-700` 或保留并说明**。
5. **分类**：OOM panic 单列（不与普通 MISSING 混），更新 triage 统计口径——`triage.yaml` 头注释 + `run_suite.py`/`suite_checks.py` 的 `stop_reason` 增加「OOM panic」一类（如 `stop_reason=oom`），整批被毁的用例记「OOM panic（毁于 fanotify04）」而非裸 MISSING。

## 接口规范

- 输入：
  - `components/linux/patches/arch/dadao/configs/defconfig.patch`（内核 config；本任务改它 → 必须 `replay_source.sh linux` → 重建 → `install-host`，否则 `check-patch-tree` 不绿）。
  - `tools/linux/suite/make_image.py`（DEVICES 表 + `cases_file_text`）、`suite_cases.py`（`Case` schema + `_CASE_KEYS`）、`run_suite.py`（qemu 内存 / `stop_reason` / `verdict_of`）、`build_ltp.py`（runtest argv 解析）。
  - `tests/unit/linux/suite/ltp/triage.yaml`（分类口径头注释）、`inventory-stage3.md`（TBROK 根因盘点，只读）。
  - `tools/infra/replay_source.sh`、`tools/infra/check_issues.py`、`tools/infra/remote.py`、`tools/infra/sync_node_artifacts.sh`。
- 输出：
  - 修改后的内核 `defconfig.patch`（loop + IKCONFIG）与镜像（loop 设备节点；`/proc/config.gz` 由内核提供）。
  - runner 改动：`argv` 字段（若走「可转发」路径）、`stop_reason=oom` 分类、可能的内存参数。
  - 修复前/后同一批用例对比结果（TBROK 85/60/15 的下降数 + ids；`fanotify04` 行为），落运行期证据目录 + 完成区。
  - `ISS-m20-700` 关闭或保留说明（写入 `issues-m20.yaml` 对应条目）。
- 约束：
  - **不改内核功能语义**，只改 config / 镜像 / runner；不改 `spec/`、`.tao/contracts/`、QEMU 模型、`components/linux/**`（除 `defconfig.patch`）、`tests/**` 判据；不改版本号；不套用 RISC-V/x86/ARM 经验（DADAO 页 64 KiB、大端）。
  - 组件补丁改动（`defconfig.patch`）必须走 `replay_source.sh linux` → 重建 → `install-host`，禁手工 `cp` 进制安装根；合入后 `check-patch-tree` 该组件段 0 problem。
  - 改 `make_image.py`/`suite_cases.py`/`run_suite.py` 属**共享 runner**，与阶段 1/2/3 在跑任务冲突——动共享代码前先 `git log --oneline -5` + `git worktree list` 核并行会话，串行协调。
  - 独立 worktree（分支 `m20-linux-021`）；实现阶段不提交 git（本件只建任务书）；还原一律 `cp`+md5，禁 `git checkout/restore/stash`。

## 验收标准

1. **修复前/后同一批用例对比**：取阶段 2/3 的 TBROK 代表用例（含 `Failed to acquire device`、`Cannot parse kernel .config`、`Test killed(timeout?)` 三类），修复前后各跑同一批，贴**三类 TBROK 的下降数 + 具体 ids**（如 loop 类 85→0、config.gz 类 60→0、timeout 类 15→N，以实测为准）。修复前基线可复用 `inventory-stage3.md` 已记录 verdict，但**修复后必须本轮真实重跑**。
2. **`fanotify04` 行为**：给出实测——提高内存后 panic 消失（`fanotify04` 及其 shard 后续 38 例不再 MISSING）或仍复现；对应关闭或保留 `ISS-m20-700` 并写清依据（`python3 tools/infra/check_issues.py` 通过）。
3. **不改内核功能语义**：`git diff` 仅出现 `defconfig.patch`（config 项）+ runner/镜像文件 + `triage.yaml` 头注释；无 `components/linux/**` 源码/`.td`/InstrInfo 改动。
4. **门控不回归**：`make check-linux-k6`、`python3 tools/infra/check_issues.py`、`make check-patch-tree`（**485/0**）均 rc=0；若因 defconfig 补丁重导出使 patch 计数变化，先说明并同步预期。
5. **`/proc/config.gz` 一致性**（仅当走 IKCONFIG 备选路径时）：镜像内 config 与运行内核一致（判据：与内核 `defconfig` 展开值逐项比对 / `zcat /proc/config.gz` == 镜像 config），否则改回 `IKCONFIG_PROC`。
6. **证据脚本**固定名 `run.sh`（落运行期证据目录），含修复前/后对比的调度 + 汇总 + 注入反例（如移除 loop 节点 → FAIL → `cp`+md5 还原 → 回绿）。
7. 体例：完成区 ≤30 行；日志 `<TASK-ID>-<purpose>.log`；实现阶段不提交 git。

## 待裁定 / 说明

1. **guest 内存提升路径**：Vast PA RAM = 1 GiB（`MEMORY.md`）。QEMU `-m` 覆盖是否对 `kaiwu-vast` 生效（机型 RAM 固定 vs 可覆盖）须工程师先核；若不可覆盖，`fanotify04` 走「设限/隔离」而非提内存，完成区写明该结论。
2. **`argv` 转发 vs 归 SUITE_ENV**：`Case` schema 加 `argv` 会动 `suite_cases.py`（共享，被 018/019/020 使用）。若与在跑阶段冲突或侵入过大，允许按「不可行」处置并把这些用例归 SUITE_ENV；两条路径都须在完成区写明选择与理由。
3. **`check-patch-tree` 预期值**：改 `defconfig.patch` 不改变 patch 总数（485），但新增 config 行会改变 `defconfig.patch` 内容 → `check-patch-tree` 按补丁树校验，预期仍 485/0；若因补丁重导出使 count 变化，先说明。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（按轮次追加）
