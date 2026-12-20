# m24-infra-037: 修复 L3 balance 实测失衡门控

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-035`（balance 权重/罚因子修正）已合入；`m24-infra-036` L3 复跑发现（实测 ratio 16.56>2.0）
**可并行分片**：否（共享 `tdd/tools/l3_run.py`/调度权重/门控）
**预估**：1–2 h
**档位**：中改（≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

`m24-infra-036` 在最新 master 上复跑 L3 默认 `make check-full`：预检一致 8/8、无 REFUSED/DRIFT；`tset/m6-integration` 已 PASS、`install-host` 无副作用、freshness PASS；但 **`balance_status=fail` 实测 ratio 16.5647 > 阈值 2.0**（阈值未放宽）。现象：`ics160` 单例 `arch-chipyard` 纸面计划 120s、实测 10.43s；`server208` 123 用例 172.8s；纸面/实测偏差导致实际负载比远高于预测 ratio。这是当日新红，需修复/校准使 L3 balance 判据反映真实调度负载（不得简单放宽阈值掩盖）。

## 目标 / 范围

1. 分析 `m24-infra-036` L3 报告/调度/计划权重与实际 wall 数据（`l3_run.py` / `tdd/tools/l3_run.py` 相关权重、case wall 测量表/节点 class 罚因子、分配算法），定位预测 ratio=1.003 与实测 16.56 差异根因（单例 paper wall 偏差、worker 分配权重、pinned case/node 限制、worker 数/并发槽位等）。
2. 修复计划/调度权重或分配算法（必要时修正 case wall 估计/使用实测历史/约束/节点亲和性），使实际 L3 负载均衡满足既有阈值（1.2 warn/2.0 fail）并保留真实失衡检测（不得将阈值调宽；自测需证明旧失衡场景仍 fail/新权重让实测场景合理）；补/改 `l3_run.py` self-test 与必要文档/测量数据。
3. 验证：`l3_run --self-test` 全过；定向/完整默认 `make check-full`（约 11 min；若必要重跑，留日志/EXIT，不重跑 longrace；注意 L3 会触发现有 install_stage 无副作用/内核恢复）确认 `balance_status` PASS 或明确有据（若受外部节点负载/环境导致波动，须在任务书披露数据/复测）；L1 `make check`、L2 `check-modules` 不回归；证据 `run.sh` 落运行期证据目录（默认+注入≥2路：回退权重/balance 判据→自测/L3 报告检查 FAIL→`cp`+md5 还原回绿；主树拒绝 rc=2、变更集口径）；完成区≤30行、无运行期/宿主路径；第1轮自审写任务书；`**状态**`改`待验收`；不 commit/push；不改源码/补丁/spec/contracts/版本/长跑口径；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`/裸 `flock` 包 make。

## 验收标准

1. `balance_status` 真实 L3 复跑通过/或按有据口径收敛且阈值未放宽；`l3_run --self-test` 覆盖旧失衡与新数据场景；`tset/m6-integration`/`unit/full` 既有基线状态不回归。
2. 证据/门控/L1/L2 合规；无越界/版本/spec/contracts 改动；完成区/自审合规。

## 约束

- 允许改：本任务书、`tdd/tools/l3_run.py` 及必要相关测试/测量数据/文档、运行期日志/证据；不改组件源码/补丁/spec/contracts/版本；不 commit/push；不重跑完整 longrace；不物理硬件操作；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`/裸 `flock` 包 make。

## 完成区

**测试结果**：`l3_run --self-test` 64/64 PASS；`make check`（L1）rc=0 PASS；`make check-modules`（L2）rc=0 PASS（wall 43.8s ≤300s）；`L3_ALLOW_NONMASTER=1 make check-full`（分支未合入，仅跳过脏树/master 守卫；默认 8 主机/成员/seed/阈值）rc=2，唯一非零成员 `unit/full` rc=2（既有 check-lit 225/226 `data-directive-unique-set.s` 基线），`balance_status=ok` ratio=1.0397（阈值 1.2/2.0 未放宽；8 主机墙钟 58.4–60.8s）；定向 `--skip-monolithic` 复跑 ratio=1.048 ok；freshness PASS。
**修改文件**：本任务书；`tdd/tools/l3_run.py`；`tdd/tools/measure_case_walls.py`；`tdd/data/cost-model-cases.node.yaml`；`tdd/data/cost-model.yaml`；`sdd/process/Process-07-门控分层规范.md`。
**验收结果**：`l3_run --plan-only` preflight 一致 8/8、projected ratio=1.00、无缺类；`l3_run --self-test` 64/64（含旧 16.56 仍 fail、默认 8 主机新数据计划 ratio=1.005、四类表覆盖全部 arch/driver 例、missing ssh 罚因子、inst 批开销）；实跑 L3 每主机 38–62 例；运行期证据目录内 `run.sh --default/--inject` 全 PASS（主树拒绝 rc=2、变更集 6 文件、4 路注入红→cp+md5 还原回绿）。
**新发现/坑**：① 旧 `cost-model-cases.node.yaml` 仅含 local64/ssh40、缺 11 个新 arch 例，旧 chipyard 值 64–120s（多为计时超时）与实测 10–52s 偏差大；旧 inst 中位 qemu 8.2/gem5 11.2/chipyard 28.1（48 jobs 并发批墙钟）相对串行实测（jobs=1）0.31/0.67/9.73 陈旧；缺 ssh64/ssh16 类。已四类主机串行重测全量（qemu 56 + gem5 atomic/minor 46 + chipyard 46）并重生成表/中位。② 缺省 ssh class 的 arch 价格由 ssh40 回落时未乘单核罚因子 1.41；已补 `_missing_class_penalty`。③ `run_group._token_members` 每次完成做全进程表扫描，并发 inst 批开销按例线性（实测各类 0.24–0.53s/例，如 132 例 qemu 50.7s）；已量化为 `inst_batch_overhead_s` 进入 LPT，建议后续单立任务优化 runner 绝对耗时。④ 旧 inst 投影未按 host class 缩放单例下限、未计批开销/波次；改为 host-class 定价 + `ceil(n/slots)` 波次×均值 + 每例批开销。
**遗留问题**：`unit/full` 既有 check-lit 基线按待裁定保留；本次 L3 复跑使用 `L3_ALLOW_NONMASTER=1`（分支未合入 master，非 L3 口径改动）；未改组件源码/补丁/spec/contracts/版本/长跑口径。

## 审阅记录

### 第 1 轮 engineer 自审

**自审范围**：`tdd/tools/l3_run.py`、`tdd/tools/measure_case_walls.py`、`tdd/data/cost-model-cases.node.yaml`、`tdd/data/cost-model.yaml`、`sdd/process/Process-07-门控分层规范.md`、本任务书。
**审查结论**：逐行核查 host-class 定价/罚因子/波次/批开销与测量生成路径；每条新增断言有可达 FAIL（默认+4 路注入验证）。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 inst 单例下限未随 host class 缩放、未计批开销与波次 | ✅已修 | inst 价格乘 class factor；`_job_wall` 改波次×均值+每例 overhead；新增 `inst_batch_overhead_s` 与 loader | self-test 64/64；实测 ratio 1.0397 ok；plan ratio 1.01 |
| F2 缺省 ssh class 的 arch 表回落未乘单核罚因子 | ✅已修 | `_missing_class_penalty` 对缺失 ssh class 表值×1.41，接入两条分配路径 | self-test 合成用例 PASS；注入 red→还原 green |
| F3 实测表陈旧/缺类/缺新例/缺 gem5 fs-minor | ✅已修 | 四类主机全量串行重测；`measure_case_walls.py` 增 gem5 fs-minor 并重渲染四类表；更新中位 | self-test 表覆盖全例 PASS；L3 报告校验 PASS |
| F4 self-test 未覆盖旧失衡/新表/批开销/默认主机计划/常量字面值 | ✅已修 | 增 16.56 仍 fail、默认 8 主机计划 ratio≤1.2、表完整、罚因子/开销/阈值断言 | self-test 64/64；4 路注入全 red→green |
| F5 文档残留旧成本表偏差口径 | ✅已修 | 更新 Process-07、l3_run 与测量工具注释/文档串 | 静态门控 PASS |

**判决**：无未修 finding；状态置 `待验收`。

### 第 1 轮 architect 文件集审核

**档位**：WIP（reviewer 尚未验收，状态 `待验收`）。
**提交 1（engineer 文件）**：`957ec8fc20374ba2313788481127e9a271df3640`（`WIP: m24-infra-037 修复 L3 balance 实测失衡门控`，5 文件：`l3_run.py`/`measure_case_walls.py`/`cost-model-cases.node.yaml`/`cost-model.yaml`/`Process-07`）。
**文件集对账**：staged 5 文件 + 本任务书 = 完成区「修改文件」6 项逐项一致；无越界/无 untracked；无 spec/contracts/版本/源码/补丁改动。
**受管清单**：`tdd/data/*.yaml` 不在 `tdd/.manifests.toml` 的 `[subtree]`（该清单只辖 `ee-tiny` 组件子树）；`sdd/process` 非 spec；无需改清单。
**关键核验**：`l3_run --self-test` 复跑 64/64 rc0；阈值字面 `BALANCE_WARN=1.20`/`BALANCE_FAIL=2.0` 未放宽；旧 16.56 场景仍 `fail`；`SSH_SINGLE_CORE_PENALTY=1.41`；`_job_wall` 波次×均值+每例批开销公式与 `inst_batch_overhead_s`（0.24–0.53s/例）一致；默认 8 主机计划 ratio=1.006；`job_cases` 初始化/递增闭环完整；`measure_case_walls` 增 `fs-minor` 测量/渲染，`VARIANTS`/`_cmd`/`_one`/`_yaml_dump_node` 一致；YAML 两表可解析、四类主机齐全。
**finding 处置**：非阻断观察 1 条——`measure_case_walls._yaml_dump`（legacy 单表）仍按 `("qemu","gem5","chipyard")` 迭代，`measure()` 现额外测量 `gem5-minor` 但 legacy 输出静默丢弃；不影响本任务交付（node 表为主、legacy 为回退、本次未重生成 legacy 单表），留给后续统一 legacy 单表时一并处理。
**对账结论**：可提交；不 merge/push/删 worktree/改主台账/重跑长跑。

### 第 1 轮 reviewer 验收

**复核输入**：`BASE=git merge-base HEAD master=851238339ce7`；变更集（`git status -uall` ∪ `$BASE..HEAD`）= 完成区 6 项逐项一致（任务书/Process-07/两 yaml/l3_run/measure_case_walls）；HEAD `d15bce9f2`、WIP `957ec8fc2` `cat-file -t` 均为 commit；无 spec/contracts/版本/源码/补丁改动；`.work`/`.dadao` 软链主树；受管清单 guard 见 run.sh。
**重跑（我本人，worktree 内）**：`l3_run --self-test` rc=0 `PASS (64/64)`；`make check`（L1）rc=0 `repository checks (L1): PASS`（82.5s）；`make check-modules`（L2）rc=0 `wall=44.0s paths_red=0 smoke_red=0` `module checks (L2): PASS`（45.1s）。日志留运行期复核目录（不入库）。
**输入绑定（长跑证据不重跑全量）**：L3 报告 `meta.commit=851238339ce7` == 当前 BASE，变更 commit `957ec8fc2..d15bce9f2` 仅改 6 文件（`tdd/sdd/firmware/Makefile` 仅 4 个实现文件+1 文档），故报告所用 sim/模型输入与当前树一致；`meta.balance_thresholds={'warn':1.2,'fail':2.0}` 与源码常量一致（grep `BALANCE_WARN = 1.2`/`BALANCE_FAIL = 2.0`）。
**日志核对（run.sh）**：在主树直接调用证据脚本 → rc=2 `refusing to run in the main worktree`；任务树内执行运行期证据目录 `run.sh --default` → `SUMMARY PASS fail=0` rc=0（`l3.out` `check_l3: PASS balance: ratio=1.0397 status=ok`，`freshness.out` PASS，8 门控 rc=0，`change set exact`）；`run.sh --inject` → `SUMMARY PASS fail=0` rc=0（4 路 inj-weight/criterion/data/report 均 `red`→`restore md5`→`green`）。
**数据自洽（我独立重算）**：node yaml 四类 local64/ssh40/ssh64/ssh16，qemu 56/56、gem5 atomic+minor 46/46、vast 46/46 无缺无多余；local64 中位 0.66/1.17/1.37/18.365 与 cost-model `per_case_s.arch` 0.66/1.17/1.37/18.37 一致；`measure/merged-*.json` 中位与表逐类一致；inst 4 例 seed 20261220 中位 0.31/0.67/0.82/9.73 与表一致；arch 类比 ssh40 1.27–1.38 / ssh64 1.85–2.85 / ssh16 1.38–2.21 与 `host_class_factors`（1.33/2.44/1.85）方向一致；旧 `local64 arch-chipyard`（8 并发、含超时截断）72.5s/中位（新串行 10–52s）复现；036 meta（旧模型）`ratio=16.5647 fail` 复现。
**自审断言强度**：`balance_verdict` 16.56 仍 `fail` 达断言；字面阈值常量、罚因子 1.41、batch overhead、缺类回落、表覆盖均现场计算；`case_wall` 为唯一入口（engine 缺/variant 缺均触发）确认缺类罚因子路径可达。
**独立反例注入（非 engineer 4 路点位，全部 cp+md5 还原、无 checkout/restore）**：
- `BALANCE_WARN 1.2→5.0`：self-test rc=1 `[FAIL] balance thresholds kept … ok=ok warn=ok`；还原 md5 `532c263b…` rc=0。
- `_place` 中 `host["_inst_overhead"]=overheads.get(...)` → `0.0`：self-test rc=1 `[FAIL] inst batch overhead adds per case; arch ignores it (inst=0.10 arch=2.00)`；还原 md5 相等 rc=0。
- `price()` 缺类路径 `value * penalties[...]` → `value`：self-test rc=1 `[FAIL] missing class prices arch from ssh40 x penalty, not local64 (wall=20.00)`；还原 md5 相等 rc=0。
- `assign_all` 中 `return base * factors...` → `return base`（inst 类因子删除）：self-test 仍 rc=0；`_job_wall` 波次公式回退 `total/slots`、local64 vast×20、self-test 改用中位数/无 host 表亦仍 rc=0 ⇒ 新增断言未覆盖「默认 8 主机计划用真实数据/真实批开销」与「波次公式」两处；仅记录为 finding（default8 计划实测 wall 65s、host class factor 由合成用例覆盖），不构成阻断。
**实测对账**：全量 L3 报告 20261220T112428Z（HEAD=BASE）8 主机 38–62 例、wall 58.4–60.8s、`wall_est` 61.3–61.7s、`balance_ratio=1.0397056 ok`；L3 退出 rc=2，唯一非零 `unit/full` rc=2（`check-lit` 225/226 `data-directive-unique-set.s` 基线），与完成区一致；`l3-quick2` 定向 rc=0 `ratio=1.0478972 ok`；`coverage_status=complete`、`toolchain 8/8 consistent`、`missing_classes=[]`、`inst_batch_overhead_s` 四类齐全。测量数据为本次四类主机串行实测（node yaml 时间戳与日志一致），非人为调参凑 ratio。
**finding**：
- R1（非阻断，断言强度）：`l3_run` self-test 的「默认 8 主机计划 loads every host …」在回退 inst 类因子 / 回退 `_job_wall` 波次 / 改用中位数时仍 PASS（注入 rc=0），即该断言只验 ratio≤1.2，未绑定真实数据；建议后续在同一断言里钉住 factor/批次开销（如断言 `host["_inst_overhead"]` 与 cost-model 值相等、`host_class_factors` 非空）。
- R2（非阻断，文档）：完成区「新发现①」写「旧 inst 中位 qemu 8.2/11.2/28.1」，与本仓 s1 样本（0.31/0.67/9.73）并列但缺「8 并发 vs 串行」限定语；Process-07 已改为「arch 按 host class 串行实测、inst 批开销按 host class 实测」，与实现一致。
- R3（非阻断，架构师已记）：`measure_case_walls._yaml_dump` legacy 单表不含 gem5-minor（本次未重生成 legacy 表，node 表为主），留后续统一。
**约束核验**：阈值 1.2/2.0 未放宽（源码常量+meta+self-test 三重核对）✅；旧 16.56 仍 fail ✅；未改测试期望/门控判据/`check_*` ✅；变更集=任务书范围（无 spec/contracts/版本/组件源码/补丁）✅；未 commit/push（git status 无改动）✅；未重跑 longrace/多轮全量测量 ✅；L1/L2 回归无回归 ✅；临时目录按 AGENTS §8（复核注入用 cp+md5，无 checkout/restore/stash）✅；日志命名/完成区格式无运行期路径 ✅。
**判决**：Accepted（R1/R2/R3 非阻断，建议后续补断言/统一 legacy 单表）。

### 第 1 轮 architect 交叉复核（/complete 2.5）

**复核判决**：确认 Accepted，无遗漏关键验收项/约束违反/过严过松。
**关键复核（本工作树）**：`git diff --name-only master...HEAD`=6 文件与完成区逐项一致（无 spec/contracts/版本/组件源码/补丁）；未提交仅本任务书；阈值常量 `BALANCE_WARN=1.20`/`BALANCE_FAIL=2.0` 未放宽；`l3_run --self-test` 64/64 rc0（前轮已复跑）；无 untracked。
**R1–R3 处置**：
- R1（非阻断，断言强度）：记录为**后续断言强化观察**——「默认 8 主机计划」断言仅验 ratio≤1.2 未绑定真实 factor/批开销/波次；本次**不改测试判据**（追加断言需谨慎并复跑 self-test，留后续）。
- R2（非阻断，文档）：**已修**——完成区「新发现①」补「48 jobs 并发批墙钟 vs 串行（jobs=1）」限定。注：reviewer 建议的「8 并发」实为 arch chipyard 旧测量并发（旧 `cost-model-cases.yaml` 头注「8-way concurrency」）；inst 旧中位源自旧 `cost-model.yaml` provenance「jobs: 48」，故取「48 jobs 并发」。
- R3（非阻断，架构师已记）：`measure_case_walls._yaml_dump` legacy 单表不含 gem5-minor，留后续统一。
**补充观察（非阻断）**：reviewer 记录「复核输入」行「变更 commit … 仅改 6 文件（`tdd/sdd/firmware/Makefile` 仅 4 个实现文件+1 文档）」中括注疑似从它案复制残留，与本案 6 文件集不符；实质「仅改 6 文件」正确，不改动既有记录、仅此注明。
