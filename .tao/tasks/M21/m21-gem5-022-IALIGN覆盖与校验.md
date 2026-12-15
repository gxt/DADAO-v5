# m21-gem5-022: IALIGN 覆盖与校验（ISS-m21-015）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-019`（同组件串行，合入后）
**可并行分片**：否（`sim/gem5/patches/**` 单写者）
**预估**：6–10 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树）

## 背景（ISS-m21-015）

`m21-gem5-013` 只修了数据侧 MALIGN 投递（SIGBUS/BUS_ADRALN）；**IALIGN**（取指地址未对齐，`ip[1:0] ≠ 0`）在 gem5 SE/FS 测试中未覆盖（无 task/无断言），是已知覆盖缺口。

## 目标

1. 从 `sdd/spec/SimRISC-00`（IALIGN/取指对齐）派生独立定向用例（不依赖 gem5 自身预期作 golden），覆盖 SE/FS、atomic/timing/minor（若 SE 适用），以及 QEMU/RTL 对照（按现有平台能力）；明确 IALIGN 触发条件、cause/退出表现。
2. 若 gem5 对 IALIGN 处理缺失/错误：最小修复并回归；若已正确：补覆盖判据/断言（落测试/运行期证据，不改语义），使未来回归可捕获。
3. 不改 ISA/契约语义；不改 `sdd/`；改动范围符合 gem5/testcases 既有规范（若只加证据/测试脚本则按运行期证据落，若入 `tdd/` 则先写清）。

## 验收

1. 定向用例由 spec 派生并与 QEMU（及 RTL 若有）对拍；SE/FS/CPU 类型覆盖矩阵与结果表；至少一条可达 FAIL 注入（破坏 IALIGN 判定/取指对齐）⇒ 断言红、`cp`+md5 还原绿。
2. 回归：`m21-gem5-013` MALIGN/数据侧用例、SE/FS 代表集不回归；三 CPU 对照（适用处）。
3. 门控：私有 gem5 树 `check-patch-tree --source-state gem5` OK、全量 patch-tree 0 problem、`check-gem5-decode`、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs`、`check-manifests-guard` rc=0；`sdd/` 0 改；未提交/未 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
4. 证据固定运行期证据目录 `run.sh`（派生/复现/三平台对照/注入/门控）、日志与 `*_EXIT`；独立 oracle 来自 spec，不从 gem5 生成期望。

## 约束

- 只改 `sim/gem5/patches/**` + `sim/gem5/series` + `sim/gem5/changelog.md` + 任务书（若新增测试脚本，按现有测试目录/运行期证据规范；不擅改 `sdd/`）；组件补丁私有树重建/导出；不提交/不 push。

## 待裁定

- 无（测试落点若需加入 `tdd/` 共享套件，写本段由主会话确定）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待工程师填写）

#### 第 1 轮 reviewer 验收
（待审查者填写）
