# m20-infra-037: 长仿真心跳（A+C）

**模块**：infra
**项目里程碑**：M20
**依赖**：无
**可并行分片**：是（按 A/C/D 三个工作区——runner 脚本、gem5 配置补丁、看板+文档——文件互不相交；但 D 的统一格式须先行定稿，A/C 各自按 D 产出，实现上建议 D 先行、A/C 随后，单 engineer 顺序落地亦可）
**预估**：4–6 h（A 的 runner JSONL 约 2–2.5 h；C 的 gem5 分块约 1–1.5 h；D 统一格式+看板字段约 0.5 h；文档+证据 `run.sh` 收尾约 0.5–1 h）
**档位**：中改（复核 ≤40 min）
**状态**：待验收
**执行环境**：本地（主控机；心跳自测用私有树/本地桩进程模拟挂死，不派节点；gem5 分块用短用例本地实测降速）

## 背景

长仿真单例（chipyard 单例数小时）内部零信息：只有 `ps` 里的 `+loadmem=` 与结束时的完成行，无法区分「慢」与「挂死」。已核事实：chipyard/Verilator 的 `trace_count`/`+cycle-count` 只在结束时打印，`+verbose` 是逐周期 printf（代价过高）；gem5 stats 只在结束时写 `m5out/stats.txt`（`discussing.md` N12）。

用户 2026-11-29 已裁 **A + C**（频率 **60 s**，落运行期日志），**B 否决**——不得改 chipyard `TestDriver.v`（sim md5 与冻结基线不动）。三条：

- **A**：宿主 runner 每 60 s 写一行 JSONL（在跑例 + 已跑时长 + `/proc/<pid>/stat` utime + `semi.out` mtime）；
- **C**：gem5 用分块 `m5.simulate(chunk)` 循环，每块打印 `curTick()`（零 C++ 改动、不重建 `gem5.opt`）；
- **D**：三种心跳统一格式 `ts / task / case / cycles_or_utime / eta`，由看板汇总。

判据：① 心跳不改仿真结果（chipyard 只写 stderr、不进 `semi.out`；gem5 走配置层分块）；② 降速 <1%（开/关对比）；③ 能区分「慢」与「挂死」（最近 N 分钟 cycles/utime 增量 = 0 ⇒ 判挂）；④ 与单二进制纪律兼容。

## 范围（逐条）

### 1. A — 宿主 runner 心跳 JSONL（核心）

在 runner 的进程监控循环里加 60 s 周期写一行 JSONL，字段：`ts`（UTC 或 epoch）/ `task`（任务号）/ `case`（在跑例 ID）/ `cycles_or_utime`（该引擎进程 `/proc/<pid>/stat` 第 14 字段 utime，累计）/ `eta`（无数据标 `n/a`，不猜），并附 `elapsed`（已跑墙钟）与 `semi.out` mtime（chipyard 用，判断半托管输出是否前进）。

- 覆盖 **只看长跑入口**：`tools/linux/suite/run_suite.py`（kselftest/ltp 长批）、`tests/unit/linux/amb_window_probe.py --soak`（2000 启）、以及 gem5 FS 长跑驱动（按现码选定）。**明确不覆盖** `tests/arch/run_arch.py` 与 `tests/ee-tiny/run_inst_tiny.py`：这两类是短跑/冒烟，跑得慢说明有问题，应查错而不是加心跳（用户 2026-12-04）。
- **落点**：每批运行目录（`docs/Process-08` §1.1 的 run 目录）下的 `<TASK-ID>-heartbeat.jsonl`，与 runner 现有 `--jsonl-out` 逐例完成行同目录、逐行即写即 flush；**不写** `semi.out`/guest 输出、不写共享源树/安装根。
- 实现要点：从 `subprocess.Popen` 拿到 pid；在已有的等待/轮询循环里挂一个 60 s 定时器（或 `threading.Timer`）；心跳落点与字段和看板 D 对齐。

### 2. C — gem5 分块 simulate

现状：`se_timing.py` 已并入 `configs/dadao/se.py` 的 `--cpu-type timing` 分支（`m16-gem5-017`），`se.py` 尾段是单次 `m5.simulate()`（源树约第 360 行）。

改为分块循环：每块 `m5.simulate(chunk)` 返回后打印 `curTick()`（模拟周期）到 stderr，再判结束因 break。**零 C++ 改动、不重建 `gem5.opt`**；chunk 以 tick 计，取「块边界开销 <1% 且打印间隔在模拟时间上稳定」的值（实测定并注明）。打印供 A/D 的 `cycles_or_utime` 取值。

- 补丁走 `components/gem5/patches/configs/dadao/se.py.patch`，改后 `make_patch.py` 重导出（`check-patch-tree` 该组件段 0 problem）。
- 打印走 stderr（加 `GEM5_HEARTBEAT` 前缀或与现有 `GEM5_EXIT_CAUSE`/`GEM5_MEM_SYSTEM` 同款），**不进** guest stdout、`--console-out`、`semi.out`。

### 3. D — 统一心跳格式 + 看板字段

- 定统一 JSONL 行格式 `ts / task / case / cycles_or_utime / eta`（A 的 `cycles_or_utime` = utime；C 的 = cycles；ETA 无数据标 `n/a`），写进 `docs/Process-08`（或 `nodes.md`）。
- 看板 `tools/testcases/tset/embench/progress.py` 增读心跳 JSONL：把「在跑例 + 最近一次 cycles/utime + ETA」合进现有 `done/run/pending` 表；`ps` 与逐例完成行仍是兜底（心跳缺数据时行为不变、`n/a` 不猜，见 `docs/Process-07` §2.2）。

### 4. 文档

`docs/Process-08`（或 `nodes.md`）记：心跳 JSONL 落点与命名、统一格式五字段、判「慢 vs 挂死」口径（最近 N 分钟 `cycles_or_utime` 增量 = 0 ⇒ 判挂，N 与频率 60 s 对齐，实测定）。同步 `progress.py` 顶部 docstring 与 `tools/testcases/README.md` 索引。

### 5. 不动项

不改 chipyard `TestDriver.v`（B 否决，sim md5 冻结）；不改 C++、不重建 `gem5.opt`；不改 `spec/`、`.tao/contracts/`；不升任何版本号；不改仿真语义/guest 侧。

## 接口规范

- 输入：`tools/linux/suite/run_suite.py`、`tests/unit/linux/amb_window_probe.py`、gem5 FS 长跑驱动（现码选定）、`components/gem5/patches/configs/dadao/se.py.patch`；**不含** `run_arch.py`/`run_inst_tiny.py`
- 输出：A 心跳 JSONL（运行期）、C 分块 `curTick()` 打印、D 统一格式 + 看板字段、文档更新、运行期证据目录内 `run.sh`。
- 约束：
  - 独立 worktree（分支 `m20-infra-037`）；挂死/降速自测用私有树或本地桩进程，不写共享源树/安装根、不派节点。
  - 心跳不得改仿真结果：chipyard 只写 stderr、不进 `semi.out`；gem5 走配置层分块（零 C++ 改动、不重建 `gem5.opt`）。
  - 不改 chipyard `TestDriver.v`（sim md5 冻结）。
  - 不提交 git（engineer/reviewer 不提交；提交由 architect 收尾显式 staging）。
  - 证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、审阅记录每轮 ≤40 行、无具体运行期路径（`.work/**` 一律 FAIL）。
  - 日志命名 `<TASK-ID>-<purpose>.log`（如 `m20-infra-037-heartbeat-red.log`、`m20-infra-037-slowdown.log`）。

## 验收标准

1. **结果逐字节相同**：开/关心跳跑同一用例两次，`semi.out`（chipyard 板级打点/退出码）逐字节一致；gem5 分块 vs 单次 `m5.simulate` 的 guest stdout / 退出码 / `stats.txt` 关键计数一致（模拟结果不受影响）。
2. **降速 <1%**：开/关心跳各跑同一代表用例，`time` 包裹真实计时，增量 <1%（贴前后 wall time；分块循环的开/关为同一配置、只差心跳开关）。
3. **挂死可见**：注入 `sleep` 模拟挂死（或桩进程停滞）⇒ 心跳 JSONL 停在最后一行、`cycles_or_utime` 增量 = 0，看板/日志能判「挂死」（贴停滞证据与判挂输出）。
4. **格式合规**：逐行解析心跳 JSONL 的 `ts/task/case/cycles_or_utime/eta` 五字段（贴样例与解析 rc）。
5. **门控全绿**：`make check-tests-index`、`make check-patch-tree`、`python3 tools/infra/check_issues.py` 全 rc=0（不引入假红；`check-patch-tree` 该组件段 0 problem）。
6. **可达 FAIL**：关掉心跳 / 缺字段 / 格式错 ⇒ 相关断言红；`cp`+md5 还原 ⇒ 回绿（不得靠重试转绿掩盖）。
7. `git diff` 逐行核对：仅 runner 脚本 + `se.py.patch` + `progress.py` + 文档 + 本任务书；无 C++、无 `TestDriver.v`、无 spec/contracts、无版本号。

## 完成区

**测试结果**：返工后连续 2 次 `run.sh` **rc=0**（`rework2-1.log` / `rework2-2.log`，各 41 PASS / 0 FAIL）。直接边际成本：A `Pump` 0.214/0.220 ms ÷ 422/427 ms = **0.051%/0.052%**；C 每次边界 0.0750/0.0818 ms × 2 边界 ÷ 1554/1546 ms = **0.0097%/0.0106%**；同贴 ON/ON 对照噪声带 A +1.743%/+1.157%、C +2.019%/−0.943%（ON/OFF 配对中位差仅作 MEASURE 参考）。开/关 `semi.out` 224 B 逐字节相同；分块 vs 单次 `simTicks=19219616000`、`simInsts=1201226`、退出码相同；SE 心跳落 `*-heartbeat.jsonl`（2 行、五字段）；注入 `sleep 5` ⇒ 3 拍 utime=0 ⇒ `stalled`；看板 `foo (-O2) [hb] !STALLED 100`；`check-tests-index`/`check-issues`/`check-patch-tree`（私有 gem5 树）rc=0。
**修改文件**：`tools/infra/heartbeat.py`（新增）、`tools/linux/suite/run_suite.py`、`tests/unit/linux/amb_window_probe.py`、`tools/testcases/parity/qemu_gem5_shim.py`、`tools/testcases/parity/run_parity.py`、`components/gem5/patches/configs/dadao/se.py.patch`、`tools/testcases/tset/embench/progress.py`、`tools/testcases/README.md`、`docs/Process-08-测试运行产物与日志组织规范.md`、本任务书。
**验收结果**：见测试结果；证据 = 运行期证据目录内 `run.sh`（含 `--inject` 等价的可达 FAIL：关心跳/缺字段/坏行 ⇒ 红，`cp`+md5 还原 ⇒ 回绿）。未改 `run_arch.py`/`run_inst_tiny.py`、C++、`TestDriver.v`、`spec/`、`.tao/contracts/`、版本号。
**新发现/坑**：① `Thread._stop()` 被 Pump 同名属性覆盖会让 `join()` 抛 `TypeError`（已改 `_stopped`）；② 同机 ON/ON 噪声带实测 ±2%，ON/OFF 独立相减无法分辨 <1% 差异 ⇒ 门控改直接边际成本（A 微基准/时长、C K-vs-1 边界归一化），配对差只作参考；③ SE 心跳文件按 append 追加，证据每次跑前必须清目录，否则行数跨轮累加；④ 看板匹配须 basename/stem 精确相等（`printf`/`sprintf`）；⑤ 心跳 `ts` 为整秒，短间隔判挂须 ≥1 s 间隔或用 `elapsed`。
**遗留问题**：无。
**复核**：第 1 轮 Needs Revision（降速判据不可分辨）→ 第 2 轮 Accepted（2026-12-04；marginal 0.04%/0.01%、连续 2 次 41/0、注入 10 ms ⇒ 2.378% 红）。

**第 1 轮返工处置（reviewer Needs Revision）**
- **阻断**：降速断言 `gem5 FS/SE <1%` 在同机噪声带 ±2% 下不可分辨（4 次重跑 2 次红）。**修法**：A = `Pump` 微基准 ÷ 代表用例总时长；C = 同路径 K 次边界 vs 1 次边界的 CPU 差 ÷ (K−1) × 默认 chunk 边界数；ON/OFF 配对中位差降为 `MEASURE`，同贴 ON/ON 噪声带。**两次 rc**：`rework2-1` rc=0、`rework2-2` rc=0，均 41/41 PASS、0 FAIL。
- **非阻断①**：SE 心跳落 `m5.options.outdir`（`GEM5_HEARTBEAT_DIR` 可覆盖）的 `*-heartbeat.jsonl`；**②** `console-<N>.live.log` 已写进 `Process-08 §1.10`；**③** 证据对 SE 文件行断言五字段（2 行）；**④** `run.sh` 变更集改为未提交 ∪ `$BASE..HEAD`（`BASE=merge-base HEAD master`）。

## 审阅记录

按轮次追加，每次返工新增一轮，避免多轮记录混杂。

#### 第 1 轮 engineer 自审

逐行审查 `heartbeat.py`、run_suite/amb/shim/parity 接线、`se.py.patch`、`progress.py`、文档与证据脚本。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `Pump` 属性 `_stop` 覆盖 `Thread._stop()`，`join()` 抛 `TypeError` | ✅已修 | 改名 `_stopped` | 心跳文件生成、shim 退出 rc=0、证据全绿 |
| F2 看板用子串匹配心跳 case，`printf`/`sprintf` 会串 | ✅已修 | basename/stem 精确匹配，取最新 ts | 看板自检 `foo (-O2) [hb]` |
| F3 心跳 `judge` 的「停拍」测试样本 age 仅 120 s < 3×60 s | ✅已修 | 测试改 `now+120`；短间隔注入用 ≥1 s 间隔 | 模块判据 `stalled` 双向可达 |
| F4 4×10⁹ tick 分块在高负载下边界占比接近 1% | ✅已修 | 默认改 16×10⁹ tick；文档注明实测定值 | 19.2×10⁹ 用例 2 块，CPU 中位差 <1% |
| F5 证据脚本先跑分块检查、后建私有树，全新 worktree 会找不到新 `se.py` | ✅已修 | 私有树/`apply_series` 前置 | `run.sh` 顺序复核 |
| F6 负 `--sim-chunk-ticks` 静默退化为单次 | ✅已修 | `parser.error`（rc=2） | 负值实测 rc=2 |

判决：6 条 finding 全部已修，无未修项；状态改 `待验收`。


#### 第 1 轮 reviewer 验收

**重跑**：仓库根执行运行期证据目录内的 `run.sh` 共 4 次（第 3 次为 reviewer 独立注入）。

| # | 环境（1-min load） | rc | 结果行（原文） |
|---|---|---|---|
| 1 | 51（并发 29×cc1plus 的 gem5 构建） | 1 | `[FAIL] gem5 SE chunk slowdown < 1% ... cpu 1.378% wall 1.471%` |
| 2 | 17 | 0 | `40 PASS / 0 FAIL`、`RESULT: PASS` |
| 3 | 11（注入） | 1 | `inject missing field ... expect=5 actual=6`、`inject malformed line ... expect=5 actual=6` |
| 4 | 6.7 | 1 | `[FAIL] gem5 FS heartbeat slowdown < 1% ... cpu 1.423% wall 1.322%` |

注入 = 改 `heartbeat.py` 使 `parse_lines` 不再校验五字段 ⇒ 两条解析断言双红；`cp`+md5 还原后 md5 仍为 `fd708f521753c1bc41d23be3c45478bc`（与注入前一致），回绿见第 2 次。

**根因（降速判据不可分辨，非实现缺陷）**：同配置对照（心跳 ON vs ON，20 对）CPU 中位差 **+2.048%**、逐对 −102~+227 ms ⇒ 噪声带 ≈ ±2% > 1% 阈值；隔离实验（同一分块路径 2 次 vs 1 次 `simulate()`）中位 +0.851%，落在噪声带内；心跳固定成本实测 0.262 ms / 486 ms = 0.054%。真实开销远 <1%，红来自证据脚本的测量方法（两次独立运行相减 + 配对内先跑侧顺序偏置）。

**其余逐条（reviewer 自跑）**：范围仅长跑入口，`run_arch.py`/`run_inst_tiny.py` 与 master 无 diff；`heartbeat.py` 五字段 + `elapsed`/`semiout_mtime`，60 s 默认，`DADAO_HEARTBEAT_INTERVAL`/`DADAO_HEARTBEAT` 可调；`se.py.patch` 默认 16e9（不传参实测 2 行心跳）、`0` 关闭、`-1` ⇒ rc=2；零 C++（`gem5.opt` mtime 09:20 早于派单 10:41）；开/关 `semi.out` 224 B `cmp` rc=0；分块/单次 `simTicks=19219616000`、`simInsts=1201226`；`sleep 5` ⇒ 3 拍同值 ⇒ `stalled`，看板 `foo (-O2) [hb] !STALLED 100`；`check-patch-tree` 12 集 480 OK rc=0、`check-tests-index` rc=0、`check_issues` rc=0、`check-knowledge-refs` rc=0；主树执行 `run.sh` 拒绝 rc=2；无 `TestDriver.v`/`spec/`/契约/版本号。

**判决：Needs Revision** —— 4 次重跑中 2 次非注入 rc=1（降速断言），验收标准 2 未在 reviewer 自己的重跑下全通过。返工要求（**不得放宽阈值凑绿**）：把 <1% 门控改为可分辨的**直接边际成本**（A：Pump 微基准 ÷ 代表用例时长；C：同一分块路径「K 次边界 vs 1 次边界」归一化每次 `m5.simulate()` 边界成本 × 代表用例边界数），配对中位差降为 `MEASURE` 参考并同贴对照噪声带；改后**连续 2 次** `run.sh` rc=0（贴两次输出）。

**非阻断 finding（交 architect）**：① gem5 SE 心跳只打 stderr、未落 `*-heartbeat.jsonl`，看板读不到 C 的心跳（D「三种心跳由看板汇总」对 SE 未闭环）；② `run_suite` 新增 `console-N.live.log` 副本未在 §1.10 登记命名；③ 证据对 SE 心跳行只 `json.loads`、未断言五字段；④ `run.sh` 变更集用裸 `git status`（应为 未提交 ∪ `$BASE..HEAD`；本分支 `master..HEAD` 为空故等价）。

#### 第 2 轮 reviewer 验收

**重跑**：仓库根执行运行期证据目录内的 `run.sh` 共 4 次（1-min load 6.5–7.3、`cc1plus=0`）——① rc=0 `41 PASS / 0 FAIL`；② rc=0 `41/0`；③ reviewer 独立注入（`Pump.stop()` 加 10 ms）⇒ rc=1 `[FAIL] A: heartbeat fixed cost ... 10.340 ms / 435 ms = 2.378%`；④ `cp`+md5 还原（`fd708f521753c1bc41d23be3c45478bc` 与注入前相同）后 rc=0 `41/0`。主树执行同一脚本仍拒绝 rc=2。

**判据**：阈值仍 `<1%`，未放宽；A marginal `0.044% / 0.049% / 0.049%`、C marginal `0.0098% / 0.0094% / 0.0099%`，且注入可红 ⇒ 可分辨。ON/OFF 配对中位差已降为 `MEASURE`（本轮 `+1.939% / +2.961% / +0.521%`）并同贴 ON/ON 对照噪声带（`+0.475% / −0.377% / +0.699%`），实证旧判据在同机不可分辨；§1.10 已写明「不得用 ON/OFF 相减当门控」及两法口径。

**非阻断 4 项已修（我核）**：SE 心跳落 `*-heartbeat.jsonl` 且断言五字段（`file rows have five fields ... actual=2`）；`console-<N>.live.log` 与 SE 落点写进 §1.10；变更集改「未提交 ∪ `$BASE..HEAD`」（`merge-base HEAD master`）并 rc=0。**回归（我自跑）**：`semi.out` `224 vs 224` 逐字节同；`simTicks=19219616000`/`simInsts=1201226` 分块与单次一致；`sleep 5` ⇒ 3 拍同值 ⇒ `stalled`；`check-patch-tree` 12 集 480 OK rc=0、`check-tests-index`/`check_issues`/`check-knowledge-refs` rc=0；`run_arch.py`/`run_inst_tiny.py` 与 master 无 diff；无 `TestDriver.v`/C++/`spec/`/契约/版本号；`gem5.opt` mtime 09:20 未动；未提交 git、未用 `pkill -f`/`checkout`/`restore`/`stash`。

**判决：Accepted** —— 验收命令块在 reviewer 自己的重跑下全部通过（非注入 3 次连续 rc=0、41/0），约束无违反；4 条非阻断 finding 均已修，遗留 1 条文档级小错见下。

**遗留（文档级，不阻断，architect 收尾改）**：§1.10 末条仍写「CPU 配对中位差 < 1%」，与上一条「不得用 ON/OFF 相减当门控」口径冲突，应改写为 marginal 口径数值。

#### 收尾提交（architect）

- **档位**：正常提交（第 2 轮 Accepted）。
- **文件集对账**：显式 staging 10 文件 = 完成区「修改文件」10 项，逐一核对无漏提/多提/越界；`manifests/issues-counts.lock.toml`（`check_issues --update` 产物）与 HEAD 一致、无额外改动。
- **合并**：`git merge master` 快进（`9e30d12d3 → 4c884bb29`），未触碰共享源树；本地 `master` 未动、未 push。
- **门控复跑（合并后）**：`check-tests-index` rc=0、`check_issues` rc=0、`check-knowledge-refs` rc=0；`check-patch-tree` rc=2（4 problem：gem5 `se.py` ⑨⑥ + embench-iot `boardsupport.c` ⑨⑥，均系「共享源树未重放补丁」——gem5 为本任务补丁未 apply 到共享树、embench 为 master `m19-testcases-014` 改补丁后未重放，非代码缺陷，待主会话合并后 `replay_source.sh` 复位；与第 2 轮 reviewer「私有 gem5 树 480/0」口径一致）。
