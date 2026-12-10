# m20-testcases-062: 异步等待 / 轮询上界实测（含 FPGA）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-gem5-020`（异步进入重试窗口统一 4096，已合入 master）
**可并行分片**：否（单点写者：`tests/arch/pmem/pmem.S` + `tests/arch/pmem/pmem_xcut.S` + `tests/arch/pmem/check_pmem_dma.py`（及对应 oracle）共享；三平台实测须同一探针口径，强串行）
**预估**：4–6 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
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

## 实测数据（m20-testcases-062）

> **口径变更（2026-12-05）**：本文是 062 的实测产出；062 的「迭代计数上限
> `POLL_LIMIT`」代码方案**已撤回**，由 `m20-qemu-011` 的「`swym 4095` × 1024 次」
> 取代（上界语义 = **swym 拍数**）。下表数据须并入 `m20-qemu-011` 作定值与回归输入。

同一探针（运行期证据目录 `probe.S`）在三平台各跑 N ∈ {4096, 16384, 65536}；
`verify_probe.py` 机械比对探针轮询体与生产宏逐条一致（BUSY 空轮询把
`and.o` 换成 `or.o` 使条件恒真，指令数/操作数/依赖链不变）。cycle 用
`cfx_time`（**cfxha 62**，见 `contracts/cfx-aliases.txt`；任务书写的 34 有误）
`cg10 rc1` 前后差；正常 DMA = START 后到 BUSY=0 的差值（2 KiB / 8 KiB）。
墙钟 = host `time.monotonic()`；RTL 的 cycle/s 取 N=65536 全程 cfx_time 增量
÷ 墙钟（含 `+loadmem` 与同机其它会话的并行负载，属保守读数）。

### 表 1：N 次空轮询（cycle/迭代）与墙钟

| 平台 | N | busy | pending | union | worst | 墙钟(s) | cycle/s |
| --- | --- | --- | --- | --- | --- | --- | --- |
| QEMU | 4096 | 7 | 7 | 9 | 9 | 0.034 | 61.24 M |
| QEMU | 16384 | 7 | 7 | 9 | 9 | 0.032 | 73.82 M |
| QEMU | 65536 | 7 | 7 | 9 | 9 | 0.039 | 89.02 M |
| gem5 timing | 4096 | 96 | 96 | 128 | 128 | 0.522 | 2.52 M |
| gem5 timing | 16384 | 96 | 96 | 128 | 128 | 0.769 | 6.82 M |
| gem5 timing | 65536 | 96 | 96 | 128 | 128 | 1.686 | 12.44 M |
| chipyard RTL | 4096 | 36 | 31 | 47 | 47 | 265.137 | 1.9 k |
| chipyard RTL | 16384 | 36 | 31 | 47 | 47 | 798.202 | 2.4 k |
| chipyard RTL | 65536 | 36 | 31 | 47 | 47 | 2918.898 | 2.6 k |

### 表 2：正常 DMA 完成

| 平台 | 2 KiB cycle / BUSY 迭代 | 8 KiB cycle / BUSY 迭代 |
| --- | --- | --- |
| QEMU | 1000011 / 90909 | 1000011 / 90909 |
| gem5 timing | 1136 / 11 | 1136 / 11 |
| chipyard RTL | 5981 / 192 | 23837 / 768 |

### 表 3：两条定值判据推得的区间（`POLL_LIMIT` = 迭代次数）

| 平台 | ① 失败路径 <10 s ⇒ 上限 | ② ≥100× DMA cycle ⇒ 下限（2 KiB / 8 KiB） |
| --- | --- | --- |
| QEMU | 98.91 M | 11.11 M / 11.11 M |
| gem5 timing | 972.1 k | 887 / 887 |
| chipyard RTL | 547 | 12.7 k / 50.7 k |

全局：① 上限 = **547**（RTL 最紧），② 下限 = **11.11 M**（QEMU 最紧）

暂取值 `POLL_LIMIT = 131072`（2^17，**已废弃**；方案由 `m20-qemu-011` 的 `swym 4095` × 1024 取代）：三平台正常路径全绿（QEMU 实测需 90909 次的 1.44 倍）；该值下 ① 仅 RTL 不成立（131072×47÷2570 ≈ 2397 s），② 仅 QEMU 不成立（余量 1.18×）。

### 表 4：FPGA 理论（同一 POLL_LIMIT）

`131072 × 47 cycles = 6,160,380 cycles`：50 MHz ⇒ **123.2 ms**，100 MHz ⇒ **61.6 ms**。上板后须按 `m19-fpga-*` 通道复测（预期不受影响；真实 DMA 时延与轮询速率均与仿真不同，仅作上界参考）。

## 待裁定（**已由 `m20-qemu-011` 解决**）

> **已由 `m20-qemu-011` 解决**：放弃「迭代次数上限 `POLL_LIMIT`」，改用
> **`swym 4095` × 1024 次**，上界语义改为 **swym 拍数**。下面 1–4 是 062 当时
> 的冲突分析，保留作数据依据（不再等待裁定）。

1. 判据①（三平台失败路径 <10 s）⇒ `POLL_LIMIT ≤ 547`；判据②（三平台
   ≥100× 实测 DMA cycle）⇒ `POLL_LIMIT ≥ 11,111,233`。**交集为空**。
   且 QEMU 正常路径实测需 **90,909** 次轮询 > RTL ① 上限 547 ⇒ 即使放弃②，
   「QEMU 正常绿」与「RTL 失败 <10 s」已不可同时成立。
2. 根因：三平台 DMA 完成模型差 **1000×**（QEMU 固定 1 ms = 1,000,011 cycles；
   gem5 固定 1 µs = 1,136；RTL 按 size 线性：2 KiB 5,981 / 8 KiB 23,837），
   叠加 RTL 实测仅 **≈2.6 k cycle/s**、轮询体 worst 47 cycles/iter。仅②一项
   在 RTL 就要 100×23,837÷47 ≈ 50,719 次 ≈ 928 s，② 与 ① 在 RTL 直接矛盾。
3. 暂取 `POLL_LIMIT = 131072`（**已废弃**）只为保三平台正常路径不回归（QEMU 90,909 的
   1.44 倍），**不声称满足 ①/②**：该值下 ① 仅 RTL 不成立（≈2,397 s）、
   ② 仅 QEMU 不成立（1.18×）；gem5 两条都满足。
4. 处置：**已由 `m20-qemu-011` 解决**（`swym 4095` × 1024，上界语义改为
   swym 拍数）；上列 A/B/C 不再需要。

## 完成区

**测试结果**：实测数据已产出（三平台正常路径 12/12 当时全绿、三个标记注入、数据表见「实测数据」）。**代码方案已撤回**：`m20-qemu-011` 给 QEMU 建模 `swym N`，轮询改用 `swym 4095` × 1024 次，上界语义改为 **swym 拍数**。
**修改文件**：无（**本件不提交代码改动**）。撤回的 5 个 `tests/arch/pmem/` 文件改动已备份在运行期证据目录 `withdrawn-062/`（含撤回前后 md5），供 `m20-qemu-011` 参考；分支仅保留本任务书。
**验收结果**：撤回前遗留证据：`run.sh` PASS（55/55，日志 `m20-testcases-062-run.log`）、`check-arch-smoke` PASS（36/36 + 25-service + ptw/tlb）、`check-tests-index`/`check-arch-self-test`/`check-patch-tree`/`check_issues.py` PASS。撤回后代码文件 md5 已回到 master，`git status` 仅任务书。
**新发现/坑**：① `cfx_time` 是 cfxha **62**（任务书 34 有误，`contracts/cfx-aliases.txt:20`）；② 平台 DMA 完成模型差 **1000×**：QEMU 固定 1 ms=1,000,011 cycles、gem5 固定 1 µs=1,136、RTL 2 KiB 5,981 / 8 KiB 23,837；③ RTL 实测仅 **≈2.57 k cycle/s**（N=65536：2,918.9 s / 7.5 M cycles），10 s 只够 ≈547 次 worst（47 cycles/iter）循环；④ 实际被驱动的是 `pmem_dma.S`（非 `pmem.S`）；⑤ RTL 每进程含 `+loadmem` ≈80 s；⑥ gem5 timing 下 arch-pmem-001 基线即红（既有 gem5 pmem 腿是 atomic）。
**遗留问题**：无。定值冲突**已由 `m20-qemu-011` 解决**（`swym 4095` × 1024，上界语义 = swym 拍数）；本件数据（cycle/iter、DMA 完成 cycle、RTL cycle/s、FPGA）须并入 011，不得丢。
**待裁定**：无（**已由 `m20-qemu-011` 解决**）。

## 审阅记录

### 第 1 轮 engineer 自审

> **口径变更（2026-12-05）**：本件代码方案已撤回、由 `m20-qemu-011` 取代；
> 下列自审仅作历史记录，本件最终交付物为「实测数据」段。

逐行审查三个载体宏（`pmem.S` / `pmem_dma.S` / `pmem_xcut.S`）、`check_pmem_dma.py`、`pmem_oracle.py` 与证据脚本（`measure.py` / `summarize.py` / `verify_probe.py` / `run.sh`）。判决：无未修 finding。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 任务书只列 `pmem.S`，但它不在索引、实际驱动是 `pmem_dma.S` | ✅已修（越界披露） | 补 `pmem_dma.S` 同形有界宏（11×BUSY + 1×PENDING 调用点） | 只改 `pmem.S` 时注入 A 实测仍 PASS；改 `pmem_dma.S` 后 rc=1+`0xBAD00004/5` |
| F2 任务书 `cfx_time`=cfxha 34 与合约 62 不符 | ✅已修 | 探针/文档用助记符并注明 62 | `contracts/cfx-aliases.txt:20`；探针 `time_freq=1e9` |
| F3 RTL 进程墙钟含 `+loadmem`≈80 s，不能当失败路径判据 | ✅已修 | `run.sh` 用 `64×cycles/iter÷cycle/s` 现场推算 | 1.23 s < 10 s |
| F4 gem5 timing 下 arch-pmem-001 基线即红 | ❌不修（非本改动） | gem5 正常路径用既有 atomic 腿 | master 同命令同 FAIL；atomic PASS |
| F5 `run.sh` 注入 <10 s 断言取空 rc（`sys.exit` 无输出） | ✅已修 | 追加 `&& echo 0 || echo 1` | 复跑 [39]/[44]/[49] PASS |
| F6 分支落后 master 导致 `check-patch-tree` 假红 | ✅已修 | `git merge master`（`40fdf35f1`） | `check-patch-tree`: 486 patches OK |
