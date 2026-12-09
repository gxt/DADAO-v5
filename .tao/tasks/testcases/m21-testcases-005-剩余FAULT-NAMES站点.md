# m21-testcases-005: 剩余 4 站 `FAULT_NAMES`/`FAULT_CODES` 全域/误标

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-004`（3 driver 收缩，验收后派）
**可并行分片**：否（4 站分属不同 suite/unit，但同口径收缩、单写者）
**预估**：1–2 h（无同类、粗估）
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树 + 相关 suite/unit 复跑）

## 背景

`m21-testcases-003`/`-004` 已修 `run_libc_test_user.py` + 3 个 driver 的全域 `FAULT_NAMES`/`rc>128` 死分支。reviewer 发现仍有 4 站同模式未穷尽：

- `tests/ee-tiny/run_picolibc_tests_tiny.py`：`FAULT_CODES` 全域，733 行按 `machine fault CFX<..>` 判 blocked，注释把 0x86 当 CFX6；
- `tools/testcases/arch/run_m5_e2e.py`、`tools/testcases/unit/run_codegen_e2e.py`、`tools/testcases/unit/run_elf_e2e.py`：全域 `range(0x80,0xC0)`。

## 范围

1. 对上述 4 站按 003/004 同口径收缩/修正 `FAULT_NAMES`/`FAULT_CODES` 与 `rc > 128` 分支。
2. 不改 gem5 / `spec/` / `contracts/`；只改这 4 个文件。

## 接口规范

- 输入：4 个文件（`run_picolibc_tests_tiny.py` / `run_m5_e2e.py` / `run_codegen_e2e.py` / `run_elf_e2e.py`）、`m21-testcases-003`/`-004` 的口径。
- 输出：修正后的 4 文件 + 相关 suite/unit 分类复跑证据。
- 约束：不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号；只改这 4 文件 + 本任务书。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 各站 signal/CFX 分类探针：guest signal 死亡不再笼统标 `CFX<..>`；`rc > 128` 分支可达（不再死分支）。
2. 现有 suite/unit 分类对照：picolibc tiny / m5 e2e / codegen e2e / elf e2e 的 known-fail / 分类口径不变或按新口径正确记录。
3. **注入**：把某站 `FAULT_NAMES`/`FAULT_CODES`/`rc>128` 分支改回（恢复死分支）⇒ 分类 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改这 4 文件（`tests/ee-tiny/run_picolibc_tests_tiny.py`、`tools/testcases/arch/run_m5_e2e.py`、`tools/testcases/unit/run_codegen_e2e.py`、`tools/testcases/unit/run_elf_e2e.py`）（+ 本任务书）；私有 gem5 树复跑，共享树只读；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：若修正改变 existing known-fail 集合（原 `CFX<..>` 归类项），需用户确认新口径；先验并登记，不改判据语义。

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
