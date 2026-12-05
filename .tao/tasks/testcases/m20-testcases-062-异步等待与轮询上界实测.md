# m20-testcases-062: 异步等待 / 轮询上界实测（含 FPGA）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-gem5-020`（异步进入重试窗口统一 4096，已合入 master）
**可并行分片**：否（单点写者：`tests/arch/pmem/pmem.S` + `tests/arch/pmem/pmem_xcut.S` + `tests/arch/pmem/check_pmem_dma.py`（及对应 oracle）共享；三平台实测须同一探针口径，强串行）
**预估**：4–6 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：主控机（gem5 timing + chipyard Vast RTL；RTL 需共享 sim；FPGA 仅作理论计算，不上板）

## 背景（已核实事实）

`tests/arch` 里「等异步中断 / DMA 完成」的轮询目前**无上界**——`br` 直接回跳、无计数，一旦条件永不满足就无限空转、靠 `runlimit.py` 的 10 s 墙钟超时兜底（无签名标记，失败路径语义不清）。已核实：

- 三处**无界轮询**（宏定义；改宏体即覆盖全部调用点）：
  - `tests/arch/pmem/pmem.S:133` `POLL_BUSY`（`PMR 4` 读 BUSY 位，等 DMA BUSY=0），调用点 15 处（326/331/348/351/369/372/392/395/409/468/488/510/589/627/642）；
  - `tests/arch/pmem/pmem.S:142` `POLL_PENDING bit`（`cfx2rd cg15 rc5` 读 pending 源位，等置位），调用点 1 处（734，`PMEM_BIT`）；
  - `tests/arch/pmem/pmem_xcut.S:119` `POLL_UNION`（等 TIMER + PMEM 两位同时置位），调用点 1 处（189）。
- **有界等待已有**（对比参考）：`tests/arch/hart/cfx15.S:433/505`、`cfx15_xcut.S:215`、`pmem_xcut.S:247` 的 300 次计时循环（等 deadline/handler phase），形如 `set.rd rd7,300` → `add.si` 计数 → `br.nz` 回跳 → 超限 `REC` 标记走 `fail_exit`（标记 `0xDEAD0003`/`0xDEAD0033`）。timing 下更宽裕、实测绿，可作为本次改造的模板。
- 失败路径超时：`tests/arch/common/runlimit.py` `DEFAULT_TIMEOUT = 10` s（`DADAO_ARCH_TIMEOUT` 可放宽）。
- 每次轮询迭代约 **3–4 条指令**；gem5 timing 约 **16 cycle/指令**（`m20-gem5-020` 实测），QEMU ≈1–3，RTL 流水线 1–2。
- 正常 DMA 完成量级：64 KiB / 8 B = **8192 beat**，约 **1 万–3 万 cycle**。
- 平台速度：QEMU 极快；gem5 约 1–10 M cycle/s；Chipyard Verilator 约 20k–100k cycle/s；**FPGA 目标 50–100 MHz 真实时钟**（100k cycle ≈ 1–2 ms）。
- 标记命名空间：载体失败标记已用 `0xBADxxxxx` / `0xDEADxxxxx`（如 `0xBAD00002` jump_fail、`0xDEAD0003`/`0xDEAD0033` 计时超限），本次沿用。
- cycle 读数源：`cfx_time`（cfxha 34，per-system 全局时间计数器，只读）经 `cfx2rd cfx_time, cg10, rc0`（freq）/`rc1`（value）读取，三平台同源，见 `tests/arch/time/time.body.S`。

## 目标 / 口径

给「等异步中断 / DMA 完成」的无界轮询**加上界**，但上界值**先实测、再定稿**；并把 **FPGA 上板（后续 `m19-fpga-*` 通道）纳入定值考虑**，避免定值只在仿真平台自洽、上板后因真实时钟频率不同而越界或虚等。

## 定值判据（写死，实测后据此定稿 `POLL_LIMIT`）

选**一个三平台统一**的上界 `POLL_LIMIT`（迭代次数），须同时满足：

1. **失败路径 < 10 s**：`POLL_LIMIT × (实测 cycle/迭代) ÷ (平台 cycle/s) < 10 s`，QEMU / gem5 timing / chipyard RTL 三平台都要成立；RTL 最慢，是**硬约束**（`runlimit.py` 默认 10 s）。
2. **正常 DMA 完成有 ≥100 倍 cycle 余量**：`POLL_LIMIT × (实测 cycle/迭代) ≥ 100 × (实测 DMA 完成 cycle)`，按**实测**的 DMA 完成 cycle 计（不是按 1 万–3 万估计）。

若二者冲突（例如 RTL 在 10 s 内跑不完 100 倍余量所需的迭代数），**不得擅自取舍**——列出两条判据各自推得的 `POLL_LIMIT` 区间、冲突点与建议，写进完成区「待裁定」段，由主会话转用户裁定。

## 范围

1. **加可配常量**：三处轮询宏改「计数递减 + 超限写唯一标记走 `fail_exit`」，上界用 `.equ POLL_LIMIT, <占位值>`（先给占位值，实测后按定值判据定稿）；标记各自唯一：
   - `POLL_BUSY`（pmem.S:133）→ `0xBAD00004`；
   - `POLL_PENDING`（pmem.S:142）→ `0xBAD00005`；
   - `POLL_UNION`（pmem_xcut.S:119）→ `0xBAD00006`。
2. **实测（核心）**：同一探针在三平台测「N 次空轮询」的 cycle 与墙钟——`cfx_time` 读 cycle 差值（跨平台同源）；QEMU、gem5 timing、chipyard RTL 各一组；**至少 N = 4096 / 16384 / 65536 三档**，给出 cycle/迭代 与 实测墙钟；**记录 RTL 仿真速度（cycle/s）**，这是 10 s 失败路径的硬约束输入。
3. **FPGA 纳入**：按 50 MHz / 100 MHz 计算同一 `POLL_LIMIT` 的最坏墙钟（应为 ms 级），并写明「上板后须复测（`m19-fpga-*` 通道），预期不受影响」。
4. **定值**：按「定值判据」选出三平台统一 `POLL_LIMIT`，回填 `.equ`，并写实测数据表。
5. **判据同步**：`check_pmem_dma.py`（或对应 oracle，`pmem_oracle.py` / `pmem_xcut_oracle.py`）加三个标记的期望；注入「不启动 DMA / 清 pending」⇒ 明确 FAIL + 对应标记，且耗时 < 10 s。
6. **验收**：三平台正常路径 verdict 不变（pmem 全绿）、注入路径明确失败、实测数据表（cycle/迭代、墙钟、RTL cycle/s）、FPGA 理论计算；证据 `run.sh`。

## 验收标准

1. 三平台正常路径 verdict 不变（`arch-pmem-001`/`002`/`003` 全绿，槽数与 master 基线一致）；`make check-arch-smoke`（QEMU）、gem5 / chipyard 对应 pmem 腿不回归。
2. 注入「不启动 DMA / 清 pending」⇒ 明确 FAIL + 对应唯一标记（`0xBAD00004/5/6` 之一），且单例墙钟 < 10 s。
3. 实测数据表：QEMU / gem5 timing / chipyard RTL 各一组，N ∈ {4096, 16384, 65536}，每格给 cycle/迭代 与 实测墙钟；另记 RTL 仿真速度（cycle/s）。
4. FPGA 理论计算：按 50 MHz / 100 MHz 给同一 `POLL_LIMIT` 的最坏墙钟（ms 级），写明上板后须复测（`m19-fpga-*`）、预期不受影响。
5. `.equ POLL_LIMIT` 为实测后按「定值判据」定稿的**一个**三平台统一值，且判据①②都成立；冲突则完成区「待裁定」段列出取舍。
6. 门控：`check-tests-index`、pmem 相关门控、`check-patch-tree`（0 problem）、`check_issues.py`；证据 `run.sh`（主工作树拒绝执行 rc=2）。
7. 完成区 ≤30 行、无运行期路径；日志命名 `<TASK-ID>-<purpose>.log`；不提交 git（提交由 architect 在任务书阶段完成）。

## 约束

独立 worktree（分支 `m20-testcases-062`）；只改 `tests/arch/pmem/pmem.S` + `tests/arch/pmem/pmem_xcut.S` + `tests/arch/pmem/check_pmem_dma.py`（及对应 oracle 如 `pmem_oracle.py`/`pmem_xcut_oracle.py`）+ 本任务书；**不改** spec/契约/RTL 语义（`spec/`、`.tao/contracts/`、`components/` 零改动）、不升版本号；`cp`+md5 还原，禁 git 还原；任务树 `.work`/`.dadao` 必须主工作树软链；注入门控须「注入 → FAIL → 还原 → 回绿」真实输出、计数现场派生；禁 `pkill -f`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待填）
