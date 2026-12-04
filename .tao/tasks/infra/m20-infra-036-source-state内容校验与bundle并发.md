# m20-infra-036: source-state 内容校验与 bundle 并发修复

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-035`（节点实测；762/763 由其第 1 轮复核发现，本件基于该复核结论落地修复）
**可并行分片**：否（两处改动集中在 `tools/infra/check_patch_tree.py` + `tools/infra/sync_node_repo.sh` 两个脚本 + `nodes.md §3.4` + issue 台账；同一门控/同步脚本不可并行，且 `运行期 node-sync 目录` 的并发竞态恰是本件要修的）
**预估**：3–4 h（① source-state 内容断言约 1.5–2 h；③ bundle 并发修复 + 自测约 1 h；④ 文档 + 收尾 0.5 h）
**档位**：中改（复核 ≤40 min）
**状态**：待验收
**执行环境**：本地（主控机；改 `tools/infra/` 两个脚本 + 文档；可达 FAIL 用私有树伪造，ics160 现状作真实反例佐证）

## 背景

`m20-infra-035` 第 1 轮复核（2026-12-04）发现两条 issue：

1. **ISS-m20-762（P2）**：`check_patch_tree.py --source-state <c>` 只验「worktree clean + commit count = base+1」（`source_state()` 仅返回 `(clean, count, porcelain)`），**不验内容**。真实实例：ics160 上 `--source-state qemu` 打印 `OK … count=1 clean=True`，但 `HEAD^{tree}` ≠ master 补丁集（66 vs 72 文件），缺 `include/semihosting/{common-semi.h,console.h}`、`linux-user/elfload.c`、`semihosting/{arm-compat-semi.c,console.c,syscalls.c}` 共 6 个 k0 退出路径文件——导致 `ISS-left-018` 的 99/0 证据取自缺补丁的二进制、无效。

2. **ISS-m20-763（P3）**：`sync_node_repo.sh` 多会话并发共用固定 `共享目录下的 master bundle（`<node-sync>/DADAO-v5-master.bundle`）`，实测 `rc=128 Refusing to create empty bundle`（一方在写/清空时另一方进）；调用方 `run.sh` 的「有据重试」转绿，掩盖竞态。

本件把 `--source-state` 从「只验状态」提升为「验状态 + 验内容」，并把节点同步的 bundle 竞态从「重试掩盖」改为「天然无竞态」，两条 issue 一并收口。

## 范围（逐条）

### 1. `--source-state` 增加内容一致性断言（核心）

复用 `check_patch_set` 现有 scratch-index 逻辑（断言 ⑥）：在 `run_source_state` 对每个组件（及其子模块 patch set）判完 `clean + count == expected` 之后，**再把补丁集应用到 base 的 scratch index**（`read-tree base` → `apply --cached`，与断言 ⑥ 同一套 `GIT_INDEX_FILE` 临时 index），逐路径比对 scratch index blob 与源树工作树文件内容：

- 对每个 `target_path`：`git cat-file -p :<target>` 与 `source/<target>` 工作树文件**逐字节比对**，不一致即 FAIL（点名路径）。
- 判定口径与断言 ⑥ 一致：`idx_content != work_content` ⇒ problem；文件在 index 有、worktree 缺 ⇒ problem（顺带覆盖「缺 6 文件」这种真实反例）。
- 空 patch set（合法 base+0）沿用 `check_patch_set` 的「空集跳过 ④⑥」逻辑，不额外比对。
- **性能可接受**：给出全仓 12 组件（12 patch set / 480 patches）跑 `--source-state` 的前后 wall time 与增量（复用断言 ⑥ 的 O(受影响字节) 计数，目标增量 <5 s 量级；`time` 包裹、证据入 `run.sh`）。

### 2. 可达 FAIL（伪造「base+1 但缺文件」⇒ 必须红）

在私有源树伪造「HEAD = base+1、clean、但内容缺文件」：

- 用 `tools/infra/private_source.sh <c> <task-id>` 建私有树，`replay_source.sh` 到 base+1 后，把某组件补丁集的若干 `target_path` 从源树删掉（或改内容），并以 commit 落地使 `git status` clean、`count=1`，使旧 `--source-state` 打印 OK、新断言**必须红**（点名缺失/不一致路径）。
- **真实反例**：ics160 上 qemu 源树现状即「base+1 缺 6 文件」，若可访问则实测 `--source-state qemu` 应由旧 OK 变红作端到端佐证；若 ics160 已被 `m20-infra-035` 重置，则以上述私有树伪造为准并记明。
- 还原：`cp` + md5 对账还原源树 → `--source-state` 回绿。

### 3. `sync_node_repo.sh` bundle 并发修复 + 两会话并发自测

- 把固定 `BUNDLE="$BUNDLE_DIR/DADAO-v5-master.bundle"` 改为**带唯一后缀**（`$$` PID + 时间戳，或 `mktemp` 先写临时文件再原子 `mv` 到唯一名），使两会话并发互不覆盖、不再触发 `Refusing to create empty bundle`。
- scp 远端文件名随本机 bundle 名派生（或 scp 后远端用固定名）；远端 `git fetch <bundle> master` 行随远端文件名同步（本机 bundle 名唯一；若改远端名须同步改远端 fetch 行）。
- **并发自测**：两会话（两个 `sync_node_repo.sh` 进程）同时跑同一 host，均 rc=0、各自 bundle 落盘且 md5 一致（同一 master HEAD）；贴两次并发实测输出与 rc。
- **可达 FAIL**：修前用固定名并发必现 `rc=128`（或至少其一非零），修后两会话都 0（贴两轮对比输出）。

### 4. 文档

`nodes.md §3.4` 补两点：① `--source-state` 语义更新（现在验「clean + base+1 + 内容一致」，不再只是状态）；② `make fetch` 前置（`--source-state`/`apply_series` 依赖已 fetch 的源树）。`check_patch_tree.py` 顶部 docstring 的 `--source-state` 说明同步更新；`sync_node_repo.sh` 顶部注释同步说明 bundle 唯一命名。

### 5. 不动项

不改 `apply/export` 语义（`make_patch.py`/`apply_series.py` 不碰）；不改其它门控；不改 `spec/`、`.tao/contracts/`；不升任何版本号。

## 接口规范

- 输入：`tools/infra/check_patch_tree.py`、`tools/infra/sync_node_repo.sh`、`.tao/knowledge/nodes.md`、issue 台账 `.tao/knowledge/issues-m20.yaml`（762/763）；主控机当前 master HEAD（含 762/763 登记提交）。
- 输出：`--source-state` 内容断言 + 可达 FAIL 红/绿证据；bundle 并发自测两会话 rc=0；文档更新；`run.sh` 证据脚本。
- 约束：
  - 独立 worktree（分支 `m20-infra-036`）；私有源树伪造用 `private_source.sh`，不写共享源树/安装根。
  - 不提交 git（engineer/reviewer 不提交；提交由 architect 收尾显式 staging）。
  - 证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、审阅记录每轮 ≤40 行、无具体运行期路径（`.work/**` 一律 FAIL）。
  - 日志命名 `<TASK-ID>-<purpose>.log`（如 `m20-infra-036-source-state-red.log`、`m20-infra-036-bundle-concurrent.log`）。
  - 可达 FAIL 不得靠「重试转绿」掩盖（763 的坑恰是重试掩盖竞态）。

## 验收标准

1. `make check-patch-tree`（= `python3 tools/infra/check_patch_tree.py`）master 基线**全绿**：12 patch set / 480 patches OK、0 problem——内容断言不引入任何假红。
2. `--source-state` 正例：全仓 12 组件（含子模块）`--source-state` 全部 OK 且逐路径内容一致（贴 rc 与前后 wall time 及增量）。
3. `--source-state` 反例：私有树伪造「base+1 缺文件」⇒ `--source-state <c>` **红**、点名缺失路径（贴 rc 与 problem 行）；`cp`+md5 还原 ⇒ 回绿；ics160 现状（若可用）作真实反例佐证。
4. 并发 bundle 自测：两会话同时 `sync_node_repo.sh <host>` 均 rc=0、bundle md5 一致；修前（固定名）并发必现 `rc=128`/其一非零，修后两会话都 0（贴两轮对比输出）。
5. `make check-tasks` 与 `python3 tools/infra/check_issues.py` rc=0。
6. 关闭 762/763：`status → closed`、`closed_in: M20`、`resolved_by: m20-infra-036`，并 `python3 tools/infra/check_issues.py --update` 同步 `manifests/issues-counts.lock.toml` 计数基线（open 数递减）。
7. `git diff` 逐行核对：仅 `tools/infra/check_patch_tree.py` + `tools/infra/sync_node_repo.sh` + `.tao/knowledge/nodes.md` + `.tao/knowledge/issues-m20.yaml` + `manifests/issues-counts.lock.toml` 改动；无 apply/export、无其它门控改动。

## 完成区

**测试结果**：证据 `run.sh` 29/29 PASS；`make check-patch-tree` rc=0（`12 patch set(s), 480 patches OK`）；`--source-state` 12/12 `OK content=OK`，wall 3.32–3.47 s（旧 1.12–1.13 s，增量 ≈2.2 s）；全量 check 6.69 s（旧 13.51 s）；`check_tasks`/`check_issues` rc=0。
**修改文件**：`tools/infra/check_patch_tree.py`、`tools/infra/sync_node_repo.sh`、`.tao/knowledge/nodes.md`、`.tao/knowledge/issues-m20.yaml`（762/763 closed）、`manifests/issues-counts.lock.toml`（--update：m20 open 0 / closed 152）；证据为运行期证据目录内的 `run.sh` 与日志（不入库）。
**验收结果**：
- 可达 FAIL：私有树伪造 `base+1` 缺 6 文件（common-semi.h/console.h/linux-user/elfload.c/arm-compat-semi.c/console.c/syscalls.c）⇒ 旧脚本 rc=0 打印 OK、新脚本 rc=1 点名 6 路径；改内容命中 `differs`；cp+md5/tree-hash 还原后回绿。
- bundle 并发：修前固定名并发第 1 轮 rc=(128,0)，`fatal: Unable to create …DADAO-v5-master.bundle.lock: File exists`；修后 6 轮×2 全部 rc=0、12 条 PASS、12 条节点 head=local master、无 `[fail]`。
- 正例/反例/回绿与耗时证据见运行期证据目录内的 `run.sh`；除本任务书外改动仅 5 文件（`run.sh` 改动集对账通过）。
**新发现/坑**：
- `git bundle` 字节非确定（同一 master 连续两次创建 md5 不同），md5 不能判「同一 HEAD」；用 `git bundle list-heads` + 节点 HEAD 判。
- 仅唯一 bundle 名仍会让两会话在节点 `index.lock` 上竞态（旧代码+唯一名实测第 3 轮失败），故节点 fetch/reset/replay 整段 `flock` 串行（等待，不重试）。
- 内容检查若逐路径起 `cat-file`，`--source-state` 约 10 s；改为一次 `ls-files -s -z` + 一次 `cat-file --batch` 后增量 ≈2.2 s。
- 期间 master 前进（m20-integ-014）且共享 qemu 源树被并发 replay，门控一度假红；replay 完成后回绿——单写者窗口内跑门控需重试确认。
- ics160 qemu 源树仍为旧补丁集（tree `119d5b2d`，自 09:19 未再 `--reset-components`）；真实反例的 6 文件形态已在私有树精确复现。
**第 1 轮返工处置**：阻断=完成区原第 80/84 行具体 `.work/**` 路径（`make check-knowledge-refs` rc=2）；修法=改为「运行期证据目录内 `run.sh`/日志」措辞；复验=`make check-knowledge-refs` rc=0、`check_issues` rc=0。
**遗留问题**：无（本任务范围）。提醒：节点 qemu 源树需按 `nodes.md §3.4` 做 `--reset-components` 后再用于评测。
**复核**：第 1 轮 Needs Revision（任务书路径）→ 第 2 轮 Accepted（2026-12-04；29/29、独立注入 return [] ⇒ 4 FAIL/还原绿、content 增量 2.2 s、bundle 6×2 全 0）

## 审阅记录

#### 第 1 轮 engineer 自审

- 审查范围：`check_patch_tree.py` 全部新增/改动函数、`sync_node_repo.sh` 全脚本、`nodes.md §3.4`、issue 台账与计数锁、`run.sh` 逐检查项。
- 逻辑：`content_consistency_problems` 与断言④⑥同源（read-tree→apply --check→apply --cached），`--source-state` 只在 `clean && count==expected` 后比对；空 patch set 仍跳过；缺失/内容不符均点名路径。`source_state_verdict` 返回值含 porcelain，避免二次 `git status`。
- 并发：本地 bundle 唯一名 + 退出删除；远端名由同一 basename 派生，`trap` 清理；`flock -w 1800` 覆盖 fetch/reset/clean 与组件重放（同一工作树单写者）。
- 证据脚本：根目录按 `git rev-parse --show-toplevel` 推导并拒绝主工作树；默认/注入/并发前/并发后各自独立 phase 目录；断言计数由 manifest 现场派生；注入用 `cp`+md5+tree-hash 还原，未用 `git checkout/restore/stash`。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 逐路径 `cat-file` 使 `--source-state` 增量约 10 s，超「<5 s 量级」 | ✅已修 | 改用一次 `ls-files -s -z` + 一次 `cat-file --batch` | 全量 `--source-state` 3.32–3.47 s（`m20-infra-036-perf.log`） |
| 仅本地 bundle 唯一名时，两 scp 仍可能写远端同名文件 | ✅已修 | 远端文件名由本机 basename 派生，fetch 后 `trap` 删除 | 6 轮×2 并发全 rc=0（`concurrent-post/`） |
| 唯一 bundle 名后两会话仍在节点 `index.lock` 竞态（实测 round3 rc=1） | ✅已修 | 节点侧整段 `flock` 串行化（等待，不重试） | 修后 6 轮×2 全 rc=0；修前对照 round1 rc=128 |
| 私有树停在旧补丁集时 `private_source.sh` 幂等拒绝，证据脚本不可重复 | ✅已修 | 证据脚本每次先删任务私有树再重建 | `private source ready` rc=0（末次 run.sh） |
| `usage()` 行号范围与新增头注释错位 | ✅已修 | `sed -n '2,32p'` | `--help` 输出完整、`bash -n` rc=0 |

判决：无未修 finding，证据 29/29，任务置「待验收」。

#### 第 1 轮 reviewer 验收

- **独立重跑（分支树，命令均在仓库根执行）**：
  - `make check-patch-tree` rc=0，`12 patch set(s), 480 patches OK`、0 problem；python3 全量 6.84 s（master 版 13.74 s）。
  - `--source-state` 12/12 `OK` + `content=OK`、rc=0、3.40 s；master 版同命令 1.20 s 且 0 处 `content=` ⇒ 增量 ≈2.2 s（<5 s）。
  - `make check-tasks` rc=0；`python3 tools/infra/check_issues.py` rc=0（3 open / 194 closed）；`--update` 后计数锁 m20 open 0 / closed 152，无额外文件改动。
  - 运行期证据目录内 `run.sh` 自跑 **29/29 PASS（rc=0）**：私有树缺 6 文件 ⇒ 新脚本 rc=1 点名 6 路径 + `content=FAIL`，`git show master:` 旧脚本同树 rc=0 打印 OK；改内容 ⇒ `differs`；`cp`+md5+tree-hash 还原回绿；修前固定名并发第 1 轮 rc=(0,128) `fatal … .lock: File exists`；修后 6 轮×2 全 rc=0、12 条 `head=b988e0901…`（= 本地 master）、0 条 `[fail]`。
  - 主工作树里执行同一 `run.sh` ⇒ `refusing to run in the main worktree` **rc=2**（ISS-left-019 判据成立）。
  - **独立注入**：把 `content_consistency_problems` 改为提前 `return []` ⇒ 同一脚本 25/29、4 项 FAIL（red rc / names 6 / content=FAIL / differs）；`cp`+md5 还原（`b9376724…` 两侧相等）⇒ 回绿 29/29。
- **约束核验**：`git diff --stat` 仅 6 项（5 文件 + 本任务书），无 apply/export、无其它门控、无 spec/contracts、无版本号；未提交 git；未用 checkout/restore/stash、未用 `pkill -f`；注入与并发各在独立 phase 目录。
- **issue 与文档**：762/763 `status: closed` / `closed_in: M20` / `resolved_by: m20-infra-036`；`nodes.md §3.4` 已写 `--source-state` 新语义 + `make fetch` 前置 + bundle 并发说明；「md5 不能判 bundle 同一 HEAD」与 ics160 qemu 源树仍旧补丁集（我实测节点 `HEAD^{tree}=119d5b2d…` ≠ 主控期望 `7267b836…`，需按 §3.4 重置）均已落任务书正文，非口头。
- **阻断（Needs Revision）**：`make check-knowledge-refs` **rc=2 FAIL**（`make check` 亦在该门控 Error 2 中止），而 master 基线同门控 rc=0 PASS；根因是本任务书第 80、84 行写死运行期证据目录的具体路径，命中 ISS-352「具体运行期目录引用一律不可复现」，并违反本任务书第 63 行自身硬约束（该门控在 L1 `_locked-check` 内）。**改法**：两处改回「运行期证据目录内的 `run.sh`」措辞、去掉具体路径，改后 `make check-knowledge-refs` 必须 rc=0。
- **判决：Needs Revision**（唯一阻断 = 上述门控；内容校验、可达 FAIL、性能、bundle 并发、issue/计数、改动范围均核验通过）。

#### 第 2 轮 reviewer 验收

- **门控**：`make check-knowledge-refs` **rc=0**，`具体路径 (不可复现): 0`、`结果: PASS`（第 1 轮 rc=2 / 2 处）。
- **路径扫描**：任务书全文无具体运行期/临时/家目录/宿主绝对路径，仅剩第 63 行规则原文与第 91 行返工说明里的 `.work/**` 占位形（非具体路径，门控亦判 0）。
- **返工范围**：仅本任务书（`git diff --stat` 6 项不变，任务书 +41/−5）；5 个交付文件 md5 与第 1 轮逐一相同——`check_patch_tree.py` `b9376724…`、`sync_node_repo.sh` `eb942a26…`、`nodes.md` `573b3c45…`、`issues-m20.yaml` `e2b3a38b…`、`issues-counts.lock.toml` `3fcc87d3…`。
- **issue**：`python3 tools/infra/check_issues.py` **rc=0**（3 open / 194 closed，约束 OK）；762/763 仍 `status: closed`、`closed_in: M20`、`resolved_by: m20-infra-036`。
- 未提交 git；未用 `pkill -f`、`git checkout/restore/stash`；工作区快照 6 项与第 1 轮一致。
- **判决：Accepted**（第 1 轮唯一阻断已消除，其余结论沿用第 1 轮重跑证据）。
