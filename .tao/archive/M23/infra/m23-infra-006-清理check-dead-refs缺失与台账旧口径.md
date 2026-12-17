# m23-infra-006: 清理 `check_dead_refs` 9 处基线缺失与 M23 台账旧口径

**模块**：infra
**项目里程碑**：M23
**依赖**：`m23-sdd-004`（`tools/infra/check_dead_refs.py`/`node_corpora.py` 迁 `sdd/flow/`，须先合入）
**可并行分片**：否（改 `Makefile`、`tdd/**`、`sdd/flow/**`、台账）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**依据**：`m23-sdd-004` 完成区「新发现/坑」+ `check_dead_refs` 现场

## 背景

`check_dead_refs`（非 L1 报告脚本）现场报 9 处路径常量缺失 + 3 处 NON-LIVE 自测夹具；用户要求能修的修掉。现场清单（以 `python3 sdd/flow/check_dead_refs.py` 为准）：

1. `Makefile:1769-1771`：`MILESTONES_M20/M21/M22 := .tao/knowledge/milestones-m2{0,1,2}.md` 指向已归档删除的台账（M20–M22 已归档 `.tao/archive/`）。
2. `tdd/tools/check_semihosting_timebase.py:345/350/355/359`：`SELF_TEST_GOOD`/`SELF_TEST_BAD` 的字典键用 `tdd/probe/{log,bad}.{c,py}` 形仓库路径，实际是内存夹具键，被扫描为死引用。
3. `tdd/unit/host/board_vast_smoke.py:45`：`DEFAULT_BIT` 指 `hdl/board-genesys2/out/top_genesys2_vast_50mhz.bit`（不存在；`m22-fpga-001` 曾定「缺 bit 显式报错 rc=2」口径）。
4. `sdd/flow/node_corpora.py:56`（现 `tools/infra/node_corpora.py`）：`Corpus("kselftest", ..., probe="tools/testing/selftests")` 是**组件源树内**相对路径，不是仓根路径，被死引用扫描误判。
5. 另：`.tao/knowledge/milestones-m23.md:31` 仍写「**未定（见 discussing.md）**：rootfs init 形态与 overlay 结构、内核配置集；`cfx_blk` 只剩 rc 编号/位名等机械细节」——这些已由 `m23-userland-003`/`m23-spec-001` 等定稿，改为事实句（不写运行期路径）。

## 目标

1. 逐项修复：
   - `Makefile`：台账循环只保留现存活册（`MILESTONES_M23/M24`，或按现场活册派生），更新注释；`check-milestones-fresh` 行为不变（四册中缺失跳过口径保留，归档由 `check_archive` 管）。
   - `check_semihosting_timebase.py`：自检夹具键改成非仓根路径形（如 `log.c`/`bad.py` 或临时树前缀），`--self-test` 行为/断言不变。
   - `board_vast_smoke.py`：删除失效 `DEFAULT_BIT` 路径常量，改为无默认值时明确报错（`SETUP ERROR` rc=2，参考既有 `--bit` 约定），不指向不存在路径。
   - `node_corpora.py` + `check_dead_refs.py`：让组件源树内 probe 路径不被当作仓根常量（加清晰字段/扫描域区分，最小改动；不要简单加通配豁免绕过其它死引用）。
   - `milestones-m23.md:31` 措辞改为已定事实句。
2. `check_dead_refs` 的 NON-LIVE 3 项是 `check_inst_macro_scope.py` 自测夹具说明（脚本自带 NON-LIVE 分类），不改。

## 验收标准（逐条贴真实 rc/输出）

1. `python3 sdd/flow/check_dead_refs.py` 输出 `0 missing`（或仅剩明确经证据的 NON-LIVE），并贴全文末行计数。
2. `check_semihosting_timebase.py --self-test`、`check_arch` 相关自检、`board_vast_smoke.py --help` / 无 `--bit` 调用 rc=2 且有明确错误；`make check` rc=0（环境红按基线逐行 diff 证明）。
3. `check-milestones-fresh` 对现存活册（M23/M24）行为不变（`--file` 单册 rc=0）。
4. 注入：任选两处回退（如 Makefile 指回归档路径、board_vast_smoke 恢复失效常量）⇒ `check_dead_refs` 报对应缺失/相应命令红；`cp`+md5 还原回绿。
5. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改上述文件与本任务书；不改归档内容、不改 `check_dead_refs` 判据以掩盖其它真缺失。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-infra-006/`。

## 完成区

**测试结果**：全绿：运行期证据目录内 `run.sh` 9 段 PASS（rc=0）；`check_dead_refs` rc=0（`scanned 307 file(s), 228 repo-path constant(s), 0 missing, 3 non-live`、`PASS`）；`check_semihosting_timebase.py --self-test` rc=0（4 项全 PASS）、实树 rc=0；`board_vast_smoke.py --help` rc=0、`--selftest` rc=0、无 `--bit`（带 `--board-dir`/`--image`）rc=2 报 `SETUP ERROR: --bit is required`、无参数 rc=2；`make check-milestones-fresh` 与 M23/M24 单册 rc=0。
**修改文件**：`Makefile`（删 M20–M22 变量与循环项，更新注释）；`tdd/tools/check_semihosting_timebase.py`（夹具键加临时树前缀 `<tmp>/tdd/probe/...`，写临时树时剥前缀）；`tdd/unit/host/board_vast_smoke.py`（删 `DEFAULT_BIT`，`--bit` 无默认并报 `SETUP ERROR` rc=2）；`sdd/flow/check_dead_refs.py`（`SOURCE_TREE_RELATIVE_FIELDS` 扫描域跳过 `Corpus.probe` 子树）；`sdd/flow/node_corpora.py`（字段相对范围说明）；`.tao/knowledge/milestones-m23.md`（改为已定事实句）；本任务书。
**验收结果**：注入 A（`Makefile` 追加 `MILESTONES_M20 := .tao/knowledge/milestones-m20.md`）⇒ `check_dead_refs` rc=1 报 `milestones-m20.md`，`cp`+md5 还原（md5 `75a9c8f6…` 一致）⇒ rc=0；注入 B（恢复失效 `DEFAULT_BIT` 指向 `hdl/board-genesys2/out/top_genesys2_vast_50mhz.bit`）⇒ rc=1 报该路径，`cp`+md5 还原（md5 `6e984d65…` 一致）⇒ rc=0；注入用独立 phase 目录。`make check` rc=0（L1 PASS）；`check-knowledge-refs`、`check-task-number-refs --check` rc=0。
**新发现/坑**：`check_semihosting_timebase.py` 的 `walk()` 只扫 `SCAN_DIRS`（含 `tdd`），故夹具键不能改成无路径形的 `log.c`/`bad.py`；用占位前缀 `<tmp>/` 既保持夹具被扫到，又让 `check_dead_refs` 按占位字符串规则排除。`Corpus.probe` 相对组件源树根，仅在构造器关键字层跳过（未加通配豁免）。
**遗留问题**：无。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行审查 6 个改动文件与证据脚本：确认 `SOURCE_TREE_RELATIVE_FIELDS` 只跳过 `Corpus.probe` 整棵子树、两次注入 `cp`+md5 还原一致、新增注释无任务号/辩解句、完成区无运行期具体路径。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| 夹具键初改 `log.c`/`bad.py` 后 `--self-test` 红（`walk()` 只遍历 `SCAN_DIRS`，命中 0 处） | ✅已修 | 键改为 `<tmp>/tdd/probe/...`，`self_test` 写入时按 `SELF_TEST_TMP_PREFIX` 剥前缀 | `--self-test` rc=0、4 项 PASS、`check_dead_refs` rc=0 |
| 初版未说明 `<tmp>/` 前缀与扫描域字段的约束 | ✅已修 | 两处各补一行事实注释/字段说明 | 逐行复查 + `make check` rc=0 |

#### 第 1 轮 reviewer 验收

**重跑记录**（仓库根执行，逐条真实 rc/输出）：
- `python3 sdd/flow/check_dead_refs.py` ⇒ rc=0，`scanned 307 file(s), 228 repo-path constant(s), 0 missing, 3 non-live`、`PASS`。
- `python3 tdd/tools/check_semihosting_timebase.py --self-test` ⇒ rc=0，4 项 `[PASS]`；实树 ⇒ rc=0（767 文件 0 处）。
- `python3 tdd/unit/host/board_vast_smoke.py --help` ⇒ rc=0（`--bit BIT ... (required)`）；`--selftest` ⇒ rc=0 PASS；缺 `--bit`（带 `--board-dir`/`--image`）⇒ rc=2 报 `SETUP ERROR: --bit is required: no default bitstream path`；无参数 ⇒ rc=2。
- `make check-milestones-fresh` ⇒ rc=0；`--file` M23/M24 单册 ⇒ rc=0。
- `make check` ⇒ rc=0（`repository checks (L1): PASS`）；`check-knowledge-refs` rc=0；`check-task-number-refs --check` rc=0；`check-dirs` rc=0；`check-manifests-guard` rc=0。
- 仓库根执行运行期证据目录内的 `run.sh`：主工作树 ⇒ rc=2 拒绝（`refusing to run in the main worktree`）；任务 worktree ⇒ rc=0 PASS。
- 独立注入 A（Makefile 追加 `MILESTONES_M20 := .tao/knowledge/milestones-m20.md`）⇒ `check_dead_refs` rc=1 报 `Makefile:2518: .tao/knowledge/milestones-m20.md`；`cp`+md5 还原（md5 `75a9c8f6…` 一致）⇒ rc=0。
- 独立注入 B（恢复 `DEFAULT_BIT` 指向 `hdl/board-genesys2/out/top_genesys2_vast_50mhz.bit`）⇒ rc=1 报 `tdd/unit/host/board_vast_smoke.py:45: hdl/board-genesys2/out/top_genesys2_vast_50mhz.bit`；`cp`+md5 还原（md5 `6e984d65…` 一致）⇒ rc=0。

**约束核验**：
- 变更集 7 项 == 完成区「修改文件」7 项（`git diff d59343715..HEAD` 逐块审阅，无越界）。
- `Makefile` 删 M20–M22 变量/循环，保留 M23/M24，`check-milestones-fresh` 行为不变（存在则校验口径保留）。
- `check_dead_refs.py` `SOURCE_TREE_RELATIVE_FIELDS = {("Corpus", "probe")}` 仅跳过 `Corpus.probe` 子树，无通配豁免。
- `milestones-m23.md` 仅第 31 行改写（1 行 `-`/1 行 `+`），表/段未破坏；事实句与 `m23-userland-003`/`m23-linux-001`/`m23-spec-001` 一致。
- 调用方兼容：`board_vast_smoke` 仅 `board_cfx_run.py` 函数级调用（不经 argparse），`hdl/README.md` 示例显式传 `--bit`；无隐性依赖默认 `--bit`。
- 新增注释无任务号/辩解句；完成区无运行期路径。

**判决**：Accepted。

#### 提交审计（architect）

- 档位：`WIP:`（reviewer 未验收，任务状态 `待验收`）。
- 提交：`094516827f81e2ea356b0a7f2fca7e03b15d8882`（`WIP: m23-infra-006 清理 check_dead_refs 缺失与台账旧口径`）。
- 文件集对账：显式 staging 7 项 == 完成区「修改文件」7 项 == `git status -uall --short` 7 项，逐项闭合、无多提/漏提/越界；无 `.manifests.toml` 受管目录命中。
- 独立重跑：`check_dead_refs` rc=0（0 missing/3 non-live）；`check_semihosting_timebase --self-test` rc=0、实树 rc=0；`board_vast_smoke --help`/`--selftest` rc=0、无参数 rc=2、缺 `--bit`（带 board-dir/image）rc=2；`check-milestones-fresh`（全/M23/M24）rc=0；`check-knowledge-refs`/`check-task-number-refs --check`/`check-dirs` rc=0；`make check` rc=0。
- 注入（独立重做，`cp`+md5 还原，md5 与完成区一致 `75a9c8f6…`/`6e984d65…`）：A `Makefile` 加 `MILESTONES_M20 := …m20.md` ⇒ rc=1 报 `Makefile:2517`；B 恢复 `DEFAULT_BIT` ⇒ rc=1 报 `hdl/board-genesys2/out/…bit`；还原后 rc=0。
- 调用方兼容：`board_vast_smoke` 仅 `board_cfx_run.py` 以 `S.run_case`/`S.check_image_size`（函数级，不经 argparse，不受 `--bit` 影响）；`hdl/README.md` 调用示例已显式传 `--bit`。无受影响调用方。
- 合并前置：`git merge-base --is-ancestor master HEAD` 成立（master == 基线 `d59343715`），无需 rebase。
