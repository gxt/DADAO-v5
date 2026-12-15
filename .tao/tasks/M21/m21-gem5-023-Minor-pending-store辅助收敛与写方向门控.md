# m21-gem5-023: Minor pending-store 辅助收敛/SE 写方向门控/field trace retry（ISS-m21-016）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-019`（同组件串行；019 负责 SE 半主机读方向修复，本件处理其余同源项）
**可并行分片**：否（`sim/gem5/patches/**` 单写者）
**预估**：8–12 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树）

## 背景（ISS-m21-016）

`m21-gem5-010`/`014` 的 FS semihosting pending-store overlay 留有三项：
1. Minor 两套 pending-store 辅助（`overlayPendingStores`/`hasPendingStores`）三队列遍历重复；
2. SE semihosting 写方向当前不可达未门控（若将来可达需正确行为）；
3. FS field trace 激活时写方向 retry 走 `fieldTraceAbort` 丢记录。

与 `ISS-m21-021`（SE 读方向，由 `m21-gem5-019` 修）同源；**019 已同时修掉 SE 写方向未门控项**（写门控去 `FsWorkload` 限制 + `SyscallRetryFault`），本件做收敛/field trace 剩余项并对 SE 写方向回归核验，不重复实现。

## 目标

1. 按 `m21-gem5-019` 落地后的实际实现，收敛重复的 pending-store 辅助为单一路径（保持等价语义；三队列遍历差异写清）。
2. SE 写方向：**019 已补齐并验证**；本件只回归核验其行为/断言不回归，并确保收敛后仍保持一致。
3. FS field trace 激活时写方向 retry：修复 `fieldTraceAbort` 丢记录（保记录且正确 retry）并加定向验证。
4. 不改 ISA/契约语义；不改 `sdd/`；兼容既有 `m21-gem5-010/014/019` 场景。

## 验收

1. 三队列遍历/辅助收敛：diff 显示重复消除、行为等价（定向例覆盖 FS 读/写方向、SE 读/写、field trace 激活）；
2. SE 写方向可达性门控/补齐有明确断言与注入（关闭门控或破坏 retry ⇒ 红；`cp`+md5 还原绿）；
3. 回归：FS 275 Minor、SE 代表集、`m21-gem5-010/014/019` 用例不回退；
4. 门控：私有 gem5 树 `check-patch-tree --source-state gem5` OK、全量 patch-tree 0 problem、`check-gem5-decode`、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs`、`check-manifests-guard` rc=0；`sdd/` 0 改；未提交/未 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
5. 证据固定运行期证据目录 `run.sh`、日志与 `*_EXIT`；独立 oracle 来自 `sdd/spec/`，不从 gem5 生成期望。

## 约束

- 只改 `sim/gem5/patches/**` + `sim/gem5/series` + `sim/gem5/changelog.md` + 任务书；组件补丁私有树重建/导出；不提交/不 push。
- 若 019 的实现改变相关函数名/接口，以 019 合入后基为准并在完成区说明；不重复做 019 已修内容。

## 待裁定

- 无（若发现必须改 gem5 用户可见默认参数/语义，写本段由主会话转用户）。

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
