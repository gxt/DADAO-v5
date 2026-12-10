# m20-testcases-025: S2 异步跨切面（进入-ack-返回/同界多源/mask-pending）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-024`（同改 `tests/arch.yaml` + `tests/arch/{hart,pmem}/`，串行）
**可并行分片**：否（同改 `tests/arch.yaml` 与 `arch/hart`/`arch/pmem`；与 S1/S3 串行）
**预估**：3–5 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

`riscv-arch-test` 移植清单 S2：异步中断面。`arch-hart-001/002`（cfx15 TIMER）、
`arch-pmem-001/002`（cfx32 DMA）已覆盖进入-ack-返回、同界多源、mask/pending 的**单源矩阵**
（boundary ✓）。本件只补**跨切面**，先盘点再定条目，不重测矩阵、不与
`m20-integ-001/002` 的 cfx/cg/rc 矩阵重复。

## 目标

1. **盘点**（完成区）：`arch-hart-*`/`arch-pmem-*` 已覆盖的进入/ack/返回/同界多源/mask/pending
   各维度；明确跨切面缺口。
2. **补跨切面用例**（候选，按盘点定、不设总数上限）：
   - 进入-ack-返回跨模式：异步在 user/supv 进入（`cfx_hart cg15 rc14` 上限）、ack 后 `escape cfx_hart`
     返回被中断现场（`rc2` = 已提交指令后的 `rb0`，不重放）。
   - 同界多源跨源：TIMER + PMEM_DMA 同一指令边界合并进入，`async_src_frame` = 位并集、`excp_async_num +1`。
   - mask/pending 跨模式：源 `cg16 rc16` mask + 当前模式 monitor `cg15 rc3` 双掩码求值、
     pending 只在 ack（W1C）清、进入不清。
   - 判据派生自 `spec/DADAO-12 §5.4`（源身份/mask/pending/ack/同界多源/精确点/进入步骤/返回），
     禁按平台输出反推。
3. 新增 case 落 `tests/arch/{hart,pmem}/` 载体 + `expected.yaml` + `tests/arch.yaml`（编号顺延）。

## 约束

独立 worktree（分支 = `m20-testcases-025`）；不提交 git；不改 `spec/`/契约/引擎源码/Makefile；
证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径；还原一律 `cp`+md5。

## 验收

1. 期望值现场派生（spec §5.4 逐项），可 `--selfcheck`/`--self-test` 双向核对；每条断言有可达 FAIL。
2. `run.sh`：三平台逐槽全绿；注入反例（改 `async_src_frame` 位并集期望）⇒ FAIL，`cp`+md5 还原回绿。
3. `check-tests-index` rc=0；完成区给「盘点结论 + 新增 case 列表 + 与矩阵/`arch-hart|pmem-*` 不重复说明」。

## 完成区

**测试结果**：新增 2 例 × 3 平台全 PASS（`run_arch --cfx 15,32 --mode umon --platforms qemu,gem5,chipyard` ⇒ PASS=12/12，含 002 回归）；hmon/smon 回归 qemu+gem5 各 PASS，RTL hmon 001（`DIV-17` 白名单）/001 pmem 全 PASS。
**盘点结论**：已覆盖——`arch-hart-001`（hmon 124 槽：同步/异步帧、cg15 布局、屏蔽→pending→放行、捕获/覆盖、`rc11` 整字返回、jump 精确点、`rc14` 上限、escape 判据；单源 TIMER）、`arch-hart-002`（S/U 38 槽：同一流程，但返回点由软件改 `cg5 rc2`、不做「不重放」计数）、`arch-pmem-001`（hmon 48 槽：DMA/一致性、捕获/覆盖、**同界 TIMER+DMA 一次进入**（supv）、`rc11` 返回）、`arch-pmem-002`（S/U 10 槽：完成落目标模式、各写自己 monitor 掩码）。缺口——① 用户态进入-ack-返回的**硬件捕获出口意图**（不写 `cg5 rc0`–`rc3`）与返回点=提交后 `rb0`、**不重放**；② 源 `cg16 rc16` mask 作为阻断面（现有用例只把它置 0）；③ **user 下**同界多源跨源与 pending 跨模式（hypv→user）不迁移/进入不清。
**新增 case**：`arch-hart-003`（umon，32 槽，`cfx15_xcut.S`）：双掩码分别阻断→进入（cg15/cg5 逐项、ack 前后 pending）→硬件出口意图回 user→jump 目标首条指令只执行一次；`arch-pmem-003`（umon，26 槽，`pmem_xcut.S`）：hypv 内 TIMER+DMA 置 pending→切 user 仍置位→两源 `rc16` mask 阻断→放行后同界一次捕获（位并集/计数只 +1）→ack 两源→硬件出口意图返回。
**与矩阵不重复**：未新增 cfx/cg/rc 寄存器矩阵、TLB 或 DMA 功能项；两例只测 `DADAO-12 §5.4` 的跨切面语义（跨模式返回、双掩码求值、同界多源位并集、pending 归源），单源矩阵仍由 001/002 承担。
**修改文件**：`tests/arch/hart/{cfx15_xcut.S,check_cfx15_xcut.py,check_hart.py,check_hart_rtl.py,check_cfx15.py,expected.yaml,README.md}`、`tests/arch/pmem/{pmem_xcut.S,pmem_xcut_oracle.py,check_pmem_dma.py,check_pmem_rtl.py,pmem_oracle.py,expected.yaml,README.md}`、`tests/arch.yaml`、`tests/arch/modes.yaml`、`tests/arch/README.md`；证据 = 运行期证据目录内 `run.sh`。
**验收结果**：`run.sh` 16/16 PASS、rc=0（5m17s）：6 项静态/自检 rc=0（`check-tests-index` PASS 513 条 / arch=49；`run_arch --self-test` PASS；4 个驱动 `--selfcheck` PASS）；三平台 PASS=12；注入 A（`async_src_frame` 位并集→仅 PMEM）、B（`excp_async_num` +1→+2）、C（`rc2` 返回点 `wait_begin`→`jump_target`）均 rc=1，`cp`+md5 还原（md5 与注入前逐字相同）后 rc=0；期望值 `--self-test` 对所有槽做可达 FAIL 变异。
**合入后复跑**：快进到含 011（`a40022557`）的 master `8def284c5` 后，`run_arch --cfx 15,32 --mode umon --platforms gem5` ⇒ 4/4 rc=0（hart-002/003、pmem-002/003）；`run.sh` 16/16 rc=0 复跑通过（5m18s）。
**新发现/坑**：① `cp` 还原同秒同长度的 `.py` 会命中 `.pyc`（mtime+size）导致假红；证据脚本必须 purge `__pycache__` + `PYTHONDONTWRITEBYTECODE=1`（本次注入 B 首次即假红）。② user 体必须先写 PTE0 的 HSJU=0xF 并失效 TLB（pmem xcut 首版缺此步 ⇒ user 取指故障落到 umon 向量哨兵槽）。③ 搜索式 `jump` 精确点若先写 `timer_ctrl.ENABLE=0` 未再置 1，会停在目标循环（hart xcut 首版）。④ 源 mask/ack 的 user 写权限依赖目标 cfx 的 user 行 `cg0 rc2` 放行（探针自行打开，三平台一致）。
**遗留问题**：S 实例的「硬件出口意图返回」未单列（002 已覆盖软件改 `rc2` 路径；语义同 U，未重复）；UART(61) 异步源无 arch 载体，不在本件 S2 候选内。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行审查新增两载体的进入/返回路径、双掩码顺序、搜索循环、handler 记录顺序、两个 oracle 的 spec 派生与驱动分派，并在 qemu/gem5/RTL 上逐条复现。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 hart 搜索循环写 `timer_ctrl=0` 未重新使能 ⇒ 停在 `jump_target` | ✅已修 | 去掉禁用，只在 `jump_setup` 置 `ENABLE=1` | qemu/gem5/RTL 003 均 PASS |
| F2 pmem user 体缺 PTE0 的 U=1 ⇒ 首条 user 指令故障（哨兵槽 `BAD00001`） | ✅已修 | `_start` 内写 PTE0 HSJU=0xF 并失效 TLB | qemu PASS（26 槽） |
| F3 注入还原后假红（`.pyc` 同秒同长度） | ✅已修 | 证据脚本 purge `__pycache__` + `PYTHONDONTWRITEBYTECODE=1` | run.sh 注入 A/B/C 全 rc=1→还原 rc=0 |
| F4 pmem selfcheck 只比硬编码槽数，未与 `expected.yaml` 对账 | ✅已修 | 两驱动加 `_registered_slots` 并与派生槽数双向核对 | 两驱动 `--selfcheck` PASS |
| F5 注入脚本 `"$driver"` 把「python3 路径」当单条命令 / 模式可能非唯一 | ✅已修 | 改 `python3 "$driver"`；python 侧要求 `count(old)==1` | run.sh 注入项 rc=1 且还原后 rc=0 |

#### 第 1 轮 reviewer 验收（2026-12-01 23:30）—— 判决 **Accepted**

**重跑（全部为我本机执行，不采信完成区转述）**：① `make check-tests-index` ⇒ rc=0，现场计数 `inst=274 / arch=49 / unit=187 / tset=3 / total=513`、`结果: PASS（513 条；ID 唯一…）`；② `run_arch.py --self-test` ⇒ rc=0 `self-test: PASS`；③ 四份 `--selfcheck`（check_hart / check_hart_rtl / check_pmem_dma / check_pmem_rtl）⇒ rc=0，含 `arch-hart-003/umon 期望 32 槽`、`arch-pmem-003/umon 期望 26 槽（现场派生 == expected.yaml）`。
④ `run_arch --cfx 15,32 --mode umon --platforms qemu,gem5,chipyard` ⇒ rc=0、逐行 `PASS=12`（4 case × 3 平台，003+002 回归）；⑤ 仓库根执行运行期证据目录内的 `run.sh` ⇒ rc=0 `run.sh: PASS (all 16 checks green)`（real 5m19s，16/16：静态 6 项、三平台 `PASS=12`、注入 A/B/C 各 rc=1 → md5 逐字相等 → 还原 rc=0）；同一脚本在主工作树执行 ⇒ `refusing to run in the main worktree`、rc=2。
**回归复现**：`--mode hmon` / `--mode smon` × qemu,gem5 ⇒ 各 rc=0、各 4 行 PASS；`--cfx 15 --mode hmon --platforms chipyard` ⇒ rc=0（`白名单命中 arch-hart-001 DIV-17@槽1, DIV-17@槽7`）、`--cfx 32 --mode hmon --platforms chipyard` ⇒ rc=0 PASS —— 完成区所报回归全部复现。
**独立注入（我自己 `cp`+md5，不靠 run.sh 内置）**：A 路改 `pmem_xcut_oracle.py` `union`→`pmem_bit` ⇒ rc=1，`[FAIL] slot 16 entry src_frame … expected 0x0000000100000000 actual 0x0000000100008000`；C 路改 `check_cfx15_xcut.py` `wait_begin`→`jump_target` ⇒ rc=1，`[FAIL] slot 20 escape intent ip … expected 0x…1004f8 actual 0x…100388`；`cp` 还原后 md5 与注入前逐字相同、两路均回 rc=0。
**期望派生抽核（spec §5.4，非按平台反推）**：`async_src_frame` 位并集 = `1<<15 | 1<<32` = 4295000064（cfxha 由 contract 别名表派生）；`excp_async_num` 每进入 +1（=1，与源个数无关）；`escape intent ip` = 提交后的 `rb0`（carrier 符号 `wait_begin`，`JUMP_ARRIVALS=1` 断言目标首条只执行一次）；`cg16 rc16` 1=屏蔽、进入不清 pending、仅 `rc18` W1C 清 —— 与 §5.4（一）（二）（三）（四）（七）逐条对得上；两 oracle 的 `facts()` 另对 spec 关键句做存在性检查（缺句 ⇒ rc=2）。
**盘点复核**：`cfx15.S`/`pmem_dma.S` 只把 `cg16 rc16` 置 0（放行、无阻断面）、U/S handler 由软件写 `cg5 rc0/rc2`（无硬件出口意图、无到达计数）、`arch-pmem-001` 多源捕获 `prev=supv`、`arch-pmem-002` 仅 10 槽单源 ⇒ 三处缺口（用户态硬件出口意图+不重放 / 源 mask 独立阻断面 / user 下同界多源与 hypv→user pending 不迁移）确为新面，**不是重复矩阵**。
**范围**：`git status` 18 项全在 `tests/arch/**` + `tests/arch.yaml` + 本任务书；排除 `tests/`、`.tao/` 后 `git diff --stat` 为空；未动 `tests/arch/{umon,ptw}`、`check_mode_env.py`、`spec/`、契约、引擎、Makefile；HEAD 仍 `aa43d78c7`、无 staged；验收前后 `git status --porcelain -uall` 快照 `diff` 逐行一致；新增 ID 唯一（513 / arch=49）。
**非阻断 finding**：① `.pyc` 同秒同长度假红（脚本已 purge `__pycache__` + `PYTHONDONTWRITEBYTECODE=1`）；② user 体须先写 PTE0 的 HSJU=0xF 并失效 TLB；③ 搜索式 `jump` 禁用 `timer_ctrl` 后须重置 `ENABLE=1`；④ 源 mask/ack 的 user 写权限依赖目标 cfx user 行 `cg0 rc2` 放行 —— 均为完成区已记的坑，不影响判决。
**合入后动作**：`m20-gem5-011` 已合入 master（`a40022557`），本件基线 `aa43d78c7` 不含其 timing 修复 ⇒ **025 合入 master 后须复跑 `arch-hart-003` / `arch-pmem-003` 的 gem5 腿**（本轮 gem5 PASS 为 011 合入前结果）。
**判决**：Accepted —— 验收命令块在我自己的重跑下全部通过、硬约束逐条守住；是否接受仍由架构师终审。
**合入后动作已了**：分支已快进到含 011 的 master `8def284c5`，`run_arch --cfx 15,32 --mode umon --platforms gem5` ⇒ 4/4 rc=0（002/003 × hart/pmem），`run.sh` 16/16 rc=0——上一条「合入后复跑 gem5 腿」已闭环。
