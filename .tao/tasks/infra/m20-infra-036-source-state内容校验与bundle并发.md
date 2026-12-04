# m20-infra-036: source-state 内容校验与 bundle 并发修复

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-035`（节点实测；762/763 由其第 1 轮复核发现，本件基于该复核结论落地修复）
**可并行分片**：否（两处改动集中在 `tools/infra/check_patch_tree.py` + `tools/infra/sync_node_repo.sh` 两个脚本 + `nodes.md §3.4` + issue 台账；同一门控/同步脚本不可并行，且 `运行期 node-sync 目录` 的并发竞态恰是本件要修的）
**预估**：3–4 h（① source-state 内容断言约 1.5–2 h；③ bundle 并发修复 + 自测约 1 h；④ 文档 + 收尾 0.5 h）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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
- scp 远端文件名随本机 bundle 名派生（或 scp 后远端用固定名）；保持远端 `git fetch ~/DADAO-v5-master.bundle master` 不变（远端文件名可固定，本机 bundle 名唯一即可；若改远端名须同步改远端 fetch 行）。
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审

#### 第 1 轮 reviewer 验收
