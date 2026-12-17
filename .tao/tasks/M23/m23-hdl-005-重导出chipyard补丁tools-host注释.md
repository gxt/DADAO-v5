# m23-hdl-005: 重导出 chipyard 补丁中 3 处 `tools/host` 旧注释

**模块**：hdl
**项目里程碑**：M23
**依赖**：无（chipyard 组件单写者；开工前确认无其它 chipyard 任务在写）
**可并行分片**：否
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**依据**：`m23-hdl-002` 遗留（当时按补丁正文豁免保留）

## 背景

`m23-hdl-002` 把 `tools/host` 迁到 `hdl/host`，但 `hdl/chipyard/patches/**` 中 3 处补丁正文注释仍写 `tools/host/...`（补丁不得手改，须重导出）：

- `hdl/chipyard/patches/generators/dadao-wuming/src/main/resources/wuming/csrc/WumingSemi.cc.patch`：`// tools/host/dadao_tsi_host.cc / dadao_semi.cc.`
- `hdl/chipyard/patches/generators/dadao-wuming/src/main/resources/wuming/vsrc/WumingSemi.v.patch`：`// (tools/host/dadao_tsi_host.cc)`
- `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingSemi.scala.patch`：`// the board host (tools/host/dadao_tsi_host.cc)`

## 目标

1. 按 `sdd/process/Process-01` 从私有源树（`sdd/flow/private_source.sh chipyard m23-hdl-005`）应用 patch series → 改源文件对应 3 处注释为 `hdl/host/...` → `make_patch` 重导出这 3 个补丁；仅注释变化，不改代码/语义。
2. 补丁 diff 仅这 3 行注释（及必要的 `index` blob 重算）；`hdl/chipyard/changelog.md` 追加一条（不改历史条目）。
3. chipyard 增量重建 + 单例 Verilator 冒烟；若注释改动不改生成物，给出生成物 md5 相同证据。
4. 不改 `hdl/.manifests.toml`（除非导出路径变化）；不改其它补丁。

## 验收标准（逐条贴真实 rc/输出）

1. `git diff -M` 仅 3 份补丁的 3 行注释（+必要的 index 重算）+ `changelog.md` + 本任务书；源树 diff 仅 3 行注释。
2. 私有源树 `check_patch_tree.py` 0 problem、`--source-state chipyard` OK；共享树 `check-patch-tree` 的「共享树陈旧」在合并前后口径如实说明（不得由本任务改共享源树；`replay_source.sh` 归主会话合并后执行）。
3. `git grep -n "tools/host" -- 'hdl/**/*.patch'` 0 命中；chipyard 增量重建/冒烟 rc=0（或生成物 md5 相同证据）；`check-index-blobs`、`check-component-changelog`、`check-knowledge-refs` rc=0；`make check` 环境红按基线行 diff 证明。
4. 注入：把 3 份补丁任一注释改回旧 `tools/host` ⇒ grep/断言红；`cp`+md5 还原回绿。
5. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改这 3 份补丁 + `hdl/chipyard/changelog.md` + 本任务书；不改 `hdl/chipyard/README.md`/补丁系列/`sdd/spec`/`sdd/contracts`。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-hdl-005/`。

## 完成区

**测试结果**：通过 17/17（默认段）+ 9/9（`--inject` 段），均 rc=0；失败原因：运行期证据脚本无失败。`make -k check` 仅 `check-patch-tree` 红（共享源树陈旧：6 problem = chipyard 3 文件 × 断言⑥⑨）；基线 `d59343715` 的 `check_patch_tree.py` rc=0（0 problem），其余 L1 全绿，无其它环境红。
**修改文件**：`hdl/chipyard/patches/generators/dadao-wuming/src/main/resources/wuming/csrc/WumingSemi.cc.patch`、`.../wuming/vsrc/WumingSemi.v.patch`、`.../scala/wuming/common/WumingSemi.scala.patch`、`hdl/chipyard/changelog.md`、本任务书。
**验收结果**：
1. 私有源树 3 文件各 1 行注释 `tools/host/dadao_tsi_host.cc`→`hdl/host/dadao_tsi_host.cc`；`make_patch.py` 导出 `3 written, 64 unchanged`；补丁 diff 仅 3 行注释 + 3 处 `index` 新 blob 重算，`series`/`hdl/.manifests.toml`/子模块补丁不变。
2. 私有源根 `check_patch_tree.py`：`14 patch set(s), 550 patches OK`、0 problem、rc=0；`--source-state chipyard`：`OK HEAD=9b03c2679af4 count=1 clean=True expected=1 content=OK`。共享源树 `check_patch_tree.py` rc=1、6 problem（shared 未 replay，属预期）；未跑 `replay_source.sh`。
3. `git grep -n "tools/host" -- 'hdl/**/*.patch'` rc=1（0 命中）；私有源树 `git grep` 同 rc=1。
4. chipyard 私有树 `make -C sims/verilator verilog CONFIG=WumingTinyConfig -j32` + `make -C sims/verilator CONFIG=WumingTinyConfig -j32` 均 rc=0；`gen-collateral` 359 文件，旧/新/还原三态仅 `WumingSemi.v`/`WumingSemi.cc` 注释行不同（其余 357 文件 md5 一致），仿真器 md5 三态均为 `9efb360b6241add6e35f4c31d9d0550d`；`fence_ciii_cfx` 冒烟 PASS（14 检查点 / 112 B / rc=0）。
5. 门控：`check-index-blobs` rc=0（403 new-file OK / 147 skipped）、`check-component-changelog` rc=0、`check-knowledge-refs` rc=0、`check-task-number-refs` rc=0、`check-manifests-guard` rc=0。
6. 注入（独立相位目录）：3 补丁回退旧注释 ⇒ 3/3 md5 变化、补丁 diff 哈希变化、grep 3 命中 rc=0、私有源根 `check_patch_tree.py` rc=1（1 problem）；`cp`+md5 还原 3/3 OK、grep 0 命中 rc=1、`check_patch_tree.py` rc=0 回绿。证据脚本见运行期证据目录内的 `run.sh`。
7. 未 commit、未 push。
**新发现/坑**：
- `gen-collateral` 内嵌 `WumingSemi.v`/`WumingSemi.cc` 源副本（含注释），注释改动会使生成树整体 md5 变化；判据须用「其余 357 文件 md5 三态一致 + 仿真器二进制 md5 三态一致」，不能照搬 `m23-hdl-003` 的 gen-collateral 总 md5 相同口径。
- 私有树构建需从共享树拷入 `.sbt`/`.ivy2`，PATH 用共享树 `.conda-env/bin`（系统 JDK21 会报 `bad constant pool index`，需 env 的 JDK20/sbt）；`cp -p` 还原源文件保留旧 mtime 会让 `make verilog` 不触发 re-elaborate，须 `touch` 后重建。
- 当前 `make -k check` 未复现 `m23-hdl-003` 记录的 `check-test-artifacts`/`check-temp-dirs`/`check-private-dirs` 环境红；基线 `d59343715` 的 `check-patch-tree` 为 0 problem，本任务 6 problem 完全来自新补丁与未 replay 共享源树之差。
**遗留问题**：主会话合并后须跑 `replay_source.sh chipyard` 并重跑 `make check`（合并前共享树 `check-patch-tree` 6 problem 属预期）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 初版证据脚本按 `m23-hdl-003` 期望 `gen-collateral` 总 md5 三态相同，实测生成物内嵌 `WumingSemi.v/.cc` 注释导致总 md5 变化 | ✅已修 | 判据改为：除这 2 文件外 357 文件 md5 三态一致 + 行数/文件数不变 + 生成注释状态断言 + 仿真器二进制 md5 三态一致 | 默认段 PASS：`359 files`、`simulator md5 new=old=restored=9efb360b…` |
| 初版脚本断言 `BASE` subject 含任务号，实际派单提交 subject 不含 `m23-hdl-005` | ✅已修 | 改为断言 `BASE` 为 `HEAD` 与 `master` 的共同祖先 | `run.sh --inject` rc=0、默认段 rc=0 |
| 手动还原源文件用 `cp -p` 保留旧 mtime，`make verilog` 未触发 re-elaborate，造成 gen 仍为旧态 | ✅已修 | 脚本还原后对 3 源文件 `touch` 再 verilog+verilator，并核对源仓 `git status` 干净 | 默认段 PASS，私有源树 `git status --porcelain` 空 |
| 手动三态 md5 与脚本 md5 因 `find` 路径前缀（`gen-collateral/` vs `./`）不可比 | ❌不修（说明） | 证据只采用脚本内部同口径比较；手动值不写入完成区 | 默认段新/旧/还原均按 `md5list` 同口径计算 |

判决：仅 3 行注释 + 3 处必要的 `index` 重算 + changelog 追加 + 任务书；补丁经私有源树 `make_patch.py` 导出非手改，无代码/语义变化，注入红绿闭环成立，状态置「待验收」。

#### 第 1 轮 reviewer 验收

**重跑记录**（worktree 内执行，rc 为命令自身退出码）：
- `git diff --name-status d59343715..HEAD`：5 文件（3 补丁 + changelog + 任务书），无越界；逐块审阅：3 补丁各仅 1 行注释 `tools/host→hdl/host` + 1 行 `index` blob 重算，changelog 仅追加 5 行，任务书仅状态/完成区/审阅记录。
- `make check-index-blobs` rc=0（403 new-file OK / 147 skipped）；`make check-component-changelog` rc=0；`make check-knowledge-refs` rc=0；`make check-task-number-refs` rc=0；`make check-manifests-guard` rc=0；`make check-dirs` rc=0。
- `git grep -n "tools/host" -- 'hdl/**/*.patch'` rc=1（0 命中）；私有源树 `git grep` 同 rc=1。
- 私有源树 `check_patch_tree.py` rc=0（14 patch set(s), 550 patches OK）；`--source-state chipyard` rc=0（OK HEAD=9b03c2679af4 clean=True content=OK）。
- 共享源树 `check_patch_tree.py` rc=1、6 problem（3 文件 × 断言⑥⑨，未 replay 预期，合并后主会话 replay）。
- gen-collateral 359 文件；`WumingSemi.v/.cc` 含 `hdl/host` 注释、`tools/host` 0 命中；仿真器 md5 `9efb360b6241add6e35f4c31d9d0550d`；`fence_ciii_cfx` 冒烟 PASS（14 检查点 / 112 B / rc=0）。
- 独立注入（临时目录，收尾已删）：3 补丁回退旧注释 ⇒ `git grep` 3 命中 rc=0、`check-index-blobs` 3 mismatch rc=2、私有树 `check_patch_tree.py` rc=1；`cp`+md5 还原 ⇒ md5 3/3 OK、grep 0 命中 rc=1、`check-index-blobs` rc=0、`check_patch_tree.py` rc=0 回绿；`git status` 干净。

**约束核验**：
- 只改 3 补丁 + changelog + 任务书：✓（5 文件，无越界）。
- 补丁 diff 仅 3 行注释 + 3 处 index 重算：✓。
- 不改 `series`/`hdl/.manifests.toml`/其它补丁：✓（name-status 无这些文件）。
- 不 commit、不 push：✓（WIP 提交为 architect 留痕，reviewer 未提交）。
- 临时目录收尾删除：✓。

**finding**：
1. 提交审计「合并前置 `git merge-base --is-ancestor master HEAD` 成立」已过期：master 已推进至 `d854ff09`（23:27），当前 rc=1。属合并期事项，主会话合并前须 rebase；不阻断本任务交付。
2. 证据脚本 `changeset.txt` 记录 4 文件（22:50 运行时任务书尚未改），最终变更集 5 文件均在允许范围；属证据时序差异，不阻断。

**判决**：Accepted。变更集、门控、私有树、生成物、注入红绿闭环均独立重跑通过；共享树 6 problem 为未 replay 预期，合并后由主会话 replay。

#### 提交审计（architect）

- 档位：`WIP:`（reviewer 未验收，任务状态「待验收」）。
- 提交号：`ddbd6967bd8d858d79718584127787438d3c37de`（`git rev-parse HEAD` 原样）。
- 文件集对账：staged 5 项 == 完成区「修改文件」5 项（3 补丁 + changelog + 本任务书），无漏提/多提/越界；`hdl/.manifests.toml` 受管但改动为内容修改（非增删改名），`check-manifests-guard` PASS。
- 独立重跑 rc：check-index-blobs=0（403/147）、check-component-changelog=0、check-knowledge-refs=0、check-task-number-refs=0、check-manifests-guard=0、check-dirs=0。
- 私有树：check_patch_tree 0 problem（14 sets/550 patches）、`--source-state chipyard` OK（HEAD `9b03c2679af4` clean）；共享树 check_patch_tree 6 problem（3 文件 × ⑥⑨，未 replay 预期，合并后主会话 replay）。
- 抽样：仿真器 md5 `9efb360b…` 与完成区一致、gen-collateral 359 文件且 `hdl/host` 注释正确 / `tools/host` 0 命中。
- 注入：3 补丁注释改回 `tools/host` ⇒ grep 3 命中 + check-index-blobs 3 mismatch（rc=1）；`cp`+md5 还原 ⇒ grep 0 命中 + check-index-blobs rc=0。
- 合并前置：`git merge-base --is-ancestor master HEAD` 成立，无需 rebase。
