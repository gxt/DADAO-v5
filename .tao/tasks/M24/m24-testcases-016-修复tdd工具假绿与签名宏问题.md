# m24-testcases-016: 修复 tdd 工具假绿与签名宏问题

**模块**：testcases
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（多 tdd 工具/签名宏文件）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单剩余明确应修项（第 7 节；证据含局部复现/核对/推理）：

1. **#57**：`tdd/tools/lib/guest_sh.c:482` 在 fork 前不刷新输出，且 `\$` 仍会展开；修复 fork 前刷新 stdout/缓冲与 `$` 转义语义（按 shell/guest_sh 现有约定）。
2. **#58**：`tdd/shared/asm/signature.inc:105` 签名宏 `br.nn` 应为 `br.n`，会误红；修正指令并检查受影响的签名数据/测试（如需 `make inst-signature-data`/`check-case-ledger` 重生成并核幂等）。
3. **#59**：`tdd/arch/run_arch.py:513-523`、`tdd/arch/common/platform.py:308` 报告写 cache-model 开启、实际关闭；核对参数传递路径，使报告与实际一致（或真正透传 flag，不静默）；按实际能实现的语义修复并留证。
4. **#60**：`tdd/ee-tiny/run_inst_tiny.py:309,478` 平台名拼错时静默少跑；改为 fail-closed 校验平台集合，未知平台报错非零（不静默跳过）。
5. **#61**：`tdd/tools/longrace.py:1589-1612` 空成员集也报 PASS；空成员集必须报错/非零（空扫描面不算成功），并加自测。

## 目标 / 范围

1. 逐项先写/跑能失败的测试/复现（guest_sh 用局部复现、signature 宏构造误红、run_arch 报告/参数核对、run_inst_tiny 未知平台、longrace 空成员自测）；确认后直接修改对应文件。
2. 验证各项修复与既有 CLI/报告格式/自测兼容；#58 同步生成物并保证幂等；跑相关测试与门控。
3. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：每项至少 1 路（共 ≥5 路）撤修复后对应测试红，还原回绿。
4. 门控：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make validate-vectors`/`check-inst-asm`（如 #58 影响）、`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；口径不明写「待裁定」。

## 约束

- 允许改：`tdd/tools/lib/guest_sh.c`、`tdd/shared/asm/signature.inc`、`tdd/arch/run_arch.py`、`tdd/arch/common/platform.py`、`tdd/ee-tiny/run_inst_tiny.py`、`tdd/tools/longrace.py`、受影响生成物（`tdd/data/inst-signature/*`/`tdd/case-ledger.tsv` 如需要）、必要测试/本任务书；不改 spec/contracts/组件补丁；不 commit/push；临时目录按 `AGENTS.md` §8。
- 注释遵循 `AGENTS.md` §9；不干扰当前 longrace/并行任务；只清自己的 PID/进程组与隔离测试目录。

## 完成区

**测试结果**：5 项均先复现后修并验收通过——#57 guest_sh 编译 rc=0、`\$HOME`/`"\$HOME"` 输出 `$HOME`、fork 前后输出顺序 `first/second/third`；#58 汇编展开分支为 `br.n`、`check_inst_sig.py --data-only` rc=0 且 `--write` 幂等、`check-inst-asm` 275/275；#59 `run_arch --case arch-umon-011 --platforms qemu --cache-model on` PASS 且 run.json 命令含 `--cache-model on`，`arch-cache-004` 覆盖为 `off`，探针断言 ctx 与报告一致；#60 未知/空 `--platforms` rc=2、合法 `qemu` rc=0；#61 `longrace --self-test` 53/53（含空成员/空选择两项）。运行期证据目录内的 `run.sh` 默认 26 项 rc=0（check-inst-asm 并发 writer 活跃时显式 SKIP，空闲时含 2 项正例检查共 28 项）、注入 31 项 rc=0（独立 phase 目录，`cp`+md5 还原，覆盖 #57a/#57b/#58/#59/#60/#61）。
**修改文件**：`tdd/tools/lib/guest_sh.c`、`tdd/shared/asm/signature.inc`、`tdd/arch/run_arch.py`、`tdd/arch/common/platform.py`、`tdd/ee-tiny/run_inst_tiny.py`、`tdd/tools/longrace.py`、`tdd/data/inst-signature/inputs.sha256`、本任务书。
**验收结果**：门控直接跑：`check_knowledge_refs` rc=0、`check_dirs --strict-worktrees` rc=0、`check_manifests_guard` rc=0、`check_task_number_refs --check` rc=0、`check_milestone_residue --check` rc=0、`validate-vectors` rc=0（275 载体）、`check_case_ledger` rc=0、`check-inst-asm` rc=0（275/275 镜像、654 例）、`check_issues` rc=0、`python3 -m compileall sdd/flow` rc=0；`make check` 等价 68 项 prerequisites 直接跑：4 处既有/环境红逐行归因——`check-isa-coverage`（llvm-isa-backend-matrix tsv/md 2 项，与 merge-base 归档重跑输出仅路径不同）、`check-cfx-aliases`（line 96 spec 465/464，与归档重跑逐字节相同）、`check-run-artifacts`（最新复跑 3 条 A3 均为并行会话 m24-infra-020 的非法日志名，无本任务；首次跑另含 m24-gem5-010 3 条）、`check-temp-dirs`（5 条均为其它任务陈旧临时目录，无本任务）；`check-private-dirs` rc=0。
**新发现/坑**：并发 `gate.lock` 被其它会话的 `flock make check` 嵌套持锁死锁，`make check/check-inst-asm` 等待 3.5 min 后按事实记录（`GATE_LOCK_FAILFAST=1` retry rc=75），改为直接跑等价命令并留证；`run_arch` 原先 ctx 缺 `cache_model` 且 `platform.py` 把 flag 关在旧门槛内，双重静默导致报告 on/实际 driver 默认 off；`longrace` 空 manifest 若 `marathon_rows` 非空（全量进 marathon 的既有自测）仍保留 PASS 语义，仅空扫描面 fail-closed。
**遗留问题**：上述 4 处既有/环境红非本任务引入（2 处基线红、2 处并行任务产物）；待其它会话释放 `gate.lock` 后由收尾统一复跑 `make check`。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 证据脚本自反注：#57a/#57b 改回旧语义引发 md5 变化但单行 revert 对 HEAD 的 `git diff` 可能为空，且 #58 原样 revert 会命中空注入判据 | ✅已修 | #58 注入保留 `br.nn` 并附 `(inject)` 标记；#59 注入改为撤 `platform.py` 转发门槛（docstring 改动仍留 diff），每路均断言 md5 变化 + `git diff --name-only` 非空 | 注入阶段 `inject #58/#59 changed ... git diff non-empty` 全 PASS，还原 md5 相等且回绿 |
| F2 注入 #59 断言 grep 未匹配日志的 `[FAIL]` 前缀，导致同轮误报 | ✅已修 | 断言改为 `grep "\[FAIL\] platform.fwd_global_default"` | 注入重跑 31/31 PASS（`inject #59 hits platform forwarding assertion`） |
| F3 #59 需确认所有 driver 接受 `--cache-model`，不能引入 CLI 回归 | ✅已核对 | 逐一 grep 全部 `kind: driver` 入口及 wrapper 载体；确认均声明 `--cache-model`；仅把转发从旧门槛中拆出，保留 `--cfx-access/--bootrom` 原门槛不变 | 实跑 `arch-umon-011`（on）与 `arch-cache-004`（覆盖 off）均 PASS；`run_arch --self-test` rc=0 |
| F4 #61 空成员判据可能误伤既有「全量入 marathon」自测 | ✅已核实 | 判据限定为 `not manifest_rows and not marathon_rows`；新增空 members 与空 run_keys 两条自测，既有 marathon 注入用例保持 PASS | `longrace --self-test` 53/53 PASS；注入 `empty_surface=False` 后自测 rc=1 且还原回绿 |
| F5 证据脚本未覆盖 #58 影响的 `check-inst-asm` | ✅已补 | default phase 增加直接 `run_inst_tiny --books-root tdd/inst --platforms qemu`（jobs=核数×3/4）及正例计数解析 | default phase 新增 check-inst-asm rc=0、正例计数校验 PASS（275/275） |

### 第 1 轮 architect 提交与文件集审核

- 档位：`WIP:`（reviewer 尚未验收，状态 `待验收`）。
- 文件集对账：`git status --porcelain -uall` = 8 个 `M`（7 engineer 文件 + 本任务书），无未跟踪/删除项；与完成区「修改文件」逐项一致；`git diff --name-only` 无 spec/contracts/组件补丁/hdl 越界。
- 受管清单：`tdd/.manifests.toml` 覆盖 `ee-tiny` 子树 13 文件；本次纯内容修改、无增删改名，`check_manifests_guard.py` rc=0（PASS，sha256 全符）。`inputs.sha256` 为 #58 重生成产物，不在清单 subtree 登记范围内，无需改清单。
- 首个提交：`1b9023fd3e6bd8cfe159552720f06a2eb0562b1c`（WIP: m24-testcases-016 修复 tdd 工具假绿与签名宏问题，7 文件，65+/15-）。
- 本记录提交：WIP: m24-testcases-016 审核记录。

### 第 1 轮 reviewer 验收

- 分析文件：`tdd/tools/lib/guest_sh.c`、`tdd/shared/asm/signature.inc`、`tdd/arch/run_arch.py`、`tdd/arch/common/platform.py`、`tdd/ee-tiny/run_inst_tiny.py`、`tdd/tools/longrace.py`、`tdd/data/inst-signature/inputs.sha256`、本任务书、运行期证据目录内的 `run.sh`。
- 变更集：`BASE=4b6f8b4b8ffc1504bf7aab4310d39ac9fbd37a23`；`$BASE..HEAD` 恰 8 文件（7 engineer 文件 + 本任务书），与完成区「修改文件」逐项一致；`git status --porcelain -uall` → 0 行；8 文件 md5 与 `git show HEAD:<f>` 全等（`guest_sh.c` 71010a60d05e851274f246ef2c3eaa6a、`inputs.sha256` 46bc2bc5f81703dea53eb92420a4ea04）。
- 提交号：`1b9023fd3e6bd8cfe159552720f06a2eb0562b1c`、`14d722a318ca002583cee483110f994823f44a8f` 经 `git cat-file -t` 均为 commit；分支 HEAD=后者。
- 证据脚本审核：`run.sh` 根判据用 `git rev-parse --show-toplevel` 与主树比较，主工作树执行 `default` → rc=2（`refusing to run in the main worktree`）；注入用独立 `phase-inject` 目录，`cp`+md5 备份还原并设 EXIT trap 兜底；各断言均有可达 FAIL 路径。
- 亲自重跑（任务 worktree 内）：
  - 仓库根执行运行期证据目录内的 `run.sh default` → rc=0（28 checks）：`#57 guest_sh flush+escape`、`#58 SIG_DUMP fallback branch br.n`、`inputs.sha256 idempotent`（46bc2bc5f81703dea53eb92420a4ea04）、`#59` 探针与 `arch-umon-011`(on)/`arch-cache-004`(override off) 实跑、`#60` 未知/空平台 rc=2、`#61` self-test 均 PASS；`check-inst-asm` 全量未 SKIP（`run_asm_suite: 275/275 镜像通过（275 个 id；链例 + 故障链 654 例）`）；变更集精确 7+1；主树拒绝 rc=2。
  - 仓库根执行运行期证据目录内的 `run.sh inject` → rc=0（31 checks）：#57a/#57b/#58/#59/#60/#61 六路均「注入→FAIL→`cp` 还原 md5 相等→回绿」。
  - `python3 sdd/flow/check_knowledge_refs.py` → rc=0；`check_manifests_guard.py` → rc=0（PASS，sha256 全符）；`check_task_number_refs.py --check` → rc=0；`check_milestone_residue.py --check` → rc=0；`make validate-vectors` → rc=0（275 载体）。
- 独立反例注入（reviewer 自定，非 engineer 六路）：仅改 `guest_sh.c` 双引号分支一处 `word_append(&w, s + 1, 1, 0)` → `word_append(&w, s + 1, 1, 1)`（备份 md5 71010a60d05e851274f246ef2c3eaa6a）→ `run.sh default` → rc=1（`[FAIL] #57 guest_sh flush+escape: expected=0 actual=1`、`FAIL double-quote \$ => [/orig]`）→ `cp` 还原 md5 相等 → 重跑 rc=0（28 checks）。
- `make check` 关联门控复核：`check-run-artifacts` → rc=0（PASS，11852 新文件 0 illegal，完成区所记并行会话 A3 本轮未复现）；`check-private-dirs` → rc=0；`check-isa-coverage` → rc=2（2 项 FAIL 均落在 `toolchain/tools/llvm/llvm-isa-backend-matrix.{tsv,md}` 与真源重派生的行号/计数差，不在本任务 8 文件内）；`check-cfx-aliases` → rc=2（line 96 spec 465/464 失配，spec 侧）；`check-temp-dirs` → rc=2（5 个陈旧临时目录均为其它任务）。以上非本任务引入，属基线/环境红。
- 约束核验：仅改允许文件；无 spec/contracts/组件补丁/hdl 越界；新增注释仅「empty member set 必须失败」事实 1 条，无任务号/日期/辩解句；无运行期/宿主路径；受管清单门控绿。
- 非阻断观察：① `guest_sh.c` 尾随反斜杠（`echo a\`）在基线即存在无限循环，非本任务引入；② `master` 已推进到 `020cff807ce98b8ba5ef45ec93d05e03c0b3156c`（`git merge-base --is-ancestor master HEAD` → rc=1），合并前需 architect rebase，属收尾事项。
- **判决：Accepted**（无阻断 finding；快检查、长跑证据输入绑定/抽样/独立注入均亲自核过）。主会话可置任务状态 `已验证`。

### 交叉复核（architect · /complete 步骤 2.5）

- 结论：**复核通过，维持 reviewer Accepted**；未发现遗漏验收项或约束违反，判决不过严也不过松。
- 变更集：`git diff master...HEAD --name-status` = 8 文件全 `M`（7 code/data + 本任务书），无增删改名，与完成区「修改文件」逐项一致；全部落在约束允许清单内，无 spec/contracts/组件补丁/hdl 越界。
- 提交号：`1b9023fd3e6bd8cfe159552720f06a2eb0562b1c`、`14d722a318ca002583cee483110f994823f44a8f`、`4b6f8b4b8ffc1504bf7aab4310d39ac9fbd37a23` 经 `git cat-file -t` 均 commit；分支 HEAD=14d722a31，`merge-base(master,HEAD)`=4b6f8b4b8。
- 逐项逻辑复核：#57 双引号 `\$`/`\"`/`\\` 以 expand=0 追加、裸 `\\X` 改 expand=0，`\$HOME`→字面 `$HOME`，`fflush(NULL)` 前置 fork；#58 `br.nn`→`br.n`（句柄为负=无效⇒回退，原 br.nn=非负⇒误回退），`sha256sum signature.inc`=`5697ff0b...e2754e3` 与 `inputs.sha256` 该行全等（幂等），数据文件 `br.nn_riii_rd` 为合法独立指令、与签名宏无关；#59 ctx 补 `cache_model=args.cache_model`，platform.py 把 `--cache-model` 拆出旧门槛恒透传，报告行 542 与 ctx 同源；#60 `PLATFORMS` + main 处空/未知 rc=2，`cfg["platforms"]=plats` 已校验；#61 `empty_surface=not manifest_rows and not (marathon_rows or [])`，两条自测（空 members / 空 run_keys）经 `_execute_static` 过滤逻辑核实均触发，marathon 全量既有用例不被误伤。
- 纪律核验：版本未升；完成区 5 行、审阅记录每轮 ≤40 行；无运行期/宿主路径（均「运行期证据目录内的 run.sh」措辞）；注释仅事实（`# 4b) empty member set…` 与 platform.py docstring 契约）；代码/注释无任务号。
- 非阻断观察处置：① 尾随反斜杠（`echo a\`）无限循环基线即存在——`if (c=='\\' && s[1])` 守卫下尾随 `\`（s[1]==NUL）落入通用词循环、`*s=='\\'` 即 break 不前进，非本任务引入，记后续（不立任务）；② master=020cff807、分支需 rebase，属 /complete 收尾事项（主会话处理）。
- 本次提交：`m24-testcases-016: 审阅记录（reviewer Accepted + 交叉复核）`，仅本任务书，显式 staging。
