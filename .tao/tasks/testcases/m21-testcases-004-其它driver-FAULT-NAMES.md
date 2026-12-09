# m21-testcases-004: 其它 3 个 driver 的 `FAULT_NAMES` 全域收缩

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-003`（libc driver `FAULT_NAMES` 修正，验收后派）
**可并行分片**：否（3 个 driver 文件分属不同 suite，但同口径收缩、单写者）
**预估**：1–2 h（无同类、粗估）
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树 + 相关 suite 复跑）

## 背景

`m21-testcases-003` 修了 `tests/ee-user/run_libc_test_user.py` 的全域 `FAULT_NAMES`（`range(0x80,0xC0)` 覆盖 128–255、`elif rc > 128` 死分支，guest signal 死亡被误标 `CFX<..>`）。reviewer 确认全仓还有 3 处同模式：`tests/ee-tiny/run_embench_tiny.py`、`tests/ee-user/run_embench_user.py`、`tests/ee-user/run_llvm_ts_user.py`。

## 范围

1. 对上述 3 个 driver 收缩/修正 `FAULT_NAMES` 与 `rc > 128` 分支，与 `m21-testcases-003` 同口径。
2. 不改 gem5 / `spec/` / `contracts/`；只改这 3 个 driver 文件。

## 接口规范

- 输入：3 个 driver（`run_embench_tiny.py` / `run_embench_user.py` / `run_llvm_ts_user.py`）、`m21-testcases-003` 的口径。
- 输出：修正后的 3 个 driver + 相关 suite 分类复跑证据。
- 约束：不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号；只改这 3 个 driver + 本任务书。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 3 个 driver 的 signal/CFX 分类探针：guest signal 死亡不再笼统标 `CFX<..>`；`rc > 128` 分支可达。
2. 现有 suite 分类对照：embench tiny / embench user / llvm-ts user 的 known-fail / 分类口径不变或按新口径正确记录。
3. **注入**：把某 driver 的 `FAULT_NAMES`/`rc>128` 分支改回（恢复死分支）⇒ 分类 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改这 3 个 driver（`tests/ee-tiny/run_embench_tiny.py`、`tests/ee-user/run_embench_user.py`、`tests/ee-user/run_llvm_ts_user.py`）（+ 本任务书）；私有 gem5 树复跑，共享树只读；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：若修正会改变 3 个 suite 的 existing known-fail 集合（原 `CFX<..>` 归类项），需用户确认新口径；先验并登记，不改判据语义。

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
