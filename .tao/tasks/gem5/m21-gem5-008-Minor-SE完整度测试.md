# m21-gem5-008: gem5 Minor SE 完整度测试（≤4 h）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-002`（已验证；Minor SE 可用）
**可并行分片**：是（与 `m21-gem5-009` FS 测试并行；共享 gem5 二进制只读，suite 不同）
**预估**：4 h（用户 2026-12-09 给定上限；超时按已完成部分收口）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（共享 gem5 构建产物 + 运行期证据目录）

## 背景

`m21-gem5-002` 已验证 Minor SE 能跑单 ELF；`m21-gem5-003` 只做了 FS 逐指令对拍。用户 2026-12-09 要求：**gem5 Minor 的 SE/FS 分别做比较完整的测试，规模控制在 4 小时内**。本件做 SE 侧；FS 侧见 `m21-gem5-009`。

## 范围

1. 使用主会话提供的**共享 gem5 二进制**（master 113 patch，已 build；不重建、不改 `components/**`）。
2. 在运行期证据目录创建 **SE 配置 wrapper**：向 `configs/dadao/se.py` 的 argv 注入 `--cpu-type minor`（不改仓库 config）；确认 `--two-phase` 等 timing 选项不被误传。
3. 按优先级跑以下 suite（全部 `--engine gem5-se`，`--jobs 24`，记录精确命令/rc/墙钟）：
   - **libc-test static**：`tests/ee-user/run_libc_test_user.py --engine gem5-se --link-mode static --gem5 <GEM5> --gem5-config <WRAPPER> --jobs 24 --json-out <EV>/libc-static.json`；目标全量（当前 337 case）。若 2 h 内未完，按 case 名字典序取前 N（N 现场记录）完成并明确标注「未跑全量」。
   - **llvm-ts static**：`tests/ee-user/run_llvm_ts_user.py --engine gem5-se --link-mode static --limit 30 --jobs 24 --gem5 <GEM5> --gem5-config <WRAPPER> --json-out <EV>/llvm-ts-30.json`；优先挑有代表性的 30 例（若脚本 `--only` 支持分组，按组取）。
   - **Embench/ansibench user**：先查 `tests/ee-user/run_embench_user.py`/`run_ansibench_user.py` 是否支持 `gem5-se`；支持则各跑全量或代表集，不支持则记录「不适用 + 证据」。
4. 分类统计：pass / fail / blocked（工具链/环境/超时）/ timeout；失败必须保留 case 名、rc、日志路径、首条差异；不得把 blocked/timeout 计入 pass。
5. 4 h 墙钟上限：在证据目录记录 START/END；到点停止并按已完成 suite 收口，剩余 suite 标「未跑」。

## 接口规范

- 输入：共享 gem5 二进制、`tests/ee-user/*`、`tests/ee-user/gem5_se_engine.py`、运行期证据目录。
- 输出：SE 测试报告（JSON + 摘要）、失败/阻塞清单、精确命令与墙钟；本任务书完成区。
- 约束：**不改** `components/**`、`tests/**`、`spec/`、`contracts/`、`.tao/contracts/`；不重建 gem5；不跑 `make check-modules`（gate lock）；只写运行期证据目录 + 本任务书。

## 验收标准

1. 至少 **libc-test static 全量**（337）或「按字典序前 N + 明确未跑全量」完成，给出 pass/fail/blocked/timeout 计数。
2. llvm-ts static 至少 30 例（或说明因 4 h 预算未跑及原因）。
3. 所有失败/阻塞/超时**逐条**有 case 名、rc、日志、原因分类；不得静默丢弃。
4. 报告含精确命令、`$GEM5`/wrapper 的 md5 或 commit、START/END 墙钟；一个已知失败/超时被如实分类（负控，不得全绿掩盖）。
5. 若发现真实 Minor SE 缺陷，登记为 issue/后续任务（本件不修代码）。

## 约束

不改仓库代码/配置；共享 gem5 只读；运行期证据目录内的 `run.sh` 必须可在任务 worktree 根执行且拒绝在主工作树执行；完成区 ≤30 行、无具体运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- T1：libc-test 是否同时跑 dynamic（默认只 static；若 4 h 有余再补，预算不足则记录）。
- T2：llvm-ts 30 例的选例口径（按 suite 目录均匀取 vs 固定清单）；本件按脚本 `--limit` 的枚举顺序取前 30，并在报告写明。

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
