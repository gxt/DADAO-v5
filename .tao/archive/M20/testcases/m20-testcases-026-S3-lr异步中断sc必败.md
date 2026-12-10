# m20-testcases-026: S3 lr 后异步中断进入 ⇒ sc 必败不写内存

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-025`（同改 `tests/arch.yaml` + `arch/hart` 或 `arch/pmem`，串行）
**可并行分片**：否（同改 `tests/arch.yaml`；异步源载体与 S2 共享 `arch/{hart,pmem}/`）
**预估**：3–4 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

`spec/SimRISC-12 §1`「保留机制」：`lr` 置保留标记后，「异常**或中断**进入」是清除事件，
`lr` 与 `sc` 之间执行过异常处理程序 ⇒ `sc` 必败、不写内存。同步四路径（MALIGN/CFXMEM/ILLI/trap）
**已由 `m16-testcases-003` 覆盖**（`tests/inst/12-misc/sc.b.nn_orrr_rd.S` 点 22–25，期望全 1）。
本件只补**异步中断进入**路径（cfx15 TIMER 或 cfx32 PMEM_DMA），不重复同步四路径。

## 目标

1. 新增 arch case：`lr.b/.w/.t/.o`（选一宽度即可，覆盖「中断进入清除」语义）→ 触发异步中断
   （`cfx15` timer cmp 到期，或 `cfx32` DMA 完成）→ 异步 handler 只 ack + `escape cfx_hart` 返回
   → `sc` **必败（rdHB=1）且不写内存**。
2. 断言：`sc` 返回非 0、目标数据单元保持初值（失败不写）、异步 `excp_async_num +1`、
   返回点 = 已提交指令后的 `rb0`（不重放被中断的 `sc`）。判据派生自 `spec/SimRISC-12 §1` +
   `spec/DADAO-12 §5.4`（异步进入/返回），禁按平台输出反推。
3. 新增 case 落 `tests/arch/{hart,pmem}/` 载体 + `expected.yaml` + `tests/arch.yaml`（编号顺延）；
   与 `arch-hart-*`/`arch-pmem-*` 及 S2 的异步机制不重复（本件只挂「lr→异步→sc」语义）。

## 约束

独立 worktree（分支 = `m20-testcases-026`）；不提交 git；不改 `spec/`/契约/引擎源码/Makefile；
不改 `tests/inst/12-misc/sc.*`（同步四路径已冻结）；证据脚本 = 运行期证据目录内 `run.sh`；
完成区 ≤30 行、无运行期路径；还原一律 `cp`+md5。

## 验收

1. 期望值现场派生（`SimRISC-12 §1` 清除事件 + `§5.4` 返回精确点），可 `--selfcheck` 双向核对；
   每条断言有可达 FAIL。
2. `run.sh`：三平台逐槽全绿；注入反例（把 `sc` 期望改成 0=成功）⇒ FAIL，`cp`+md5 还原回绿。
3. `check-tests-index` rc=0；完成区说明「与 `sc.b.nn_orrr_rd.S` 点 22–25（同步四路径）不重复、
   与 S2/`arch-hart|pmem-*` 矩阵不重复」。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 20/20 PASS；三平台 arch-hart-004 全绿（25 槽归一化全 1）；`check-tests-index` rc=0（arch=50 现场统计）；`run_arch --self-test` rc=0；同步四路径回归 `sc.b.nn_orrr_rd` 1/1 PASS。
**修改文件**：新增 `tests/arch/hart/cfx15_lrsc.S`、`tests/arch/hart/check_cfx15_lrsc.py`；改 `tests/arch/hart/{check_hart.py,check_hart_rtl.py,expected.yaml,README.md}`、`tests/arch/{arch.yaml,modes.yaml,README.md}`。
**验收结果**：`run.sh: PASS (all checks green)`。三平台同 case 逐槽一致；注入 A（`sc` 期望改成 0=成功）⇒ rc=1，`cp`+md5 还原 ⇒ rc=0；注入 B（进入点前移到 `lr` 前）⇒ rc=1，还原 ⇒ rc=0。
**新发现/坑**：① **sc 源必须 ≠ 目标单元初值**（否则「失败不写」不可观测——成功写也是同值；本件已用 SRC≠INIT 并在判据里断言）；② 新文件为 untracked，注入非空证明用 md5 变化而非 `git diff`；③ 进入点用「pending 先置位、`lr` 后放行当前模式掩码」钉到放行后的首条边界（= `sc` 本身，复用 001/S2 的 mask-release 路径），免 cycle 搜索；④ selfcheck 输出会被后续 `check_rc` 覆盖，派生槽数须单独落盘。
**遗留问题**：无。与 `sc.b.nn_orrr_rd.S` 点 22–25 不重复（本件只测异步中断进入）；与 S2 `arch-hart-003`（进入-ack-返回/双掩码/jump 不重放）及 `arch-hart-001/002` 单源矩阵不重复，本件只挂「lr→异步→sc 失败不写」语义。

## 审阅记录

### 第 1 轮 engineer 自审

逐行审查载体/判据/驱动接线；期望值全部现场取自 `spec/SimRISC-12 §1`（清除事件、sc 失败不写、lr 加载）与 `spec/DADAO-12 §5.4`（提交后 rb0、excp_async_num/escape_num 计数、TIMER bit0），未按平台输出反推。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 判据 `except OracleError` 捕不到复用 `facts()` 抛出的 `core.OracleError` | ✅已修 | 改为 `except core.OracleError` | self-test rc=0；三平台 PASS |
| F2 `expected()` 中 `ha` 未使用 | ✅已修 | 删除该局部变量 | self-test/三平台仍 PASS |
| F3 run.sh 从 `$TMP/out` 取派生槽数，但该文件已被后续检查覆盖 | ✅已修 | 单独落盘 `hart_self.txt` 再解析 | evidence `slots-derived-eq-registered 25==25` |
| F4 注入目标为 untracked 新文件，`git diff` 恒空会误判「空注入」 | ✅已修 | untracked 用 md5 变化证明非空、tracked 仍查 git diff | 两组 `inject-*-applied md5 changed; tracked=0` |
| F5 每条断言可达 FAIL | ✅验证 | 判据逐槽变异/截断自检 + 两组真实注入 | `every slot mutation is rejected`；注入 rc=1 后还原 rc=0 |
| F6 sc 源与初值相同时，「失败不写」断言恒真（成功写同值不可观测） | ✅已修 | sc 源改 `SRC_DATA ≠ INIT`，并加 `INIT==SRC ⇒ OracleError` 守卫；判据槽名注明 | 注入 B（进入点前移）后 sc 成功、内存变 SRC ⇒ rc=1 |
| F7 进入边界原先落在 sc 前的计数指令，非「被中断的 sc」 | ✅已修 | 去掉计数指令，`entry_point` 直接标在 `sc`；`cg15 rc2`=sc 地址=提交后 rb0 | 三平台 PASS；预期 25 槽 |

### 第 1 轮 reviewer 验收（2026-12-02）

**重跑**（证据脚本 = 仓库根执行运行期证据目录内的 `run.sh`；判决只依据本人输出）
- 主工作树执行该脚本 ⇒ `refusing to run in the main worktree`，rc=2（仓库根守卫生效）。
- 任务 worktree 全量重跑 ⇒ rc=0、`20 PASS`（三平台 arch-hart-004 PASS=3、`slots-derived-eq-registered 25==25`、注入 A/B 各 applied→rc=1→还原 md5 相等→reenabled rc=0）；本人复跑两轮均 rc=0。
- 独立 `run_arch.py --case arch-hart-004 --mode umon --platforms qemu,gem5,chipyard` ⇒ rc=0，三平台 verdict PASS、`signature_count=25` 全 1。
- 原始签名流过判据（真 ELF 符号）⇒ `summary: 25 slot(s), 0 failure(s)` rc=0；`nm` `entry_point`=0x10024c，`llvm-objdump` 该址即 `sc.o.nn rd5,rd4,[rb3]`（`lr`@0x10021c、放行 `cfx2rc`@0x100248，其间无计数指令）。
- 语义抽核（§1/§5.4）：槽 04 lr=0x0123456789ABCDEF（INIT）、槽 08/16 cause_ip=0x10024c、槽 20 `rdHB`=1、槽 21 数据仍=INIT（SRC=0xDEADBEEFCAFEF00D 未写入）、槽 22/23 `excp_async_num`/`escape_num`=1/1。
- `check_cfx15_lrsc.py --self-test` rc=0；`check_hart.py`/`check_hart_rtl.py --selfcheck` rc=0（arch-hart-004/umon 期望 25 槽）；`check-tests-index` rc=0（arch=50 现场统计）；`run_arch --self-test` rc=0；同步四路径 `sc.b.nn_orrr_rd` 独立重跑 `1/1 镜像通过` rc=0。
- **独立注入 C**（与 A/B 不同：把 `entry_point:` 从 `sc` 前移到其后）⇒ `run.sh` rc=1（three-platforms FAIL）；`cp`+md5 还原 `d41ec5f0…` 相等 ⇒ 重跑 rc=0 回绿。

**约束核验**：前后 `git status` 快照逐行相同（10 项，2 新增 + 8 修改），md5 全一致；未动 `spec/`、`.tao/contracts/`、引擎、`tests/inst`、`arch/{umon,ptw,common}`、`Makefile`；`INIT_DATA≠SRC_DATA` 且判据含 `INIT==SRC ⇒ OracleError` 守卫；`entry_point` 落在 `sc`、`cg15 rc2`=sc 地址；未提交 git；未触节点。

**判决：Accepted**（非阻断 finding 2 条：① 任务专属临时目录留有 engineer 中间件 `b2.S`/`e_car.S`/`e_sc.py`/`*.elf`/`evidence*.log`，建议收尾清理；② `run.sh` 只打印 `arch-total` 未门控，arch=50 由本轮现场复核确认）。
