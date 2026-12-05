# m20-infra-039: qemu 内存护栏（防 anon-rss 失控触发 oom-killer，默认 16 GiB）

**模块**：infra
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（新增一份共享 RSS 助手，`run_group.py`/`run_suite.py`/`boot_busybox.py` 三处都依赖其接口先定稿；且 `run_group.run()` 是被 `runlimit.py` 广泛复用的核心路径，`GroupResult` 字段变更须一次协调，不宜并行分片）
**预估**：2–3 h（共享助手 + run_group 轮询与标记约 1–1.5 h；run_suite boot 循环 + boot_busybox 两模式约 1 h；证据 `run.sh` 与注入/还原约 0.5 h）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（主控机；只改 runner 脚本、不碰 qemu 组件代码，注入自测用私有树/本地短启动，不派节点）

## 背景（2026-12-05 事故 + 用户裁定）

2026-12-05 10:49 一个 `qemu-system-dadao` 进程 anon-rss 从 29 GiB 涨到 **114.7 GiB**（页表 241 MB），触发宿主 `ALL CPUs/TCG invoked oom-killer`，随后宿主 12:23 日志中断、12:38 重启。根因形态：qemu 的 guest RAM（`-M kaiwu-vast` 1 GiB）为 lazy 分配，正常情况下不涨，但异常路径（未装载监视器、极端 guest 行为、dump 失控等）会让 anon-rss 无限增长直到打满宿主内存——当前 runner 只有**墙钟超时**与 **dump 字节上限**两道护栏，没有任何**内存（RSS）上限**，失控进程能一路涨到 114 GiB 才被内核 oom-killer 兜底。

用户裁定：**加 qemu 内存护栏**，阈值可扩到 **16 GiB**（以实测为准）。主会话已实测各正常场景峰值：正常启动 81 MB、长跑 12 min 84.6 MB 稳定、`check-arch` full 38 MB、`--build`+guest dd 84.6 MB——即正常峰值约 **85 MB**，16 GiB 有约 190× 余量，正常场景绝不误触发。主会话建议默认 **16 GiB**（用户意向），并支持环境变量 `DADAO_QEMU_RSS_LIMIT_MB` 覆盖，便于将来调小/调大；`0` 或负值表示禁用（显式记录，不静默）。

**已核实事实**：
- qemu 启动点两类：① `tests/arch/common/runlimit.py` → `tools/testcases/run_group.py:run()`（已有 `POLL_SECONDS=0.05` 轮询循环 + `kill_group()`，是加护栏的天然位置）；② `tools/linux/suite/run_suite.py` 的 `boot()` 用裸 `subprocess.Popen`（靠 host timeout + heartbeat + idle 检测，第 249 行起）。
- `tools/linux/boot_busybox.py` 也直接起 qemu（交互 shell / `--command` 两种模式），需覆盖。
- `tests/unit/linux/check_k6.py` 也直接 `subprocess.run` 起 qemu，但它是短闭环门控（`TIMEOUT_QEMU` 有界），**本次不在范围**（用户范围只列 ①run_group ②run_suite ③boot_busybox）。
- 现有失败语义：超时 `TIMEOUT`、dump 超限 `DUMP-CAPPED`；新增应**单列 `RSS_LIMIT`** 并**保留 `smaps` 现场**，不得并入既有两类。

## 目标

给所有 `qemu-system-dadao` 的宿主启动路径加一道 **RSS 上限护栏**：运行期按轮询读取 qemu 进程的 `VmRSS`，超限即组杀、结果单列 `RSS_LIMIT`、并捕获 `smaps_rollup` + `status` 摘要作现场；默认 16 GiB，`DADAO_QEMU_RSS_LIMIT_MB` 可覆盖、`0`/负值禁用。只对 `qemu-system-dadao` 生效，不误伤其它进程（gem5、其它 qemu）。

## 范围（逐条）

### 1. 共享助手 `tools/testcases/rss_guard.py`（新增，DRY）

三处启动点共用一份机制，避免各写各的（对齐 `runlimit.py`「只提供一处机制」的既有做法）：

- **环境变量**：`DADAO_QEMU_RSS_LIMIT_MB`，默认 `16384`（16 GiB）；非法非整数值**显式失败**（对齐 `_env_int`/`_env_float` 风格），`0`/负值 = 禁用（返回 `None` 并允许调用方记录「护栏已禁用」）。
- **`matches_qemu(cmd)`**：argv[0] 的 basename 命中 `qemu-system-dadao`（相等或前缀），仅此返回 True；gem5/其它进程/其它命令一律 False。
- **`read_rss_kb(pid)`**：读 `/proc/<pid>/status` 的 `VmRSS:` 字段（单位 kB），读不到（进程已退/非 Linux）返回 `None`。
- **`capture_smaps(pid, out_path)`**：读 `/proc/<pid>/smaps_rollup` 全文 + `/proc/<pid>/status` 摘要（`VmSize`/`VmRSS`/`VmPeak`/`RssAnon`/`RssFile`/`RssShmem`），写 `out_path`；**必须在 kill 之前调用**（进程还活着才能读 smaps）。

### 2. `run_group.run()`（覆盖 arch 载体，经 `runlimit.py`）

- 轮询循环（`while True` 里、`proc.poll()`/dump/超时检查旁）新增：当 `matches_qemu(cmd)` 且护栏未禁用时，每次（或每 N 次轮询，N 实测定并注明）读 `read_rss_kb(proc.pid)`；`read_rss_kb > limit_mb*1024` ⇒ **先 `capture_smaps`**（写 caller 指定的 `smaps_out` 路径）**再 `kill_group()`**，置 `rss_capped=True` 并 break。
- `GroupResult` 增 `rss_capped: bool`（默认 False）与 `rss_limit_mb: int|None`；新增 `RC_RSS_LIMIT = -4`（`-2` 超时 / `-3` dump 超限已占）；命中即 `rc = RC_RSS_LIMIT`（与既有 `dump_capped`/`timed_out` 互斥）。
- `run()` 增可选参数 `smaps_out`（path）；`rss_limit_mb` 参数缺省走环境变量（保持向后兼容）。
- `runlimit.py:run()` 透传：把 `rss_limit_mb` 与 `smaps_out`（落在该载体的 dump/证据目录）传下去，`RunResult` 增 `rss_capped`；arch 驱动在 `rss_capped` 时把问题标记为 `RSS_LIMIT`（对齐 `dump_capped` 的分支），`finish_dump` 逻辑不变。

### 3. `run_suite.py` 的 `boot()` 等待循环

- `boot()` 的 `while True`（`done.wait(1.0)` / idle / total 检查旁）新增：当 qemu 命中且未禁用时读 `read_rss_kb(proc.pid)`；超限 ⇒ **先 `capture_smaps`**（写 run_dir 下的 `*-rss-limit.smaps.txt`）**再 break**，`reason = "rss-limit"`。
- `boot()` 返回的 `reason` 增 `"rss-limit"`；`_run_boots` 把该 `stop_reason` 记入 `boots[]` 与 `results.json`；`verdict_of()` 对「未完成/缺失」用例在 `stop_reason == "rss-limit"` 时返回 `RSS_LIMIT`（对齐 `oom → OOM_PANIC` 的既有分支），boot 级原因单独可见。
- smaps 现场落 run_dir（与 `console-*.log`、`results.json` 同目录），命名 `<TASK-ID>-rss-limit.smaps.txt`。

### 4. `boot_busybox.py`

- 交互模式（`args.command is None`）与 `--command` 模式当前都是阻塞 `subprocess.call`/`subprocess.run`，**无轮询循环**；改为 `Popen` + 轮询（交互模式须保持 stdin/stdout 直连 tty、逐字节透传；`--command` 模式喂 `feed()` 的 stdin），轮询里加同样的 RSS 检查：超限 ⇒ 先 `capture_smaps` 再 `terminate/kill`，明确打印原因并返回非零退出码（对齐现有 `2` 退出码或新增明确值，实现时定并写进 docstring）。
- smaps 现场落 `SCRATCH`（`BUILD / "boot_shell"`）或运行期日志目录，命名含 `rss-limit`。

### 5. 文档

- `run_group.py` 模块 docstring 与 `runlimit.py` docstring 补 `RSS_LIMIT`/`-4` 与 `DADAO_QEMU_RSS_LIMIT_MB` 的说明；`boot_busybox.py` docstring 补护栏说明。
- 若 `docs/Process-08` 有 run 产物命名登记处，补一行 smaps 现场命名；无则不改文档（保持最小改动）。

## 接口规范

- **输入**：`tools/testcases/run_group.py`、`tests/arch/common/runlimit.py`、`tools/linux/suite/run_suite.py`、`tools/linux/boot_busybox.py`（含新建 `tools/testcases/rss_guard.py`）；**不含** `tests/unit/linux/check_k6.py`（短闭环门控，不在范围）。
- **输出**：新增 `rss_guard.py`；`run_group.run()`/`runlimit.run()` 的 `rss_capped` + `RC_RSS_LIMIT=-4`；`run_suite` 的 `RSS_LIMIT` verdict 与 `*-rss-limit.smaps.txt`；`boot_busybox` 的轮询 + 护栏；运行期证据目录内 `run.sh`。
- **约束**：
  - 独立 worktree（分支 `m20-infra-039`）；注入自测用私有树/本地短启动，不写共享源树/安装根、不派节点。
  - 只改 runner 脚本；**不改 qemu 组件代码**；不改 `spec/`、`.tao/contracts/`；不升任何版本号。
  - 护栏只对 `qemu-system-dadao` 生效，`matches_qemu` 机械判据，不误伤 gem5/其它 qemu/其它命令。
  - 顺序纪律：**先 `capture_smaps` 再 `kill_group`**；结果标记单列 `RSS_LIMIT`，不得并入 `TIMEOUT`/`DUMP-CAPPED`。
  - `0`/负值禁用须**显式记录**（日志/结果里可见），不静默回退；非法值显式失败。
  - 不提交 git（engineer/reviewer 不提交；提交由 architect 收尾显式 staging）。
  - 证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、审阅记录每轮 ≤40 行、无具体运行期路径（`.work/**` 一律 FAIL）。
  - 日志命名 `<TASK-ID>-<purpose>.log`（如 `m20-infra-039-rss-limit-red.log`）。

## 验收标准

1. **注入（可达 FAIL + 回绿）**：临时把上限设为 `DADAO_QEMU_RSS_LIMIT_MB=64` ⇒ 正常启动的 qemu（RSS 峰值约 85 MB）被护栏杀掉、结果/日志明确报 `RSS_LIMIT`、证据目录留下 `smaps_rollup` + `status` 摘要（含 `VmRSS` 数值）；`cp`+md5 还原（或恢复默认 16 GiB）后回绿（正常跑完、verdict 不变）。
2. **正常路径 verdict 不变**：默认 16 GiB 下，① 一个 arch smoke（经 runlimit/run_group 路径）；② 一个 Linux suite 小批（`--only` 少量用例）——verdict/退出码与加护栏前一致。
3. **16 GiB 不误触发**：正常场景实测峰值约 85 MB，远低于 16384 MB；贴一次真实启动/长跑下的 `VmRSS` 读数作证（不靠断言放水）。
4. **不误伤**：`matches_qemu` 对 `gem5.opt`/其它命令返回 False，护栏不生效（证据脚本覆盖正反例）。
5. **证据脚本**：运行期证据目录内 `run.sh`，含「注入 → FAIL → 还原 → 回绿」真实输出与退出码；断言捕被检命令自身退出码。
6. **门控不回归**：`make check-patch-tree`（本任务只改 runner，无补丁变更，应保持绿/或逐条核对与本任务无关）、`python3 tools/infra/check_issues.py`、`make check-linux-k6` 不回归（rc 与基线一致；KNOW-RED 须逐行与主树相同才可记）。
7. **范围核对**：`git diff` 仅 runner 脚本 + 本任务书 + 文档登记行；无 qemu 组件、无 `spec/`/`.tao/contracts/`、无版本号、无 `check_k6.py`。

## 不做

- 不改 qemu 组件代码（不碰 `hw/dadao`、机器描述、内存模型）；护栏只挂在宿主 runner 侧。
- 不改 `spec/`、`.tao/contracts/`；不升任何版本号。
- 不改 `tests/unit/linux/check_k6.py`（短闭环门控，用户范围未含；将来需要可复用 `rss_guard`）。
- 不做「按进程名全局扫杀」式护栏（那是 `pkill`/系统级行为，违背进程组纪律）；护栏只在既有轮询循环内、对已知 qemu pid 生效。
- 不把 16 GiB 写死不可调；必须留 `DADAO_QEMU_RSS_LIMIT_MB` 覆盖口。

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
