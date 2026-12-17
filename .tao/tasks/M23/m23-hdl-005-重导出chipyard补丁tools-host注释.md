# m23-hdl-005: 重导出 chipyard 补丁中 3 处 `tools/host` 旧注释

**模块**：hdl
**项目里程碑**：M23
**依赖**：无（chipyard 组件单写者；开工前确认无其它 chipyard 任务在写）
**可并行分片**：否
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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
