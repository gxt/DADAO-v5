# m23-userland-010: busybox 开启交互式 shell（行编辑 + 补全 + 作业控制）

**模块**：userland
**项目里程碑**：M23
**依赖**：`m23-kernel-003`（semihost 控制台 termios/作业控制内核支持，须先合入）
**可并行分片**：否
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证

## 背景

`userland/busybox/config.min` 目前关闭了 `CONFIG_FEATURE_EDITING`、`CONFIG_FEATURE_TAB_COMPLETION`、`CONFIG_ASH_JOB_CONTROL`、`CONFIG_HUSH_JOB`（README 第 22 行有理由记录），原因是 M20 时内核 semihost 控制台不支持 termios/作业控制。`m23-kernel-003` 已补齐内核侧；用户 2026-12-15 裁定支持交互式 shell。`/bin/sh` = ash（`SH_IS_ASH`）。

## 目标

1. `config.min` 打开交互式所需符号：`CONFIG_FEATURE_EDITING=y`、`CONFIG_FEATURE_TAB_COMPLETION=y`、`CONFIG_ASH_JOB_CONTROL=y`；`CONFIG_HUSH_JOB` 视 hush 配置（`HUSH` 已开）一并打开并注明。历史大小/保存历史等子项按 busybox defconfig 默认处理（`FEATURE_EDITING_HISTORY` 等），若默认 `FEATURE_EDITING_SAVEHISTORY=y` 在只读根/无 `$HOME` 可写时有副作用，须在验收里实测说明并做最小合理处理（不静默坏）。
2. 检查 `userland/busybox/patches/shell/ash.c.patch`：在作业控制打开后是否仍必要/是否与新路径冲突；注释与内容按事实调整（需重新导出则走私有源树，不手改补丁正文）。
3. 更新 `userland/busybox/README.md` 的「关闭项及理由」（行编辑/作业控制不再是关闭项）与 `changelog.md`（组件条目按已有格式追加；不改历史条目）。
4. 重新 `make build-busybox`，确认 applet 集/配置双向判定/可复现哈希等既有门控仍通过；`/bin/sh`、K6 镜像与 rootfs 使用同一 busybox 产物。
5. 新增自动化交互测试（pty 驱动 QEMU 交互 shell，落 `kernel/tests/unit/linux/` 与 `check-linux-k6` 同机制或独立门控并接入 L2 列表；须可注入失败）：
   - 方向键上/下历史召回与执行；Tab 文件名/命令补全；行内左右移动或退格编辑；
   - `^C` 中断前台命令并回提示符；`^Z` 停住前台作业并回提示符，`jobs` 显示 Stopped，`bg`/`fg` 可用，`kill %1` 可终止；
   - `cmd &` + `jobs` + `wait` 正常；
   - 非交互 `--command`/脚本管道路径不回归（`check-linux-k6` 现有成员全绿）。

## 验收标准（逐条贴真实 rc/输出）

1. `config.min` 含 `FEATURE_EDITING`/`FEATURE_TAB_COMPLETION`/`ASH_JOB_CONTROL`（`=y`），`build-busybox.py --check-config` rc=0；`make build-busybox` rc=0，产物 ELF 属性/大小/hash 按既有记录口径更新。
2. 交互测试逐项通过并贴真实 pty 输出：历史、补全、编辑、`^C`、`^Z`+`jobs`+`fg`/`bg`+`kill %1`、`&`+`wait`；在 minifs（K6）镜像实跑；rootfs（Vast）至少冒烟一次或说明为何共用同一 busybox 二进制即可。
3. 回归：`make check-linux-k6` rc=0；`check-patch-tree`、`check-config-pins`、`make check` rc=0（环境红按基线错误集逐行 diff 证明）。
4. 注入：把 `ASH_JOB_CONTROL` 改回 `n`（或 `FEATURE_EDITING` 改 `n`）⇒ 交互测试对应项 FAIL；`cp`+md5 还原回绿。
5. 完成区 ≤30 行、不写运行期路径；证据脚本放运行期证据目录。

## 约束

- 只改 `userland/busybox/**`（config.min/README/changelog/必要补丁重导出）、新增/修改交互测试与门控接线；不改内核、不改 `sdd/spec`、`sdd/contracts`。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-userland-010/`。

## 完成区

**测试结果**：证据脚本（运行期证据目录内 `run.sh`）18/18 PASS rc=0；`make build-busybox` rc=0（2,128,176 B、sha256 `f753d619eb415a2a485f516cfc0feb3eb43fca9e61b8710d9032795bbbe4543c`，ELF64/MSB/0xDA0/ET_EXEC 无 PT_INTERP/PT_DYNAMIC；`build.py --clean` 重建同哈希）；`build.py --check-config` rc=0（449 symbols）；`check_k6_interactive.py --selfcheck` rc=0（10 路翻转）；交互门控 28/28 PASS；`make check-linux-k6` 90/90 rc=0；`check-patch-tree` 13 sets/547 patches rc=0；`check-config-pins` 92 项 rc=0；`make -k _locked-check` 仅两项环境红（check-test-artifacts、check-private-dirs），归一化失败行与 master 基线逐行 diff rc=0。
**修改文件**：`userland/busybox/config.min`、`userland/busybox/build.py`、`userland/busybox/README.md`、`userland/busybox/changelog.md`；新增 `kernel/tests/unit/linux/check_k6_interactive.py`；`Makefile`、`tdd/tools/l3_run.py`、`sdd/process/Process-07-门控分层规范.md`；本任务书。
**验收结果**：`config.min` 开 `FEATURE_EDITING`/`FEATURE_TAB_COMPLETION`/`ASH_JOB_CONTROL`/`HUSH_JOB=y`，并显式 `FEATURE_EDITING_SAVEHISTORY=n`（实测 minifs `/` 可写且 init 环境 `HOME=/`，默认 SAVEHISTORY=y 会生成 `/.ash_history`；关闭后 HISTFILE 不设、内存历史默认 200 条）；`shell/ash.c.patch`：该 SIGCHLD 说明注释为基线既有（上游 `init()` 已调用 `setsignal(SIGCHLD)`），本任务未改该补丁（与基线逐字节相同），作业控制下仍必需、无行为冲突、无需重导出。新增门控 `make check-linux-k6-interactive`（K6 已归 L3，接入 `GATE_LOCKED_TARGETS` 与 L3 DEFAULT_MEMBERS；L2 现为四引擎预算层）复用 K6 镜像并以 pty 驱动：I0 配置符号、I1 上/下历史召回执行、I2 命令/文件 Tab 补全、I3 左右插入+退格、I4 `^C`、I5 `^Z`/jobs Stopped/bg/fg/`kill %1`、I6 `sleep 2 &` + jobs + wait、I7 无 `.ash_history`、E `exit 0`。rootfs（Vast）未另起全量 Buildroot 重建：现场验证 `build_rootfs.make_busybox_config` 同样产出上述符号，rootfs boot initramfs 复用同一静态 busybox 产物（bin/busybox 尺寸 == K6 产物），配方经 `BUSYBOX_OVERRIDE_SRCDIR` + `config.min` 共用，交互语义一致。
**新发现/坑**：① minifs `HOME=/` 且根 ramfs 可写，默认 SAVEHISTORY=y 写 `/.ash_history`，须显式关；② 内核 `/dev/console` 输入在 reader 的 `read()` 内按需拉取，ISIG `^C/^Z` 仅在控制台读者进程（如 `cat`）存在时解释；测试用 `cat` 测 `^Z/^C`、`yes > /dev/null &` 测后台 `kill %1`（`sleep`/纯循环不读控制台，收不到 `^Z`，且 `sleep` 信号处理延迟）；③ 注入 `FEATURE_EDITING=n` 须同时置 `FEATURE_TAB_COMPLETION=n`（Kconfig 依赖，否则 build.py 断言失败）；④ 任务书「接入 L2 列表」按现行分层落 L3 `DEFAULT_MEMBERS` + GATE_LOCKED_TARGETS。
**遗留问题**：无（rootfs 未跑完整构建/启动，按任务书允许的「说明共用」口径处理）。
**返工更正（第 1 轮 reviewer）**：F1 三处断言改为比较后立即 `check_rc=$?` 再传 `record`（隔离等价注入失败 ⇒ 3 项 `[FAIL]`、还原 ⇒ 3 项 `[PASS]`，重跑证据脚本 rc=0）；F2 删除孤儿导入 `k0_boot_probe`（门控 `--selfcheck` 与正式门控 rc=0）；F3 I5 补判 `KILLWAIT-0`（门控 28/28）；F4 README/完成区/本次追加条目改为「基线既有、本任务未改补丁（与基线逐字节相同）」。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行审查 `config.min`、`build.py`、README/changelog、新门控脚本、Makefile、`l3_run.py`、Process-07：期望值均现场派生、断言有可达 FAIL、PTY 驱动不依赖宿主 tty、注入走独立 phase 目录并以 `cp`+md5 还原、日志名合规、无任务号/具体运行期路径泄漏。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 `FEATURE_EDITING=n` 注入因 `TAB_COMPLETION` 依赖使构建设法 FAIL，未到交互断言 | ✅已修 | 注入同时置 `FEATURE_TAB_COMPLETION=n` | `--inject editing-off` rc=0，I1 FAIL 后还原回绿 |
| F2 注入态 FAIL 计入主报告导致 `--inject` rc=1 | ✅已修 | 注入/还原改用独立 quiet Report | 两路注入均 rc=0 |
| F3 minifs 默认 `SAVEHISTORY=y` 生成 `/.ash_history` | ✅已修 | `config.min` 显式 `SAVEHISTORY=n`，I7 断言无文件/HISTFILE 空 | 门控 28/28，I7 PASS |
| F4 纯循环/重定向 job 不读控制台收不到 `^Z` 致挂死 | ✅已修 | 用 `cat` 测 `^Z/^C`、`yes > /dev/null &` 测 `kill %1`；`sleep 2 &` 消 jobs 竞态 | 多次 28/28，pty 见 Stopped/Running/Terminated |
| F5 Process-07 插入行吃掉表后空行 | ✅已修 | 补回空行 | diff 仅 +1 行 |
| F6 注释/任务号/日志命名/运行期路径 | ✅已修 | 新代码无任务号/日期/具体运行期路径；日志 `<任务号>-<用途>.log` | `check-task-number-refs`/`check-knowledge-refs`/`check-run-artifacts` PASS |

判决：全部 finding 已修，标「待验收」。

#### 第 1 轮 reviewer 验收

**重跑记录（reviewer 独立执行；命令在任务工作树内以相对路径运行）**
- 证据脚本：仓库根执行运行期证据目录内的 `run.sh`。第 1 次 `rc=1`（`PASS=17 FAIL=1`，L1 归一化失败行 `diff` rc=1）；第 2 次 `rc=0`（`18/18`，`RUN.EXIT`=rc=0，diff 文件 0 字节）。第 1 次差异定位为环境漂移：两轮 L1 之间某在跑任务的临时目录跨过 2 h 阈值、另一在跑任务向共享日志目录写入 2 个非法名文件；第 2 次两树失败行集合各 14 行、逐行相同。按环境干扰有据重跑 1 次（累计 2 次）。
- `python3 kernel/tests/unit/linux/check_k6_interactive.py --selfcheck` → rc=0（`PASS (10 路注入可翻转)`）。
- `make check-linux-k6-interactive` → rc=0（`28/28 passed`）；`make check-linux-k6` → rc=0（`check_k6: 90/90 passed`）。
- `make build-busybox` → rc=0（2,128,176 B、sha256 `f753d619eb415a2a485f516cfc0feb3eb43fca9e61b8710d9032795bbbe4543c`；`build.py --clean` 重建同哈希）；`build.py --check-config` → rc=0（449 fragment symbols）。
- `check-patch-tree` → rc=0（13 patch set(s), 547 patches）；`check-config-pins` → rc=0（92 项）；`check-knowledge-refs`/`check-task-number-refs`/`check-dirs`/`check-manifests-guard` → rc=0；`check-run-artifacts` → rc=2（红因 = 另一在跑任务的非法日志名，两树同集，非本任务产物）。
- 在主工作树执行 `run.sh` → rc=2（`refusing to run in the main worktree`），仓库根判据有效。
- 独立注入（reviewer 自做，非脚本内置）：`CONFIG_FEATURE_EDITING_SAVEHISTORY=n → y` 后 `make check-linux-k6-interactive` → rc=2、`27/28`，仅 `I7 关闭 SAVEHISTORY` FAIL；`cp` 还原 + md5 `e5cc87ec2a15a0f2d7adba139ba09146` 对账相等 → 重建回绿 `28/28` rc=0。
- 工作区快照对账：验收前后 `git status --porcelain -uall` 均为空、HEAD 仍 `0d8ae6584551904e94f727dc9492f0473b94b191`，9 个变更文件 md5 与开审快照逐项相等（注入零残留）。

**约束核验**
- 变更集 9 文件与完成区「修改文件」逐项一致，无越界（未动内核 / `sdd/spec` / `sdd/contracts`）；`userland/busybox/patches/shell/ash.c.patch` md5 与基线相同、逐字节未改。
- 门控名-层-锁定一致：`Makefile` PHONY 81 / `GATE_LOCKED_TARGETS` 201 / help 297 / `_locked-` 1248，`tdd/tools/l3_run.py` L3 `DEFAULT_MEMBERS`，`sdd/process/Process-07` L3 表行。
- 注入走独立 phase（`K6I_PHASE=inject`），还原用 `cp`+md5、未用 git 还原；脚本在主工作树拒绝运行。
- 完成区 ≤30 行、无 `.work/**`/临时目录路径；`config.min` 五符号与 `.config` 实值一致，`SAVEHISTORY` 关闭理由（根可写、`HOME=/`、Kconfig 默认 `y`）与上游源码一致。

**finding**
- F1（阻断）证据脚本 3 条断言恒真、无可达 FAIL：`run.sh` 90–92 行（clean 重建同哈希）、165–167 行（boot cpio 静态 busybox）、222–224 行（L1 失败行 diff）——`record ... "$?"` 的前一实参含 `$(log_of …)`，命令替换把 `$?` 抹成 0；已用与原文逐行相同的 bash 片段复现（比较失败仍打印 `[PASS]`）。其中前两处无其它记录兜底（可复现哈希、rootfs cpio 目前不可能让脚本变红），第三处由紧随的 `l1/locked-check-env-red-only`（直接传 `$drc`）兜底。改法：比较后立刻 `rc=$?` 存变量再传，且 `record` 的实参在 `"$?"` 之前不得含命令替换。
- F2（须同轮清）`kernel/tests/unit/linux/check_k6_interactive.py:47` 孤儿导入 `sim.tools.qemu.k0_boot_probe as k0` 未使用（AST 无引用、`ruff` F401）；按「清掉自己改动产生的孤儿」删除该行。
- F3（非阻断）I5「kill %1 返回 0 且 wait 观察到终止」只判 `KILLWAIT-` 前缀存在、不校验值；组内另有「作业表清空」兜底，建议补判 `KILLWAIT-0`。
- F4（文档口径，非阻断）完成区/README「补丁仅加 SIGCHLD 说明注释」易读作本任务新增；实测注释为基线既有、补丁逐字节未改，建议补一句「基线既有，本任务未改补丁」。

**判决：Needs Revision**（F1、F2）。重跑、独立注入、约束核验、门控接线均通过；返工后只需复验 F1/F2 两项。

#### 提交审计（architect）

- 档位：`WIP:`（reviewer 未验收，任务「待验收」）。
- 内容提交号：`68a524f39e8b13f28811e7e91167f7fcf64337e2`（本追加审计记录另成一提交）。
- 文件集对账：staged 9 文件与完成区「修改文件」逐项一致，无越界/漏提/多提；未跟踪新文件 `kernel/tests/unit/linux/check_k6_interactive.py` 已显式 `git add`。
- `shell/ash.c.patch` 合规：**未改动**（`git show HEAD:… | diff` 逐字节 `IDENTICAL_TO_HEAD`），SIGCHLD 说明注释为基线既有内容；无手改补丁、无需重导出；README/changelog 对该补丁的描述为事实口径。
- 门控独立重跑（rc）：`build-busybox`=0（hash `f753d619…` 复现）· `build.py --check-config`=0（449 symbols）· `check_k6_interactive --selfcheck`=0（10 路翻转）· `make check-linux-k6-interactive`=0（28/28）· `make check-linux-k6`=0（90/90）· `check-patch-tree`=0（547）· `check-config-pins`=0（92）· `check-knowledge-refs`/`check-task-number-refs`/`check-dirs`/`check-run-artifacts`/`check-manifests-guard`=0。`check-temp-dirs`=0（**非红**）。两项环境红 = `check-test-artifacts`（`.dadao/tests` 顶层 `gem5-minor-cycles`/`m22-gem5-003`/`m22-gem5-004`）与 `check-private-dirs`（`m21-chipyard-040/042/045/048`、`m22-gem5-004-rtl` 陈旧私有目录），均指向其它任务产物、与本任务零交集，基线同集。
- 三处一致：`Makefile`（PHONY 行 81 / `GATE_LOCKED_TARGETS` 行 201 / help 行 297 / `_locked-check-linux-k6-interactive` 行 1248）、`tdd/tools/l3_run.py`（L3 `DEFAULT_MEMBERS`）、`sdd/process/Process-07`（L3 表行）门控名/层/锁定目标一致。
- rebase：master 并行推进 `34874f0f3 → dc586dad8`（两笔仅动 `.tao/knowledge/issues-m21.yaml` 与 `milestones-m21.md`），与本次改动零交集；两次 rebase 均干净无冲突，终态 `merge-base --is-ancestor master HEAD` 成立。

#### 第 2 轮 engineer 自审（返工）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1（阻断）run.sh 三处 `record ... "$?"` 被前一实参命令替换抹成 0 恒真 | ✅已修 | 三处比较后立刻 `check_rc=$?` 存变量并作为 `record` 末实参 | 隔离等价 harness：注入失配三项全 `[FAIL]` rc=1，还原三项全 `[PASS]` rc=0；重跑 `run.sh` rc=0 PASS=18 FAIL=0 |
| F2（阻断）`check_k6_interactive.py` 孤儿导入 `k0_boot_probe` | ✅已修 | 删除该 import 行 | `--selfcheck` rc=0；交互门控 28/28 rc=0 |
| F3（非阻断）I5 `KILLWAIT-` 仅判前缀 | ✅已修 | 断言改为 `b"KILLWAIT-0"` | 交互门控 28/28 rc=0 |
| F4（文档）「补丁仅加 SIGCHLD 说明注释」易读作本任务新增 | ✅已修 | README/完成区/changelog 本任务条目改为「基线既有、本任务未改该补丁（与基线逐字节相同）」 | 措辞核对 grep；`shell/ash.c.patch` 与基线逐字节相同 |

判决：全部 finding 已修，状态保持「待验收」。

#### 提交审计（architect，返工）

- 档位：`WIP:`（reviewer 第 1 轮 Needs Revision 返工后，任务仍「待验收」，待 reviewer 第 2 轮验收）。
- 内容提交号：`a24ee5230ed8432d97bc68409a4d6f89803207a0`（本追加审计记录另成一提交）。
- 文件集对账：staged 4 文件（任务书 / `check_k6_interactive.py` / README / changelog）与返工声明逐项一致，无越界/漏提/多提；diff 仅含 F2（删 `k0_boot_probe` 孤儿导入）、F3（I5 `KILLWAIT-`→`KILLWAIT-0`）、F4（README/changelog/完成区措辞改为「基线既有、本任务未改补丁」）。
- `shell/ash.c.patch`：md5 `8eae3e3472f1a15f1d9ec6396239111a` 与 HEAD 逐字节相同（未改）。
- run.sh（运行期）三处 `record` 实参核验：三个 `check_rc=$?` 均紧随 `[ … ]` 比较、其间无命令替换；唯一残留 `record … "$?"`（`inject/config-md5-restored`，`"$now"` 为普通变量、无命令替换）安全；其余 `$rc`/`$drc` 均为先行捕获变量。`RUN.EXIT`=rc=0、`l1-diff.txt` 0 字节、worktree/baseline 失败集逐行相同。
- 门控独立重跑（rc）：`--selfcheck`=0（10 路翻转）· `make check-linux-k6-interactive`=0（28/28）· `check-knowledge-refs`=0 · `check-task-number-refs`=0 · `check-run-artifacts`=0 · `check-dirs`=0。
- merge-base：`git merge-base --is-ancestor master HEAD` 成立（master=`dc586dad8`，无并行推进）。

#### 第 2 轮 reviewer 验收（返工复核）

**返工 diff 核验**
- `git diff <上轮 HEAD 0d8ae6584>..HEAD` 仅 4 文件（本任务书 / `kernel/tests/unit/linux/check_k6_interactive.py` / `userland/busybox/README.md` / `userland/busybox/changelog.md`），逐块读过：py 只删 `k0_boot_probe` 导入行 + I5 断言 `KILLWAIT-`→`KILLWAIT-0`；README/changelog/完成区只改 F4 措辞；`config.min`、`build.py`、`Makefile`、`l3_run.py`、`Process-07` 未再动（md5 与第 1 轮开审快照逐项相等），无越界。
- `userland/busybox/patches/shell/ash.c.patch` md5 `8eae3e3472f1a15f1d9ec6396239111a` == `git show dc586dad8:…` 同值，逐字节未改。
- 运行期证据脚本 `run.sh` 三处修复逐行读过：90–92 / 165–167 / 222–224 均为「`[ … ]` 比较 → `check_rc=$?` → `record … "$check_rc"`」，其间无命令替换；唯一残留 `record … "$?"`（md5 对账处）前置实参为普通变量、`$?` 取自其上的 `[ ]` 比较，实测可达 FAIL。

**F1 抽测（reviewer 自建等价片段；`record()`/`log_of()` 逐字取自 `run.sh`；注入失配 → 还原）**
- A（clean 重建同哈希，90–92）：哈希失配 ⇒ `[FAIL] … rc=1`；一致 ⇒ `[PASS] … rc=0`。
- B（boot cpio 静态 busybox，165–167）：`make_rc=1` ⇒ `[FAIL] rc=1`；全 0 ⇒ `[PASS] rc=0`。
- C（L1 归一化失败行 diff，222–224）：`drc=1` ⇒ `[FAIL] rc=1`；`drc=0` ⇒ `[PASS] rc=0`。
- D（残留处 197–200）：md5 失配 ⇒ `[FAIL] rc=1`；`cp` 还原一致 ⇒ `[PASS] rc=0`。
- 汇总 `summary: PASS=4 FAIL=4`、`probe_rc=0` ⇒ 三处已由恒真变为可失败，残留处亦非恒真（要求抽测 ≥2 处 + 还原，实做 4 处）。

**独立重跑（reviewer 自己执行的 rc/输出）**
- `python3 kernel/tests/unit/linux/check_k6_interactive.py --selfcheck` → rc=0（`PASS (10 路注入可翻转)`）；`make check-linux-k6-interactive` → rc=0（`28/28 passed`）；`make check-linux-k6` → rc=0（`90/90 passed`，S 21/21 C 49/49 E 4/4 R 16/16）。
- `check-knowledge-refs`=0、`check-task-number-refs`=0、`check-dirs`=0、`check-run-artifacts`=0（`A3 9983 new file(s) checked, 0 illegal`）、`check-patch-tree`=0（13 patch set(s), 547 patches）、`check-config-pins`=0（92 项）、`check-manifests-guard`=0、`build.py --check-config`=0（449 symbols）。
- 仓库根执行运行期证据目录内的 `run.sh` → rc=0（`PASS=18 FAIL=0`、`RUN.EXIT`=rc=0、L1 归一化失败行 diff 0 字节、两树失败集 `diff` rc=0 各 13 行逐行相同，红项均为其它任务的陈旧私有目录/临时目录/未归属测试目录）。
- F2 复核：文件内 `grep k0_boot_probe` 无命中、AST 未用导入为空（`ruff` 仅余与既有 `check_k6.py` 同款 `noqa E402` 提示）。

**约束核验**：未 commit/push（HEAD 仍 `e5a1aac421d8c799d9343e379880c2da33e04046`）、未改实现；写入本记录前 `git status --porcelain -uall` 为空、9 个变更文件 md5 与开审快照相等（注入零残留）；完成区 9 行、状态仍「待验收」；F1–F4 逐条闭环（F3 已改判 `KILLWAIT-0`，门控仍 28/28）。

**判决：Accepted**（F1–F4 全部闭环；返工 4 文件 diff、F1 四处抽测、全部重跑与证据脚本绿跑均以 reviewer 自己的输出为准。主会话可将状态改为「已验证」。）
