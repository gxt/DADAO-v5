# m20-chipyard-010: RTL 按 ADR-0065 重排 cfx 现场寄存器与进入屏蔽

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m20-spec-008`（ADR-0065 已合入）、`m20-chipyard-009`（power 块 1，可并行）
**可并行分片**：**是（用户 2026-12-02 裁定）**：私有 `private_source.sh chipyard <task>` 树、**不综合/不跑 Vivado**，可与 `m19-chipyard-018` 并行；合并顺序由主会话串行
**预估**：1–2 天
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（chipyard 私有树 + Verilator 功能仿真；**不做综合**）

## 目标（ADR-0065 D1–D6，Vast + Tiny 涉及的部分）

1. **寄存器布局**（`WumingParams`/`WumingCore`/`Gewu` 的 cfx 寄存器实现）：
   - `cg4`：rc2 prev intr mask / rc3 excp cause ip；
   - `cg5`：rc2 escape intr mask / rc3 escape ip；
   - monitor `cg15 rc2` = async mask；rc3 读 0；
   - `cfx_hart cg15`：rc2 prev intr mask / rc3 async cause ip；
   - `cfx_hart cg8`：rc0 current run mode / rc1 current cfx / rc2 保留读 0 / rc3 hart id / rc4 cycle / rc5 insn；全 RO。
   - Tiny 侧同布局；Tiny 若没有 `cfx_hart`，cg8/cg15 访问按未实现/`CFXREG`，与 spec/Kaiwu §2 一致。
2. **进入即屏蔽**：同步异常、`trap`、异步进入：保存进入前模式 mask 到入口记录；把进入后运行模式 monitor 的 `cg15 rc2` 全置 1；`escape` 按 cg5 rc2 整字恢复、IP 取 cg5 rc3。
3. 不改 `cg6`/`cg16`/异步 pending/ack 语义；不改 `power cg6`（那是 009 的）。

## 验收

1. **功能性 RTL 探针**（Verilator，不综合）：用数值 `cfx2rd/cfx2rc` 读写 cg4/cg5/cg15/cg8；cg8 RO/rc2 读 0、monitor mask rc2、`cfx_hart cg15` rc2/rc3；Vast 与 Tiny 各一份（Tiny 若未实现 hart 则断言 `CFXREG`）。
2. **进入屏蔽**：Vast 的 sync fault / `trap` / timer 异步各一次，进入后 mask 全 1、入口记录=前值；`escape` 恢复目标 mask、IP=cg5 rc3。Tiny 的 `trap`/同步进入同理（其实现范围内）。
3. 注入：撤“置全 1”、cg5 rc2↔rc3 各 ⇒ 红；`cp`+md5 还原 ⇒ 绿。
4. 私有 `check-patch-tree` chipyard 段 0 problem；`check-knowledge-refs` rc=0；不改 spec/契约/qemu/gem5/Linux/`tests/arch` 期望。
5. **不跑综合/Vivado**；不改 `WumingFP`（018 的文件）；若与 018 同文件（`WumingCore`）冲突，按“两边语义合并、保留 018 的 done/flags 对齐”处理，并在完成区披露。

## 约束

- 独立 worktree（分支 `m20-chipyard-010`）；不提交 git；私有树 `private_source.sh chipyard m20-chipyard-010`；**不综合、不接板**；共享树只读。
- 还原 `cp`+md5；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。
- 新 issue `ISS-m20-480`–`489`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待填）
