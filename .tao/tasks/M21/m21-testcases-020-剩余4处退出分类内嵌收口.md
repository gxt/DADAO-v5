# m21-testcases-020: 剩余 4 处退出分类内嵌收口（018 reviewer 建议）

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-019`（同模块 testcases 串行；019 合入后）
**可并行分片**：否（`tdd/` 单写者）
**预估**：6–10 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

`m21-testcases-018` reviewer 遗留：范围外仍有 4 处同口径内嵌退出分类实现——`tdd/ee-user/run_libc_test_user.py`（签名 `(case, rc)`）及 `tdd/tools/arch/run_m5_e2e.py`、`tdd/tools/unit/run_codegen_e2e.py`、`tdd/tools/unit/run_elf_e2e.py`；建议另立收口任务，使 `classify_guest_exit`/`guest_signal_death` 口径全仓统一。

## 目标

1. 盘点 4 处内嵌实现与 `tdd/shared/signature.py` 的 `classify_guest_exit`/`guest_signal_death`/`classify_exit` 差异；确认 `run_libc_test_user.py` 的 `(case, rc)` 签名与分类字面量兼容路径。
2. 收敛 4 处到共享实现（必要时给共享 helper 增参数/适配器，不破坏既有调用方），保持各工具输出格式/判据/状态映射不变；不改变 017/018 已确立的 signal/CFX15 口径。
3. 补一致性 A/B 探针与可达 FAIL（覆盖 4 个调用方）；更新 `tdd/shared/README.md`。

## 验收

1. 4 处改接共享实现后，代表/窗口/碰撞/保留码字面量与分叉点基线逐格零差异（现场 A/B 覆盖计数给出）；重复逻辑消除（diff 证据）。
2. 可达 FAIL：改共享规则或漏接任一调用方 ⇒ 探针/断言红；`cp`+md5 还原绿。
3. 门控：`check-knowledge-refs`、`check-index-blobs`、`check-manifests-guard`、`check-task-number-refs`、`check-tests-index`、`check-interface`、`check-run-artifacts`、`check-semihosting-timebase` 等 rc=0；`sdd/` 0 改；未提交/不 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
4. 证据固定运行期证据目录 `run.sh`（默认/探针/回归/注入/门控）+ 日志/`*_EXIT`；主树执行拒绝 rc=2；不改 `sim/gem5`、`sdd/`。

## 约束

- 只改 `tdd/**` + 任务书；不改 `sdd/`/gem5；不改变输出格式/判据口径。
- 若某调用方分类口径确有差异且合并会改行为，先列差异写「待裁定」，不擅自统一。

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
