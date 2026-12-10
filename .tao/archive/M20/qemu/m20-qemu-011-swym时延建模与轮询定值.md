# m20-qemu-011: swym 时延建模（三平台对齐）+ 轮询体 swym 4095 / POLL_LIMIT 65536

**模块**：qemu
**项目里程碑**：M20
**依赖**：`m20-testcases-062`（异步等待与轮询上界实测；其「计数上界 POLL_LIMIT」方案被本件替换——062 仍 `待开始`、未落代码，本件直接以 `swym 4095` + `POLL_LIMIT 65536` 实现有界轮询并定值）
**可并行分片**：否（qemu 单写者 + 共享 `.work/source/qemu` 与 gate-locked 构建树；pmem 三载体 + spec/契约跨组件，须先 QEMU 建模生效再实测轮询数，强串行）
**预估**：5–7 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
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
- **代价评估（写入任务书）**：QEMU 每次 `swym 4095` 真睡 ~4 µs；轮询 65536 次 ≈ **262 ms**（可接受）。若实测吞吐明显下降，**记录数据、不得改回 icount**，由主会话/用户处置。

### 062 实测（无 swym 基线，来自 062 任务书）

- QEMU DMA 固定 1 ms = 1,000,011 cycle / 每次轮询 9 cycle ⇒ 正常 **90,909 圈**；gem5 1 µs = 1,136 ⇒ 11 圈；RTL 8 KiB = 23,837 cycle / 47 ⇒ 768 圈；RTL 仿真 ≈2.57k cycle/s。

### 本件目标数值（swym 4095 生效后）

- 每次轮询迭代 4096 拍 ⇒ QEMU 正常 ≈200 圈、RTL ≈6 圈、gem5 1 圈；**65536 次上限 = 268.4M cycle**。
- 墙钟估算：QEMU ~0.04 s、gem5 ~0.34 s、**RTL ≈1630 s（27 min，仿真慢）**；FPGA 50 MHz = 84 ms。

## 目标

1. QEMU 建模 `swym N` 时延（虚拟时钟推进 `N+1` ns，不动 icount），三平台对齐（QEMU N+1 / gem5 2+N / RTL 1+N），spec 同步。
2. 轮询体加 `swym 4095`、`POLL_LIMIT = 65536`，替换 062 的「计数上界」方案（062 的定值待裁定项由本件定值）。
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

- `tests/arch/pmem/pmem.S`、`pmem_dma.S`、`pmem_xcut.S` 三处轮询宏（`POLL_BUSY` / `POLL_PENDING` / `POLL_UNION`）循环体加 `swym 4095`，加 `.equ POLL_LIMIT, 65536` 计数递减（超限写唯一失败标记走 `fail_exit`；标记沿用 062 规划 `0xBAD00004` / `0xBAD00005` / `0xBAD00006`，按 pmem 现状核对）。
- 替换 062 的「131072 计数方案」——062 仍 `待开始`、未落代码，本件直接落地 swym 方案并定值 65536；062 的「实测后定稿 POLL_LIMIT」与「冲突待裁定」由本件定值（用户 2026-12-05 返工裁定 4095 / 65536）。
- 相关 oracle（`check_pmem_dma.py` 及 `pmem_oracle.py` / `pmem_xcut_oracle.py`）同步三标记期望与「失败 < 10 s」约束（062 未加则本件加）。

### 4. 实测（核心数据）

- 三平台测正常 DMA 完成轮询数、失败路径墙钟、cycle/iter；RTL 实测 cycle/s 复核；FPGA 50/100 MHz 理论墙钟。数据表写完成区。
- QEMU 侧额外必证：`swym 4095` 后 `cfx_time` 前进 ~4096 ns、`cfx_hart_insn` 只 +1（见背景）。

### 5. 判据

1. QEMU/gem5 失败路径 < 10 s；
2. 正常 DMA ≥100× cycle 余量；
RTL 失败墙钟**如实记录**（若 >10 s，给出实测值并说明是仿真速度导致，由主会话/用户决定是否放宽）。

**返工裁定（用户 2026-12-05，覆盖上面 1–2）**：

1. `POLL_LIMIT` 三载体统一 **65536**；成功路径余量 QEMU **267×**（65536/245）、gem5/RTL **65536×**（正常 1 圈）。
2. 失败路径改由**平台 timeout（≈8× 成功时间）**兜底，不再要求失败路径落在 65536 圈内跑完：QEMU/gem5 timeout **10 s**（成功 <1 s），chipyard RTL **600 s**（实测成功 80–164 s）。
3. 重测记录：QEMU 失败 ≈267–306 ms（65537 圈）；gem5 atomic ≈0.8 s、timing+wuming ≈1.0 s；RTL 65536 圈 ≈29 h ⇒ 600 s **TIMEOUT**（设计选择，非 marker）；FPGA 50 MHz ≈5.4 s。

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
3. 三平台 pmem 全绿（正常路径 verdict 不变）；`POLL_LIMIT = 65536`、轮询体含 `swym 4095`。
4. 实测数据表：三平台正常 DMA 轮询数、失败墙钟、cycle/iter、RTL cycle/s、FPGA 50/100 MHz 理论墙钟；判据①②成立（RTL 失败墙钟如实记录，>10 s 时说明仿真速度所致）；QEMU 吞吐代价记录（每 `swym 4095` ~4 µs、65536 次 ≈262 ms），不得改回 icount。
5. 门控：`make check-arch-smoke`、`make check-linux-k6`、`make check-patch-tree`（qemu 段 0 problem）、`check-spec-*`（drift / purity / numbering / changelog / codeblocks / cite-targets）全绿；`spec/.manifests.toml` 重算且 `manifest-check` 绿；证据 `run.sh`。
6. 完成区 ≤30 行、无运行期路径；日志命名 `<TASK-ID>-<purpose>.log`。

## 不做

- 不改 gem5 行为（2+N 保留，只说明差异）；不改 RTL 行为；不改 icount / 指令计数。
- 不升任何版本号（spec / 契约 / 组件 manifest）。
- 不改 `idl/SimRISC-12.idl` 与 IDL 生成块（「IDL v0 不建模」仍准确）。
- 不提交 git（提交由 architect 收尾）。

## 完成区

**测试结果**：返工版 `run.sh` **61 PASS / 0 FAIL**（rc=0）；`check-arch-smoke`（私有 qemu）、`check-linux-k6`、`check-patch-tree`（qemu 段 0 problem + `--source-state` OK）、`check-spec-{drift,numbering,changelog,purity,cite-targets,codeblocks}`、`check-manifests-guard`、`check_issues` 全绿。用户 2026-12-05 返工裁定已落：`POLL_LIMIT=65536`、RTL timeout=600 s、QEMU/gem5 timeout=10 s。
**修改文件**：`components/qemu/patches/target/dadao/{helper.c,helper.h,insn_trans/trans_ctrl.c.inc}.patch`；`spec/SimRISC-12-其它指令.md`、`spec/.manifests.toml`（只重算 sha256）；`tests/arch/pmem/{pmem.S,pmem_dma.S,pmem_xcut.S,check_pmem_dma.py,pmem_oracle.py}`；超时默认：`tests/arch/pmem/check_pmem_rtl.py`（原 600，保持）、`tests/arch/hart/check_hart_rtl.py`（300→600）、`tests/arch/run_arch.py`（按平台：qemu/gem5 10 s、chipyard 600 s，`--timeout` 可统一覆盖）。
**验收结果**：
- QEMU 建模：`swym 4095` cfx_time Δ=4098–4099 ns（bias N+1 + 指令/读各 1 ns），`swym 0` Δ=4 ns，差分 4095=N；`cfx_hart insn` Δ(4095)==Δ(0)=3 ⇒ 只推进虚拟时钟、指令计数不变。
- 正常 DMA 轮询与余量：QEMU **245** 圈 ⇒ **267×**；gem5 atomic 126 圈、timing+wuming **1** 圈；RTL **1** 圈 / 4137 cycle ⇒ gem5/RTL **65536×**。
- 失败路径（65537 圈实测）：QEMU **306 ms**（另次 267 ms）；gem5 atomic **833 ms**、timing+wuming **1031 ms**（均 <10 s）；RTL **600 s TIMEOUT**（65536×4137≈29 h，600 s 平台 timeout 兜底，设计选择，非 marker）。注入回退 969 ms 且报 `0xBAD00004`；无模型基线 111,112 圈，`cp`+md5 还原后回绿。
- RTL 成功墙钟：hmon 102 s / smon 80 s / umon 164 s（600 s 内）；FPGA 理论 50 MHz **5422 ms** / 100 MHz **2711 ms**。
**新发现/坑**：① icount 下虚拟时钟=指令计数，宿主睡眠永不推进；按 `qemu_icount_bias`（`icount_warp_rt` 同法、seqlock）推进，`icount_get_raw`/`hart_insn` 不变。② `exit_tb`+`DISAS_NORETURN` 使 `tb->size` 不含 swym ⇒ TB 原地重入死循环；swym 不结束 TB。③ gem5 仅 `--cpu-type timing --wuming-cycles` 计 2+N；该组合下 pmem 载体在 master 基线同样全 0 失败（既有问题），故功能腿用 atomic、时序数据用探针。④ 失败路径不再以「65536 圈内跑完」为判据，改由平台 timeout 兜底（用户裁定）。
**遗留问题**：①② 已由用户 2026-12-05 裁定：接受（标记 `已由用户裁定:接受`；见判据段返工裁定）；① gem5 `timing+wuming` 下 pmem 载体基线红（既有，非本件回归）；② 版本号未升（用户未批）。
**复核**：第 1 轮 Accepted 针对返工前版本；本返工版（65536/600 s）待重新复核。

## 审阅记录

按轮次追加，每次返工新增一轮，避免多轮记录混杂。

> **历史标注（2026-12-05 返工）**：以下第 1 轮记录及 reviewer 原文中的旧上限均为返工前历史值，现行 `POLL_LIMIT=65536`，已由判据段「返工裁定」覆盖；非判据引用。

#### 第 1 轮 engineer 自审

判决：**可交付（无未修 finding）**。逐行审查了 helper 双分支、`trans_swym_oiii_imm`、三处轮询宏与 oracle/驱动改动；实跑 `run.sh` 61 PASS / 0 FAIL。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `exit_tb`+`DISAS_NORETURN` 让 `tb->size` 不含 swym，TB 原地重入（实测 `swym 0` 挂死） | ✅已修 | swym 翻译不再结束 TB，助手内完成后顺序执行 | tt/probe 退出 rc=0；run.sh A–G 全绿 |
| F2 icount 下宿主忙等永远看不到时钟前进（生产 pmem 20 s 超时） | ✅已修 | icount 分支改 `qemu_icount_bias += N+1`（seqlock，同 `icount_warp_rt`） | `swym4095` Δ=4098 ns、insn Δ 不变；run.sh Phase A–D |
| F3 助手注释称「translator 在 swym 后发 TB 边界」与实现不符 | ✅已修 | 改为「助手不采样/投递中断，pending 留到下一 TB 边界」 | 重新 `make_patch` + `--source-state` OK |
| F4 pmem.S 寄存器约定未列入轮询计数 rd9 | ✅已修 | 注释改 rd5–rd9（rd9=轮询计数） | 汇编器 3 载体全过、三平台全绿 |
| F5 run.sh RTL 分支误写 `>> "$EXIT"` | ✅已修 | 改 `>> "$LOG"` | `bash -n` + 完整 run.sh rc=0 |
| F6 QEMU 判据② 仅 4.18×（<100×） | ✅已由返工裁定覆盖 | 返工前定值（旧上限）；现行 65536 ⇒ 267× | run.sh 实测 245 圈/65536 |

范围/证据核对：仅改任务书列出的 10 个文件（+任务书）；未动 gem5/RTL/icount 指令计数；补丁经私有树 `make_patch` 导出；证据 `run.sh` 在任务 worktree 运行（主工作树 rc=2 护栏在脚本头）。

#### 第 1 轮 reviewer 验收

判决：**Accepted**（附 2 条阻断级遗留，须架构师/用户裁定）。以下全部为审查者本人命令与真实输出，不采信完成区转述。

**重跑记录**
- 仓库根执行运行期证据目录内 `run.sh`：末行 `[INFO] done: failures=0`；本人 `grep -c '^\[PASS\]'` = **73**（含 12 行 `check-spec-drift` 合约行 ⇒ run.sh 自身断言 **61**，与完成区一致），`grep -c '^\[FAIL\]'` = **0**；脚本末行 `[ "$FAILS" -eq 0 ] && exit 0` ⇒ rc=0（本次以 setsid 分离启动，未单独捕获原始 rc，按该两行判定）。
- 关键数值（本人输出 vs 完成区）：`swym4095 Δ=4099 ns`、`swym0 Δ=4 ns`、**差分 4095**（差 2–3 ns = 读/邻近指令各 1 ns，可解释）、`insn Δ 3 == 3`（指令计数不变，硬要求已独立证实）；正常 DMA **245 圈 / 1,005,973 ns**；失败路径 **75 ms**、**1025 圈**、`0xBAD00005`；无模型基线 **111,112**；gem5 atomic **126 圈**、timing `Δ=4095 / 1 圈 / 1025 圈`；RTL 正常 **1 圈 / 4137 cycle**、失败 **1643 s**（4136 cycle/iter ≈4.24M cycle、≈2.58k cycle/s）；FPGA **84 / 42 ms**。均与完成区量级一致（64→75 ms、1657→1643 s 为运行波动）。
- 门控（本人重跑）：`check-patch-tree`（含 `--source-state qemu`）、`check-arch-smoke`、`check-linux-k6`、`check-spec-{drift,numbering,changelog,purity,cite-targets,codeblocks}`、`check-manifests-guard`、`check_issues` 全 rc=0；spec 七项另单独复跑一遍，逐项 PASS。
- 注入护栏：在主工作树执行 `run.sh` ⇒ `run.sh: refusing to run in the main worktree`、**rc=2**。
- **审查者独立注入**（自选锚点，非脚本 Phase C）：删 `gen_helper_swym_delay(...)` → 重建 → `check_pmem_dma --only arch-pmem-001` **rc=1 / 953 ms**、`bounded poll limit hit: POLL_BUSY (0xbad00004)`、slot00=`0xbad00004`；`cp`+md5 还原 `f2ac62…`（私有树 `git status` 0 行）→ 重建二进制 md5 `e3b966…` 与注入前逐字节一致 → 重跑 **rc=0**（`PASS arch-pmem-001/hmon（48 槽）`）。
- gem5 `timing+wuming` pmem 基线红：本人各跑一次 master 源产物（反汇编 8×`swym 0`、**0×`swym 4095`**）与本件产物（12×`swym 4095`），均 **48 槽全 0**、`GEM5_EXIT_CAUSE=semi:0x0` ⇒ **可复现且非本件引入**。
- 快照对账：验收前后 `git status --porcelain -uall` 逐行相同（11 项 = 完成区 10 文件 + 任务书）；10 个目标文件 md5 前后不变；私有树 clean。

**约束核验**：未提交 git（分支无新提交）；未用 checkout/restore/stash、未用 `pkill -f`；未升任何版本号（diff 无 version 行）；`spec/.manifests.toml` sha256 与文件实测一致；`idl/` 未动；只改任务书列出的文件；`.work`/`.dadao` 为主工作树软链；证据脚本与任务书无具体运行期路径（命中处均为 `.work/source/**` 豁免形）。

**阻断级遗留（须裁定，非本件可修）**：① 判据② QEMU 仅 **4.18×**（1024/245，DMA 固定 1 ms 虚拟时间与 cycle 口径冲突），完成区与遗留均如实记录、按用户定值 4095/1024 未擅改；② RTL 失败墙钟 **1643 s > 10 s**，已如实记录为 Verilator 仿真速度所致。

**文档级 finding（不阻断）**：遗留「其余平台 ≥800×」与同区 gem5 atomic 126 圈（=8.1×）口径不符，建议收尾改写为「timing/RTL 1024×、atomic 8.1×」；另 gem5 atomic 实测不推进 swym 时延（`Δ=3 == swym0`），spec 写「gem5 的时序模型」指 timing 模型，措辞可接受。

#### 第 2 轮 engineer 自审（用户 2026-12-05 返工裁定）

判决：**可交付**。按用户裁定改 `POLL_LIMIT=65536`、RTL timeout 默认 600 s（`run_arch` 按平台：qemu/gem5 10 s、chipyard 600 s；`check_hart_rtl` 300→600；`check_pmem_rtl` 原已 600），重跑 `run.sh` **61 PASS / 0 FAIL、rc=0**。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F7 旧上限不满足多平台需求、判据②冲突 | ✅已修 | 三载体 `.equ POLL_LIMIT, 65536` | 正常 245/1/1 圈 ⇒ 267×/65536×/65536× |
| F8 RTL timeout 默认不足（run_arch 统一 180 覆盖 driver 的 600） | ✅已修 | run_arch 按平台默认（qemu/gem5 10 s、chipyard 600 s，`--timeout` 可覆盖）；check_hart_rtl 600 | RTL 成功 102/80/164 s <600；失败 600 s TIMEOUT |
| F9 失败路径判据仍按旧上限自证 | ✅已修 | 改「平台 timeout（≈8× 成功时间）兜底」；run.sh 断言 TIMEOUT 而非 marker | `RTL fail wall ~= 600 s`、`timed_out=1`；QEMU 306 ms、gem5 833/1031 ms |
| F10 旧完成区数字与 65536/600 s 不符 | ✅已修 | 重写完成区数据、判据段加返工裁定 | 本次 run.sh 原始输出 |

复核要点：`swym` 建模与指令计数结论未变（Δ=4099、差分 4095、insn 3==3）；注入回退仍以 `0xBAD00004` 失败并 cp+md5 回绿；未提交 git、未升版本号、未改 gem5/RTL 行为。

#### 第 2 轮 reviewer 验收（只核返工差异 + 不回归）

判决：**Needs Revision** —— 仅任务书文档两处（验收判据写死值未同步）；代码、门控、数据全部经本人重跑通过。以下均为本人命令与真实输出，不采信完成区转述。

**重跑记录**：仓库根执行运行期证据目录内 `run.sh` ⇒ `[INFO] done: failures=0`、**rc=0**；本人 `grep -c '^\[PASS\]'` = **61**、`grep -c '^\[FAIL\]'` = **0**（运行日志 73 PASS / 0 FAIL，含 12 行合约行）。关键数值（本人 vs 完成区）：`swym4095 Δ=4099 / swym0 Δ=4 / 差分 4095`、`insn 3==3`；正常 **245 圈 ⇒ 267×**；QEMU 失败 **301 ms / 65537 圈**（306）；gem5 atomic **845 ms**、timing **1084 ms**（833/1031）；RTL 成功 **104/78/161 s**（102/80/164）、失败 **600 s TIMEOUT**（`timed_out=1` 非 marker、`RTL fail wall 600 in [590,620]`）；RTL 正常 1 圈/4137 cycle ⇒ **65536×**；FPGA **5422/2711 ms**；无模型基线 **111,112**。

**门控（本人重跑，均 rc=0）**：`check-arch-smoke`（36/36）、`check-linux-k6`（111/111）、`check-patch-tree`（`--source-state qemu: OK … clean=True content=OK`）、`check-spec-{drift,numbering,changelog,purity,cite-targets,codeblocks}`、`check-manifests-guard`、`check_issues`；主工作树执行 `run.sh` ⇒ `refusing to run in the main worktree`、**rc=2**。

**审查者独立注入**（自选锚点：只注释 `gen_helper_swym_delay` 一行，非脚本 Phase C）：重建后 `check_pmem_dma --only arch-pmem-001` **rc=1 / 992 ms**、`bounded poll limit hit: POLL_BUSY (0xbad00004)`、slot00=`0xbad00004`；`cp`+md5 还原 `f2ac62…`、私有树 0 行 → `build-qemu: PASS` → 重跑 **rc=0**（`PASS arch-pmem-001/hmon（48 槽）`）。

**快照对账**：验收前后 `git status --porcelain -uall` 逐行相同（6 项）、5 个代码文件 md5 不变、分支无新提交（HEAD 仍 `43770588c`）；未提交、未用 checkout/restore/stash、未用 `pkill -f`、未升版本号、`idl/` 未动。

**约束核验（通过）**：三载体 `.equ POLL_LIMIT, 65536`；返工仅 6 文件；`check_pmem_rtl` 仍 600（master 同值）、`check_hart_rtl 300→600`、`run_arch` 平台默认 **qemu/gem5 10 s、chipyard 600 s**（`--timeout` 可覆盖，BACKENDS 三键齐），**QEMU/gem5 未被放大到 600**；oracle/驱动对上界值无硬依赖。

**失败项（返工差异，须修，均只改文档）**：
1. **验收标准 3 仍写 `POLL_LIMIT = 1024`**（标题、依赖、目标 2、范围 3 同为 1024）⇒ 与交付 65536 直接矛盾，且是验收判据写死值（按「计数」类阻断）。改法：按用户 2026-12-05 返工裁定改为 65536，或逐处注明「已由判据段返工裁定覆盖」。
2. **遗留①②未标「已由用户裁定：接受」**：本人 `grep -c "已由用户裁定：接受"` = **0**；第 1 轮两条阻断级遗留（判据② QEMU 4.18×、RTL 墙钟 1643 s > 10 s）在完成区被直接替换、无接受标记。改法：完成区遗留段补「①② 已由用户 2026-12-05 裁定：接受（见判据段返工裁定）」。

**非阻断 finding**：`pmem_oracle.py`、`check_pmem_dma.py` 注释仍写 `POLL_LIMIT = 1024`（与断言值无关），建议随上条一并改 65536；修完无需重跑门控，只复核本记录第 1、2 条与 65536 出现处。

#### 第 3 轮 reviewer 验收（只核第 2 轮两处文档失败项 + 不引入新问题）

判决：**Accepted**。以下均为本人在仓库根执行的命令与真实输出，不采信完成区转述。
1. `grep -n '1024'` 任务书 ⇒ 仅 4 行（169/171/201/204），全部落在「审阅记录」第 1/2 轮历史原文内；标题、依赖、目标 2、范围 3、验收标准 3 均已为 `65536`（108 行 `POLL_LIMIT = 65536`）。
2. `grep -c '已由用户裁定:接受'` 任务书 ⇒ **1**（完成区遗留段真实标记，且遗留①②已注明裁定：接受）。
3. `grep -n POLL_LIMIT tests/arch/pmem/pmem_oracle.py tests/arch/pmem/check_pmem_dma.py` ⇒ 57 / 199 行均写 `65536`；两文件 `grep -n 1024` 无命中（rc=1）。
4. `make check-knowledge-refs` ⇒ **rc=0**、`结果: PASS`（悬空 0、具体路径引用 0）。
5. 按约定未重跑全量 `run.sh`；代码无新改动：`git status --porcelain -uall` 8 项 = 第 2 轮 6 项 + 本次两 py 文件；`git diff` 两 py 文件各仅 1 行注释 1024→65536；其余 5 个代码文件 mtime 仍 16:41、md5 `94d1939f / 4fd3811e / 197a3365 / 672d1361 / ecd6a359`；HEAD 仍 `43770588c` 无新提交。
6. 未提交 git、未用 checkout/restore/stash、未用 `pkill -f`；验收前后快照（status + 7 个代码文件 md5）逐行相同。
