# m20-infra-039: qemu 内存护栏（防 anon-rss 失控触发 oom-killer，默认 16 GiB）

**模块**：infra
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（新增一份共享 RSS 助手，`run_group.py`/`run_suite.py`/`boot_busybox.py` 三处都依赖其接口先定稿；且 `run_group.run()` 是被 `runlimit.py` 广泛复用的核心路径，`GroupResult` 字段变更须一次协调，不宜并行分片）
**预估**：2–3 h（共享助手 + run_group 轮询与标记约 1–1.5 h；run_suite boot 循环 + boot_busybox 两模式约 1 h；证据 `run.sh` 与注入/还原约 0.5 h）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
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

**测试结果**：证据 `run.sh` 26/26 通过（rc=0）；`check-patch-tree` / `check_issues.py` / `check-linux-k6` / `check-arch-smoke` 均 rc=0；`rss_guard --self-test` 14/14、`run_group --self-test` 10/10。
**修改文件**：新增 `tools/testcases/rss_guard.py`；改 `tools/testcases/run_group.py`、`tests/arch/common/runlimit.py`、`tools/linux/suite/run_suite.py`、`tools/linux/suite/suite_cases.py`（VERDICTS 加 `RSS_LIMIT`）、`tools/linux/boot_busybox.py`、`tests/arch/common/check_mode_env.py`、`tests/arch/time/check_time.py`、`tests/arch/power/power_vast.py`、`tests/arch/umon/umon_fence.py`、`tests/arch/cache/check_cache.py`、`tests/arch/ptw/ptw_carrier_tlb.py`、`tools/testcases/arch/node_probe_prelude.py`、`tools/testcases/arch/run_m5_e2e.py`；`docs/Process-08` 1 行命名登记；本任务书。
**验收结果**：注入 64 MB：`boot_busybox` rc=3 + `RSS_LIMIT qemu pid … VmRSS 65704 kB > 64 MB`、smaps 落证据（VmRSS>65536）；suite 单例 verdict `RSS_LIMIT`、stop_reason `rss-limit`、run_dir 留 `<TASK-ID>-rss-limit.smaps.txt`；还原默认 16 GiB：boot rc=0/BOOTOK、suite `PASS` rc=0、无 smaps。真实 qemu 峰值 **81024 kB**（62 采样）≪16384 MB。gem5.opt/其它 qemu 不命中。
**新发现/坑**：① 护栏必须读 `VmRSS` 而非 `VmSize`：真实启动 smaps `VmSize≈2.18 GiB`（实测 2282508 kB）、`VmRSS≈65 MB`（guest RAM lazy 映射）。② qemu 在 `stdin=/dev/null` 下 guest shell 收到 EOF 空转，RSS 3.5 s 涨到 ~118 MB（6 s ~437 MB）——是 guest 行为非护栏误判，探针须喂脚本并 drain console（实测 81 MB）。③ `runlimit` 调用方无 dump 时（如 `check_hart`）不产 smaps 文件，仅在 stderr 打 `RSS_LIMIT` 行。
**遗留问题**：`boot_busybox` 交互模式需 tty，本机无 tty 未实跑（代码路径与 `--command` 共用 `_run_guarded`，仅 stdio 继承不同）。多 boot 均命中时 run_dir 内 smaps 同名覆盖（按任务书固定命名）。

**关联（reviewer 复现结论）**：`stdin=/dev/null` + guest shell EOF 空转 ⇒ QEMU 宿主侧匿名内存**线性增长 ~105–125 MB/s、无平台期**（15 s 1.56 GB / 165 s 19.2 GB / 外推 114 GiB ≈ 17 min，与 12-05 10:49 事故形态吻合）；本护栏默认 16 GiB 约 **137 s** 兜住；根因在 qemu 组件侧，**另立修复任务**（runner 侧可先规避：不把 `stdin=/dev/null` 留给 guest shell）。

**复核**：第 1 轮 Accepted（2026-12-05；run.sh 26/26、注入 64 MB 触发 RSS_LIMIT、还原绿、三入口实测、VmRSS vs VmSize 35×）

## 审阅记录

按轮次追加，每次返工新增一轮，避免多轮记录混杂。

#### 第 1 轮 engineer 自审

逐行自审 14 个 runner 文件 + 证据脚本；另跑了 3 类注入/还原与 4 个门控。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 任务书接口清单只列 4 个入口，但 §2 要求「arch 驱动标记 RSS_LIMIT」；8 个 driver 有 `dump_capped` 分支 | ✅已修（判为范围内：driver 是 runner 侧，非组件/spec） | 各加 `elif res.rss_capped`（ptw/node_probe 并入条件）；`runlimit` 自动派生 `<dump>.rss-limit.smaps.txt` | run.sh 26/26；arch-smoke PASS |
| F2 `RSS_LIMIT` 不在 `suite_cases.VERDICTS`，triage 覆盖（NON_PASS）会漏 | ✅已修 | `VERDICTS` 加 `RSS_LIMIT` + docstring 词表 | suite 注入 verdict 进 results.json；run.sh PASS |
| F3 自写探针用 stdin/stdout=DEVNULL，guest 空转致 RSS 虚高到 437 MB，会误当「正常峰值」 | ✅已修 | `probe_peak_rss.py` 改为喂 `exit` 脚本 + 线程 drain console | 峰值 81024 kB，与主会话 85 MB 同量级 |
| F4 `run_group` 的 `0`/负值禁用与非法值路径无外部证据 | ✅已修 | `probe_run_group.py` 增 disabled + invalid 两项断言 | probe 9/9 PASS（含 stderr 禁用行） |
| F5 runlimit 对无 dump 调用方无 smaps 文件 | ❌不修（记录） | — | 有 dump 的调用方均落 `<dump>.rss-limit.smaps.txt`；无 dump 者仅 stderr 行（见遗留） |

范围越界披露：`docs/Process-08` 加 1 行命名登记（任务书 §5 要求）；`suite_cases.py` 为词表一致性（非 spec/contract）。

#### 第 1 轮 reviewer 验收

**重跑记录**（全部本机实跑，命令在任务 worktree 内；证据 = 运行期证据目录内 `run.sh`）
- `run.sh` 第 1 次 **rc=0，26/26 PASS**（108 s）；在主工作树执行 **rc=2 拒绝运行**（`run.sh: refusing to run in the main worktree`）。
- **独立反例注入**（`cp`+md5 备份 `rss_guard.py`，把 `limit_mb()` 改为忽略 `DADAO_QEMU_RSS_LIMIT_MB`）⇒ 同一脚本 **rc=1、6 FAIL**：`qemu/inj` exit 3→**0**、`suite/inj` verdict=**PASS**、stop_reason=**guest-done**、self-test、run_group inj/green 各 1 项；`cp` 还原后 md5 `2b0e5864…` 与注入前相等 ⇒ 重跑 **rc=0、26/26**。
- **门控自跑 rc**：`check-arch-smoke`=**0**（PASS 三段）、`check-linux-k6`=**0**（111/111）、`check-patch-tree`=**0**（12 set/486 patches）、`check_issues.py`=**0**（2 open/214 closed）、`check-knowledge-refs`=**0**。
- 单测自跑：`rss_guard --self-test` **14/14**、`run_group --self-test` **10/10**（含 `-4`+smaps 先于 kill、默认上限只走 timeout）。

**约束核验**
- **护栏语义**：`read_rss_kb()` 只匹配 `VmRSS:`（`VmSize` 仅进 `capture_smaps` 摘要）；实测注入现场 `VmSize 2282508 kB` vs `VmRSS 65672 kB`（35×）——读错字段必然误杀，**字段正确**。默认 16384、`DADAO_QEMU_RSS_LIMIT_MB` 覆盖、`0`/负值禁用（stderr 打「RSS guard disabled」显式行）、非整数抛 `RssGuardError`→显式失败；`matches_qemu` 对 `gem5.opt`/`qemu-system-riscv64`/`bash` 为 False（probe 正反例齐）。
- **三入口**：`run_group` 先 `capture_smaps` 再 `kill_group`、`rc=RC_RSS_LIMIT=-4` 且与 `-2/-3` 互斥、`GroupResult.rss_capped/rss_limit_mb`；`run_suite.boot` `reason="rss-limit"`、`verdict_of`→`RSS_LIMIT`（且已进 `suite_cases.VERDICTS`，`suite_checks.NON_PASS` 由其派生）、run_dir 留 `<TASK-ID>-rss-limit.smaps.txt`；`boot_busybox` 轮询 + `RSS_LIMIT_RC=3`、smaps 落 boot scratch。**先取证后杀**三处均成立。
- **注入/回绿**：64 MB ⇒ boot rc=3（`VmRSS 65784 kB > 64 MB`）、suite `verdict=RSS_LIMIT`+`stop_reason=rss-limit`、两份 smaps `VmRSS 65672/68560 kB > 65536`；默认 16 GiB ⇒ boot rc=0+`BOOTOK`、suite `PASS`、无 smaps；真实峰值 **81032 kB**（62 采样）。
- **范围**：`git diff master`+未跟踪 = **16 路径**，与完成区声明逐条一致；无 `spec/`、`.tao/contracts/`、`components/`、`check_k6.py`、无版本号；8 个 driver 补 `rss_capped` 分支属任务书 §2（`ptw`/`node_probe` 标签为自由文本 `RSS-LIMIT`）。`.work`/`.dadao` 仍为主树软链；分支无新提交；**验收前后 `git status` 快照逐行相同**、注入后 `rss_guard.py` md5 还原相等；无 `pkill`/`checkout`。

**第 5 项独立复现（与 114 GiB 事故关联）**：`stdin=/dev/null` + guest shell EOF 空转 ⇒ `VmRSS` **线性 ~105–125 MB/s、无平台期**：15 s 1.56 GB、60 s 7.0 GB、120 s 14.4 GB、165 s **19.2 GB**（16 GiB 约在 **137 s** 被越过；线性外推 114 GiB ≈ **17 min**，与 12-05 10:49 形态吻合）。**判因＝guest 空转触发的 qemu 宿主侧匿名泄漏，不是输出缓冲/TCG 汇吐**：`stdout=/dev/null`（控制台 **0 字节**）同样增长；喂 `sleep` 脚本的对照组 20 s 稳在 79 MB；增量全部是新增 **128 MB `rw-p` 匿名映射**（`RssAnon`/`Private_Dirty` 同步涨），而 guest RAM 仅 1 GiB ⇒ 也不是 guest RAM lazy touch。**本件默认 16 GiB 护栏能在 ~2.5 min 内兜住该场景**；根因在 qemu 组件侧（本件明确不改组件代码），**建议另立修复任务**（runner 侧可先规避：不把 `stdin=/dev/null` 留给 guest shell）。

**判决：Accepted** —— 验收命令块在我的重跑下全绿（26/26 ×2 + 反例 rc=1 + 还原回绿），硬约束无违反。
**文档级小错（不阻断，收尾提交改）**：完成区「`VmSize≈2.28 GiB`」实测 2282508 kB = 2229 MiB ≈ **2.18 GiB**（2.28 是十进制 GB），单位笔误。
