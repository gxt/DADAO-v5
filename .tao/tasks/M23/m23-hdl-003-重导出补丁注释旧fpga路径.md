# m23-hdl-003: 重导出补丁注释里的旧 `fpga/` 路径

**模块**：hdl
**项目里程碑**：M23
**依赖**：无（原 `m21-chipyard-047` 阻塞已随 M21 归档解除）；开工前确认 `hdl/chipyard` 无在途写者（组件单写者）
**可并行分片**：否（chipyard 单写者）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证

## 背景

`m23-hdl-001` 把 `fpga/genesys2` 改为 `hdl/board-genesys2`、`fpga/fesvr` 改为 `hdl/fesvr`，但三份补丁正文里的注释仍写旧路径，`git grep` 会命中：

- `hdl/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch:177`：`fpga/genesys2/top_genesys2.v`；
- `hdl/chipyard/patches/generators/chipyard/src/main/scala/config/WumingConfigs.scala.patch:76`、`:188`：`fpga/genesys2`；
- `hdl/fesvr/patches/0001-elfloader-enable-dual-endian.patch:10`：`fpga/fesvr`。

补丁不得手改（AGENTS §1），必须从组件源树重新导出（`sdd/process/Process-01`）。

## 目标

1. chipyard 两个 `.scala` 补丁：在私有源树内把三处注释的 `fpga/genesys2` 改为 `hdl/board-genesys2`，仅改注释，不改代码；重新导出对应补丁文件。
2. fesvr 补丁 0001：一处注释 `fpga/fesvr` 改为 `hdl/fesvr`，按 fesvr patch 树自身流程重新生成（`hdl/fesvr/{series,upstream.lock}` 与 `apply.sh` 的既有做法）。
3. 除这 4 行注释外，补丁内容逐行不变（导出前后 `git diff` 只应出现这 4 行）。
4. 不改任何 RTL/生成器逻辑、不改补丁集归属与 `series` 顺序。

## 验收标准（逐条贴真实 rc/输出）

1. 源树改动点只有 4 行注释（源文件 diff 展示）；导出后的补丁 `git diff` 同样只有 4 行变化。
2. `tools/infra/check-patch-tree.py`（或 make 等价目标）该组件段 0 problem；`tools/infra/replay_source.sh chipyard` 后 `--source-state` 复核通过。
3. `hdl/chipyard` 与 `hdl/fesvr` 补丁应用后 `git grep -n "fpga/genesys2\|fpga/fesvr"` 在补丁正文 0 命中（历史/归档/任务书除外）。
4. 因补丁集是编译输入：chipyard 增量重建 + 单例 Verilator 冒烟（Verilator 生成与跑一个既有用例）通过；fesvr 重建 `libfesvr.a` 通过。若判断注释改动不改变编译产物，须给出「重建前后生成物 md5 相同」或等价证据，不得只声明。
5. `make check` rc=0；完成区 ≤30 行、不写运行期路径。
6. 注入：把导出的补丁恢复成旧注释 ⇒ `check-patch-tree` 或 grep 断言红；`cp`+md5 还原回绿。

## 约束

- 只动上述 4 行注释与重导出的 3 个补丁文件；不动 `hdl/.manifests.toml` 的补丁登记（除非导出路径变化）。
- chipyard 私有源树单写者：开工前确认无其它会话在写；不写共享安装根。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-hdl-003/`。

## 完成区

**测试结果**：通过 22/22（默认段）+ 13/13（`--inject` 段），均 rc=0；失败原因：运行期证据脚本无失败。`make check`：共享源树下仅 `check-patch-tree` 红（4 problem，chipyard 断言 ⑥⑨，因共享树待主会话 replay）；私有源树下 `make -k check` 仅 3 项环境红（`check-test-artifacts` 1、`check-temp-dirs` 5、`check-private-dirs` 2），失败项与基线 `5122a064a` 逐行同类同项（仅路径/耗时差 0.1 h），无本任务引入的红项。
**修改文件**：`hdl/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch`、`hdl/chipyard/patches/generators/chipyard/src/main/scala/config/WumingConfigs.scala.patch`、`hdl/fesvr/patches/0001-elfloader-enable-dual-endian.patch`、`hdl/chipyard/changelog.md`、本任务书。
**验收结果**：
1. 私有源树改动：`DadaoConfigs.scala` 1 行、`WumingConfigs.scala` 2 行，仅注释 `fpga/genesys2`→`hdl/board-genesys2`（与基线源树逐行 diff：3 行，代码 0 变化）；`make_patch.py` 导出 2 written / 65 unchanged，补丁归一化 `index` 后与基线仅 4 行注释不同（`files=3 replaced_lines=4 other_diff=0`），另 2 处 chipyard 补丁 `index` 新 blob 行由导出工具重算；fesvr `0001` 由锁定上游源树重生成，仅 1 行注释 `fpga/fesvr`→`hdl/fesvr`。
2. 私有源根 `check_patch_tree.py`：`14 patch set(s), 550 patches OK`、0 problem、rc=0；`--source-state chipyard`：`OK HEAD=173d22c32a6d count=1 clean=True expected=1 content=OK`；`replay_source.sh` 未跑（主会话合并动作）。
3. 补丁正文 `fpga/genesys2|fpga/fesvr` grep 0 命中（rc=1）；私有源文件 0 命中。
4. chipyard 私有树 `make -C sims/verilator CONFIG=WumingTinyConfig -j32` rc=0（simulator md5 `80d9fb2d…`）；旧/新/还原注释三态重跑 `verilog` 的 `gen-collateral` md5 相同（`d3f71f32…`，359 文件）；`fence_ciii_cfx` 冒烟 PASS（14 检查点 / 112 B / rc=0）。fesvr `apply.sh`（无 `.git` 源树走 unverified 分支，见坑）+`build.sh` rc=0，`libfesvr.a` 有 `load_elf`/`memif_t::write`、guard REMOVED；注入旧注释前后 `libfesvr.a` sha256 相同（`0f33cade…`）。
5. 门控：`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs`、`check-manifests-guard`、`check_task_number_refs --check hdl/chipyard/` rc=0。
6. 注入（独立相位目录）：3 份补丁回退旧注释 ⇒ grep 4 命中、`check-patch-tree` rc=1（4 problem）；`cp`+md5 还原后 3 份 md5 全 OK、grep 0 命中、`check-patch-tree` rc=0。
**新发现/坑**：
- 预存在：`hdl/fesvr/apply.sh` 的 `manifest_commit` awk 仍匹配 `[[submodule]]`（清单已为 `[[submodules.submodule]]`，且 `path` 在 `commit` 前），返回上一子模块（libgloss `39234a…`）⇒ 带 `.git` 源树必报 commit 不符；本任务未改该脚本（越界），用 `git archive` 的无 `.git` 源树走其 `unverified` 分支完成 rebuild，并独立核对源 HEAD=`9c190a07…` 与清单 pin 一致。建议后续任务按 `[[submodules.submodule]]` 分块解析并校验 `path`/`commit` 配对。
- 任务书背景行号（`DadaoConfigs:177`、`WumingConfigs:188`）与当前文件（`:174`、`:174`）有偏移，按内容定位仍为 4 行注释。
**遗留问题**：
- 主会话合并后须跑 `replay_source.sh chipyard` 并重跑 `make check`（共享树未 replay 时 `check-patch-tree` 4 problem 属预期）；`apply.sh` 的 awk 预存在缺陷建议另立任务修复。
- 共享/环境基线红非本任务引入：`check-test-artifacts` 的 `.dadao/tests/gem5-minor-cycles`、`check-temp-dirs` 5 项、`check-private-dirs` 2 项（均与基线 `5122a064a` 错误集逐行一致）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 初版 `run.sh` 用私有源 `HEAD^..HEAD` 统计源改动，把整个补丁集 67 文件算入（假红） | ✅已修 | 改为与共享基线源树旧注释逐行比对，只允许 3 行路径替换 | `source-comment-diff: files=2 replaced_lines=3 code_changes=0` |
| 初版生成物 md5 直接比共享树，但共享 `gen-collateral` 是旧版本构建（358 vs 359 文件，含 `WumingMemUnit.sv` 缺失），不能作对照 | ✅已修 | 改为私有树旧注释重建 `verilog` → 还原重建三态 md5 比对 | `gen-collateral` md5 `d3f71f32…`（359 文件）三态相同，`make verilog` 三跑 rc=0 |
| `hdl/fesvr/apply.sh` 预存在 manifest 解析缺陷（awk 模式与清单结构不符） | ⏸延后 | 任务约束只动 3 份补丁；用脚本自带 unverified 分支绕过并独立核对 commit | 完成区坑/遗留，apply/build rc=0、源 HEAD 与 pin 一致 |
| 任务书背景引用的行号与现状有偏移 | ❌不修（说明） | 按内容定位 4 处旧路径注释并修改，不改背景行号 | 完成区坑② |
| 初版证据脚本把 `git archive` 出的上游源树放进证据目录（体积膨胀） | ✅已修 | 源树改放运行期临时目录，证据目录只留日志与脚本 | 证据目录 464K/112K；default 22/22、inject 13/13 复跑 rc=0 |

判决：改动仅 4 行注释与 3 份重导出补丁（+changelog 条目）；补丁经 `make_patch`/锁定源树重生成，非手改；无代码逻辑变化；可交付验收，状态置「待验收」。

#### 第 1 轮 reviewer 验收

**重跑记录**（worktree 内执行，rc 为命令自身退出码）：

- `git diff --name-only 5122a064a..HEAD` → 5 文件（3 补丁 + changelog + 任务书），无越界；`git status --porcelain -uall` 空。
- `make check-component-changelog` rc=0（12 文件 × 4 断言 = 48 项 PASS）。
- `make check-index-blobs` rc=0（403 new-file OK / 147 modification skipped）。
- `make check-knowledge-refs` rc=0（0 具体 `.work/**` 引用、0 悬空小节级互指）。
- `make check-manifests-guard` rc=0（10 清单、85 文件、sha256 36 全符）。
- `make check-dirs` rc=0。
- `python3 tools/infra/check_task_number_refs.py --check hdl/chipyard/` rc=0（0 hits）。
- 共享树 `python3 tools/infra/check_patch_tree.py` rc=1、4 problem（chipyard 断言 ⑥⑨ × DadaoConfigs/WumingConfigs）；共享源树 `grep fpga/genesys2` 3 命中（源树未 replay，属预期）。
- 补丁自洽：`git hash-object --stdin` 重算 2 处 chipyard new-file index blob 前缀匹配（`1c30fc8`/`57debcb`）；fesvr `0001` 对 `git archive` 出的 riscv-isa-sim 源树 `patch -p1` rc=0。
- 注入（独立相位目录）：3 补丁回退旧注释 ⇒ grep 4 命中（rc=0）、私有树 `check_patch_tree.py` rc=1 4 problem；`cp`+`md5sum -c` 还原 3/3 OK、grep 0 命中（rc=1）、`check_patch_tree.py` rc=0 0 problem。
- 长跑证据核对（不重跑全量）：`gen-collateral` 三态 md5 `d3f71f32…`（359 文件，rc=0/0/0）；`libfesvr.a` 注入前后 sha256 `0f33cade…` 相同；冒烟 `fence_ciii_cfx` PASS（14 检查点 / 112 B / rc=0）。
- `hdl/fesvr/apply.sh` awk 缺陷核实：实测返回 libgloss `39234a…`（应为 riscv-isa-sim `9c190a07…`），预存在、本任务未改该文件。

**约束核验**：只动 4 行注释 + 3 补丁 + changelog + 任务书 ✅；`hdl/fesvr/apply.sh` 未改 ✅；补丁经 `make_patch`/锁定源树重导出非手改 ✅；无 RTL/生成器逻辑变化 ✅；不 commit/不 push ✅；临时目录已清理 ✅。

**finding**（文档级，不阻断）：
1. changelog 条目写「私有树 Tiny 生成物 `gen-collateral` md5 与共享树一致」，与完成区「共享树 gen-collateral 旧版本（358 vs 359 文件）不能作对照」矛盾；实际证据为三态（新/旧/还原）md5 相同。建议 architect 收尾提交时改为「三态 md5 相同」。
2. 提交审计段写共享树 `check-patch-tree` rc=2，实测 rc=1（4 problem 不变）。

**判决：Accepted**。改动仅 4 行注释与 3 份重导出补丁（+changelog 条目）；补丁自洽、可应用；注入→红→还原→绿闭环成立；长跑证据输入绑定一致（私有源 HEAD `173d22c32a6d`、riscv-isa-sim HEAD `9c190a07…` 与清单 pin 一致）；门控全绿（共享树 4 problem 属预期待 replay）。

#### 提交审计（architect）

- 档位：`WIP:`（reviewer 未验收，状态「待验收」）。
- 提交号：`5154c56754d4764890ea9bab2579c8f344801656`（分支 `m23-hdl-003`）。
- 文件集对账：显式逐项暂存 5 项 = 3 份补丁（`hdl/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch`、`.../WumingConfigs.scala.patch`、`hdl/fesvr/patches/0001-elfloader-enable-dual-endian.patch`）+ `hdl/chipyard/changelog.md` + 本任务书；与 `git status -uall --short` 一致，`git diff --cached --name-only` 同为 5 项，无漏提/多提/越界，无 untracked。
- diff 核验：仅 4 行注释（DadaoConfigs 1 + WumingConfigs 2 + fesvr 1）+ 2 处 chipyard new-file 补丁 `index` blob 重算（`1c30fc8`、`57debcb`）+ changelog 只追加 5 行不改历史 + 任务书状态/完成区/审阅记录；无其它改动。
- 补丁自洽：`check-index-blobs` rc=0（403 new-file OK / 147 modification skipped，含上述 2 补丁 index blob 已正确重算）；fesvr `0001` 为修改补丁（无 index 行，无需重算）；chipyard 2 补丁为 new-file（`--- /dev/null`）格式正确。
- 共享树 `check-patch-tree` rc=1、4 problem（chipyard 断言 ⑥⑨ × DadaoConfigs/WumingConfigs）属预期：共享源树 `DadaoConfigs.scala:168`、`WumingConfigs.scala:70/168` 仍为旧 `fpga/genesys2`（grep 3 命中），补丁已为新注释 ⇒ 根因「源树未 replay（主会话合并动作）」，非补丁缺陷；待 `replay_source.sh chipyard` 后回绿。
- 独立重跑门控 rc=0：`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check-task-number-refs`。
- fesvr awk 缺陷核实（属实）：`hdl/fesvr/apply.sh` 的 `manifest_commit` awk `/^\[\[submodule\]\]/` 不匹配清单实际 `[[submodules.submodule]]`、且 `path` 在 `commit` 前 ⇒ 实测对 `toolchains/riscv-tools/riscv-isa-sim` 返回上一 block libgloss `39234a16247ab1fa234821b251f1f1870c3de343`（正确应为 `9c190a07c6838f6392bafa4ad83acea462c7f759`）；本任务未改 `apply.sh`（越界合规），遗留问题「建议另立任务」属实。
- rebase：无需。`git merge-base --is-ancestor master HEAD` 成立（master == HEAD == `5122a064a`）；remote master 落后本地 7 提交（未 push，正常）。
- 未 push。
