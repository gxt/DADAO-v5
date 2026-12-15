# m21-testcases-017: gem5 SE signal 日志接入 judge（ISS-m21-018）

**模块**：testcases
**项目里程碑**：M21
**依赖**：无（与 gem5 组件修改无直接依赖；同模块 testcases 串行）
**可并行分片**：否（`tdd/` 测试驱动/判据单写者）
**预估**：6–10 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景（ISS-m21-018）

gem5 SE 的 signal 行打在 `gem5.log` 而非调用方 console；`0x8F` 等在 gem5 下按无证据 `CFX15` 归类（与 `m21-testcases-005` F-c 同条）。需把 gem5 日志传入 judge，使 guest signal/退出分类有证据、不误标 `CFX15`。

## 目标

1. 定位现有 judge/退出分类代码路径（`tdd/ee-user`/`tdd/ee-tiny`/`tdd/shared` 等驱动与 signature/judge）；用实际 gem5 SE signal 例复现“日志在 gem5.log、console 无证据 ⇒ 误标 CFX15”。
2. 修改 judge/调用方：把 gem5 日志（或解析后的 signal 证据）传入分类；区分真实 guest signal 与无证据路径，避免 CFX15 兜底误标；保持 QEMU/宿主路径兼容。
3. 补定向探针/用例（含 0x8F 等信号）与可达 FAIL 注入；更新相关 driver 判据；不改 ISA/契约语义、不改 `sdd/`。

## 验收

1. 复现前后对照：目标例的 signal/退出分类由无证据 CFX15 变为有证据分类（列出输入/期望/实际）；QEMU/宿主/既有 005 系列判据不回归。
2. 可达 FAIL：注入去掉 gem5 log 传入或改回 CFX15 兜底 ⇒ 断言红；`cp`+md5 还原绿（真实输出/退出码）。
3. 门控：`check-knowledge-refs`、`check-index-blobs`、`check-manifests-guard`、`check-task-number-refs`、相关 `tdd/` 门控 rc=0；`sdd/` 0 改；未提交/不 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
4. 证据落运行期证据目录 `run.sh`（复现/回归/注入/门控）+ 日志/`*_EXIT`。

## 约束

- 只改 `tdd/**`（驱动/judge/测试）+ 任务书；不改 `sdd/`；不改 gem5 引擎（本件是 judge/测试侧；若需 gem5 引擎改动写待裁定给主会话）。
- 以现场真实日志/退出码为准，不凭记忆。

## 待裁定

- 无。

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
