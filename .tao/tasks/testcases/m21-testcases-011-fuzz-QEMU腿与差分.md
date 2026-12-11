# m21-testcases-011: 随机差分——QEMU 腿与两方差分驱动

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-010`
**可并行分片**：否（`tests/fuzz/legs/qemu.py`、`driver` 单写者）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

IDL↔QEMU 是第一对可运行差分。QEMU 用 `qemu-system-dadao` 跑同一 ELF，trace 走现有 `idl_qemu_trace.py` 或等价（如无现成 hook，按 `tests/ee-tiny/run_inst_tiny.py` 的 QEMU 腿取签名/退出，trace 用现有工具）。

## 范围

1. `tests/fuzz/legs/qemu.py`：镜像 → QEMU 运行 + trace/签名/退出码。
2. `tests/fuzz/driver.py`：IDL↔QEMU 按 `seq` 对齐、字段比对、失败定位、报表（JSON）。
3. Makefile：`check-isa-fuzz` 冒烟入口（100 例，种子固定）。

## 验收

1. 100 例 IDL↔QEMU 逐字段一致（或差异按 `known-diff` 显式登记，不得静默）。
2. 注入：改 QEMU 侧一条 trace/签名 ⇒ 差分 FAIL 并定位；`cp`+md5 还原回绿。
3. 报表含种子/清单哈希/失败 `seq`+字段。
4. 只改 `tests/fuzz/` + Makefile（如需 target）+ 任务书；不改 `spec/`/`contracts/`；不提交/不 push。
5. 完成区 ≤30、无运行期路径。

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
