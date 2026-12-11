# m21-testcases-015: 随机差分——RTL 腿

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-011` + RTL trace producer（`m21-chipyard-025`）
**可并行分片**：是（`legs/rtl.py` 与 014 文件不交）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（小批 RTL 仿真）

## 背景

RTL 侧已有逐指令 trace producer（`m21-chipyard-025`）。本件把 fuzz 镜像接进去，做 IDL↔RTL 差分（小规模、节点批、进程复用、`+verbose` 流解析）。

## 范围

1. `tests/fuzz/legs/rtl.py`：镜像 → chipyard Verilator 运行 + trace/签名/退出码（复用 025 与 `tools/chipyard/inst_sweep.py` 的装载）。
2. `driver.py` 支持 `--engine rtl`；失败定位 `seq`+字段；批跑控制（进程复用、超时、日志）。

## 验收

1. 30 例 IDL↔RTL 逐字段一致；差异按 `known-diff` 显式登记。
2. 注入：改 RTL 侧一条 trace ⇒ FAIL 且定位；`cp`+md5 还原回绿。
3. 只改 `tests/fuzz/`；不改 RTL 语义、不改 `spec/`/`contracts/`；不提交/不 push；完成区 ≤30、无运行期路径。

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
