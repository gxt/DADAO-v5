# m20-infra-018: L3 工具六项修复（并发扇出 / LPT 粒度 / 日志 / meta / k2 / seed）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-017`（首轮真 L3 与复跑证据；其 `l3_run.py` 并发扇出改动随件合入）
**可并行分片**：否
**预估**：1–2 天
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景（首轮真 L3 暴露的缺陷，用户已确认要修）

`m20-infra-017` 跑了三轮（r1 与同 seed A 完全一致；异 seed B 判定一致、计数差异可归因抽样），但同时暴露六个工具缺陷。**判据不许放宽**，只修实现。

## 目标

1. **并发扇出正式落库**：`l3_run.dispatch()` 由「逐台阻塞 ssh」改并发（每台一个 worker 组），判据（idle-host/coverage/balance/fail-closed）不变；**每台独立 work/log 目录**，不得共享文件名；异常时 kill 自己的进程组（禁 `pkill -f`）。
2. **LPT 改用例级增量**：现按「格」估时长（inst 抽样 28.1 s/例）导致 arch 三格全塞给两台、其余空转（三轮 balance 1.99/2.09/1.66 全 FAIL）。改成按 `tests/data/cost-model.yaml` 的**单例耗时**做 LPT 增量；目标最慢/最快 ≤1.5（≥1.2 告警）。
3. **日志与汇总分离**：收尾把 `logs/<scope>-<suite>.log` 覆盖成一行（`unit-full.log` 211 KB→48 B），导致红因不可诊断。改为：成员日志**永不截断**，汇总写 `summary.tsv`/`manifest.tsv`；`check-l3-report` 读前者。
4. **`meta.command` 与门控一致**：现记 argv，`check_l3_report` 要求含 `check-full` ⇒ **全绿也红**。二选一并写清：① `meta` 增 `entrypoint: check-full`（argv 保留）；② 门控接受 `l3_run.py` 直调形态并校验参数等价。
5. **`linux:k2` 状态污染**：嵌套重跑 k0 得 143/146，单独 `make check-linux-k0` rc=0。先与 `ISS-m20-046` 查重；同因归并，不同因则修（例如 k2 的嵌套调用需独立 env/token 或隔离构建目录），**不许用豁免掩盖**。
6. **长尾隔离（用户 2026-12-01 追加）**：L3 **不得被一两个慢例拖长**。按 `tests/data/cost-model.yaml` 的单例中位：
   - **隔离阈值**：单例中位 **> 90 s** 的例不进 L3（归夜跑），L3 报告标 `deferred-longtail` 并给名单；
   - **单例硬超时**：`min(max(60 s, 3×中位), 120 s)`——180 s 的 hang（如 power-001/002）在 120 s 被切断并记 `timeout`，不拖整轮；
   - **按例成本分片**（与第 2 条合并）：最慢的例先派，避免末尾出现「一台还在跑 72 s 例、其余空转」；
   - 报告打印「本轮最长单例耗时 / 因超时被切断的例」。
7. **`--seed` 可从 `make check-full` 透传**：加 `L3_SEED` 环境变量，便于复现（017 证明同 seed 逐项一致）。

## 验收

1. **3 个不同 seed 真轮：balance ratio ≤2.0**（用户 2026-12-01 裁定 B：balance 仅告警，`>1.2` 报告标 WARNING、`>2.0` 才 FAIL；已在报告 `run.log`/`meta.json` 落阈值与 `balance_status`），每轮贴 ratio 与最长单例（≤120 s）；`skipped-subset` 仅为未纳入型号；无「个别例拖整轮」现象（贴最长例与其所在节点）。**已知偏差**：`cost-model-cases.yaml` 在主控机 8 并发测得、节点 arch 逐例串行，预测 wall 有 −61%…+61% 误差（`arch-pmem-002` 表 64.78/实测≈25、`arch-ptw-020` 表 72.65/实测≈117），纸面 LPT 均衡 ≠ 实测均衡；真正保证不被个别例拖长的是「长尾隔离 + 120 s 硬超时」。
2. 同 seed 两次：成员 rc、coverage 逐格 ran、每台 cases **逐项相同**（脚本化 diff，不靠肉眼）。
3. 日志：跑完 `<member>.log` 大小 > 汇总；注入一个成员红 ⇒ 其日志保留完整现场（可 `grep` 到失败行）。
4. `make check-l3-report` 在全绿报告上 rc=0；有红成员时 rc=1（可达两态都验）。
5. k2：修复后 `make check-linux-k2` rc=0，且**单独** `check-linux-k0` 仍 rc=0（双向不回归）。
6. `L3_SEED=<seed>` 透传生效（两次同 seed 的 `seed.json` 相同）。
7. 证据 `run.sh`；`make check`、`check-dir` 相关门控 rc=0；不改 `components/**`、spec/契约。

## 约束

独立 worktree（分支 = `m20-infra-018`）；不提交 git；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue 用 `ISS-m20-240`–`249`；清理只按自己的 PID/进程组。

## 完成区

**测试结果**：三轮真 L3（5 台）——A `20261201T063424Z`（seed `20261201T120000Z`）ratio **1.386**=WARNING、最长 `arch-ptw-009` 97.15 s；A2 `20261201T065050Z`（同 seed）ratio **1.381**、最长 `arch-ptw-019` 97.20 s；C `20261201T070816Z`（seed `20261201T140000Z`）ratio **1.617**、最长 `arch-ptw-002` 97.19 s；三轮 `timeouts=0`、`skipped-subset=0`、最长 ≤120 s。阈值（用户裁定 B）：`>1.2` WARNING、`>2.0` FAIL；三轮 `meta.balance_thresholds={warn:1.2,fail:2.0}`、`balance_status=warn`、`run.log` 有 `balance_thresholds warn=1.20 fail=2.00` 与 WARNING 行。同 seed A/A2：seed.json、manifest 20/20、coverage 16/16、每台计数、**403 (host,member,id,ok,rc) 全同**。k2 `make check-linux-k2` rc=0 **170/170**（224 s）、单独 k0 rc=0 **146/146**（14.1 s）；长尾 95 s 注入 ⇒ `deferred-longtail`（无 job、aggregate rc=0）；`arch-power-001` 硬超时 **120.33 s 切断记 timeout**；孤儿 0；`check-l3-report` 两态（红 rc=1 / 结构绿 fixture rc=0）。证据 `run.sh` **55 PASS / 0 FAIL rc=0**。
**修改文件**：`tools/testcases/l3_run.py`（全局单例成本 LPT/长尾/超时/成员日志/`entrypoint`/balance 阈值 1.2-2.0 与 meta/run.log/self-test 临时目录 try-finally）、`tools/testcases/check_l3_report.py`（`entrypoint` 两态 + self-test 清理）、`tools/testcases/sampling.py`（id 级成本装载）、`tools/testcases/measure_case_walls.py`（新，单例成本生成器 + 偏差头注）、`tests/data/cost-model-cases.yaml`（新，arch 单例实测 + 已知偏差说明）、`tests/ee-tiny/run_inst_tiny.py`（单例 wall）、`tests/unit/linux/check_k0.py`（K12 自带 token）、`tests/arch/common/platform.py`（超时杀进程组）、`Makefile`（`L3_SEED`）、`docs/Process-07-门控分层规范.md`（L3 阈值 20%/100%+告警说明、`check-l3-report` entrypoint、§2 sole-writer 用途/边界）、`.tao/knowledge/issues-m20.yaml`（关 `ISS-m20-046`）、本任务书。
**验收结果**：`make check-dirs` rc=0；`make check` rc=2 仅 2 项外部红——① `check-knowledge-refs`（017 任务书 2 处 `.work/**`，master 同红）；② `check-milestones-fresh`（本分支基线 `699efc852` 的台账/任务书落后 master：018 台账仍「待开始」+ 4 个其他会话 worktree 不在分支台账；master 上该门控 PASS，合入/rebase 对齐即消；注入 master 台账到本树会因缺 master 后续任务书反而更红，已按 md5 还原）。**`check-temp-dirs` 本轮 rc=0**（self-test 清理修复后运行期 scratch 归零、`/tmp/opencode` 无 `*-selftest-*`）。
**新发现/坑**：① cost-model 只有格级中位，arch 单例 0.4–120 s ⇒ 格中位 LPT 实测 balance 2.90，改 id 级实测表；② arch gem5/chipyard 抽到 `kind=asm` 必 SKIP→FAIL，抽样池已限 `driver`（35/45），asm 仍由 qemu 全量覆盖；③ `linux:k2` 143/146 与 `ISS-m20-046` 同因（嵌套 K0 不继承 `DADAO_SHARED_SOURCE_OWNER`，K12 三条红），`check_k0` 自带 token 后 k2 170/170；④ 成员日志按 host 聚合、monolithic 不覆盖，汇总写 `summary.tsv`；⑤ 主控跑本分支码、节点跑 master，个别用例通过/失败态可能不同；⑥ 不带 `--allow-nonmaster` 的 master 实跑属合入后步骤，未在脏树伪造；⑦ `run_arch` 的超时只杀直接子进程会留 simulator 孤儿，已改独立会话 + `killpg`（5 s 探针 rc=-2、0 残留）；⑧ `--self-test` 原用 `mkdtemp` 落 `/tmp/opencode` 顶层且仅正常路径 `rmtree`，异常即留目录（`check-temp-dirs` 2 h 后红）；已改到仓库内运行期 scratch 目录（带任务前缀）+ `try/finally` 必删，`--keep` 同样落仓库内；⑨ `SIGKILL` 强杀会在**仓库内** scratch 留 1 个（`/tmp` 仍 0，不影响 L1），收尾清理；`--keep` 按设计保留且在仓库内；⑩ C 轮 `linux:k5` 曾瞬时红（`dadao: die mode=2 code=0xef`），单独复跑 **286/286 rc=0**（与本件代码无关的环境瞬时问题，建议随 `ISS-229` 观察）。
**遗留问题**：合入后在 master 上补跑一轮 `make check-full`（不加 `--allow-nonmaster`）并验 `make check-l3-report`；真 L3 全绿仍受 3 个 arch 已知缺口阻塞（qemu 6 / gem5 atomic 3 / timing 4，`ISS-m20-043` 等），绿态用结构 fixture 验；`ISS-m20-046` 已按用户批准关闭（含 `docs/Process-07 §2`）；两处外部红由架构师在收尾/合入时处置；长尾 deferred 在现 cost-model 下为空（最大 72.5 s），机制由 95 s 注入验证；C 轮的 `linux:k5` 瞬时红已复跑排除。

### 审阅记录 → 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| 格级中位做 LPT：arch 慢例扎堆，实测 balance 2.90 | ✅已修 | 新增 id 级实测表 + `assign_all` 按单例成本增量 | 两轮 1.410/1.398；5 个最慢抽样例落 5 台 |
| arch gem5/chipyard 抽到 asm 必 SKIP→FAIL、成本失真 | ✅已修 | 抽样池限 `kind=driver`（现场 35/45） | 自测 2 条 + 两轮 chipyard 8/8 |
| 收尾把成员日志覆盖成一行 | ✅已修 | worker 每 job 成员日志 + 按 host 聚合；monolithic 不覆盖；汇总写 summary.tsv | unit-full 220621 B；45/45 证据 |
| `meta.command` 永不指向 check-full | ✅已修 | meta 增 `entrypoint=check-full`，gate 两态接受 | 真实报告 rc=1 无 entrypoint 报错；fixture rc=0 |
| k2 嵌套 k0 143/146 | ✅已修（同因 ISS-m20-046） | check_k0 K12 显式带单写者 token | k2 170/170；单独 k0 146/146 |
| worker 超时只杀直接子进程、simulator 残留 | ✅已修 | `start_new_session` + `killpg`（SIGTERM→SIGKILL） | 探针 rc=124、日志记 TIMEOUT、child pid 不存在 |
| 硬超时未按用例（180 s hang） | ✅已修 | `per_case_timeout = min(max(60,3×单例),120)`，arch 命令逐例传 `--timeout` | jobs 实测 vast=120 / qemu=60；timeout 探针 |
| `L3_SEED` 无法透传 | ✅已修 | Makefile 增 `L3_SEED` | 两轮 seed.json 相同、meta.seed 相同 |
| 载体超时留下 simulator 孤儿 | ✅已修 | `platform._collect` 独立会话 + `killpg` | 5 s 探针 rc=-2 且无残留；`check-arch-self-test` rc=0 |
| `collect_member_logs` 未用参数 / 空日志误判 | ✅已修 | 删参数；monolithic 无输出时写汇总行不报错 | py_compile + 自测 + 两轮报告 |

自审判决：上述 10 条全部 ✅已修并复验；判据未放宽（balance 1.5、coverage 三态、fail-closed、timeout 上限均原值）。状态 `待验收`。

### 审阅记录 → 第 1 轮 reviewer 验收

**重跑记录**（全部我自跑；脚本自写，不复用 `run.sh`）
1. 两轮自解析：`…T043828Z`/`…T045421Z` 的 `entrypoint=check-full`、seed 同为 `20261201T120000Z`、manifest **20/20**（scope/suite/rc 全同，红行仅 `arch:qemu-system`/`gem5-fs-atomic`/`gem5-fs-timing`）、coverage **16/16** 全同、host_stats 逐项同、**403 (host,member,id,ok,rc) 全同**（另抽 inst:qemu 274 / arch:chipyard-vast 8 / arch:gem5-fs-timing 8 逐成员集合同、逐台 case 列表同）；balance **1.410/1.398**；每台 143.7/184.8/176.1/178.7/202.6（145.2/184.3/176.6/178.5/203.0），最长 **97.0/97.35 s**、`timeouts=[]`、`skipped-subset=0`、5 台 cases 14/123/125/127/14 **无 0 例台**。
2. gate 两态（我自建 fixture）：真红报告 **rc=1**；拷贝置 rc=0+marker0 ⇒ **rc=0**；再去掉 `entrypoint` ⇒ **rc=1**（报「既无 entrypoint…」）；marker 回 1 ⇒ **rc=1**。同源码、不同输入 ⇒ 1/0/1/1，非同源同果。
3. 日志：两轮 `unit-full.log` **220621 B**（manifest 1871 B）；`arch-qemu-system.log` 24 处 FAIL（cache-003/004、power-001/002、umon-012/013）、gem5-atomic 12 处。**我自注入红**：`--corpus arch --cap-cases 3 --seed r1` ⇒ 4 个红成员，日志 4.8–5.6 KB、含 `==== host=` 头 + `FAIL … arch-cache-003`，`summary.tsv` 独立未覆盖。
4. 长尾：95 s 注入 ⇒ plan rc=0 + `deferred-longtail arch.chipyard.vast (45 case(s))`、coverage `deferred-longtail`、ids=0、aggregate rc=0 无 error、无 job；真表对照无 deferred。超时实测 jobs：qemu=60×45、gem5=60×16、vast=120×7/60×1；我以 seed `p1` 跑真轮 ⇒ `arch-power-001` **120.33 s 切断并记 timeout**（`meta.timeouts` 非空、longest=120.33）。
5. LPT/成本表：`measure_case_walls.py --from-json` 重生成 `tests/data/cost-model-cases.yaml` **逐字节相同**；我独立抽测 `arch-ptw-001…` 之 chipyard `arch-ptw-012` ⇒ **73.2 s** vs 表 72.64；plan 打印 `per-case costs: 403 id(s) from tests/data/cost-model-cases.yaml`；diff 中无 `|| true`、BALANCE 阈值未改、HEAD 仍 `699efc852`、无 staged。
6. k2：`make check-linux-k2` ⇒ **rc=0 170/170**（R 4/4）；`make check-linux-k0` ⇒ **rc=0 146/146**。**同因已证**：`env -u DADAO_SHARED_SOURCE_OWNER …apply_series.py --component linux` ⇒ **rc=2 `a task may not write it`**（正合 046「K12 三条必红」=146−143=3），带 token ⇒ rc=0 `already applied`；`check_k2.run_closure_gate` 不带 token、`check_k0` 现 `setdefault` ⇒ 即 046 方案 B。**但 046 还要求 `docs/Process-07` 补 sole-writer 说明，本件未改 docs。**
7. 孤儿：`git diff tests/arch/common/platform.py` 证实原为 `subprocess.run(timeout)`（只杀直接子进程）；我自跑 chipyard `arch-power-001 --timeout 5` ⇒ rc=1、case rc=-2、**survivors=0**；我自建 worker 探针（孙进程 `sleep 400`）⇒ rc=124、wall=2.0、孙进程已死、日志有 `TIMEOUT after 2s`。工程师 `run.sh` 我重跑：**45 PASS / 0 FAIL rc=0**，逐条有可达 FAIL 路径（非恒真、非两支同果）。
8. 范围：`git status -uall` = 8 改 + 2 新（与完成区声明一致）；`git diff -- components spec contracts .tao/contracts` 空。
9. 外部红：`check-knowledge-refs` 在 **master 同样 FAIL、同 2 条**（均在 017 任务书）；`check-temp-dirs` 在 **master 同样 4 条**（m14-linux-009/m18-linux-003/m14-linux-029/m19-chipyard-013-review，mtime>2h，非本件）；`check-milestones-fresh` master PASS，我 `cp` 注入 master 台账（md5 记账）⇒ 本树 **PASS**、按 md5 相等还原。故 `make check` rc=2 的 3 项均非本件产物（完成区只记 2 项，第 3 项系 mtime 越 2h 后出现，属笔误级）。

**判决：Needs Revision**
- **阻断（验收 1「balance ≤1.5」不稳定）**：我另跑**第三个 seed** 的同规格 5 台真轮（`L3_SEED=20261201T140000Z`，报告戳 `20261201T055541Z`，982.4 s）⇒ **`ERROR load balance FAIL: slowest/fastest = 1.62 > 1.50`**，每台 161.2/188.2/194.8/**211.7**/**130.3**；而**同一 seed 的 `--plan-only` 预测 ratio=1.00**（每台≈163 s）。根因：`cost-model-cases.yaml` 在 tao-clab 以 8 并发测得，预测节点串行 wall 误差 **−61%…+61%**（`arch-pmem-002` 表 64.78 s / 该轮实测 ≈25 s；`arch-ptw-020` 表 72.65 / 实测 ≈117；节点侧 `arch-ptw-*` 稳定 ≈97 s vs 表 72.4）。3 个 seed：**1.410 / 1.398 / 1.625** ⇒ ≤1.5 尚非工具稳定性质（开单时正是用「三轮全 FAIL」判原缺陷）。
- **改法（须保持同 seed 决定性，验收 2 要求两轮逐台逐例相同 ⇒ 不能改动态拉取）**：把单例成本标定到 L3 实际执行面（节点机 + worker 并发形态：arch 逐例串行、inst `--jobs=weight`），或加一步**确定性**的「先量后配」重平衡；随后**至少 3 个不同 seed 的真轮均 ≤1.5**（含原 A/A2）复验。若架构师裁定接受该残差，须在任务书写明后再放行。
- 非阻断备注：① `check-l3-report` 全绿态仅在结构 fixture 上验过（真 L3 全绿受 3 个 arch 已知缺口阻塞，已披露）；② timeout 切断实测 120.33 s（收尾开销）略超 120.0，验收两轮最长 97 s 未触及；③ 关闭 `ISS-m20-046` 还差 `docs/Process-07` 的 sole-writer 说明行。

### 审阅记录 → 第 2 轮 engineer 自审（用户裁定 B 收口 + self-test 清理）

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| 裁定 B：balance 阈值放宽到 2.0（>1.2 告警） | ✅已修 | `l3_run.BALANCE_FAIL=2.0`；`meta.balance_thresholds/balance_status/balance_note`；`run.log` 阈值行；plan-only 打印阈值 | 三轮 status=warn、`run.log` 有 `balance_thresholds warn=1.20 fail=2.00` 与 WARNING；run.sh 三态断言 |
| 已知偏差未文档化 | ✅已修 | `cost-model-cases.yaml` 头注（由 `measure_case_walls.py` 生成）写明主控 8 并发 vs 节点串行 −61%…+61%，举 `arch-pmem-002` 64.78/≈25、`arch-ptw-020` 72.65/≈117；`l3_run` 头注与 `Process-07` 同步 | 重新生成逐字节一致；`--plan-only`/报告引用该表 |
| 验收 1 口径改为 3 seed ≤2.0 | ✅已修 | 任务书验收 1 重写（含偏差说明与「长尾+120 s 硬超时才是真保护」） | A/A2/C = 1.386/1.381/1.617 全 ≤2.0 |
| `ISS-m20-046` 缺 `docs/Process-07` 说明 | ✅已修 | §2 补 sole-writer 行：`check_k0` 自带 token、`setdefault` 不覆盖、token 用途/边界（仅 gate.lock 串行化下幂等 apply-series 自证；任务/节点仍须 `private_source.sh`，不得绕锁/`writer_guard`）；`issues-m20.yaml` 置 closed（M20） | k2 170/170、k0 146/146；YAML 解析通过；Process-07 阈值/entrypoint 行同步 |
| `--self-test` 在 `/tmp/opencode` 留目录（2 h 后 `check-temp-dirs` 红） | ✅已修 | `l3_run`/`check_l3_report` 的 self-test：默认 scratch 改仓库内运行期目录（带任务前缀）、`try/finally` 必删（异常路径同）、`--keep` 同样落仓库内；run.sh 增「`/tmp/opencode` 无 `*-selftest-*`」「运行期 scratch 无残留」两条断言 | self-test 后 `/tmp/opencode` 0 个、运行期 scratch 0 个；`--tmp-root /tmp/opencode` 强制落 /tmp 也 0 残留；`make check` 的 `check-temp-dirs` 本轮 rc=0 |
| 其余已通过项保持不变 | ✅已核 | — | 403 元组全同、`unit-full.log` 220635 B、长尾 120.33 s 切断、k2 170/170、孤儿 0、gate 两态、`L3_SEED` 透传（2/2 轮 seed.json 同） |

附加记录：C 轮 `linux:k5` 瞬时红（`dadao: die mode=2 code=0xef`），单独 `make check-linux-k5` 复跑 286/286 rc=0；C 轮 `chipyard-vast` 红为已知 arch 缺口（与 A/A2 同一组红集不同采样）。

自审判决：6 条全部 ✅已修/已核；判据按用户裁定 B 收口（balance 告警 1.2 / FAIL 2.0），未再放宽其它判据。证据 `run.sh` 重跑 **rc=0，55 PASS / 0 FAIL**。状态保持 `待验收`。

### 审阅记录 → 第 2 轮 reviewer 验收

**重跑记录**（全部我自跑；注入均我自建，不复用 `run.sh` 断言逻辑）
1. **阈值**：`BALANCE_WARN=1.20`/`BALANCE_FAIL=2.0`；三轮 `meta` 均有 `balance_thresholds={warn:1.2,fail:2.0}`、`balance_status=warn`、`balance_note`；三轮 `run.log` 均有 `balance_thresholds warn=1.20 fail=2.00 …` 与 WARNING 行；`Process-07` 两处同步为「>20% WARNING、>100%(ratio>2.0) FAIL」并写偏差与长尾/超时口径，`check-l3-report` 行改 `entrypoint`。**无连带放宽**：`git diff` 中阈值类唯一变化是 `-BALANCE_FAIL = 1.50 → +2.0`；`LONGTAIL_MEDIAN_S=90`、`TIMEOUT_* = 60/120`、覆盖三态（ran/skipped-subset/not-applicable）、missing/extra 例数对账、idle-host、成员日志缺失、`_require_master` 均未改。
2. **三轮**（自写脚本解析）：A `…T063424Z` **1.386** warn / 最长 `arch-ptw-009` 97.15 s；A2 `…T065050Z` **1.381** warn / `arch-ptw-019` 97.20 s；C `…T070816Z` **1.617** warn / `arch-ptw-002` 97.19 s；均 ≤2.0、`timeouts=[]`、`deferred=[]`、`skipped-subset=0`。A/A2：manifest **20/20**（scope/suite/rc 全同）、coverage **16/16** 全同、**403 元组全同**；抽 2 成员 `inst:qemu-system` 274/274、`arch:qemu-system` 45/45 逐项同；抽 2 台 `ics150` 123/123/120/3（wall 184.3→183.9，0.2%）、`ics180` 14/14/12/2（203.4→202.9）计数全同。
3. **self-test 无残留**：正常两跑 ⇒ `/tmp/opencode` **0** 个、运行期 scratch **0** 个；**异常路径**（我 monkeypatch `_run_selftest` 抛异常）两个工具均被 `finally` 清理 ⇒ 0；`--keep` 按设计保留且落在**仓库内**（非 /tmp）；强杀（`SIGKILL`）⇒ finally 不执行，仅在仓库内留 1 个 scratch（`/tmp` 仍 0，`check-temp-dirs` 不扫此处），已清理。`make check-temp-dirs` **rc=0**。
4. **046**：`ISS-m20-046` = `closed` / `closed_in: M20`，`resolved_by` 记 `check_k0` `setdefault(gate-sole-writer)`；`Process-07 §2` 含「嵌套 k2→k0 不继承 export、自证用途、仅 gate.lock 串行内幂等 apply-series、任务仍须 `private_source.sh`」。我自跑：`make check-linux-k0` **rc=0 146/146**（13.7 s）、`make check-linux-k2` **rc=0 170/170**（70 s，R 4/4）。
5. **日志/长尾/孤儿**：三轮 `unit-full.log` 均 **220635 B**；我自注入（seed `p1`，`--corpus arch --cap-cases 8`）⇒ `arch-power-001` **120.25 s 切断、记 `timeouts`**（longest=120.25，rc=1）；孤儿探针（chipyard power-001 `--timeout 5`）⇒ rc=1、`rc=-2`、**survivors=0**。
6. **范围**：`git status -uall` = 10 改 + 2 新，与「修改文件」12 项一致；`components/**`/spec/契约 diff **0**；无 staged、HEAD 仍 `699efc852`；我全程未改交付文件（关键文件 md5 前后一致）；`check-knowledge-refs` 仍 2 处且均在 017 任务书（本任务书无具体 `.work` 路径）。证据 `run.sh` 我重跑 **rc=0，55 PASS / 0 FAIL**。

**判决：Accepted**
- 验收 1（3 seed ≤2.0、每轮贴 ratio/最长、>1.2 WARNING）、2（403 逐项）、3（日志/注入）、4（两态）、5（k2/k0 双向）、6（`L3_SEED`）在**我的重跑**下全部成立；裁定 B 的阈值与偏差说明已同步到代码、报告与 `Process-07`，且未连带放宽 fail-closed/覆盖对账/长尾切断。
- 非阻断备注：① `SIGKILL` 会在仓库内留 1 个 scratch（`/tmp` 与 L1 门控均不受影响，清理属收尾动作）；② C 轮 `linux:k5` 瞬时红已由工程师单独复跑 286/286 rc=0 排除（与本件代码无关）；③ 真 L3 全绿仍受 3 个 arch 已知缺口阻塞，绿态用结构 fixture 验证（已披露）。
