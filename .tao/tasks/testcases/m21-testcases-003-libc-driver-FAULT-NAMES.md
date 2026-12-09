# m21-testcases-003: libc driver `FAULT_NAMES` 与 `rc>128` 死分支

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-gem5-008`（Minor SE 完整度，验收后派）
**可并行分片**：否（`tests/ee-user/run_libc_test_user.py` 单写者）
**预估**：1–2 h（无同类、粗估）
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树 + libc 337 复跑）

## 背景（008 证据）

`tests/ee-user/run_libc_test_user.py` 的 `FAULT_NAMES` 覆盖 128–255 全域，`elif rc > 128` 为**死分支**，所有 guest signal 死亡被标 `CFX<..>`（`m21-gem5-008` reviewer 发现）。

## 范围

1. 修 `FAULT_NAMES` 与 `rc > 128` 分支（让 guest signal 死亡正确分类，而非笼统 `CFX<..>`）。
2. 先验是否影响 known-fail/分类口径；修后复跑 libc 337 分类。
3. 只改 `tests/ee-user/run_libc_test_user.py`。

## 接口规范

- 输入：`tests/ee-user/run_libc_test_user.py`、`m21-gem5-008` 的分类证据。
- 输出：修正后的 driver + libc 337 分类复跑证据。
- 约束：不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号；只改 `tests/ee-user/run_libc_test_user.py` + 本任务书。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. `FAULT_NAMES` 修正后 guest signal 死亡不再笼统标 `CFX<..>`；`rc > 128` 分支可达（不再是死分支）。
2. libc 337 分类复跑：known-fail/分类口径不变或按新口径正确记录（不静默豁免）。
3. **注入**：把 `FAULT_NAMES`/`rc>128` 分支改回（恢复死分支）⇒ 分类 FAIL（或死分支告警）；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `tests/ee-user/run_libc_test_user.py`（+ 本任务书）；私有 gem5 树复跑，共享树只读；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：若修正分类会改变 existing known-fail 集合（原 `CFX<..>` 归类项），需用户确认新口径；本件先验并登记，不改判据语义。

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
