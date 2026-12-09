# m21-gem5-012: Minor SE `statvfs` 失败（`f_bsize`/`f_blocks` 返回 0）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-008`（Minor SE 完整度，验收后派）
**可并行分片**：否（`inst.cc`/SE syscall 路径单写者）
**预估**：2–4 h（无同类、粗估）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树）

## 背景（008 证据）

`m21-gem5-008` 发现 Minor SE `regression/statvfs` 失败：Minor 下 `f_bsize=0`/`f_blocks=0`，atomic 通过（reviewer 双侧各 2 次复现，非偶发）。

## 范围

1. 根因先查 `statvfs`/`fstatfs`/`f_bsize` 在 Minor 的返回路径（SE syscall 实现 + Minor 下 `statvfs` 结构填充），定位为何 Minor 下 `f_bsize`/`f_blocks` 归 0。
2. 修 gem5（只 `components/gem5/patches/**`）；改后跑 libc `statvfs` 定向 + 全量 libc 337 回归。
3. 不回归 atomic（`statvfs` 仍通过）。

## 接口规范

- 输入：`src/arch/dadao/`（SE syscall / `statvfs`）、`m21-gem5-008` 的 `regression/statvfs` 证据。
- 输出：`statvfs` Minor 修复 + libc 回归证据。
- 约束：不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号；只改 `components/gem5/patches/**` + 本任务书。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. `regression/statvfs` 在 Minor 下 PASS（`f_bsize`/`f_blocks` 非 0，与 atomic 一致）。
2. 全量 libc 337 回归不退化（Minor/atomic 对照）。
3. **注入**：把修复回退（`f_bsize`/`f_blocks` 归 0）⇒ `statvfs` FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/gem5/patches/**`（+ 本任务书）；私有 gem5 树构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：若根因是 `statvfs` syscall 在 Minor 下走 functional 读路径（与 `m21-gem5-010` 同源），并入 010 并关闭本件；否则独立修。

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
