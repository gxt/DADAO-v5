# m23-hdl-004: 修复 `hdl/fesvr/apply.sh` 的 manifest commit 解析

**模块**：hdl
**项目里程碑**：M23
**依赖**：无
**可并行分片**：否
**预估**：30–60 min
**档位**：小改（复核 ≤20 min）
**状态**：待开始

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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
