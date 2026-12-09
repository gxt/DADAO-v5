# m21-gem5-013: SE 未对齐访问 MALIGN 投递（`faults.hh:81` 改投递 guest MALIGN）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-008`（Minor SE 完整度，验收后派）
**可并行分片**：否（`faults.hh`/异常路径单写者）
**预估**：4–6 h（无同类、粗估）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树）

## 背景（008 证据）

`m21-gem5-008` 发现 gem5-SE 未对齐 guest 访问在 `faults.hh:81` **panic host abort**，不投递 guest MALIGN；4 例复现（`pthread_cancel`/`flockfile-list`/`pthread_cond_wait-cancel_ignored`/`raise-race`），**atomic 同样 panic**（非 Minor 专属，是 SE 通用缺陷）。

## 范围

1. `faults.hh:81` 改为**投递 guest MALIGN**（`MalignInstruction`）而非 host panic abort。
2. 覆盖上述 4 例 + atomic/timing 回归。
3. 只改 `components/gem5/patches/**`。

## 接口规范

- 输入：`src/arch/dadao/faults.hh`、`inst.cc`（MALIGN 投影）、`m21-gem5-008` 的 4 例证据。
- 输出：SE 未对齐访问投递 guest MALIGN + 4 例回归证据。
- 约束：不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号；只改 `components/gem5/patches/**` + 本任务书。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 4 例（`pthread_cancel`/`flockfile-list`/`pthread_cond_wait-cancel_ignored`/`raise-race`）不再 host panic，投递 guest MALIGN（行为与 QEMU/RTL 一致）。
2. 不回归 atomic/timing（合法对齐访问不受影响；原本 panic 的 4 例按 guest MALIGN 语义收口）。
3. **注入**：把 `faults.hh` 改回 panic ⇒ 4 例 host abort FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/gem5/patches/**`（+ 本任务书）；私有 gem5 树构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：未对齐访问的 guest MALIGN 是否需区分「取指未对齐（IALIGN）」vs「数据未对齐（MALIGN）」——按 `spec/SimRISC` 口径，先查原文再定；本件只修数据侧（`faults.hh:81`）。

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
