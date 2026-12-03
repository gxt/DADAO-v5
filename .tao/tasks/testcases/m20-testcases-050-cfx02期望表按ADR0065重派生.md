# m20-testcases-050: check_cfx02_regs 期望表按 ADR-0065/0066 + §3.4–3.8 重派生（ISS-m20-301）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无（三引擎 ADR-0065 迁移已合入：`m20-qemu-007`/`m20-gem5-013`/`m20-chipyard-010`；本件只改测试侧探针与判据，不依赖其分支）
**可并行分片**：否（`check_cfx02_regs.py` 与 `cfx02_regs.S` 同点同改；RTL 探针单写者）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min；期望表 + 探针字段重排 + RTL 跑批核对）
**状态**：待开始
**执行环境**：本地（chipyard WumingVastConfig 私有树跑批；qemu/gem5 只作寄存器模型静态交叉核对）

## 背景（ISS-m20-301，P3）

`tests/arch/umon/check_cfx02_regs.py` 的期望表（`expected_records`）与 `parse()` 仍是 **0.8.1 合并前寄存器图**：`cg4` 当配置/计数（`cfx_id`/`trap_num`/`excp_sync_num`/`excp_async_num`/`escape_num`/`scratch_regs_num`）、`cg6` 当暂存、`cg7` 当空间描述、向量用 `rc8`(switch)/`rc10`(vector)。`DADAO-12` 0.8.2（§3.4–§3.8，`ADR-0065`/`ADR-0066`）已把布局重排为：`cg4` 同步异常现场（`prev_run_mode`/`prev_cfx_code`/`prev_intr_mask`/`excp_cause_ip`/`excp_cause_id`/`excp_cause_info`）、`cg5` 出口意图（`escape_run_mode`/`escape_cfx_code`/`escape_intr_mask`/`escape_ip`）、`cg6` 内部空间描述（16 块 × 4 rc：desc/start/size/attr，全 RO）、`cg7` 配置与暂存（`rc0 cfx_id`、`rc2 trap_num`、`rc3 excp_sync_num`、`rc4 excp_async_num`、`rc5 escape_num`、`rc6 scratch_regs_num`（范围 **2..16**）、`rc48–63` scratch）；`switch_run_mode`/`excp_vector` 迁到 `rc14`/`rc15`。三引擎（qemu/gem5/chipyard）均已按新布局迁移，但本探针期望表未迁，若被重新接成用例会逐条自陷。当前**未登记** `tests/arch.yaml`（无 case 引用、不在任何门控内），属休眠探针。

## 范围

1. **重派生期望表（independent oracle，只从 spec/ADR/契约，不照引擎调）**：改 `check_cfx02_regs.py` 的 `parse()`（`DADAO-12` 段落正则与 `contract-see` 引用）与 `expected_records()`，逐字段映射到新布局：
   - `cg4 rc0..5` = prev_run_mode / prev_cfx_code / prev_intr_mask / excp_cause_ip / excp_cause_id / excp_cause_info（`rc0–rc3` HW/RO、写 ⇒ `CFXREG`；`rc4/rc5` HW）；删除旧 `cg4` 的计数/`scratch_regs_num` 与旧 `cg5 rc5 pending`、旧 `cg5 rc0 prev_mode`/`rc2 cause_id` 的记录，改为 `cg5 rc0..3` 出口意图（`rc2` 复位全 1）。
   - 计数与 `scratch_regs_num` 迁 `cg7 rc2..rc6`；`cfx_id` 迁 `cg7 rc0`；暂存读写迁 `cg7` 的 scratch 窗口（`rc48..63`，`N` = 2..16，`N=2 ⇒ rc63/rc62`）。
   - 空间描述迁 `cg6`（16 块 × 4 rc），`cfx_umon`（cfx0）无内部空间 ⇒ 16 块全 `exists=0`（desc/start/size/attr 读 0）；`cfx_smon`（cfx2）块 0 = 64 KiB SRAM（desc=`exists|SRAM`、start、size、attr=`R|W|X`），其余块 `exists=0`。
   - `switch_run_mode`/`excp_vector` 由 `rc8`/`rc10` 迁 `rc14`/`rc15`；`excp_vector` 写仍丢低 2 位。
   - `scratch_regs_num` 范围 **2..64 → 2..16**（`parse()` 正则与 `check()` 的 `range` 校验都要改）。
   - 异步来源掩码：`cg8 rc1` → 当前运行模式 monitor 的 `cg15 rc2`（复位全 1）；`cg8` 变为 `cfx_hart` 全 RO 管理面（`ADR-0065 D5`），旧 `cg8 rc1` 记录删除。
   - 保留 rc 与 `CFXREG` 记录同步新表（如 `cg0–cg3 rc4–13` 保留、`cg3 rc13` 保留、`cg5 rc4+` 保留、`cg6` 全 RO 写 ⇒ CFXREG、`cg7 rc7–47` 保留）。
2. **同步改探针 `cfx02_regs.S`** 的 `__REC` 顺序与 `cfx2rd`/`cfx2rc` 字段访问（A–G 各组按新布局重排），记录顺序与 `check_cfx02_regs.py` 逐条对齐；`cfx02_regs.lds` 若字段偏移涉及则同步。
3. **三平台核对**：在 chipyard `WumingVastConfig` 私有树跑批（探针唯一承载平台，hmon/hypv 模式）→ 期望全绿；再与已迁移的 qemu（`m20-qemu-007`）/gem5（`m20-gem5-013`）寄存器模型**静态交叉核对**新布局一致性（读其 `cfx` 寄存器实现/`contract-see`），发现任一引擎与 spec 不一致 ⇒ 登记 divergence issue（用预留号段），**不得照引擎改期望**。
4. 不登记 `tests/arch.yaml`（保持休眠探针，原因见 `tests/arch/umon/README.md`：chipyard 后端 fail-closed + 依赖 `+loadmem`/hmon 返回槽固件）；仅保证 `--self-test` 与 `--expected` 自洽 + RTL 跑批绿。

## 验收

1. `check_cfx02_regs.py --expected` 输出逐条与 §3.4–§3.8/ADR-0065/0066 对应，无旧 `cg4 计数`/`cg6 暂存`/`rc8/rc10 向量` 记录；`scratch_regs_num` 用 `2..16` 范围（非 2..64）。
2. `--self-test` rc=0（每条记录变异都被拒绝、短/长/非对齐流都拒绝）。
3. chipyard 私有树跑批：新探针 `__REC` 流被 `--stream` 判据 rc=0（贴真实 rc）；注入：把某条期望值改坏 ⇒ `--stream` 判 FAIL，`cp`+md5 还原 ⇒ 回绿。
4. qemu/gem5 静态交叉核对结论写入完成区；任何 spec↔引擎偏差只登记、不改期望。
5. 不改 `spec/`/契约/三引擎生产代码；`git status -uall` 只含 `tests/arch/umon/{check_cfx02_regs.py,cfx02_regs.S}`（+`cfx02_regs.lds` 如涉及）+ 本任务书。

## 约束

独立 worktree（分支 `m20-testcases-050`）；私有 chipyard 源树跑批、共享源树只读；不提交 git；还原一律 `cp`+md5；证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、无运行期路径；新 issue 号段 `ISS-m20-540`–`549`（派单口径）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
