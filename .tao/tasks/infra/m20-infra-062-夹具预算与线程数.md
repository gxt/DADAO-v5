# m20-infra-062: 夹具修正（arch gem5 单例预算 10 s→60 s、timing 成员 num-threads）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-testcases-065`
**可并行分片**：否
**预估**：1 h
**档位**：小改
**状态**：已验证
**执行环境**：本地

## 背景（065 判定的 E 类 6 例）

1. `run_arch.py:539` 的 `platform_timeout={"qemu":10,"gem5":10,…}` 对 gem5 太小：4 条 `arch-cache-00x` 实测 10.33–10.56 s，卡在 10 s 预算上被判 `rc=-2`；`--timeout 120` 四条全 PASS。
2. gem5 timing 的 `--num-threads` 默认 1（`se.py`），`pthread_cond-smasher` 因只有 1 个 ThreadContext 而失败；给 64 后 PASS。

## 范围

1. `run_arch.py` 的 gem5 单例预算提到 **≥60 s**（与其它平台口径一致：由 longrace 的 `--timeout` 覆盖时以覆盖为准）；
2. longrace 矩阵里 gem5 timing 成员按需传 `--num-threads ≥64`（或驱动默认改为 64，二者择一并说明）；
3. 不改测试语义。

## 验收

- `arch-cache-001..004` 在 gem5 上 PASS（无需手动 `--timeout 120`）；
- `pthread_cond-smasher` 在 gem5-se-timing 上 PASS；
- 证据 `run.sh` 正例 PASS + 注入 FAIL。

## 约束

不改 `spec/`、契约、版本号；不提交 git。

## 完成区

**测试结果**：证据 `run.sh` 17/17 PASS（rc=0）。`arch-cache-001..004` × gem5 缺省预算（未传 `--timeout`）全 PASS；`pthread_cond-smasher` × gem5-se-timing PASS（pass=1/fail=0/blocked=0）。注入：gem5 预算改 1 s ⇒ arch-cache-001 rc=-2；删去 per-case `--num-threads 64` ⇒ cond-smasher pass=0/fail=1（phase 0 超时）；两次注入后源码 md5 未变，随后正例回绿。
**修改文件**：`tests/arch/run_arch.py`、`tests/ee-user/run_libc_test_user.py`
**验收结果**：证据：运行期证据目录内的 `run.sh`（日志在运行期日志目录）；arch 正例 28.8 s、cond 正例 8.6 s（本机串行）。
**新发现/坑**：num-threads 选「按需传」→ 落在驱动既有 per-case `GEM5_SE_SIM_ARGS`（与 raise-race 同机制；065 triage 亦写「或用例声明」），只影响该 case，不给全部 timing 成员放 64。gem5 SE 驱动在并行会话持写者锁时被 read guard 拒（rc=75，本次 1 次），按用户口径加 `--allow-concurrent` 读共享二进制；guard 仍起止 md5 对账，共享 `gem5.opt` 真被替换会 FAIL。未碰 `longrace_sched.PLATFORM_CASE_TIMEOUT_S`。
**遗留问题**：✅已修（reviewer 第 1 轮阻断）：完成区「验收结果」去掉两处具体 `.work/` 路径，改为运行期目录占位措辞；`python3 tools/infra/check_knowledge_refs.py` 复跑 **rc=0**（具体 `.work/**` 引用 0、悬空 0）。代码本轮零改动。

## 审阅记录

### 第 1 轮 engineer 自审

- `tests/arch/run_arch.py`：只改 `platform_timeout` 的 gem5 值 + help 文案；`args.timeout` 覆盖优先级未动。正例实测 4 例 28.8 s（~7 s/例），对 60 s 有 8x 余量；065 并行场景 10.33–10.56 s 也有 5.8x 余量。
- `tests/ee-user/run_libc_test_user.py`：`GEM5_SE_SIM_ARGS` 是既有 per-case 注入点（`run_gem5_se_case` 以 `sim_args=` 传入 `gem5_se_engine.evaluate`），未改默认值、未动其它 case（raise-race 仍 128）。
- 证据脚本：两处注入都在子进程内存改源码文本后 exec，源码不落盘；arch/cond 各用独立 phase 目录；注入 FAIL 与正例 PASS 均已实测。
- finding：无（0 项待修）。

### 第 1 轮 reviewer 验收

- **重跑（本人执行）**：任务 worktree 内运行期证据 `run.sh` ⇒ **rc=0，17/17**（WALL=44.71 s；基线轮 45.75 s）；主工作树跑同一脚本 ⇒ **rc=2** 拒跑（`refusing to run in the main worktree`），且未删未写产物（phases 时间戳不变）。独立跑 `python3 tests/arch/run_arch.py --cfx 5 --platforms gem5 --cache-model on`（**不传 `--timeout`**）⇒ rc=0、4/4 PASS、**WALL=29.42 s**（~7.4 s/例，对 60 s 余量 8.2×）；加 `--timeout 1` ⇒ rc=1、判 `rc=-2`、WALL=1.20 s ⇒ 覆盖优先级未变。
- **代码核对**：`run_arch.py:541/543` `platform_timeout` gem5=60 且 `ctx.timeout = args.timeout if args.timeout is not None else platform_timeout[platform]`；`run_libc_test_user.py:1294` `sim_args=GEM5_SE_SIM_ARGS.get(case.cid, ())` ⇒ 仅 `regression/pthread_cond-smasher` 收 `--num-threads 64`，`raise-race` 仍 128，其余 case 得 `()`，作用范围不外溢。
- **独立注入（改被测产物 + `cp` 备份 + md5 对账）**：① gem5 60→1（`cab8e1d9…`→`571f2c84…`）⇒ 同一脚本 **rc=1、10/17**，arch 四例全 `rc=-2`；② 删 per-case `--num-threads 64`（`86ac420e…`→`8555dbc3…`）⇒ **rc=1、12/17**，正例段 FAIL 根因 `main thread in phase 0 … Operation timed out`。两次 `cp` 还原后 md5 与备份逐一相等，复跑 ⇒ **17/17 rc=0** 回绿。
- **二进制（第 6 项）**：实测读 worktree `.work` 软链指向的 `.work/source/gem5/build/DADAO/gem5.opt`，md5 `4fed24560299c42f4c28f033d82ce6ef`、mtime 12-05 09:41，我各轮起止一致；当时并发者只有 m20-gem5-024/022 的**私有树**构建与探针，`m20-gem5-023` 进程数 = **0** ⇒ 结论**不依赖 023**。
- **约束核验**：主树 `git status --porcelain -uall` 0 行；变更集 = 任务书 + 两脚本共 3 项；`spec/`+`.tao/contracts/` 0 行；`longrace_sched.PLATFORM_CASE_TIMEOUT_S` 未改（diff 为空）；注入相位 `arch-inj`/`cond-inj` 与默认相位分离；未提交、未改分支；`make check-tasks` rc=0。
- **阻断项（Needs Revision）**：worktree 内 `python3 tools/infra/check_knowledge_refs.py` ⇒ **rc=1**，`FAIL (2 具体 .work/** 引用)`，命中完成区「验收结果」行的两处具体运行期路径（证据脚本 + 日志目录）。主树 rc=0 仅因该改动尚未提交，合入后 L1 `make check` 会转红。**改法**：该行改写为「证据：运行期证据目录内的 `run.sh`（日志在运行期日志目录）」，去掉两处具体 `.work/` 路径，再重跑该脚本至 rc=0。
- 其余 5 项验收命令在本人重跑下全部通过；本项落在「门控/退出码」阻断面，不适用文档级小错豁免。

### 第 2 轮 reviewer 复验（只验阻断项）

- 门控：分支 worktree 内 `python3 tools/infra/check_knowledge_refs.py` ⇒ **rc=0**（`具体路径 (不可复现): 0`、`结果: PASS (0 具体 .work/** 引用; 0 悬空小节级互指)`）；`make check-knowledge-refs` ⇒ **rc=0**。
- 完成区自查：grep `.work/`、`/tmp`、`~/`、`/home/`、`/mnt/` ⇒ 唯一命中为第 39 行「两处具体 `.work/` 路径」的规则提法（其后无路径成分，门控正则不匹配、计 0），无任何具体运行期路径；完成区非空 7 行 ≤30。
- 代码零改动：`tests/arch/run_arch.py` = `cab8e1d9f09ad2b8284d1e6d57e7b647`、`tests/ee-user/run_libc_test_user.py` = `86ac420e06059000a05ef21ba5184047`，与第 1 轮**逐字节相同**；`git status --porcelain -uall` 仍 3 项（任务书 + 两脚本）。完成区第 35/36/38 行与第 1 轮 `diff` 无差异，仅第 37（改运行期目录措辞）、39（补记返工）两行变动。
- 主树 `git status --porcelain -uall` ⇒ **0 行**。
- 其余 5 项沿用第 1 轮结论（代码字节未变 ⇒ 行为/注入/证据结论继续成立）。
- **判决：Accepted**（阻断项已修，门控在我本人重跑下 rc=0）。
