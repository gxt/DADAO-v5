# m20-infra-037: 长仿真心跳（A+C）

**模块**：infra
**项目里程碑**：M20
**依赖**：无
**可并行分片**：是（按 A/C/D 三个工作区——runner 脚本、gem5 配置补丁、看板+文档——文件互不相交；但 D 的统一格式须先行定稿，A/C 各自按 D 产出，实现上建议 D 先行、A/C 随后，单 engineer 顺序落地亦可）
**预估**：4–6 h（A 的 runner JSONL 约 2–2.5 h；C 的 gem5 分块约 1–1.5 h；D 统一格式+看板字段约 0.5 h；文档+证据 `run.sh` 收尾约 0.5–1 h）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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

- 覆盖 **至少两处**：`tests/arch/run_arch.py`、`tools/linux/suite/run_suite.py`、`tests/ee-tiny/run_inst_tiny.py`（三选二；推荐 `run_arch` + `run_inst_tiny`，两者是长跑批入口；`run_suite` 的 `boot()` 已有 idle/total 监控循环，可作第三处可选）。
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

- 输入：`tests/arch/run_arch.py`、`tools/linux/suite/run_suite.py`、`tests/ee-tiny/run_inst_tiny.py`、`components/gem5/patches/configs/dadao/se.py.patch`（对应源树 `configs/dadao/se.py`）、`tools/testcases/tset/embench/progress.py`、`docs/Process-08`（或 `nodes.md`）、`tools/testcases/README.md`。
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
