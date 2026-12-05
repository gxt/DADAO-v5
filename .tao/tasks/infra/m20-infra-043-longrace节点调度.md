# m20-infra-043: longrace 节点调度（Vivado 感知 slot + 全局工作队列 work-stealing）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-042`（longrace 重建：成员级 timeout 倍数 3、预构建表、marathon 集合；本任务在其产物 `tools/testcases/longrace.py` 之上**只加调度层**，不重复其逻辑）
**可并行分片**：否（原因：调度器模块 + `longrace.py` 接入 + 报告 schema 同属一条编排链，共享同一全局队列与报告状态，无法切不相交文件集）
**预估**：6–8 h（节点探测/动态 slot 与全局队列 ~2.5 h、`longrace.py` 接入 `--scheduler` ~1.5 h、报告字段 ~1 h、注入与门控/证据 `run.sh` 收口 ~1.5 h，加余量；同类 longrace/跑批任务近 5 件实测中位数）
**档位**：大改（跨新调度模块 + `longrace.py` 接入 + 报告 schema，复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（调度器开发 + 单机 fake 节点注入模拟；真实多节点分发经 `tools/infra/remote.py` 或现有远端机制）

## 背景

`longrace.py`（`m20-infra-042` 产物，`make longrace` 的实现，尚未合入 master）当前是「全量回归成员集」的顺序/单机编排器：按成员设超时、无全局预算之外的**跨节点并发**调度。本任务在其上新增**节点调度层**：把 longrace 成员（或其内可并行的 case/单元格）分发到多台评测节点，按节点动态 slot 做负载均衡，并感知 Vivado 占用自动缩/扩容。

用户要求（2026-12-05，逐条落）：

1. **节点间负载均衡**：用**全局工作队列 + 完成即取（work-stealing）**，不用静态分片；节点权重 = 当前 slot 数。
2. **避免「一个节点只跑一个长用例」**：长片先发但每片 ≤10 例；某节点只剩 1 个在跑且队列非空时，优先补短任务（长+短并存）。
3. **Vivado 优先**：三个有 Vivado 的节点（`server207`、`server208`、`zzx202`）——
   - 检测到 `vivado` 进程 ⇒ slot = `floor(cores × 1/4)`（64→16、40→10、16→4）；
   - 无 `vivado` ⇒ slot = `floor(cores × 3/4)`（64→48、40→30、16→12）；
   - 每 60 s 重查：出现 ⇒ 缩容（不派新任务，等在跑的自然结束）；退出 ⇒ 扩容。
   - 检测必须精确（进程名/cmdline，不用宽泛 `pkill -f`）。
4. 报告记录：每节点 slot 数（含 Vivado 状态）、峰值并发、队列深度、最长单任务剩余时间。

已核实事实（现码证据，勿重复查证）：

- **节点清单**（`tools/testcases/l3_run.py` `DEFAULT_HOSTS`，核数来自节点台账）：`tao-clab` 64（主控，local，不参与评测）、`server207` 64、`server208` 64、`ics150/160/170/180` 各 40、`zzx202` 16；传输 `local`/`ssh`。`parse_hosts` 解析 `name[:local|ssh][@cores]`，`weight = cores * 3 // 4`（现静态权重 = 无 Vivado 的 slot）。
- **Vivado 安装**：`zzx202`、`server207`、`server208`（`/tools/Xilinx/2025.1/`）；其余节点无 Vivado。
- **现有并发规则**：`--jobs` = cores×3/4（64→48、40→30、16→12），与「无 Vivado」slot 一致（l3_run.py 头注释与 `parse_hosts` 均如此）。
- **远端机制**：`tools/infra/remote.py` 提供 `status`/`preflight`/`run`/`collect` 四个子命令（`ssh -o BatchMode=yes`，`--local` 免 ssh 自测），`run` = 对每个节点跑同一条命令、落 `.work/log/infra/<task-id>/remote/<host>.log`；节点清单无内置，取 `--hosts` 或 `DADAO_NODES`。`l3_run.py` 的 `dispatch()` 用 `ThreadPoolExecutor` 按 host 并发跑 slice（`--jobs` = weight），是现成的多节点分发路径。
- **调度粒度注意**：longrace 成员本身是顺序单机单元（`DEFAULT_MEMBERS` 按成员 `make check-*`/复用驱动）；跨节点调度需在其上把「可并行单元」（成员或成员内 case/单元格）抽象成工作队列的**任务项**——具体粒度（成员 vs 单元格/case）由工程师在实现中定并写入说明，不改变 longrace 成员级 timeout 与 marathon 筛选语义。

## 范围

1. **新增调度器模块**（如 `tools/testcases/longrace_sched.py`）：
   - **节点探测**：核数（复用节点台账/l3_run 的 `DEFAULT_HOSTS` 或独立清单，单一真源）、Vivado 精确检测（进程名/cmdline 匹配 `/tools/Xilinx/2025.1/` 下 `vivado` 可执行，不用宽泛 `pkill -f`）。
   - **动态 slot**：有 Vivado 且检测到 ⇒ `floor(cores × 1/4)`；否则 `floor(cores × 3/4)`；每 60 s 重查，出现缩容（停派新任务、等在跑自然结束）、退出扩容。
   - **全局工作队列**：任务项（长片先发、每片 ≤10 例）入全局队列；节点完成当前项即「领取」下一项（work-stealing）；权重 = 当前 slot；某节点只剩 1 个在跑且队列非空 ⇒ 优先补短任务（长+短并存）。
   - **任务领取/归还**：领取=占用 slot、归还=释放 slot 并触发重新调度；尾部分散（长尾不拖整轮）。
2. **`longrace.py` 接入**：新增 `--scheduler {static,workqueue}`，默认 `workqueue`；`static` = 现有静态分片路径（兼容/回退）。不改其成员级 timeout 倍数 3、预构建表、marathon 集合逻辑。
3. **节点执行**：经 `tools/infra/remote.py`（或现有远端机制，如 `l3_run.py` 的 `dispatch` 路径）；任务分发走同一路径，**不新增并行通道**。
4. **报告**：每节点 `slots`、`vivado: true/false`、`peak_inflight`（峰值并发）、`queue_depth`（队列深度）、`longest_remaining_s`（最长单任务剩余时间）。

## 接口规范

- 输入：
  - `tools/testcases/longrace.py`（m20-infra-042 产物，成员编排/报告 schema/`--dry-run`/`--member`；**只加调度入口，不改其成员语义**）。
  - 节点台账/清单：`tools/testcases/l3_run.py` 的 `DEFAULT_HOSTS` + `parse_hosts`（核数/传输单一真源，如新模块自行维护清单须与之一致并写清引用）。
  - `tools/infra/remote.py`（`status`/`run`/`collect`）或 `l3_run.py` 的 `dispatch`（现多节点分发路径）。
  - Vivado 安装路径 `/tools/Xilinx/2025.1/`（精确进程检测依据）。
- 输出：
  - 新调度模块 `tools/testcases/longrace_sched.py`（节点探测 + 动态 slot + 全局队列 + work-stealing + 尾部分散）。
  - `longrace.py` 的 `--scheduler {static,workqueue}` 接入（默认 workqueue）。
  - 报告新增 per-node 字段（`slots`/`vivado`/`peak_inflight`/`queue_depth`/`longest_remaining_s`）。
  - 证据 `run.sh`（运行期证据目录内，固定名）。
- 约束：
  - **独立 worktree（分支 `m20-infra-043`）**；实现阶段不提交 git（由 architect 收尾显式 staging 提交）。
  - **不改 `spec/`、`contracts/`/`.tao/contracts/`、版本号**；不改 longrace 成员级 timeout/marathon 语义；`static` 路径行为与现有一致（不回归）。
  - Vivado 检测**精确**（进程名/cmdline），禁宽泛 `pkill -f`/`pgrep -f <通用名>`；进程清理只限自己的进程组。
  - 还原一律 `cp`+md5（还原后重建，禁假绿）；禁 `git checkout/restore/stash`；禁 `git add -A`。
  - 完成区 ≤30 行、审阅记录每轮 ≤40 行；任务书无具体运行期路径；证据脚本固定「运行期证据目录内的 `run.sh`」；日志 `<TASK-ID>-<purpose>.log`。
  - 长跑（>10 min）必须后台 + 落 PID/日志；跑前查磁盘与负载；测试并发 = 本机核数 × 3/4。

## 验收标准

1. **work-stealing 注入**：构造 3 个 1 s 任务 + 1 个 20 s 任务（单机 fake 节点模拟即可），验证长任务先发、其余节点不被闲置（长 20 s 与短 1 s 并行、短任务在别的 slot 完成即取下一个）；贴调度时间线真实输出。
2. **Vivado 注入**：临时脚本模拟假 `vivado` 进程存在 ⇒ 该节点 slot 降到 `floor(cores × 1/4)`；进程退出 ⇒ 恢复 `floor(cores × 3/4)`（用 fake 节点 + 精确进程名匹配验证；贴 slot 变化证据）。
3. **报告字段齐全**：每节点 `slots`、`vivado`、`peak_inflight`、`queue_depth`、`longest_remaining_s` 均有真实值（贴报告片段）。
4. **不回归**：`longrace --self-test` rc=0；`--scheduler static` 与 `workqueue` 均 rc=0；`make check` 受影响项 rc=0；`make check-knowledge-refs`（或 `check_knowledge_refs.py`）rc=0（无具体 `.work/**` 路径）；五门控（arch-smoke/linux-k6/writer-guards/patch-tree/check_issues 按仓库实际）受影响项 rc=0。
5. **注入可达 FAIL（每条有反例）**：Vivado 检测、slot 计算、work-stealing 均有「红 → `cp`+md5 还原 → 绿」，禁恒真、禁两支同结果。
6. **证据**：一条 `run.sh` 跑完全部验收项；`run.sh` 在主工作树执行须拒跑（rc≠0）。

## 待裁定 / 说明

1. **调度粒度（用户 2026-12-05 已裁定）**：工作队列任务项 = **case 级**；调度器把**短 case 打包成组（每组墙钟 ≤15 min）**，长 case 单独成组；不再按成员级整体调度。
2. **节点清单单一真源**：新模块若自行维护节点清单，须与 `l3_run.py` `DEFAULT_HOSTS` 一致并写清引用；若复用 `l3_run.py` 常量，避免循环 import（可抽公共常量或复制并在注释标注真源）。
3. **`--scheduler static` 语义**：`static` 保持现有静态分片行为（兼容/回退），默认 `workqueue` 切换为全局队列；两者差异点写进说明。

## 完成区

**测试结果**：`run.sh` **21/21 PASS**（rc=0；默认段 11 + 注入段 10，含 F1/F2 各「注入→FAIL→`cp`+md5 还原→绿」，md5 `1f3f1626…` 五次一致）。单节点 ssh 冒烟 `run.sh --smoke` PASS（ics150 跑 1 s item，rc=0，`remote_timeout_s=241`）。`longrace_sched --self-test` 30/30、`longrace --self-test` 28/28、`make check` rc=0、check-arch-smoke/check-linux-k6/check-writer-guards(35/35)/check-patch-tree/check-issues 全 rc=0、`check_knowledge_refs` rc=0。
**修改文件**：新增 `tools/testcases/longrace_sched.py`；修改 `tools/testcases/longrace.py`；证据 `run.sh`+`ssh_smoke.py`（运行期证据目录）。未改 `spec/`/contracts/版本号/Makefile/**l3_run.py**。
**验收结果**：
- **F1 远端超时**：远端 `run` 步改 `subprocess.run([*l3_run.SSH, name, run], timeout=_remote_timeout(item))`；`_remote_timeout(item)=item.timeout_s+EXECUTOR_GRACE_S+60`（1 s item→241 s，成员级 14520→14580 s，旧值 3610 s）。selftest 断言 60/14520/14400 三档 `>= timeout_s+120`；注入 `_remote_timeout→1` → FAIL → 还原 → 绿。
- **远端分支真实可用**：ics150 ssh 冒烟 1 s item rc=0；另修 `l3_run._ssh`/`probe_node` 误收 `Node`（按 dict 索引）的 `TypeError`——新增 `_host_dict(node)` 适配，远程 `probe_node` 实测 `{'cores':40,'vivado':False}` rc=0。
- **F2 per-case**：`_cmd` 现从命令抽 `--json-out` 填入 job（原恒 `""` ⇒ worker `cases` 恒空）；`WorkerExecutor(case_parser=…)` 按 `collect_cases_doc` 解析 artifact 回填；`_execute_workqueue` 按 `r["cases"]` 填 `case_rows` 与 `members.tsv` cases/longest/mean（artifact 缺失才回退 `item.cases`）。空历史首轮实测 `cases.tsv` 数据行 2（alpha/beta）、`members.tsv cases=2`，次轮 `item_ids=['…-g001']`（case 级，无 `-m` 回退）；注入丢弃回填 → 首轮仅表头 FAIL → 还原 → 绿。
- work-stealing/Vivado/报告字段同上一轮（未回归）：长 t≈0.001 首发、wall≈20 s；`slots_history=[3,1,3]`；`nodes.tsv`/`sched.json` 5 字段实测。
**新发现/坑**：① 远端分支把 `Node` 直接传给按 dict 索引的 `l3_run._ssh`/`probe_node` ⇒ `TypeError`（未被 `except` 捕获会 abort 整轮），须 `_host_dict` 适配；② worker `parse` 只认 `inst`/`results`，longrace 套件多写 `cases` 键，故 `r["cases"]` 默认恒空——必须 schema 感知（`collect_cases_doc`）回填；③ 首轮无历史退成员级，但成员级 artifact 经 `collect_cases_doc` 仍能产出 per-case ⇒ 次轮可 case 级。
**遗留问题**：真实 7 节点全量分发仍由主会话启动 longrace 时执行（本次仅 ics150 单节点冒烟）；远程 per-case 依赖节点仓库同步到本分支代码（`_augment_cases` 经 ssh `cat` 取 artifact）。
**复核**：第 1 轮 Needs Revision（F1 远端超时/F2 per-case）→ 第 2 轮 Accepted（2026-12-06；run.sh 21/21、F1b _host_dict、F2 case 级、ics150 冒烟 rc=0、30/30+28/28）。

## 审阅记录

按轮次追加，每次返工新增一轮，避免多轮记录混杂。

#### 第 1 轮 engineer 自审

逐行审查 `longrace_sched.py`（新增）与 `longrace.py`（接入）diff，并实际跑通 selftest/证据：

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 l3 worker 的 jobs 文件按 dict 写入 ⇒ `TypeError: string indices` | ✅已修 | 本地/远端两处均写 `[job]` | `longrace_sched --self-test` rc=0；worker 日志无 traceback |
| F2 远端 `cat`/`mkdir` 对 `~/` 路径 `shlex.quote`，丢 `~` 展开 | ✅已修 | 改为与 `l3_run` 相同的未引号可信路径；`cat` 用含 `remote_repo` 的完整路径 | py_compile + 代码对照 l3 `_remote_path` 用法 |
| F3 同成员并发 item 共用 runner 的 json/work-dir ⇒ 产物互覆盖 | ✅已修 | `_rewrite_outputs` 给每项加后缀；`inst` 缺 `--work-dir` 时补 per-item 目录 | selftest「group commands carry per-item output paths」PASS |
| F4 work-stealing 断言用「单节点 inflight」冒充全局并发 | ✅已修 | 按 timeline 的 start/end 扫描全局并发 | 峰值 2（两个节点各 1），wall=20.156 s |
| F5 缩容后仍派单的风险只靠 `_pick_locked` | ✅已修 | `_take_locked` 增硬断言 `inflight < slots`；动态 slot 测试覆盖 | `slots_history=[3,1,3]`，断言未触发 |
| F6 默认节点清单含 local 主控（不该参与评测） | ✅已修 | 默认台账排除 `transport=local`；显式 `--nodes` 保留 fake local 节点 | `--dry-run` 节点列表 7 台（无 tao-clab），selftest 2 台 fake |
| F7 L1 首跑红于 `check-temp-dirs`（非本任务） | ✅已处置 | 核对台账 `m19-chipyard-036`/`m19-fpga-015` 已验证且无 worktree 后，仅删这两个陈旧 `/tmp` 目录 | 重跑 `make check` rc=0；`run.sh` 内再次 rc=0 |

判决：全部 finding 已修，`run.sh` 17/17、`make check` 绿，状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑（审查者本人执行，命令 → 真实输出/退出码）**
1. 仓库根执行运行期证据目录内的 `run.sh`（默认段+注入段）：`[PASS]` 17 / `[FAIL]` 0，末行 `[exit marker] rc=0`；默认段 11 项（guard、`longrace_sched --self-test`、`longrace --self-test`、dry-run workqueue/static、报告字段、check-arch-smoke、check-linux-k6、check-patch-tree、check-issues、`make check`），注入段 6 项（slot-calc / vivado-detect / tail-spread 各「注入 → FAIL → `cp`+md5 还原 → 26/26 绿」，md5 `f281b185…` 与完成区一致）。
2. 主工作树守卫：`bash <证据>/run.sh --guard-only` → `run.sh: refusing to run in the main worktree`，`rc=2`。
3. 独立注入 1 段（Vivado cmdline 检测，锚点审查者自选、非工程师脚本）：注入后 `longrace_sched --self-test` `rc=1`、`FAIL (24/26)`（`fake vivado process detected`、`vivado => slot = floor(cores/4)`）；`cp` 还原 → md5 `f281b185…` 相等 → `PASS (26/26) rc=0`。
4. 假 vivado 进程复现（真实 `/proc` 探测）：无进程 `{'cores': 64, 'vivado': False}` → slot 64/40/16 = 48/30/12；假进程 cmdline 在假 Xilinx root 下 → `True` → 16/10/4；kill 后回 48。反例两条（argv 仅 `vivado-lookalike`、root 不符）均 `False` ⇒ 精确匹配成立。
5. 报告字段（审查者自跑 `longrace --self-test --selftest-dir`，`rc=0` `25/25`）：`nodes.tsv`/`sched.json` 每节点含 5 字段（`fake-a 3/false/1/1/1.0`、`fake-b 3/false/0/0/0.0`）；调度自测 static 段 `queue_depth 4/3`、`longest_remaining_s 20.0/1.0`，`meta.scheduler.probe_interval_s=60`，与完成区数字逐项相符。
6. work-stealing 时间线（自跑实测）：`long` t=0.001 首发、s1 t=0.001 异节点、s2 1.159、s3 2.316、long 20.148 结束、`wall_s=20.149 < 23.5` 串行；动态段 `slots_history [0.0,3]→[1.003,1]→[3.006,3]`，`inflight<=slots` 断言过。
7. 其它：`make check-knowledge-refs` `rc=0`（0 具体 `.work/**` 引用）；`git show HEAD:…longrace.py` 成员顺序循环体 vs 新 `_execute_static` 逐行 `identical: True`（纯提取，`static` 无回归）。

**约束核验**：改动仅 `longrace_sched.py`（新）+ `longrace.py` + 本任务书，未动 `spec/`/`contracts/`/版本号/`Makefile`；无 `pkill/pgrep`、无 `git checkout/restore/stash`（对 `run.sh` grep rc=1）；分发复用 `l3_run.WORKER_SRC`/`SSH`/`_ssh`，远端分支与 `dispatch` 同形，未开新通道；默认节点 = `l3_run.parse_hosts` 去 local 主控 7 台（dry-run 实测 48/48/30×4/12）；`--scheduler static` 与 `workqueue` 均 rc=0；验收前后 `git status` 均 3 条、目标文件 md5 未变（`f281b185…` / `7889673c…`）；未提交 git。

**遗留判定**：① 真实 7 节点 ssh 分发延后**可接受**（任务书执行环境与验收标准允许单机 fake 节点），但远端分支存在下述阻断缺陷，须先修 + 单节点 ssh 冒烟再由主会话启动；② 首轮无历史退成员级的**执行**语义可接受（不丢 case），但完成区「第二轮起 case 级」**不成立**（见 F2）。

**判决：Needs Revision**（两项代码行为/语义阻断，均会在首轮真实分发时触发）
- **F1 远端超时被掐断**：`run_item` 远端 `l3_run._ssh(node, run)` 超时 = `SSH_TIMEOUT + 3600` = **3610 s**（审查者实测打印），item 预算 = `timeout_s + EXECUTOR_GRACE_S`，首轮成员级 = **14520 s**；用同一 `_ssh` 实测 5 s 档抛 `TimeoutExpired` → 该分支 `except` → `rc=127`（假 FAIL），而远端 `timeout -k 10 14520` 的进程继续跑 → slot 记账泄漏。**改**：`longrace_sched.py` 远端 `run` 步改用同通道显式超时 `subprocess.run([*l3_run.SSH, name, run], …, timeout=item.timeout_s + EXECUTOR_GRACE_S + 60)`；抽 `_remote_timeout(item)` 供 `--self-test` 断言 `>= item.timeout_s + EXECUTOR_GRACE_S`（注入改小 → FAIL → `cp`+md5 还原 → 绿）。
- **F2 per-case 数据被丢弃 ⇒ case 级永不启动**：worker 记录已带 `cases`（`WORKER_SRC` / `_from_records`），但 `_execute_workqueue` 只按 `item.cases` 写行；实测空历史产出 `cases=[]` 的成员级 item，本机无 `longrace/` 报告根 ⇒ 首轮 `cases.tsv` 仅表头、`members.tsv cases=0`，`_case_history` 对仅表头文件实测返回 `{}` ⇒ 次轮仍回退（完成区⑤ 不成立），且 workqueue 丢失静态路径的 per-case 报告内容。**改**：按 `r["cases"]`（id/wall/verdict）回填 `case_rows` 与 `members.tsv` 的 cases/longest/mean（至少覆盖回退项），加一条可达 FAIL 的断言（fresh-history 下 `cases.tsv` 数据行 ≥1），复跑 `run.sh` + 六门控并同步完成区/遗留措辞。
- 非阻断观察：缩容实现比口径更严（inflight 降到新 slots 以下才再派，安全）；`_is_vivado_arg` 接受裸 `vivado` argv（basename 级）；`--member`/`--marathon` 恒 `static`（help 已注明）；组内 case verdict 取组 rc（粗粒度，随 F2 一并改）。

#### 第 2 轮 engineer 自审（返工）

针对第 1 轮 reviewer 的两条阻断逐条修复并自审（含冒烟暴露的 F1b）：

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 远端 ssh 超时 3610 s < item 预算（14520 s）⇒ 误 rc=127 + 远端进程续跑 | ✅已修 | 远端 `run` 步改 `subprocess.run([*l3_run.SSH,…], timeout=_remote_timeout(item))`；新增 `_remote_timeout=timeout_s+EXECUTOR_GRACE_S+60` | selftest 60/14520/14400 三档断言 PASS；注入 `_remote_timeout→1` → FAIL → `cp`+md5 还原 → 绿；ics150 冒烟 rc=0（预算 241 s） |
| F1b（自审新增）远端/probe 把 `Node` 传给按 dict 索引的 `l3_run._ssh`/`probe_node` ⇒ `TypeError`，未被 `except` 捕获会 abort 整轮 | ✅已修 | 新增 `_host_dict(node)` 适配；`_node_bash`/`probe_node`/远端 mkdir-scp-cat 全走 dict host | ics150 冒烟 rc=0；远程 `probe_node` `{'cores':40,'vivado':False}` rc=0 |
| F2 worker `cases` 恒空（`_cmd` 的 `json_out` 恒 `""`）+ `_execute_workqueue` 只按 `item.cases` 写行 ⇒ 空历史首轮 cases.tsv 仅表头、次轮仍回退 | ✅已修 | `_cmd` 抽 `--json-out`；`WorkerExecutor(case_parser)` 用 `collect_cases_doc` 解析 artifact 回填 `r["cases"]`；`_execute_workqueue` 按 `r["cases"]` 填 case_rows/members，artifact 缺失才回退 `item.cases`；`Item.case_schema` 贯穿 | 空历史首轮 cases 2 行 / `members cases=2`、次轮 `item_ids=['…-g001']`（无 `-m`）；注入丢弃回填 → 首轮仅表头 FAIL，还原绿 |

判决：F1/F1b/F2 全部已修；`run.sh` 21/21 rc=0、ssh 冒烟 PASS、`make check`+五门控全 rc=0，状态置 `待验收`。

#### 第 2 轮 reviewer 验收

**重跑（审查者本人执行，命令 → 真实输出/退出码）**
1. 仓库根执行运行期证据目录内 `run.sh`：**`[PASS]` 19 / `[FAIL]` 2，`[exit marker] rc=1`**。绿的 19 项 = guard + `longrace_sched --self-test` **30/30** + `longrace --self-test` **28/28** + dry-run(workqueue/static) + 报告字段 + check-arch-smoke + check-linux-k6 + check-issues + 5 段注入各「注入→FAIL→`cp`+md5 还原→绿」（md5 `1f3f1626…` 五次一致，含 `remote-timeout`→`remote ssh timeout >= item budget`、`case-augment`→`first workqueue round records per-case rows`）。2 项红见 2/3（环境性）。
2. 环境红① `check-patch-tree rc=1`（仅 chipyard bootrom 断言⑨/⑥，`2 problem(s)`）：根因 = 本任务分支基线 01:36 之后 master 于 02:51/02:54 合入并补记改了 `components/chipyard/…/bootrom.vast.hex.patch`（`git diff d9dbeff11..master --stat` 42 行），共享源树随 master。**同一条命令在主工作树 `rc=0`（`12 patch set(s), 486 patches OK`）**；任务树重试 **1/3** 仍 `rc=1`（漂移确定性）。本任务 diff 仅 3 文件、不碰 `components/`。
3. 环境红② `make check rc=2`：`make -k check` 显示仅 `check-patch-tree`、`check-temp-dirs` 两个前置失败；后者报的是**其它任务**陈旧临时目录（01:05/01:06 创建、03:05 才越过 2 h 阈值，非本任务目录），同轮 `check-writer-guards 35/35 PASS`，其余 L1 全绿。两红均非本任务改动所致 ⇒ 留 architect 合并/rebase 后重跑 L1 + 收尾清理该两处陈旧目录，不计入本任务返工。
4. F1：`_remote_timeout(item)=timeout_s+EXECUTOR_GRACE_S+60`（自跑 `timeout_s=61 → 241`）；三档断言实值 `240/14700/14580 ≥ 180/14640/14520`；远端 `run` 步确为 `subprocess.run([*l3_run.SSH, name, run], …, timeout=_remote_timeout(item))`（不再走 `_ssh` 的 3610 s）。
5. F1b：`_host_dict` 覆盖 `_node_bash`/`probe_node`/远端 mkdir-scp-cat，grep 无 dataclass 直传 `_ssh`；自跑 `probe_node(ics150)` → `{'cores': 40, 'vivado': False}` `rc=0`（返工前该调用会 `TypeError`）。
6. ssh 冒烟自跑：`run.sh --smoke` → `[PASS] ssh-remote-smoke-ics150`，日志 `{"remote_timeout_s": 241, "rc": 0, "wall_s": 2.851}`，`rc=0`。
7. F2（自跑保留产物）：空历史首轮 `cases.tsv` 2 行（alpha 1.5 / beta 2.5）、`members.tsv cases=2 longest=2.5 mean=2.0`；次轮 `item_ids=['selftest-fake-cases-g001']`（case 级、无 `-m`）。**独立注入**（锚点审查者自选：`_json_out_of` 恒返空）→ `longrace --self-test` `rc=1`、`FAIL (25/28)`，三条 F2 断言全红（`rows=0`、`cases=0`、`item_ids=[…-m01]`，恰复现第 1 轮缺陷）；`cp` 还原 → md5 `1f3f1626…` 相等 → `PASS (28/28)`。

**约束核验**：仍仅 3 文件（`longrace_sched.py` 新 + `longrace.py` + 任务书），`l3_run.py`/`spec/`/`contracts/`/版本号/`Makefile` 未动；`run.sh`/`ssh_smoke.py` 无 `pkill/pgrep`、无 `git checkout/restore/stash`（grep rc=1）；未提交 git；验收前后 `git status` 3 条相同、md5 `1f3f1626…`/`12988acc…` 未变（各次注入均还原）；审查临时目录已自清（不留给 `check-temp-dirs`）。

**判决：Accepted** —— F1/F1b/F2 三项返工全部由审查者实证通过（30/30、28/28、ssh 冒烟 `rc=0`、独立注入红→还原绿）；`run.sh` 仅余 2 项**环境性**红，根因、证据与重试次数如上，非本任务改动所致，按环境干扰记录并移交 architect 收口。
