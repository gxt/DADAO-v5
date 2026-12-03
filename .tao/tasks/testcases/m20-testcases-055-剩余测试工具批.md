# m20-testcases-055: 剩余测试工具批（13 条 open issue 承接）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-054`（chipyard TLROM 一致性校验，进行中）、`m20-integ-012`（SYS_CLOSE/ELAPSED，进行中）——本批同写 `tests/**`、`tools/**`，与其它写 `tests/**` 的任务串行
**可并行分片**：否（同写 `tests/arch/**`、`tools/**`、`tests/unit/linux/**`；gem5 子项独立树）
**预估**：12–15 h（13 条按条累计，见逐条）
**档位**：中改（跨 tests/tools 多文件，复核 ≤40 min）
**状态**：已验证（13 条全部收口：6 条完成/关闭 + 7 条归属 `m20-infra-033`，见完成区）
**执行环境**：本地（主控机；`run_arch`/`run_suite` 派 qemu/gem5 本机）

## 背景

本批承接 `issues-m20.yaml` 中**仍 open 且属测试工具/跑批流程**的一批 issue，防上下文压缩丢失。统一口径：不改 spec/契约语义、不改引擎生产语义；每条独立验收、每条有可达 FAIL。

## 覆盖 issue（逐条）

## 归属裁定（主会话 2026-12-04，跨书去重后生效）

本批**只做**：`ISS-m20-155/156/058/461` + `ISS-407` + `ISS-left-003`（`ISS-m20-087` 自 2026-12-04 划归 `m20-infra-033`，与 `left-016` 同改 `run_suite.py`，勿在本件重复）。
**不承接**：`ISS-372/431/465/050/left-016/left-024` → `m20-infra-033`。
若正文对应小节仍在，按本节裁定跳过并在完成区记一行「归属他书」。

### ISS-m20-155 · 单平台模式未套用 `expected-divergences.yaml` slots 白名单
- **范围**：`tests/arch/run_arch.py`（单平台模式按登记差异判）。
- **现码**：单平台模式未套用 `expected-divergences.yaml` 的 `slots` 白名单：chipyard `arch-hart-001` 槽 1/7 期望 3、实测 63 正是 DIV-17 登记的 chipyard 值，单平台仍判 FAIL（误报）；多平台模式才套用。
- **要做**：单平台也按登记差异判。
- **验收**：chipyard `arch-hart-001` 单平台不再误报 FAIL（槽 1/7 按 DIV-17 判通过）。
- **可达 FAIL**：注入「单平台不套白名单」⇒ 槽 1/7 误报 FAIL；套用 ⇒ 通过。

### ISS-m20-156 · `arch-umon-011` gem5 未承载
- **范围**：`tests/arch/**`（补齐 gem5 shim 承载，或登记 KNOWN-RED）。
- **现码**：`arch-umon-011` 在 gem5 上显式 `check_mode_env: gem5 shim 尚未承载本用例（只接 QEMU）; fail-closed`（rc=2），atomic/timing 均如此。
- **要做**：补齐 gem5 shim 承载（接线该用例）或登记 KNOWN-RED（贴依据 + 为何不承载）。
- **验收**：`arch-umon-011` gem5 腿 rc=0，或登记 KNOWN-RED（明确「gem5 暂不支持」的语义依据）。
- **可达 FAIL**：注入「去掉 shim 承载」⇒ rc=2 fail-closed；补齐 ⇒ rc=0。

### ISS-m20-058 · `issues-counts.lock.toml` 多会话冲突的流程/工具加固
- **范围**：`/complete` 口径固化（文档/流程）+ 必要时 `check_issues.py --update` 工具面加固。
- **现码**：`manifests/issues-counts.lock.toml` 在多会话并行时互相打红：任何会话新增/关闭 issue 都会让别的会话 `check_issues` 变红，直到有人跑 `--update`。
- **要做**：固化收尾口径——`/complete` 关闭/新增 issue 后**必须**重跑 `python3 tools/infra/check_issues.py --update` 并随改动提交；合并冲突时以合并后台账重算（同 `spec/.manifests.toml` 合并态口径，`docs/Process-07 §5a`）。落点：流程文档 + 若工具可机械判（如 `check_issues` 报红时提示「跑 --update」）则加提示。
- **验收**：流程文档写明该口径；`check_issues` 报红时能给出「跑 --update」提示（或文档明确该步）。
- **可达 FAIL**：注入「关闭 issue 后不跑 --update」⇒ `check_issues` 红；跑 --update ⇒ 绿。

### ISS-m20-087 · `run_suite` 读守卫快照早于构建
- **范围**：`tools/testcases/lib/run_suite.py`（或 linux 侧 run_suite；快照时机）。
- **现码**：读守卫快照在构建之前；只要该轮还要重建内核（stall 用例强制第二张镜像、记录只能留一张）就必判 `binary replaced`，全量 `run_suite` 因此拿不到 rc=0；每 boot 的 `cpio_sha256` 都在 `results.json`、判词与 `suite_checks` 不受影响。
- **要做**：把守卫快照移到构建之后（或按 boot 组分别快照），并在守卫判词里豁免「本轮本组确有重建」的 boot。
- **验收**：全量 `run_suite`（含重建轮）rc=0，不再误判 `binary replaced`。
- **可达 FAIL**：注入「快照仍在构建前」⇒ 重建轮判 `binary replaced`；后移 ⇒ rc=0。

### ISS-m20-050 · 探针/跑批超时只杀 driver、子进程继续跑
- **范围**：`tests/arch/common/platform.py`（`_collect` 走 runlimit/组杀）+ `run_probe`/`run_arch`/`run_inst_*` driver + 收尾检查。
- **现码**：`tests/arch/common/platform.py:323-328` 的 `subprocess.run` 无 `start_new_session`（超时只杀载体，qemu/gem5 子进程存活），`runlimit.py:105-119` 的组杀未被 arch 驱动统一使用。
- **要做**：① driver 以 `setsid` 起子进程、超时 `killpg`（或 `pkill -P` 递归），退出时校验「无遗留子进程」；② 收尾检查加「任务合入后无挂着的 driver 子进程」；③ 可加 L1 报告型门控扫「运行超 N 分钟且父进程已消失的 qemu/gem5/verilator」。
- **验收**：超时后无 qemu/gem5 子进程残留；driver 退出时校验通过。
- **可达 FAIL**：注入「去掉 start_new_session/组杀」⇒ 超时后子进程残留（复现）；组杀 ⇒ 无残留。

### ISS-m20-461 · `build_gem5.py` `relative_to` 越界
- **范围**：`tools/gem5/build_gem5.py:183,187,194,206`。
- **现码**：日志用 `log.relative_to(ROOT)`/`source.relative_to(ROOT)`，当 `--source` 是私有树（位于主仓库 `.work/private/<task>/source/gem5`，工作树外）时抛 ValueError（rc=1），私有构建只能绕过 Makefile 直接调脚本。
- **要做**：对 `source` 先 `Path.resolve()` 并用 `os.path.relpath`（或仅打印绝对路径），与 `link_build_dir` 的 ISS-355 同类修法。
- **验收**：`--source` 指向私有树时 `build_gem5.py` 不再抛 ValueError（rc=0）。
- **可达 FAIL**：注入「改回 `relative_to(ROOT)`」⇒ 私有树路径抛 ValueError；`relpath` ⇒ rc=0。

### ISS-m20-474 归属（不重复）
- `ISS-m20-474`（`tests/data/cfx/cfx-register-matrix.tsv` 其余行 + `check_cfx_coverage`）**归书 A（`m20-chipyard-018`）承接**，本批不重复覆盖；本批仅在文件集中不涉 `tests/data/cfx/**`。

## 关闭 issue 的时机

- 每条 issue：**修完 + reviewer 复核 Accepted 后**由主会话关闭（`resolved_by: m20-testcases-055` + `python3 tools/infra/check_issues.py --update` 刷新 `manifests/issues-counts.lock.toml`）。

## 追加条目（覆盖自检 2026-12-03，7 条）

覆盖自检发现以下 open issue 无既有任务书承接、属本批范围，追加如下。

### ISS-372 · `run_pool` 派单 4 缺陷（零引用 → 归档退役或小改）
- **范围**：`tests/ee-user/run_gem5se_pool_user.py`（归档退役，或按原文改）。
- **现码**：队列键只有 `case`（static/dynamic 无法共存）、EVIDENCE_DIR 绑 `m13-testcases-005`、`driver_md5` 取主控机；Makefile/tools/docs 零引用。
- **要做**：零引用 → 归档退役；若保留则按原文①键改 `(case,link_mode)` ②目录参数化 ③指纹取节点侧。
- **验收**：归档后全仓无引用（`grep run_gem5se_pool_user` 0 命中），或保留项改完自测。
- **可达 FAIL**：注入「保留旧键」⇒ static/dynamic `--resume` 误跳另一档；改键 ⇒ 不误跳。

### ISS-431 · `run_inst_tiny.py` 默认共享 work-dir 并发假红
- **范围**：`tests/ee-tiny/run_inst_tiny.py:474-479`（按 task-id/pid 派生 work-dir，或加文件锁）。
- **要做**：按 task-id/pid 派生 work-dir，或启动时检测占用则报错退出。
- **验收**：两批并发不再互覆产物（同参空闲重跑全绿）。
- **可达 FAIL**：注入「共享 work-dir」⇒ 两批并发假红；派生 ⇒ 不互覆。

### ISS-407 · 覆盖声明与探针状态不一致 → lessons.md 一行
- **范围**：`.tao/knowledge/lessons.md` 补一行「声明左右/先后/边界的用例须由探针 dump 证明两侧状态不同」。
- **要做**：按用户 2026-11-25 口径补 lessons.md 一行后关闭。
- **验收**：lessons.md 含该条。
- **可达 FAIL**：注入「删除该行」⇒ grep 无命中；补回 ⇒ 命中。

### ISS-left-003 · `check_power_rtl.py` argparse 不接受 `--signature-out`/`--mode`
- **范围**：`tests/arch/power/check_power_rtl.py:469-480`（接受并忽略两参数）。
- **要做**：接受并忽略两参数（或 run_arch 对 power 探测后不传）。
- **验收**：`run_arch --platforms chipyard --cfx 63`（power）不再 rc=2。
- **可达 FAIL**：注入「去掉参数接受」⇒ `--platforms chipyard --cfx 63` rc=2；接受 ⇒ 不再 rc=2。

### ISS-465 · 探针超时遗留 gem5.opt + 巨大 `-D` trace 写满盘
- **范围**：跑批入口统一 `timeout --kill-after` / `setsid`+组杀 + `-D` 调试日志配 `--debug-start/--debug-end` 机械门控。
- **要做**：跑批入口统一 kill-after；证据脚本模板断言「-D 必须配窗口」。
- **验收**：超时后无 gem5.opt 残留；`-D` 无窗口时报错。
- **可达 FAIL**：注入「去掉 kill-after」⇒ 超时后 gem5.opt 残留；加 kill-after ⇒ 无残留。

### ISS-left-016 · `run_suite.py` 跑内核套件不取写者锁
- **范围**：`tools/linux/suite/run_suite.py`（接 `writer_guard.start_guard(component=linux)`）。
- **要做**：跑批入口接 start_guard(component=linux)，或检测到源树有写者则拒绝启动。
- **验收**：与内核重放/重建并行时不再落在半改写内核上假红。
- **可达 FAIL**：注入「不接 start_guard」⇒ 并行假红（复现）；接 ⇒ 互斥。

### ISS-left-024 · `check-linux-k6` 不派生 `CONFIG_INITRAMFS_SOURCE`
- **范围**：`tests/unit/linux/check_k6.py:427`（build_kernel 显式 `apply_config_lines(CONFIG_INITRAMFS_SOURCE=…/initramfs.cpio)`，照抄 `tools/linux/make_ldso_image.py:832-845`）。
- **要做**：K6 门控显式派生 initramfs 源。
- **验收**：`make check-linux-k6` 不再静默启动错误 /init。
- **可达 FAIL**：注入「删该行」⇒ 切错 cpio 镜像后 4 条 S/C/E 失败；补回 ⇒ 绿。

## 验收标准

1. 逐条按上面「验收」跑通，贴真实 rc；每条有可达 FAIL 自证（改坏 → 红 → `cp`+md5 还原 → 绿），证据 `run.sh`。
2. 不改 `spec/`、`.tao/contracts/` 语义；不改引擎生产语义（ISS-m20-156 若登记 KNOWN-RED 须有明确语义依据）。
3. 范围对账：`git status -uall` 只含 tests/tools 受控文件 + 任务书 + `issues-m20.yaml` + `issues-counts.lock.toml`；无 `components/**` 改动（ISS-m20-156 若补 gem5 shim 属 testcases 侧，不改 `components/gem5/**`）。
4. 收尾跑 `run_arch --self-test`、`check-tests-index`、`check_knowledge_refs` rc=0（基线红按 AGENTS §4 记 KNOWN-RED）。

## 约束

- 独立 worktree（分支 = `m20-testcases-055`）；不提交 git（工程师）；还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径、无 `.work/**` 具体路径；证据脚本 = 运行期证据目录内 `run.sh`。
- 同写 `tests/arch/**`，与其它写 `tests/**` 的在跑任务串行（见依赖）；gem5 子项（ISS-m20-156 若需引擎侧）独立树。
- 禁 `pkill -f`（ISS-m20-050 的组杀按 `killpg`/进程组，不按通用名扫杀）、禁 `git add -A`。
- **新发现只能用预留号段 `ISS-m20-740`–`759`（本件专用，按出现顺序取用；不得越段、不得与其它任务撞号）**。

## 阶段记录

### 阶段 1（2026-12-04，三条）

- **ISS-407**：`.tao/knowledge/lessons.md` 已有「`ISS-407`（声明「左右/先后/边界」却未证明两侧状态）」条（`m20-integ-008` 引入，含「探针 dump」+「两侧 dump 相同 ⇒ 不可达 FAIL」）；本次核对存在后按指令关闭（`status: closed`、`closed_in: M20`、`resolved_by: m20-testcases-055`），不新增重复条目。
- **ISS-left-003**：`tests/arch/power/check_power_rtl.py` 已在 `m20-testcases-034` 接受 `--signature-out`/`--mode`；本次按真实调用形态复核 `run_arch --level full --platforms chipyard --cfx 63` rc=0（`arch-power-001/002` 均 PASS）。issue 留待复核 Accepted 后关闭。
- **ISS-m20-058**：`check_issues.py` 的 `write_expect` 改为临时文件 + `os.replace` 原子替换（保留原权限），判据语义不变；`.opencode/commands/complete.md` 与 `docs/Process-07 §5a` 固化「关闭/新增 issue 后必须 `--update` 并随改动提交、合并冲突按合并后台账重算」。

**阶段 1 证据**：运行期证据目录内 `run.sh`（每条「注入→红→`cp`+md5 还原→绿」；收尾含 `run_arch --self-test`、`check_tests_index`、`check_knowledge_refs`）。

**后续待做（4 条）**：`ISS-m20-155`（单平台 slots 白名单；现码已套用，需复核后关）、`ISS-m20-156`（`arch-umon-011` gem5）、`ISS-m20-087`（`run_suite` 快照时机）、`ISS-m20-461`（`build_gem5.py` `relative_to`）。另 `ISS-372/431/465/050/left-016/left-024` 归属 `m20-infra-033`，本件不做。

### 阶段 2（2026-12-04，两条）

- **ISS-m20-155**：单平台 slots 白名单与 raw 域改判已由 `m20-testcases-043` 落地（`_registered_slots_check` + `run_arch` 单平台分支）；本次复核 chipyard 单平台 `arch-hart-001` rc=0（WL 命中 DIV-17@槽1/7），并把单平台判据从「清单非空」收紧为「实测分歧必须全部已登记」（防误绿），多平台 `qemu+chipyard` 仍按 DIV-17 记 DIVERGED。已关闭。
- **ISS-m20-461**：新增 `display_path()`（库内相对 `ROOT`、库外回退绝对路径），用于 `log`/`source`/`binary` 四处；私有树（工作树外）构建日志不再 `ValueError`，共享树标签仍为 `.work/source/gem5`。已关闭。

**阶段 2 证据**：同一 `run.sh` 增补两条（单平台真实/注入/还原、多平台不变、私有树构建/注入/还原）。

### 阶段 3（2026-12-04，最后一条；含 `git merge master` 到 054/032/030）

- **ISS-m20-156**：gem5 承载已由 `m20-gem5-011` 落地（删 `check_mode_env.py` 的 `.py` fail-closed、加 `_engine_cmd` 走 shim）；本次复核 gem5 `arch-umon-011` hmon/smon/umon 三模式 rc=0，`PARITY_GEM5_ARGS=--cpu-type timing` 的 smon 亦 rc=0；注入回退承载（重加 fail-closed）⇒ rc=2 / `run_arch` FAIL。已关闭。
- **分支合并**：本分支无提交、工作树有未提交改动，无法直接 `git merge`；按 3-way（`git merge-file`，base=`ceea8344d`、theirs=master）合并 5 个双方都改的文件，其余 master 变更用 `git diff --binary base master | git apply` 落地，再 `git reset --mixed master` 把 HEAD/index 快进到 master（工作树不动，等价 ff，不产生提交）。

**阶段 3 证据**：同一 `run.sh` 增补 gem5 三模式 + timing + 注入/还原。

## 完成区

**测试结果**：13 条收口（本件完成/关闭 6 条 + 7 条归属他书）；三阶段证据脚本 30 项 PASS / 0 FAIL（8 条「注入→红→`cp`+md5 还原→绿」）。
**修改文件**：
- `tools/infra/check_issues.py`（`write_expect` 原子替换 + 保留权限；判据语义不变）
- `tests/arch/run_arch.py`（单平台判据收紧为「实测分歧必须全部已登记」；多平台分支未动）
- `tools/gem5/build_gem5.py`（`display_path`：库内相对、库外绝对）
- `.opencode/commands/complete.md`、`docs/Process-07-门控分层规范.md`（收尾/合并态口径）
- `.tao/knowledge/issues-left.yaml`（407 closed）、`issues-m20.yaml`（155/461/156 closed）、`manifests/issues-counts.lock.toml`（`--update`）
- 本任务书；运行期证据（不入库）：`run.sh`、`check_407.py`、`concurrency.py`
**验收结果**：
- ISS-407 / left-003 / 058：见阶段 1；lessons/台账、power RTL 真实调用、并发 `--update` 各自注入红→还原绿。
- ISS-m20-155 / 461：见阶段 2；单平台白名单（真实/删登记/还原 + 多平台不变）、私有树日志（真实/注入/还原）。
- ISS-m20-156：gem5 `arch-umon-011` hmon/smon/umon 三模式 rc=0，timing（`--cpu-type timing`）smon rc=0；注入回退承载（重加 fail-closed）⇒ rc=2 / `run_arch` FAIL；还原 ⇒ rc=0。
- 收尾门控：`run_arch --self-test` / `check_tests_index` / `check_knowledge_refs` / `check_issues` 均 rc=0。
**复核**：阶段 1 Accepted → 全量第 2 轮 Accepted（2026-12-04；30/0、独立注入 fail-closed ⇒ 9 FAIL/还原绿、gem5 三模式+timing rc=0）
**新发现/坑**：
- 156 的承载（`check_mode_env.py` 去 fail-closed + `_engine_cmd` 走 shim）已由 `m20-gem5-011` 落地；本次为复核 + 关闭。
- 407 / left-003 / 155 同样在此前任务（`m20-integ-008` / `m20-testcases-034` / `m20-testcases-043`）已修 ⇒ 本件价值在复核、加固与关闭。
- 分支无提交时无法直接 `git merge`：3-way（`merge-file`）+ `git apply` 落地 master 变更，再 `reset --mixed master` 快进（不产生提交）。
**遗留问题**：无代码遗留。`ISS-087/372/431/465/050/left-016/left-024` 归 `m20-infra-033`，`ISS-m20-474` 归 `m20-chipyard-018`。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-04）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 证据脚本 `restore_all` 按 basename 还原，仓库根留 `check_issues.py`/`lessons.md` 等未跟踪副本 | ✅已修 | 备份名改用路径转义 + `.path` 登记相对路径；收尾加「仓库根无未跟踪副本」断言 | 第三轮证据 18/18 PASS，`git status -uall` 无 `??` |
| F2 `mkstemp` 缺省 0600 覆盖原 0644 | ✅已修 | `write_expect` 在 `os.replace` 前 `os.chmod(tmp, 原 mode)` | `--update` 后 `stat -c %a` = 644 |
| F3 C1 断言 needle 漏反引号、注入未真删行（假 FAIL/假 PASS） | ✅已修 | needle 含反引号；注入按同一子串删行 | 注入 ⇒ 红（缺条目），还原 ⇒ 绿 |
| F4 ISS-407/left-003 现码已在 `m20-integ-008`/`m20-testcases-034` 修好，任务书按未修描述 | ❌不修 | 不改代码/文案，阶段记录写明来源，issue 由主会话复核后关闭 | `git blame` 指向前述提交；`run_arch` 真实调用 rc=0 |

### 第 2 轮 engineer 自审（2026-12-04，阶段 2）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F5 阶段 2 证据首跑：P2B 注入按 `{display_path(source)}` 替换，源码实为 `display_path(source)` ⇒ 注入 AssertionError、假绿（25 PASS/1 FAIL） | ✅已修 | 注入改为替换 `display_path(source)` / `display_path(binary)` 调用串 | 复跑 26 PASS/0 FAIL；注入 rc=1（ValueError），还原 rc=0 |
| F6 ISS-m20-155 的 slots 白名单（后端 raw 改判 + 单平台分支）已由 `m20-testcases-043` 落地，无需新增读取 | ❌不修 | 仅把单平台「分歧必须全部已登记」收紧（原为「清单非空」）；数据注入删 DIV-17 登记证明白名单载荷有效 | 单平台 PASS（WL@1/7）→ 删登记 rc=1 → 还原 rc=0；多平台 DIVERGED rc=0 |
| F7 阶段 2 新增两次 RTL 复跑，证据总时长约 20 min | ❌不修 | 不做 `--fast` 分档：单一默认入口避免分档漏测；需要时人工选跑单段 | 本次实测 rc=0，全量耗时记录在 `run.log` |

### 第 3 轮 engineer 自审（2026-12-04，阶段 3）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F8 ISS-m20-156 的 gem5 承载（去 fail-closed + `_engine_cmd` 走 shim）已由 `m20-gem5-011` 落地，任务书按未修描述 | ❌不修 | 不改承载代码；复核三模式 + timing 后关闭 | gem5 hmon/smon/umon rc=0；timing smon rc=0；`git show a40022557` 含该改动 |
| F9 分支无提交 + 工作树脏 ⇒ `git merge master` 被拒；`stash/checkout/restore` 均禁用 | ✅已处置 | 5 个双方都改的文件用 `git merge-file`（base=`ceea8344d`/theirs=master），其余用 `git diff --binary base master \| git apply`，再 `git reset --mixed master` 把 HEAD/index 快进（工作树不动，零提交） | `git log -1`=master `36fc3394d`；`git status` 仅本任务 9 个文件；`git diff master` 仅本任务 delta |
| F10 首试「回退承载」注入改 `_engine_cmd` 无效（shim 有 shebang 可直接执行）⇒ 假绿 | ✅已修 | 注入改为重新插入原 `.py` fail-closed 分支，精确复现 issue 的 rc=2 症状 | 注入 ⇒ rc=2 / `run_arch` FAIL；还原 ⇒ rc=0 |

### 第 1 轮 reviewer 验收（2026-12-03，阶段 1 三条）

- **重跑证据**：仓库根执行运行期证据目录内 `run.sh` ⇒ rc=0、`PASS=18 FAIL=0`；含真实 `run_arch --level full --platforms chipyard --cfx 63` rc=0（arch-power-001/002 两 case PASS）、并发 `--update`×2 读方 0 坏快照、C3/C5 注入 ⇒ rc=2/rc=1、还原 ⇒ 绿。
- **独立注入（reviewer 自做）**：删 `lessons.md` 的 `ISS-407` 行 ⇒ 重跑同一 `run.sh` rc=1、`FAIL=2`；`cp`+md5 还原（两侧 md5 相等）后重跑 ⇒ rc=0、18/0。
- **门控自跑**：`check_issues` rc=0（60 open / 127 closed / 187 条）、`check_tests_index` rc=0（514 条）、`check_knowledge_refs` rc=0、`run_arch --self-test` rc=0。
- **058**：`git diff` 仅 `write_expect` 写盘路径（同目录 `mkstemp` + `os.chmod` 保 0644 + `os.replace`），计数与判据逻辑零改动；基线文件 `stat` 仍 644；截断态可达 FAIL 由 C5 自证。
- **407**：`git blame` lessons 条 = `aac7768b0`（`m20-integ-008` 引入），本件只关闭（台账 closed / M20 / resolved_by 含本任务号）。
- **left-003**：`--signature-out`/`--mode` blame = `f93bea3a4`（`m20-testcases-034`）；真实调用 rc=0。台账仍 open ⇒ 按约定合并后由主会话关闭（058 同样留主会话关闭）。
- **范围**：`git status -uall` 6 文件与完成区「修改文件」逐条对账一致，无未跟踪残留、无 `components/**`；`complete.md` / `Process-07` 属 058 明写流程范围且完成区已说明。
- **快照对账**：验收前后 6 文件 md5 与 `git status` 逐行相同（注入已完全还原）。
- **判决：Accepted**（仅阶段 1；阶段 2 四条 + 归属他书 6 条不在本轮）。

### 第 2 轮 reviewer 验收（2026-12-04，阶段 1–3 全量；第 1 轮已覆盖阶段 1，轮次递增为 2）

- **重跑（仓库根执行运行期证据目录内 `run.sh`）**：rc=0、`PASS=30 FAIL=0`（609 s）。含 8 条「注入→红→`cp`+md5 还原→绿」：407 lessons 行 / 407 台账态、left-003 参数改名（自检 + 真实 `run_arch --level full --platforms chipyard --cfx 63`）、058 非原子写并发、155 删 DIV-17 登记（单平台+多平台）、461 回 `relative_to(ROOT)`、156 重插 fail-closed；四门控段均 rc=0。
- **独立注入（reviewer 自做，非 engineer 自检）**：向 `tests/arch/common/check_mode_env.py` 重插 `.py` fail-closed 分支（`cp` 备份，md5 `f85add343afeee8f9121299cd14ddca9`）⇒ 重跑同一 `run.sh` **rc=1、PASS=23 FAIL=9**，其中 P3 gem5 三模式 + timing 全红且输出含 `载体 rc=2`；`cp` 还原 md5 相等后重跑 ⇒ **P3 四项全部 PASS**（回绿），同轮门控段全 rc=0。
- **环境红（非本件缺陷，重试 2 次有据记录）**：上述两轮中 C4/P2A 判红源于 ISS-429 守卫——共享运行期 canonical bootrom 在审阅窗口内被并发会话整体重建（01:22:34、01:32:16 两次，step5/tiny 产物同秒重写），与证据自带仿真器内嵌固件**窗口内差 39 B**；同期 master 前进 4 笔（01:13，含「共享 sim 重建」）。红态可解释、稳定，未改判据、未凑绿；`run.sh` 在主工作树执行 **rc=2（拒绝运行）**已实测。
- **门控独立自跑（不在脚本内）**：`run_arch --self-test` rc=0；`check_tests_index` rc=0（514 条）；`check_knowledge_refs` rc=0；`check_issues` rc=0（52 open / 138 closed，`resolved_by`/`closed_in` 约束 OK）。
- **范围与还原**：`git status -uall` = 9 文件，与完成区「修改文件」逐条对账一致；`git diff master` 同 9 文件；**无** `platform.py` / `components/**` / `spec/**` / `.tao/contracts/**` 改动；证据 C4 用 `bootrom_guard` 校验过的 sim 对、不重建共享树。验收前后快照逐行相同，7 个涉改文件 md5 与注入前相等，无 `??` 未跟踪。
- **issue 台账**：`resolved_by` 含本任务号者 **4 条**（`ISS-407`/`-155`/`-156`/`-461`，均 `closed` + `closed_in: M20`）；`ISS-left-003`、`ISS-m20-058` 仍 `open` —— 按任务书「关闭时机」与第 1 轮约定留 **reviewer Accepted 后由主会话关闭**（收尾请补关并 `--update`）。7 条他书归属（`ISS-m20-087/050`、`ISS-372/431/465`、`ISS-left-016/024`）实测均 `open`，未被误关（`ISS-m20-474` 亦 open）。
- **156 归属**：承载改动在 `m20-gem5-011`（`a40022557`，`check_mode_env.py` +22/−11），本件工作树未改该文件（md5 与 HEAD 一致）⇒ 本件为复核 + 关闭，未改平台/引擎生产语义。
- **判决：Accepted**（阶段 1–3 六条全部达标；环境红 1 项、待主会话关闭 2 条 issue，均不阻断）。
