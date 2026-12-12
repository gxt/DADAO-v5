# m22-chipyard-013: chipyard 配置拆分（WumingConfigs.scala）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-005`（同组件单写者，005 完成后派单）
**可并行分片**：否（`chipyard` 补丁集与 `series` 单写者）
**预估**：4–8 h
**档位**：中改（配置拆分 + 重建对照，复核 ≤40 min）
**状态**：待开始
**派发条件**：`m22-chipyard-005` Accepted

## 背景

- `generators/chipyard/src/main/scala/config/DadaoConfigs.scala` 目前把三类内容放在同一文件：共享 fragment（`WithDadao*`）、两套地址图、Wuming Tiny/Vast 的全部配置类。
- wuqing 的配置已经单独成文件（`WuqingConfigs.scala`），并复用 `DadaoConfigs` 里的共享 fragment；Wuming 侧仍混在一起，阅读与维护成本高。
- 用户裁定：把 Wuming 的配置类拆成独立文件（形态与 `WuqingConfigs.scala` 一致），**配置名、参数、地址图、生成 RTL 均不变**。

## 目标

1. 新建 `generators/chipyard/src/main/scala/config/WumingConfigs.scala`，迁入：
   - `WumingTinyBaseConfig`、`WumingTinyConfig`、`WumingTinyTraceConfig`、`WumingTinyFPGAConfig`；
   - `WumingVastBaseConfig`、`WumingVastConfig`、`WumingVastFPGAConfig`。
2. `DadaoConfigs.scala` 保留**共享片段与地址图**，供 Wuming 与 wuqing 共用：
   - `WithDadaoTinyAddressMap`、`WithDadaoIncoherentCoherence`、`WithDadaoNoAtomicNoInterrupts`、`WithDadaoFPGA50MHz`、`WithDadaoVastAddressMap`；
   - `WumingTinyAddressMap`、`WumingVastAddressMap`（被上述 fragment 与 WumingConfigs 引用）。
   同一符号不得在两处定义。
3. 配置名与参数不变（`CONFIG=WumingTinyConfig` 等被 Makefile/脚本引用）；WumingConfigs 不新增/删除 profile。
4. `series` 由 `make_patch` 重导出（新增一行 `.../config/WumingConfigs.scala.patch`），不手改。
5. **可达 FAIL ≥1 路**：从新文件删掉一个被引用的配置类（或漏迁一个 fragment 的定义）⇒ elaboration 失败；恢复后通过。

## 验收（逐条贴真实 rc/输出）

1. 文件清单：`WumingConfigs.scala.patch` 与 `DadaoConfigs.scala.patch` 的行数；`grep` 证明 `Wuming*Config` 类只在 WumingConfigs、共享 fragment/地址图只在 DadaoConfigs。
2. 生成物对照：`WumingTinyConfig` 与 `WumingVastConfig` 各做一次 `make verilog`（或等价 elaborate），rc=0；与拆分前的生成文件集合一致；若 md5 不同，逐文件说明是否仅为注释/行号。
3. wuqing 不回归：`WuqingTinyConfig`（及 FPGA 变体）elaborate rc=0，证明共享 fragment 未被搬走。
4. 可达 FAIL（见目标 5），注入/还原 `cp`+md5。
5. 门控：`check-patch-tree` chipyard 段 0 problem、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0。
6. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-chipyard-013`；补丁只 `make_patch`。
- 只拆文件，不改任何 config 的参数/地址图/频率；不改 RTL 与 `spec/`/`contracts/`。
- 代码/注释不写任务号；注释只写事实（新规则）。
- 完成区不写运行期路径。

## 待裁定

- 地址图对象（`Wuming*AddressMap`）放 `DadaoConfigs` 还是随配置一起迁走：默认留 `DadaoConfigs`，因为共享 fragment 与 wuqing 引用它；若迁走需同时改 wuqing 的引用。
- 拆分后是否顺手把 `DadaoConfigs` 改名为更准确的名字（如 `DadaoFragments.scala`）：默认不改（改名会动 `series` 与引用，超出本任务）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
