# m21-testcases-014: 随机差分——gem5 腿

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-011` + gem5 trace producer（`m21-gem5-003`）
**可并行分片**：是（`legs/gem5.py` 与 015 文件不交）
**预估**：3–4 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

gem5 SE 已有逐指令 trace producer（`m21-gem5-003`）。本件把 fuzz 镜像接进去，做 IDL↔gem5 差分（L3 抽样）。

## 范围

1. `tests/fuzz/legs/gem5.py`：镜像 → gem5 SE 运行 + trace/签名/退出码（复用 003 的 producer 与 `tests/ee-tiny/run_inst_tiny.py` 的 gem5 腿）。
2. `driver.py` 支持 `--engine gem5`；失败定位 `seq`+字段。

## 验收

1. 50 例 IDL↔gem5 逐字段一致；差异按 `known-diff` 显式登记。
2. 注入：改 gem5 侧一条 trace ⇒ FAIL 且定位；`cp`+md5 还原回绿。
3. 只改 `tests/fuzz/`；不改 `spec/`/`contracts/`；不提交/不 push；完成区 ≤30、无运行期路径。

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
