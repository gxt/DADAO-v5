# m23-hdl-004: 修复 `hdl/fesvr/apply.sh` 的 manifest commit 解析

**模块**：hdl
**项目里程碑**：M23
**依赖**：无
**可并行分片**：否
**预估**：30–60 min
**档位**：小改（复核 ≤20 min）
**状态**：已验证

## 背景

`hdl/fesvr/apply.sh` 的 `manifest_commit()` 用 awk 在 `hdl/.manifests.toml` 里按 `path` 取 `commit`：

- 清单块的节头是 `[[submodules.submodule]]`，但 awk 重置规则写的是 `/^\[\[submodule\]\]/`（旧格式，永不匹配）；
- 块内 `path =` 在 `commit =` 之前，故 `p == want && c != ""` 会提前命中**上一块**遗留的 `c`；
- 实测 `toolchains/riscv-tools/riscv-isa-sim` 返回了上一块 libgloss 的 `39234a16…`，正确应为 `9c190a07c6838f6392bafa4ad83acea462c7f759`。

后果：源树带 `.git` 时 `apply.sh` 必报 `source tree HEAD != locked commit`；`m23-hdl-003` 为取证只能走无 `.git` 源树的 `unverified` 分支（已记录，当时未越界修改）。

## 目标

1. 修正 `manifest_commit()` 的块边界与配对解析，使 `[[submodules.submodule]]` 内 `path`/`commit` 正确配对；不依赖清单块顺序、不误取注释/其它 `commit` 行。
2. 不改 `apply.sh` 其它逻辑（source 探测、补丁应用、PROVENANCE 格式、main-worktree 拒跑）。
3. 不改 `hdl/.manifests.toml`。

## 验收标准（逐条贴真实 rc/输出）

1. 对当前 `hdl/.manifests.toml` 解析 `toolchains/riscv-tools/riscv-isa-sim` ⇒ `9c190a07c6838f6392bafa4ad83acea462c7f759`；再抽 2–3 个不同顺序的 `path` 验证配对正确。
2. 带 `.git` 的源树（`git rev-parse HEAD` == 锁定 commit）跑 `apply.sh` 走 `verified` 分支 rc=0；`build.sh` rc=0。
3. 注入：源树 HEAD 换成错误 commit（或临时改一份清单副本的 commit）⇒ 报 `HEAD (...) != locked commit`、rc≠0；还原后回绿（`cp`+md5，不用 git 还原）。
4. `bash -n hdl/fesvr/apply.sh` rc=0；`make check`、`check-knowledge-refs`、`check-task-number-refs`、`check-component-changelog` rc=0（环境红按基线错误集逐行 diff 证明）。
5. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `hdl/fesvr/apply.sh`（及必要的 `hdl/fesvr/README.md` 说明）与本任务书；不改补丁正文、不改其它组件。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-hdl-004/`。

## 完成区

**测试结果**：通过 13/13（运行期证据目录内的 `run.sh`，rc=0）；解析 79/79 与 `tomllib` 独立比对 0 mismatch；`bash -n` rc=0；带 `.git` 源树 `apply.sh` verified rc=0、`build.sh` rc=0；注入错误源树 HEAD ⇒ rc=1，还原回绿 rc=0（清单与源树 `.git` md5 前后一致）。
**修改文件**：`hdl/fesvr/apply.sh`；本任务书（状态/完成区/审阅记录）。
**验收结果**：
- 解析：`toolchains/riscv-tools/riscv-isa-sim` ⇒ `9c190a07c6838f6392bafa4ad83acea462c7f759`；另 `fpga/fpga-shells` ⇒ `17bd8d286297468a0256b15f908be08396cf804e`、`generators/boom` ⇒ `5223e44cfeb26f41380057a2eb4d651197475f69`、`tools/torture/env` ⇒ `1b76fd1f1c63dfe4cea93f426434a7384d2bf801`。
- `bash -n hdl/fesvr/apply.sh` rc=0。
- `apply.sh` 输出 `commit=9c190a07c6838f6392bafa4ad83acea462c7f759 (verified)` rc=0；`build.sh` rc=0（size=3954288 objects=14）。
- 注入错误源树 HEAD `19e2ea84d3de4b2c0860d9a701511d392b069d9d`：报 `source tree HEAD (...) != locked commit (9c190a07...) in hdl/.manifests.toml`，rc=1；切回真实源树 rc=0 verified。
- `make check-knowledge-refs` rc=0；`make check-task-number-refs` rc=0（0 hits）；`make check-component-changelog` rc=0（12 文件×4 断言现场统计）。
- `make check` rc=2：仅 `check-test-artifacts` FAIL（共享测试产物目录顶层未归属目录 `gem5-minor-cycles`，环境红）；`cp`+md5 临时换回基线 `apply.sh` 重跑 `make check`，FAIL/Error 行与修复后逐行 `diff` rc=0（错误集相同），再还原并 md5 校验 OK。
**新发现/坑**：清单节头为 `[[submodules.submodule]]`；块内 `path`/`commit` 须按块收集并在离块时输出，不能依赖字段先后。`check-test-artifacts` 会被主仓共享测试产物目录的未归属目录打成环境红，须按基线错误集 diff 判定。
**遗留问题**：无（`make check` 环境红为基线既有，非本任务改动）。

## 审阅记录

#### 第 1 轮 engineer 自审

审查范围：`hdl/fesvr/apply.sh` 的 `manifest_commit()` 与证据脚本。
- 逻辑：`^[` 节头先 flush 当前块再重置，仅 `[[submodules.submodule]]` 置 `inblk=1`；`path`/`commit` 仅在该块内收集，字段顺序任意；注释行不匹配；无匹配输出空、由调用方 `die`；`exit` 后 END 由 `found` 防重复输出。
- 核查：全清单 79/79 与 `tomllib` 独立对照 0 mismatch；首/中/尾多个不同顺序块实测配对正确；未改 `apply.sh` 其它逻辑、函数签名与清单。
- 注释：无新增注释，不触犯注释规则。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 证据脚本成功提示误写 `expected rf!=0` | ✅已修 | 文案改为 `expected rc!=0` | `bash -n` 通过；默认模式 13/13 PASS |

#### 第 1 轮 reviewer 验收

**重跑记录**（worktree `m23-hdl-004`，HEAD `88dccc27f`，基线 `af74a577b`）：
- 仓库根执行运行期证据目录内的 `run.sh` 默认模式：13/13 PASS，rc=0（解析 4 项 + 全清单 79/79 tomllib 对照 0 mismatch + bash -n + apply/build + 注入/还原 + 3 门控）。
- 独立 awk 解析：`toolchains/riscv-tools/riscv-isa-sim` ⇒ `9c190a07c6838f6392bafa4ad83acea462c7f759`；全清单 79/79 与 tomllib 对照 0 mismatch；不存在路径输出空。
- 合成清单边界测试：块顺序（commit 先于 path）、引号/裸值、行尾注释、空 commit 跳过、重复 path 取首个、末块 END flush、其它节 `path`/`commit` 不误取——均正确。
- 独立注入（副本目录，不动共享源树）：改源树 HEAD ⇒ rc=1，报 `source tree HEAD (179630761bd0544161128e5c51722bd93b794c51) != locked commit (9c190a07c6838f6392bafa4ad83acea462c7f759)`；还原后 rc=0 verified，清单与源树 `.git` md5 前后一致。
- 门控：`check-knowledge-refs`/`check-task-number-refs`/`check-component-changelog`/`check-dirs`/`check-manifests-guard` 均 rc=0。
- `make check` rc=2：仅 `check-test-artifacts` FAIL（共享测试产物目录顶层未归属目录 `gem5-minor-cycles`），与 master 同集逐行 diff rc=0（错误集相同，环境红）。

**约束核验**：
- 只改 `hdl/fesvr/apply.sh` 与本任务书：diff name-status 恰 2 项，apply.sh 仅 `manifest_commit()` awk 重写（22+/4-），未改其它逻辑与清单。
- 不 commit、不 push：worktree 状态干净，HEAD 为 WIP 提交。
- 完成区 ≤30 行（15 行）、审阅记录 ≤40 行、不写运行期路径：通过。

**finding**：
- 合成清单边界测试中，`[[submodules.submodule]]` 节头带行尾注释或键前导空格时 awk 不匹配（当前清单无此形态，不阻断）。

**判决**：Accepted

#### 提交审计（architect）
- 档位：`WIP:`（reviewer 未验收，状态「待验收」）。
- 文件集对账：`git status -uall --short` 恰 2 项（`hdl/fesvr/apply.sh` + 本任务书），与完成区「修改文件」逐项一致；显式逐项暂存后 `git diff --cached --name-only` 同为 2 项，无漏提/多提/越界。受管目录 `hdl/`（`hdl/.manifests.toml`）为**修改**（非增/删/改名），无需改清单；`check-manifests-guard` rc=0。
- diff 性质：仅 `manifest_commit()` awk 重写（块边界 `[[submodules.submodule]]`、`value()` 引号/裸值、`flush()` 于离块与 END、`^[` 遇其它节重置、不误取注释/他节 `commit`），未改 `apply.sh` 其它逻辑与清单。
- 独立重跑（architect）：`bash -n` rc=0；全清单 79/79 awk 与 `tomllib` 对照 0 mismatch，目标 `toolchains/riscv-tools/riscv-isa-sim` ⇒ `9c190a07c6838f6392bafa4ad83acea462c7f759`、不存在路径输出空；带 `.git` 源树 `apply.sh` `verified` rc=0、`build.sh` rc=0；注入源树 HEAD `dcb5f0c7…` ⇒ 报 `HEAD (...) != locked commit` rc=1，`cp`+md5 还原（HEAD md5 `2cf57997…` 前后一致）后回绿 rc=0。
- 门控独立重跑：`check-knowledge-refs`/`check-task-number-refs`/`check-component-changelog`/`check-dirs` 均 rc=0；`make check` rc=2 仅 `check-test-artifacts` 环境红（共享 `.dadao/tests` 未归属目录 `gem5-minor-cycles`），`cp`+md5 换回基线 `apply.sh` 重跑后 FAIL/Error 行与修复后逐行 `diff` rc=0（错误集相同），还原 md5 校验一致。
- 合并前置：`git merge-base --is-ancestor master HEAD` 成立（HEAD == master == `af74a577b`），无需 rebase。
- 结论：提交 `WIP: m23-hdl-004 修复 fesvr apply 的 manifest commit 解析`。
