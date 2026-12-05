# m20-qemu-011: swym 时延建模（三平台对齐）+ 轮询体 swym 4095 / POLL_LIMIT 1024

**模块**：qemu
**项目里程碑**：M20
**依赖**：`m20-testcases-062`（异步等待与轮询上界实测；其「计数上界 POLL_LIMIT」方案被本件替换——062 仍 `待开始`、未落代码，本件直接以 `swym 4095` + `POLL_LIMIT 1024` 实现有界轮询并定值）
**可并行分片**：否（qemu 单写者 + 共享 `.work/source/qemu` 与 gate-locked 构建树；pmem 三载体 + spec/契约跨组件，须先 QEMU 建模生效再实测轮询数，强串行）
**预估**：5–7 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（主控机共享 `.work/source/qemu` + `make build-qemu` gate-locked、`JOBS=32`；gem5 timing / chipyard Vast RTL 实测在共享 sim 或节点；FPGA 仅理论计算不上板）

## 背景（已核实事实，全部有依据）

### spec 现状与三平台差异

- `spec/SimRISC-12 §2`（空转指令）：`swym N` 总时延 = **1 + N 拍**，`N = immu18[11:0]`（0..**4095**）；`immu18[17:12]` 为 SBZ（非 0 ⇒ ILLI）；执行期间不取中断、pending 中断在完成后下一个指令边界才取用（中断响应延迟上界 = 1+N 拍）。**明文**（§2 末句）：「QEMU 不建模时延（按 NOP 执行），gem5 / chipyard 实现 1 + N 拍与原子语义」——这句与「三平台均建模」的裁定冲突，须改。
- **gem5**：`components/gem5/.../exec/b6.hh` `swymHint(N)` 建模 **2 + N** cycles（changelog：M19 解码流水线 +1，叠加 016 的 1+N ⇒ 2+N）；与 spec「1+N」**差 1 拍**，是 M19 解码一拍的有意差异、非笔误。
- **RTL（chipyard）**：`WumingCore` 第 17 状态 `sSwym` + `swymN`/`swymLeft`，`swym 0` 1 拍、`swym N` 1+N 拍；`sSwym` 不采样中断 ⇒ 原子。与 spec「1+N」一致。
- **QEMU**：`insn.decode.patch` 有 `swym_oiii_imm`；`insn_trans/trans_ctrl.c.inc.patch` 的 `trans_swym_oiii_imm` 只做 SBZ 检查（`hb != 0` ⇒ ILLI），合法 `swym N` **纯 NOP、不推进时间**（注释原文「QEMU has no cycle model, so a legal swym N is a pure NOP」）。

### QEMU 时间模型（决定实现方式，最重要）

- `target/dadao/helper.c` `dadao_time_now_ns()` = `qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL)`，注释明确「test-machine model: **1 count = 1 ns**」；`cfx_time_value`（cg10 rc1）与 `cfx_hart_cycle`（cg8 rc4）都从它派生；DADAO 的 cycle 源就是这块 VIRTUAL 虚拟时钟，**不是 icount**。`cfx_hart_insn`（cg8 rc5）是**指令计数**，由 translate.c 按 TB 累加——「cycle」与「insn」是两个不同量。
- DMA 完成定时器：`helper.c:2480` `#define DADAO_PMEM_DMA_DELAY_NS 1000000ULL /* 1 ms */`，`helper.c:2604` `timer_mod(pmem_dma_timer, qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) + DADAO_PMEM_DMA_DELAY_NS)`。
- ⇒ **QEMU 的「1 ms DMA」是真实虚拟时间 1 ms、不是 cycle 数**；guest 轮询 ~818k 指令只为消磨这 1 ms，所以「正常 DMA 轮询数」随 guest 指令速度变（062 实测 90,909）。

### `swym N` 的实现方式（用户裁定，已定死）

- **只做虚拟时钟推进，不动 icount / 指令计数**（用户 2026-12-05：icount 是指令个数、统计指令数时才有用，不应这么累加）。
- **正确建模 = 让 `QEMU_CLOCK_VIRTUAL` 前进 `N+1` 拍 = `N+1` ns**（1 count = 1 ns）；`cfx_hart_insn`（指令计数）保持「+1」不动。
- 实现建议：helper 里让 QEMU **真睡 `N+1` ns 量级**（无 icount 时虚拟时钟随宿主时间推进），或等价地 `timer_mod` 提前推进虚拟时钟；**二选一实现，不得引入 icount 绑定**。
- **实测必证**：`swym 4095` 后 `cfx_time` 读数确前进了 **~4096 ns**，且 `cfx_hart_insn`（指令计数）**只 +1**。
- **代价评估（写入任务书）**：QEMU 每次 `swym 4095` 真睡 ~4 µs；轮询 1024 次 ≈ **4 ms**（可接受）。若实测吞吐明显下降，**记录数据、不得改回 icount**，由主会话/用户处置。

### 062 实测（无 swym 基线，来自 062 任务书）

- QEMU DMA 固定 1 ms = 1,000,011 cycle / 每次轮询 9 cycle ⇒ 正常 **90,909 圈**；gem5 1 µs = 1,136 ⇒ 11 圈；RTL 8 KiB = 23,837 cycle / 47 ⇒ 768 圈；RTL 仿真 ≈2.57k cycle/s。

### 本件目标数值（swym 4095 生效后）

- 每次轮询迭代 4096 拍 ⇒ QEMU 正常 ≈200 圈、RTL ≈6 圈、gem5 1 圈；**1024 次上限 = 4.19M cycle**。
- 墙钟估算：QEMU ~0.04 s、gem5 ~0.34 s、**RTL ≈1630 s（27 min，仿真慢）**；FPGA 50 MHz = 84 ms。

## 目标

1. QEMU 建模 `swym N` 时延（虚拟时钟推进 `N+1` ns，不动 icount），三平台对齐（QEMU N+1 / gem5 2+N / RTL 1+N），spec 同步。
2. 轮询体加 `swym 4095`、`POLL_LIMIT = 1024`，替换 062 的「计数上界」方案（062 的定值待裁定项由本件定值）。
3. 三平台实测轮询数 / 墙钟 / cycle，FPGA 理论，判据①②达成。

## 范围（逐条）

### 1. QEMU 建模 `swym N`（核心）

- 在 `trans_swym_oiii_imm` / helper 执行路径上推进虚拟时钟 **`N+1` ns**（`N = immu18[11:0]`）；保持「执行期间不取中断」（`swym` 完成前不采样 / 不投递 pending 中断）；`swym 0` 仍 1 拍（总时延 1+N，N=0 时推进 1 ns 或等价地不额外推进——与「总时延 1+N」一致即可）。
- **只推进虚拟时钟，不动 icount / 指令计数**；`cfx_hart_insn` 累加保持原样。
- 实现二选一（用户已排除 icount）：① helper 真睡 `N+1` ns 量级（`g_usleep` 之类，宿主睡眠同步推进虚拟时钟）；② `timer_mod` 提前推进虚拟时钟。两者等价性在完成区说明，选改动最小者。
- 补丁按 Process-01 走私有树 `private_source.sh qemu m20-qemu-011` → `make_patch` 导出（`--source-state` OK）；保持 SBZ 检查不变（`hb != 0` ⇒ ILLI 仍功能性、translate 期）。

### 2. spec 同步

- `spec/SimRISC-12 §2` 末句「QEMU 不建模时延（按 NOP 执行）…」改为「三平台均建模」：QEMU 推进虚拟时钟 **N+1**、RTL **1+N**、gem5 **2+N**；gem5 与 spec「总时延 1+N 拍」差 1 拍（M19 解码一拍）**在 spec 里说明差异**（默认「说明差异」，不改 gem5 行为；若判定应「统一」则留待主会话/用户裁定，本件不擅自改 gem5）。
- **不升版本号**（用户未批）；`spec/.manifests.toml` 重算 `SimRISC-12-其它指令.md` 的 sha256；`idl/SimRISC-12.idl` 与 IDL 生成块不动（「IDL v0 不建模」表述仍准确）。
- `check-spec-*`（drift / purity / numbering / changelog / codeblocks / cite-targets 等）全绿。

### 3. 062 载体（有界轮询）

- `tests/arch/pmem/pmem.S`、`pmem_dma.S`、`pmem_xcut.S` 三处轮询宏（`POLL_BUSY` / `POLL_PENDING` / `POLL_UNION`）循环体加 `swym 4095`，加 `.equ POLL_LIMIT, 1024` 计数递减（超限写唯一失败标记走 `fail_exit`；标记沿用 062 规划 `0xBAD00004` / `0xBAD00005` / `0xBAD00006`，按 pmem 现状核对）。
- 替换 062 的「131072 计数方案」——062 仍 `待开始`、未落代码，本件直接落地 swym 方案并定值 1024；062 的「实测后定稿 POLL_LIMIT」与「冲突待裁定」由本件定值（用户裁定 4095 / 1024）。
- 相关 oracle（`check_pmem_dma.py` 及 `pmem_oracle.py` / `pmem_xcut_oracle.py`）同步三标记期望与「失败 < 10 s」约束（062 未加则本件加）。

### 4. 实测（核心数据）

- 三平台测正常 DMA 完成轮询数、失败路径墙钟、cycle/iter；RTL 实测 cycle/s 复核；FPGA 50/100 MHz 理论墙钟。数据表写完成区。
- QEMU 侧额外必证：`swym 4095` 后 `cfx_time` 前进 ~4096 ns、`cfx_hart_insn` 只 +1（见背景）。

### 5. 判据

1. QEMU/gem5 失败路径 < 10 s；
2. 正常 DMA ≥100× cycle 余量；
RTL 失败墙钟**如实记录**（若 >10 s，给出实测值并说明是仿真速度导致，由主会话/用户决定是否放宽）。

### 6. 验收

见「验收标准」。

## 接口规范

- **输入**：`components/qemu/patches/**`（`insn_trans/trans_ctrl.c.inc`、`helper.c`、`insn.decode`）+ `components/qemu/series`；`tests/arch/pmem/pmem.S` / `pmem_dma.S` / `pmem_xcut.S` + `check_pmem_dma.py` 及对应 oracle；`spec/SimRISC-12-其它指令.md` + `spec/.manifests.toml`。
- **输出**：qemu 补丁（swym 虚拟时钟推进建模）；spec 改动 + `spec/.manifests.toml` 重算；pmem 载体改动 + oracle 同步；运行期证据目录内 `run.sh`。
- **约束**：
  - 独立 worktree（分支 `m20-qemu-011`）；`.work`/`.dadao` 为主工作树软链（ISS-389）；worktree 缺 `.cache` 时先软链主工作树。
  - qemu 单写者；补丁走私有树 `private_source.sh qemu m20-qemu-011` → `make_patch` 导出；重建 `make build-qemu` gate-locked、`JOBS=32`；禁手工 `cp` 进制安装根；禁 `pkill -f`，按进程组收尾。
  - **不引入 icount / 不改指令计数**；不改 gem5/linux/RTL 行为；gem5 2+N 与 spec 1+N 只「说明差异」不「统一」（除非主会话/用户另裁）。
  - 不升任何版本号。
  - 证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、审阅记录每轮 ≤40 行、无具体运行期路径（`.work/**` FAIL）；日志 `<TASK-ID>-<purpose>.log`。
  - 不提交 git（engineer/reviewer 不提交；提交由 architect 收尾显式 staging）。

## 验收标准

1. QEMU `swym N` 建模生效：注入回退（`trans_swym_oiii_imm` 仍 NOP）⇒ 正常 DMA 轮询数回到 **90,909**（证明建模推进了虚拟时间）；`cp`+md5 还原 ⇒ 回绿（两条断言均有可达 FAIL）。
2. `swym 0` 仍 1 拍、`swym 4095` = 4096 拍（虚拟时间推进 N+1 ns）；`cfx_time` 前进 ~4096 ns 且 `cfx_hart_insn` 只 +1；执行期间不取中断（静态 + 探针证明 pending 中断落在 swym 之后边界）。
3. 三平台 pmem 全绿（正常路径 verdict 不变）；`POLL_LIMIT = 1024`、轮询体含 `swym 4095`。
4. 实测数据表：三平台正常 DMA 轮询数、失败墙钟、cycle/iter、RTL cycle/s、FPGA 50/100 MHz 理论墙钟；判据①②成立（RTL 失败墙钟如实记录，>10 s 时说明仿真速度所致）；QEMU 吞吐代价记录（每 `swym 4095` ~4 µs、1024 次 ≈4 ms），不得改回 icount。
5. 门控：`make check-arch-smoke`、`make check-linux-k6`、`make check-patch-tree`（qemu 段 0 problem）、`check-spec-*`（drift / purity / numbering / changelog / codeblocks / cite-targets）全绿；`spec/.manifests.toml` 重算且 `manifest-check` 绿；证据 `run.sh`。
6. 完成区 ≤30 行、无运行期路径；日志命名 `<TASK-ID>-<purpose>.log`。

## 不做

- 不改 gem5 行为（2+N 保留，只说明差异）；不改 RTL 行为；不改 icount / 指令计数。
- 不升任何版本号（spec / 契约 / 组件 manifest）。
- 不改 `idl/SimRISC-12.idl` 与 IDL 生成块（「IDL v0 不建模」仍准确）。
- 不提交 git（提交由 architect 收尾）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

按轮次追加，每次返工新增一轮，避免多轮记录混杂。

#### 第 1 轮 engineer 自审
（工程师自审 subagent 的意见、问题、判决及 finding 处置）

#### 第 1 轮 reviewer 验收
（审查者独立验证的重跑记录、约束核验、判决；Needs Revision 返工后，下一轮标 `第 2 轮`）
