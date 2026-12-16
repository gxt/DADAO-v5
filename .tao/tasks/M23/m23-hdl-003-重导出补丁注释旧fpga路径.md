# m23-hdl-003: 重导出补丁注释里的旧 `fpga/` 路径

**模块**：hdl
**项目里程碑**：M23
**依赖**：无（原 `m21-chipyard-047` 阻塞已随 M21 归档解除）；开工前确认 `hdl/chipyard` 无在途写者（组件单写者）
**可并行分片**：否（chipyard 单写者）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始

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
