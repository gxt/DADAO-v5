# m21-testcases-010: 随机差分——IDL 腿与逐指令差分

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-009`（布局/收缩可用）
**可并行分片**：否（`tests/fuzz/legs/idl.py`、`run.py` 单写者）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

IDL 是语义 golden。复用 `idl/tools/idl_exec_trace.py` 与 `idl_trace_common.py`，把随机镜像跑成 `idl/docs/trace-format.md` 的 JSONL，按 `seq` 对齐、失败定位到 `seq`+字段。

## 范围

1. `tests/fuzz/legs/idl.py`：镜像 → IDL trace（复用现有入口，不重写执行器）。
2. `tests/fuzz/run.py --engine idl`：批量（种子/清单/并发）、失败定位、退出码汇总。
3. 与 QEMU 无关的自校验：同一镜像两次运行 trace 逐字节相同（确定性）。

## 验收

1. 100 例批量跑通，trace JSONL 符合 `trace-format.md`（字段/排序/`rb0`/`rd0` 不列/`seq` 连续）。
2. 注入：改一条 trace 的 `val`（或删一条记录）⇒ 对齐断言 FAIL 并定位 `seq`；`cp`+md5 还原回绿。
3. 确定性：同镜像 ×2 的 trace md5 相同。
4. 只改 `tests/fuzz/`；不改 `spec/`/`contracts/`；不提交/不 push；完成区 ≤30、无运行期路径。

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
