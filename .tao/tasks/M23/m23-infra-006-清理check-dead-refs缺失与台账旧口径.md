# m23-infra-006: 清理 `check_dead_refs` 9 处基线缺失与 M23 台账旧口径

**模块**：infra
**项目里程碑**：M23
**依赖**：`m23-sdd-004`（`tools/infra/check_dead_refs.py`/`node_corpora.py` 迁 `sdd/flow/`，须先合入）
**可并行分片**：否（改 `Makefile`、`tdd/**`、`sdd/flow/**`、台账）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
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
