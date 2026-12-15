# m21-gem5-024: SE Minor 下 forkprobe/execmem `panic: DADAO ILLI` 既有现象（新发现 P3）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-020`（合入后；同组件 gem5 串行；与 021/022/023 按主会话排序）
**可并行分片**：否（`sim/gem5/patches/**` 单写者）
**预估**：6–10 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树）

## 背景（来自 020/019 验收）

`m21-gem5-020` 与 `019` 备注：在 SE Minor 模式下，`m21-gem5-017` 的 `forkprobe`/`execmem` 探针于基线与修后同一点 `panic: DADAO ILLI`（输出前缀相同），属既有现象、非 019/020 引入；017 探针回归按 atomic。需定位该 panic 的根因（指令/地址/异常原因/是否 SE Minor 下 `m21-gem5-017` 的 clone/exec 串行化或 ILLI 判定路径），判断是 git 既有探针限制、SE Minor 功能缺陷、还是 `m21-gem5-017` 修复不完整；按 spec 真源最小修复或给出合规处置（known-diff/探针调整需 reviewer 判定），并补可达 FAIL 证据。

## 目标

1. 复现 `forkprobe`/`execmem` 在 SE Minor 下的 `panic: DADAO ILLI`（记录输入 ELF/引擎/命令/完整日志/退出码），与 atomic/timing 对照；定位触发点（哪条 PC/指令/异常向量/是否执行了非法指令或 fetch 对齐/数据布局）。
2. 按 `sdd/spec/`/`contracts/` 判断正确行为并最小修复（gem5 SE Minor 或探针/guest 侧；不改 ISA 语义/`sdd/`）；若属既有探针/Semihosting 限制，给证据与合规登记/探针修正。
3. 回归：`m21-gem5-017` atomic forkprobe 59/59/execmem ok 不回退；FS 275 Minor 不回归；三 CPU 代表集；注入红/`cp`+md5 还原绿。

## 验收

1. 复现根因表（PC/指令/异常/栈/寄存器证据）与处置；`forkprobe`/`execmem` SE Minor 行为由红转绿或给出合规结论 + 证据。
2. 回归：017 atomic、FS 275 Minor、SE 代表集不回归；注入（关修复/改回）⇒ 红、`cp`+md5 还原重建绿。
3. 门控：私有 gem5 树 `check-patch-tree --source-state gem5` OK、全量 patch-tree 0 problem、`check-gem5-decode`、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs`、`check-manifests-guard` rc=0；`sdd/` 0 改；未提交/不 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
4. 证据固定运行期证据目录 `run.sh`（复现/对照/回归/注入/门控）+ 日志/`*_EXIT`。

## 约束

- 只改 `sim/gem5/patches/**` + `sim/gem5/series` + `sim/gem5/changelog.md` + 任务书（探针/证据脚本在运行期证据目录；若属既有探针问题按现行位置最小改并披露）；不改 `sdd/`/ISA；不提交/不 push；私有树重建/导出。
- 结论以现场证据为准；不凭记忆；不扩大为无关重构。

## 待裁定

- 无（若证实需改 guest 测试程序/契约语义，写本段交主会话/用户）。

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
