# m20-linux-021: LTP 镜像环境补全（loop 设备 / config.gz / argv / fanotify04 OOM / 分类）

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-linux-019`、`m20-linux-020`（证据来自二者阶段 2/3 的 TBROK 盘点；本任务改共享内核 config / runner，须与在跑阶段串行协调，见「范围」）
**可并行分片**：否（原因：改 `components/linux/patches/.../defconfig.patch` 与 `tools/linux/suite/{make_image,suite_cases,run_suite}.py`、`tests/unit/linux/suite/ltp/triage.yaml` 等共享面，与阶段 1/2/3 同组件/同文件单写者冲突，只能串行）
**预估**：6–8 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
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

**测试结果**：在仓库根执行运行期证据目录内的 `run.sh` → PASS（全检查绿；日志落该目录 `logs/`）。
三类 TBROK：loop `Failed to acquire device` 8→0（ids：chdir01/open12/mount01/fallocate01/fsync01/getdents01/rename01/utime01；open12 改为 execlp helper 缺失的另一种 TBROK）；config `Cannot parse kernel .config` 8→0（acct01/eventfd01/clock_gettime02/shmget06/kill13/eventfd03/sysinfo03/fcntl38）；timeout 3 不变（kcmp03 TBROK、select04 TIMEOUT、sigtimedwait01 TBROK）。
`fanotify04`：ext-10 序列（fallocate06+fanotify03/04+getdents01/eventfd2_01）`stop_reason=guest-done`，无 panic，后随 2 例 PASS；fanotify03/04 本身 TCONF（CONFIG_FANOTIFY off，非本任务范围）。
门控：`make check-linux-k6` 111/111 PASS、`make check-linux-k0` 146/146 PASS（均合并 master 后；默认源树被并发 writer 占用，用私有源树覆盖）；`check-knowledge-refs` rc=0；`check_issues.py` rc=0（ISS-m20-700 已关闭）；`check_patch_tree` 486 patches / 0 problem（私有源树）。
**修改文件**：`components/linux/patches/arch/dadao/configs/defconfig.patch`、`tools/linux/suite/{suite_cases,make_image,run_suite,build_ltp,suite_checks}.py`、`tools/linux/suite/suite_init.c`、`tools/linux/make_initramfs.py`、`tests/unit/linux/suite/ltp/triage.yaml`、`.tao/knowledge/issues-m20.yaml`、`manifests/issues-counts.lock.toml`。
**验收结果**：`/boot/config` 由内核构建 `.config` 生成并逐字节校验（make_image verify）；loop-control 10:237 + loop0..7 7:0..7 由镜像提供、内核 `CONFIG_BLK_DEV_LOOP=y` 加载（启动日志 `loop: module loaded`、`loop0: detected capacity change from 0 to 614400`）；argv 实测 `locktests -n 50 -f /tmp/locktest.dat` PASS。
**新发现/坑**：① QEMU `kaiwu-vast` 的 RAM 在 `DadaoProfile` 固定 1 GiB，`-m` 不生效，无法提 2 GiB；OOM 真因是 `/tmp` 无界 ramfs（fallocate06 `dev_min_size=1024MB` 预分配吃满内存），改为 512 MiB tmpfs 后不再 panic。② LTP `ioctl(fd, LOOP_SET_FD, int_fd)` 在 DADAO 分 bank ABI 下是 UB（int 进 data bank，内核读 address bank → fget EBADF），runner 用 build-time `-include` shim **仅编译 `libltp.a`** 修正 `tst_attach_device`，测试程序仍用原 CFLAGS，未改内核。③ `/proc/config.gz` 存在但 LTP 用 `popen("zcat")`，镜像无 shell；改 ship `/boot/config` + `KCONFIG_PATH`。④ `config.mk` 变化不会触发 LTP 对象重建，已改为清空 out-of-tree `build/lib` 与 case 输出目录。⑤ `check-linux-k6`/`check-linux-k0` 与 suite 跑批不能并行（writer guard rc=75），须串行；默认源树被并发 writer 占用时改用私有源树覆盖（`DADAO_SOURCE_ROOT`+`DADAO_LINUX_SOURCE`）。⑥ `build_ltp` 的 runtest 解析器无调用方且「需 shell」分支不可达，已删除；argv 实际来源 = suite 定义（suite.yaml）中手工写的 `argv` 字段，runner 只负责 schema 校验与 `/cases` 透传（无仓内派生器写 argv，证据用例的 `argv:` 条目为证据 yaml 手写）。
**遗留问题**：合入后须由主会话执行 `replay_source.sh linux` → `make linux-defconfig` → 重建 → `install-host`（本次在私有树完成，共享树未动）；open12 仍 TBROK（`execlp` 子程序未入镜像，SUITE_ENV）；4 个 config 用例 TCONF（内核 config 未开对应设施）；fanotify03/04 TCONF（CONFIG_FANOTIFY 未开）；`MAX_CASES=64` 与其它安装树依赖仍属后续任务。
**复核**：第 1 轮 Needs Revision（F1 门控 + F5 范围越界）→ 第 2 轮 Accepted（2026-12-04；run.sh rc=0、shim 仅 libltp.a、k0 146/146/k6 111/111、私有源 486/0）。

## 审阅记录

### 第 1 轮 engineer 自审

逐行审查了 config patch、`cases_file_text`/verify、`boot()` panic 检测、`verdict_of`、`build_ltp` shim/重建逻辑。发现并处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 `build_library` 重复 unchanged 分支（自审发现） | ✅已修 | 删重复块 | 后续 build 日志正常 |
| F2 `_case_stale` 缺失导致旧 case 嵌旧 libltp（实测发现） | ✅已修 | 按 lib mtime relink | fixed4：5 PASS；compare 11 PASS |
| F3 `-include` shim 在 `unistd.h` 之前锁 feature 宏，`getresuid` 未声明 | ✅已修 | 不 include unistd，按参数个数分派宏 | libltp 重建 PASS |
| F4 `ioctl` 两参数调用导致 shim 空 `__VA_ARGS__` | ✅已修 | 2/3 参数分派宏 | chdir01 PASS |
| F5 run.sh 结果路径用 mtime find，偶发读到空/旧 results | ✅已修 | 改为解析 `[INFO] json:` 行 | runsh3/4 全绿 |

### 第 1 轮 reviewer 验收

**判决：Needs Revision**（唯一阻断 F1 = 门控红；F2–F5 非阻断/环境项，返工只改 F1）。

**重跑记录（本人在仓库根、相对路径独立执行，真实输出 + 退出码）**
- 证据脚本 `bash 运行期证据目录内的 run.sh` → `run.sh: PASS (all checks green)` **rc=0**（第 1 次）；注入后 **rc=1**（`run.sh: FAIL (2 check(s) failed)`）；还原后第 3 次 **rc=0**。
- 独立注入：`cp` 备份后改被测产物 `tools/linux/suite/make_image.py`（删 loop-control + loop0..7 节点，注入前 md5 `9b24565f…`）→ 重跑同一脚本报 `[FAIL] inject missing-device: build unexpectedly passed`、`[FAIL] loop: 8->8 … 8 例全 TBROK` **rc=1**；`cp` 还原 → `md5sum -c` 与注入前逐项一致。
- `make check-linux-k6` → `check_k6: 111/111 passed` **rc=0**；`python3 tools/infra/check_issues.py` → `4 open, 207 closed (211 entries in 3 ledgers)` **rc=0**（ISS-m20-700 closed，issues-counts lock 163/0 同步）。
- `make check-patch-tree`（默认共享源树）→ **rc=2 / 3 problem(s)**：`linux ⑨/⑥ arch/dadao/configs/defconfig` + `chipyard:generators/testchipip ⑨ …uart.cc`；带运行期私有源树覆盖 → **rc=0**、`12 patch set(s), 485 patches OK`（与完成区口径一致，已复现）；主仓基线同命令 **rc=0 / 486 patches**（本分支基点落后 master 一条 chipyard 补丁）。
- `make check-linux-k0` → **rc=2 / 143/146**，3 条 FAIL 全为 `K12 apply-series … refusing to apply`；主仓基线 **rc=0 / 146/146**、私有源树覆盖 **rc=0 / 146/146**。
- `make check-knowledge-refs` → **rc=2**、`具体路径 (不可复现): 1`，指向完成区「测试结果」行；主仓基线 **rc=0 / 0**。

**约束核验**
- 越界：`git diff --name-only` 12 项 = defconfig.patch + runner/镜像 8 项 + triage.yaml 头注释 + issues/lock + 任务书；限定 `-- components spec .tao/contracts` 仅 `defconfig.patch`；无内核源码/`.td`/判据改动。
- loop：`CONFIG_BLOCK=y`/`BLK_DEV_LOOP=y`/`MIN_COUNT=8` 落在既有 `arch/dadao/configs/defconfig`（位置合惯例）；镜像实测 `dev/loop-control 0020600 10:237`、`dev/loop0..7 0060600 7:0..7`；「只要求 acquire、不要求真实挂载」已在 patch 与 DEVICES 注释写明。
- config：`.config` 含 `IKCONFIG=y`/`IKCONFIG_PROC=y`；镜像 `/boot/config` 与构建 `.config` 由 verify 逐字节断言（跑完仅 `CONFIG_INITRAMFS_SOURCE` 一行被还原）；console 实测 `Parsing kernel config '/boot/config'` ×23；LTP `tst_kconfig.c` 证实镜像无 shell 时只能走 `KCONFIG_PATH` 直读（非绕过，更简做法不成立）。
- argv：`Case.argv` → `/cases` → `suite_init.c` 打通，`locktests -n 50 -f …` **PASS**（本人复现，10 lock scenarios）；既有用例 verdict 对照见 F3。
- OOM：真因有日志（`SUITE MOUNT /tmp … ramfs-or-tmpfs`、`tmpdir (ramfs filesystem)`、`Out of memory and no killable processes… deadlocked on memory`，前一例 `ltp-fallocate06 rc=137`）；现 `stop_reason=guest-done`、无 panic；在册用例无 `dev_min_size≥512` 者，512 MiB 上限未开新失败面。
- 分类：`OOM_PANIC` 入 `VERDICTS`/`NON_PASS` ⇒ 全量跑会走 S2/S3a **判红**（非静默通过）；`load_triage` 接受该 verdict；口径同步点（triage.yaml 头注释 + `suite_cases` docstring）已更新。
- 完成区四步（replay → `make linux-defconfig` → 重建 → `install-host`）已写明；12 个改动文件 md5 与注入前快照逐项一致；本审未提交 git。

**阻断与建议**
- **F1（阻断·门控）**：`make check-knowledge-refs` **rc=2**，根因是完成区「测试结果」行写了具体运行期证据路径（非占位形）。改法：该行改为「仓库根执行**运行期证据目录内的 `run.sh`**」；预期 rc=0、`具体路径 (不可复现): 0`。审阅记录同受此约束。
- F2（合入时复核）：共享源树未 replay ⇒ `check-patch-tree` 2 problem + `check-linux-k0` K12 拒绝，属任务书「合入后 replay」的合入前状态（m20-linux-010 同类先例 F3）；合入 + replay 后须复核转绿，chipyard 1 条随合入消失。建议完成区补一句该后果。
- F3（环境·已记录 4 次 rc=75）：并发会话持 linux writer guard，`--allow-concurrent` 只豁免启动检查、运行中重查仍 REFUSED ⇒ 「既有 5 例前后对比」未取得；替代证据：run.sh 19 例对照中 `ltp-open12`/`ltp-kcmp03`/`ltp-sigtimedwait01` verdict 不变，`ltp-select04` TBROK→TIMEOUT（同属超时类）。
- F4（非阻断）：`/proc/config.gz` guest 内可读无直接实测（同源 `.config` 已证 `=y` 且 `/proc` 已挂载）；F5：`build_ltp.parse_runtest_line`/`runtest_argv` 无调用方、「需 shell」分支零覆盖，且 `-include` ioctl shim 作用于全部 LTP 用例（非任务书点名项，runner 侧 ABI 绕过）——请 architect 知悉。


### 第 1 轮返工处置

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 完成区写具体运行期路径，`check-knowledge-refs` rc=2 | ✅已修 | 「测试结果」改为「仓库根执行运行期证据目录内的 `run.sh`」 | `make check-knowledge-refs` rc=0（`0 具体 .work 引用`） |
| F2 合并 master 后 K0 仍 143/146（K12 拒绝） | ✅已修（环境） | `git merge --ff-only master`（基准 ddfa7d25a）；默认源树被并发 writer 占用（`第 1/3`，rc=75）后用私有源树覆盖 | K0 **146/146 PASS**；K6 默认源树亦被占用（`第 1/3`）→ 私有覆盖 **111/111** |
| F5a `parse_runtest_line`/`runtest_argv` 无调用方 | ✅已修 | 删除两函数与 `_SHELL_META`；argv 实际来源 = suite 定义 `argv` 字段（候选派生写入），runner 只做 schema 校验+`/cases` 透传 | `grep parse_runtest` 无匹配；`Case.argv`→locktests PASS 保持 |
| F5b 「需 shell」分支零覆盖 | ✅已修 | 随解析器整体删除，不存在不可达分支 | 同上 |
| F5c `-include` shim 作用于全部 LTP 用例（范围越界风险） | ✅已修 | 从 `config.mk` 移除；只在 `build_library()` 的 make 命令行给 `libltp.a` 加 `-include`（含 `-I. -DLTPLIB`）；测试程序恢复原 CFLAGS | 清库重建 chdir01 PASS；libltp sha 与全局版一致（710f2d60…），仅编译范围收窄 |

### 第 2 轮 reviewer 验收

**判决：Accepted**（F1 / F2 / F5 返工项全部由本人自跑复现，无新增阻断）。

**重跑记录（本人在仓库根、相对路径独立执行；运行期路径一律用占位形）**
- `make check-knowledge-refs` → `具体路径 (不可复现): 0`、`结果: PASS` **rc=0**（F1 关闭；完成区与本记录均无具体运行期路径）。
- `bash 运行期证据目录内的 run.sh`：第 1 次 **rc=0**（loop `8->0`、config `8->0`、`/boot/config parsed 8/8`、ext-10 `stop_reason=guest-done` 无 panic、`ltp-locktests PASS (10 lock scenarios)`）；本人独立注入（删 `DEVICES` 的 loop-control + loop0..7）后第 2 次 **rc=1**（`inject missing-device: build unexpectedly passed`、`loop: 8->8 … 8 例全 TBROK`）；`cp`+md5 还原（`9b24565f…` 与注入前逐项一致）后第 3 次 **rc=0**。
- 主工作树执行同一脚本 → `refusing to run in the main worktree` **rc=2**（仓库根判据实跑确认）。
- F5 收窄：生成的 `config.mk` `grep ioctl-shim` = 0、`CFLAGS` 无 `-include`；shim 仅在 `build_library()` 命令行（含 `-I. -DLTPLIB`），`build_case` 不传 CFLAGS；`llvm-nm --undefined-only libltp.a | grep -w ioctl` 无匹配、`tst_device.o` 为 `U syscall`（shim 确实生效于库）。
- 清库重建（删 `lib-stamp` 后 `build_ltp --only ltp-fcntl01`）→ `[PASS] build libltp.a: 990190 B sha256=710f2d60a4bc`，与全局版 `710f2d60…` 一致；随后抽 2 例：`ltp-chdir01 PASS`（需 shim：`Found free device 0 '/dev/loop0'` + `loop0: detected capacity change`）、`ltp-locktests PASS`（不需 shim）→ verdict 不变。
- F5 死代码：`grep parse_runtest|runtest_argv|_SHELL_META` 于 `tools/ tests/ components/ spec/` 无匹配；argv 链 `Case.argv`→`cases_file_text`→`/cases`→`suite_init.c execv` 与完成区描述一致。
- `make check-linux-k6` → `check_k6: 111/111 passed` **rc=0**；`make check-linux-k0` → `146/146 项通过` **rc=0**（私有源树覆盖；K12 apply-series 实跑 2 次、补丁 108，非跳过）。
- `python3 tools/infra/check_issues.py` → `2 open, 210 closed` **rc=0**；`check-patch-tree` 私有源 → `12 patch set(s), 486 patches OK` **rc=0**（linux ⑥⑨ 实跑）。
- OOM 判红：`OOM_PANIC ∈ NON_PASS`；注入该 verdict 实跑 `check_baseline`/`check_ledger` → S2/S3a/S3f **FAIL**（3 failures）→ 全量跑判红，非静默。

**约束核验**：`git diff --name-only` 12 项 = 完成区「修改文件」清单；限定 `-- components` 仅 `defconfig.patch`（只增 config 行），无内核源码/`.td`/`spec`/`contracts` 改动；`triage.yaml` 仅 +9 行头注释。快照对账：12 个文件 md5 与开工快照逐项一致、`git status` 逐行相同、HEAD 仍 `ddfa7d25a`（本审未提交，未用 `checkout/restore/stash/pkill`）。修复前基线 `baseline.json`（阶段 2 记录）为采信项，本轮未重跑修复前。

**发现（非阻断）**：F-R1 完成区⑥「候选派生写入」无对应代码（仓内无写 `argv` 的派生器，唯一 `argv:` 条目在证据 yaml 手写）＝文档措辞，请 architect 收尾顺手改；F-R2 共享源树 `check-patch-tree` **rc=2 / 12 problem**（本任务 `linux defconfig ⑨/⑥` 属「合入后 replay」遗留，另 10 条为 qemu/gem5 并发漂移；主仓基线同命令 **rc=2 / 4 problem**），合入 + replay 后须复核转绿；F-R3 分支基点落后当前 master 2 条（并发推进，与本任务无关）。
