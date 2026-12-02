# m20-linux-012: 按 ADR-0066 重写内核入口/出口与异步上下半部（含 ADR-0065 迁移）

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-spec-008`/`009`（ADR-0065）、`ADR-0066`（Accepted）、`m20-linux-008`（分析移交）
**可并行分片**：否（linux 单写者；入口/出口/异步同源）
**预估**：3–5 天
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（内核私有树 + qemu/gem5 Vast）

## 用户裁定（2026-12-02）

- **内核主体在 `cfx_umon`**；`cfx_smon` 只处理 S-mode 异常；
- 用户返回 `escape cfx_umon`，**不用 `trap` 进用户**；
- 每次从用户进入 `cfx_umon`/`cfx_hart`，入口保存现场、出口恢复；
- 异步：上半部在 `cfx_hart`；**下半部 `escape cfx_hart` 进 `cfx_umon`** 处理；不切换则直接 `escape cfx_hart`；
- **其他 cfx 入口须用户逐项同意**（本件不允许新增 hmon 等调用）。

## 范围

### A. ADR-0065 寄存器迁移

- `arch/dadao/include/asm/cfx.h`、`trap.S`、`async_trap.S`、`traps.c`、`process.c`、`entry_common.c`、`irq.c`、`time*`：
  - cg4 rc2=mask / rc3=cause ip；cg5 rc2=mask / rc3=ip；
  - monitor `cg15 rc2` mask、rc3 读 0；
  - `cfx_hart cg15` rc2=mask / rc3=async cause ip；
  - `cfx_hart cg8` rc0=current mode / rc1=current cfx / rc2 保留 / rc3 id / rc4 cycle / rc5 insn。
- `cfx_hart_cycle/insn` 的旧 rc2/rc3 引用改 rc4/rc5（timekeeping/perf 等）。

### B. 入口/出口模型

- 用户 `trap cfx_umon` 进入后，**syscall、用户缺页/非法指令等都在 umon 处理**；删除 `trap cfx_smon, FROM_USER` 的用户异常下沉。
- `cfx_smon` 只保留 S-mode 异常（内核 fault）；`escape cfx_smon` 回进入前的 cfx（通常 umon，也可能是 hart 的 supv continuation）。
- **supv 下的异步仍进 `cfx_hart`**（与当前 cfx 无关）；S-mode 页故障进 `cfx_smon`（嵌套）。
- **smon 不开启异步**：`cfx_smon cg15 rc2` 保持全 1；supv 期间异步 pending，回到用户后由 umon 的 user mask 放行。
- 正常用户返回改 **`escape cfx_umon`**（cg5 rc0=user、rc1=umon、rc2=user mask、rc3=ip）；**删除 `dadao_enter_user()` 的 `trap cfx_umon` 返回路径**（首次进入用户也由 umon 上下文 escape；若确有首次 trap，需写「待裁定」）。
- 每次用户→umon/hart 入口保存任务帧；出口恢复；不依赖共享 `cg5` 单帧、不用静态 `dadao_user_frame`。

### C. 异步上下半部

- 上半部（hart）：冻结捕获、保存现场、决定是否需要下半部/调度；不做长工作、不睡眠。
- **hart 的出口恒为 `escape cfx_hart`**，只调 `cg5` 目标/IP；不得用其它方式离开 hart。
- 不需要：`escape cfx_hart` 直接回被中断点。
- 需要：
  1. 改写 `cfx_hart cg5` 为 `cfx_umon`/supv/continuation/目标 mask；
  2. `escape cfx_hart` 进 umon；
  3. 在 umon 跑下半部（softirq/tasklet/workqueue）与调度；
  4. `escape cfx_umon` 回用户。
- 不再走“supv continuation + `dadao_enter_user`”；hart 的 escape 目标可以是 umon continuation，但仍是 `escape cfx_hart`。
- 上下半部之间保存/恢复上下文；smon 内不跑下半部、不开启异步。

### D. 保留项

- `si_addr` 口径（ILLI/UNDI/CFXREG 用 `frame->ip`）与信号映射保留，随帧位置迁移。
- 111（页故障风暴）不在本件修，`m20-linux-011` 承接；本件只保证入口/出口模型不恶化它。

## 验收

1. **功能**：mandel-2 **5/5**；drop3 **≥20 轮**（`rc=0`，0 die、0 `rc=139`）；Fhourstones ≥2；lemon 如实记 111；`check-linux-k0/k2/k5/k6` rc=0。
2. **用户返回**：确认所有返回路径都是 `escape cfx_umon`；`grep` 无 `trap cfx_umon` 作为用户返回；`escape` 后 `cg5 rc2` 恢复 umon mask。
3. **异步**：不切换场景直接 `escape cfx_hart`；切换场景 hart→umon→schedule→escape umon；各用至少一个用例/探针。另验证 **supv 下 S-mode fault 嵌套进 smon**、以及 **smon 的 `cg15 rc2` 始终全 1（异步 pending 不投递）**。
4. **迁移自检**：寄存器布局探针；`siaddr`、信号 frame；`check-modules`（本轮）rc=0。
5. **注入**：把用户返回改回 `trap cfx_umon` 或把下半部留在 hart ⇒ 红；`cp`+md5 还原 ⇒ 绿。
6. 不改 spec/契约/引擎/RTL/`tests/arch` 期望；若需进入其他 cfx，先停下写「待裁定」。

## 约束

- 独立 worktree（分支 `m20-linux-012`）；不提交 git；私有 linux 源树；还原 `cp`+md5；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。
- 合入后按 Process-01 replay linux + 重建 kernel/install；节点验证由主会话。
- 号段 `ISS-m20-490`–`499`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待填）
