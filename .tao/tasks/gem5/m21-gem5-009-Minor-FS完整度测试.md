# m21-gem5-009: gem5 Minor FS Tiny 完整度测试（≤4 h）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-002`（已验证；Minor Tiny FS 可用）
**可并行分片**：是（与 `m21-gem5-008` SE 测试并行；共享 gem5 二进制只读，suite 不同）
**预估**：4 h（用户 2026-12-09 给定上限；超时按已完成部分收口）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（共享 gem5 构建产物 + 运行期证据目录）

## 背景

`m21-gem5-002` 已验证 Minor Tiny FS 能跑单镜像；`m21-gem5-003` 只做了逐指令对拍。用户 2026-12-09 要求：**gem5 Minor 的 SE/FS 分别做比较完整的测试，规模控制在 4 小时内**。本件做 FS 侧；SE 侧见 `m21-gem5-008`。

## 范围

1. 使用主会话提供的**共享 gem5 二进制**（master 113 patch，已 build；不重建、不改 `components/**`）。
2. 主判据：`tests/ee-tiny/run_inst_tiny.py --platforms gem5 --gem5 <GEM5> --gem5-args '--cpu-type minor' --jobs 24 --json-out <EV>/inst-gem5-minor.json`，目标 **275 个 inst 镜像全量**。判据按脚本现场派生（签名槽 + 退出码）；不得只看 rc。
3. 若 4 h 有余：追加 `--platforms qemu,gem5` 的**代表集**（按册/指令族均匀抽 50–70 镜像）做双平台签名对照；全量三平台不在本件预算内。
4. 记录每个镜像的 pass/fail/timeout/blocked（签名不一致、退出码、超时、工具链/环境），失败保留镜像名、册、日志路径、首条差异。
5. 检查 gem5 FS 是否支持 `run_picolibc_tests_tiny.py`/`run_embench_tiny.py` 的 gem5 engine；不支持则明确记录「不适用 + 证据」（当前 argparse 只有 qemu/chipyard，预计不适用，但必须现场确认）。
6. 4 h 墙钟上限：证据目录记录 START/END；到点停止并按已完成部分收口，剩余镜像标「未跑」。

## 接口规范

- 输入：共享 gem5 二进制、`tests/ee-tiny/run_inst_tiny.py`、`tests/inst/**`、运行期证据目录。
- 输出：FS 测试报告（JSON + 摘要）、失败/超时清单、精确命令与墙钟；本任务书完成区。
- 约束：**不改** `components/**`、`tests/**`、`spec/`、`contracts/`、`.tao/contracts/`；不重建 gem5；不跑 `make check-modules`（gate lock）；只写运行期证据目录 + 本任务书。

## 验收标准

1. 275 个 inst 镜像在 **gem5 FS Tiny + Minor** 下全量跑完（或 4 h 到点后按已完成 N 收口，明确未跑清单），给出 pass/fail/timeout/blocked 计数。
2. 失败/超时逐条有镜像名/册/rc/日志/首条差异；不得把 timeout/blocked 计入 pass。
3. 报告含精确命令、`$GEM5` md5/commit、START/END 墙钟；至少一个已知失败/超时被如实分类（负控）。
4. 若发现真实 Minor FS 缺陷，登记为 issue/后续任务（本件不修代码）。
5. 若追加双平台代表集，给出抽样口径、N、逐槽/退出码对照结果。

## 约束

不改仓库代码/配置；共享 gem5 只读；运行期证据目录内的 `run.sh` 必须可在任务 worktree 根执行且拒绝在主工作树执行；完成区 ≤30 行、无具体运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- T1：双平台代表集是否在 4 h 内追加（优先全量 gem5 Minor；有余再双平台）。
- T2：`run_inst_tiny` 的 gem5 超时默认值是否需按 275 全量调大；以脚本默认 + 现场记录为准，不写死。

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
