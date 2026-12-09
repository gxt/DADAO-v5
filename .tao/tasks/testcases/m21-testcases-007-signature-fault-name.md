# m21-testcases-007: `signature.py` fault_name 全域收缩

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-005`（剩余 4 站 FAULT 收缩，验收后派）
**可并行分片**：否（`tests/shared/signature.py` 单写者）
**预估**：1 h（无同类、粗估）
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树 + 相关 suite 复跑）

## 背景

`m21-testcases-005` 收口后，reviewer 发现 `tests/shared/signature.py:78` 的 `fault_name` 仍对 0x80–0xBF 全域造 `CFX<..>`，活调用方 `run_ansibench_tiny.py:492`、`run_picolibc_clock_probe.py:246`。另记：三 e2e 的 `guest_signal_death` 证据源在 qemu 下恒无，靠 `128<rc<=192` 兜底，将来接 gem5 需改 sim log（本件不处理 gem5 接入，只登记）。

## 范围

1. `signature.py` 的 `fault_name` 收缩（与 003/004/005 同口径），修正 0x80–0xBF 全域 `CFX<..>`。
2. 覆盖两个活调用方（`run_ansibench_tiny.py`、`run_picolibc_clock_probe.py`）。
3. 不改 gem5 / `spec/` / `contracts/`；只改 `tests/shared/signature.py` + 本任务书。

## 接口规范

- 输入：`tests/shared/signature.py`、两个调用方、`m21-testcases-005` 的口径。
- 输出：修正后的 `fault_name` + 相关 suite 复跑证据。
- 约束：不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号；只改 `tests/shared/signature.py` + 本任务书。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. `fault_name` 对 0x80–0xBF 不再笼统造 `CFX<..>`；分类探针正确。
2. 现有 suite（ansibench tiny / picolibc clock probe）分类对照不变或按新口径正确记录。
3. **注入**：把 `fault_name` 改回全域 `CFX<..>` ⇒ 探针 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `tests/shared/signature.py`（+ 本任务书）；私有 gem5 树复跑，共享树只读；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：若修正改变 existing known-fail 集合，需用户确认新口径；先验并登记，不改判据语义。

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
