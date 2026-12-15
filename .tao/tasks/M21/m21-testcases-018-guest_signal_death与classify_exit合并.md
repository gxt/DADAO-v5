# m21-testcases-018: 共享 guest_signal_death / classify_exit 与 4 driver 内嵌实现合并（ISS-m21-019）

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-017`（同模块 testcases 串行；017 合入后再派）
**可并行分片**：否（`tdd/` 驱动单写者）
**预估**：6–10 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景（ISS-m21-019）

共享 `guest_signal_death`/`classify_exit` 与 `m21-testcases-005` 的 4 个 driver 内嵌实现同口径未合并（DRY）：`tdd/ee-tiny/run_picolibc_tests_tiny.py`、`tdd/ee-tiny/run_embench_tiny.py`、`tdd/ee-user/run_embench_user.py`、`tdd/ee-user/run_llvm_ts_user.py` 等存在重复分类逻辑，后续改动易漂移。

## 目标

1. 盘点共享实现与 4 driver 内嵌实现的同口径/差异（逐 driver 列出分类规则差异，避免合并后改变已有正确分类）。
2. 抽取/收敛为共享 helper（`tdd/shared/` 或既有共享模块），4 driver 改调用共享实现；保持各 driver 既有判据与输出格式不变（除非确为 bug，须单独举证）。
3. 补一致性探针/对照（同一输入经共享与旧逻辑分类结果一致；保留可达 FAIL）。

## 验收

1. 4 driver 改为共享实现后，代表用例/探针分类结果逐项与改前一致（列 A/B 逐项输出）；重复逻辑消除（diff 证据）。
2. 可达 FAIL：注入改共享分类规则或漏接一个 driver ⇒ 探针/断言红；`cp`+md5 还原绿。
3. 门控：`check-knowledge-refs`、`check-index-blobs`、`check-manifests-guard`、`check-task-number-refs`、相关 `tdd/` 门控 rc=0；`sdd/` 0 改；不改 `sdd/` 语义；未提交/不 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
4. 证据落运行期证据目录 `run.sh` + 日志/`*_EXIT`。

## 约束

- 只改 `tdd/**` + 任务书（不改 `sim/gem5`、不改 `sdd/`；若发现需改 gem5 行为写待裁定）。
- 不改变既有分类口径/输出契约；任何差异先举证再由主会话裁定。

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
