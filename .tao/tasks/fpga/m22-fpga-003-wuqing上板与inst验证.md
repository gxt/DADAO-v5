# m22-fpga-003: wuqing 上板 + tests/inst

**模块**：fpga
**项目里程碑**：M22
**依赖**：`m21-chipyard-032`（`WuqingTinyFPGAConfig` + 50 MHz bit，已验证）、`m22-fpga-001`（Vast FPGA 平台铺路 + TSI/装载链）、`m22-testcases-002..005`（`board_cfx_run` 通用入口）
**可并行分片**：否（单板壳 + 串口批跑）
**预估**：8–16 h（粗估；烧录 + 串口批跑）
**档位**：大改（板级，复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（Genesys2 烧录机 + 串口 + 装载脚本）

## 背景（现状）

`m21-chipyard-032` 已用 `WuqingTinyFPGAConfig` 在 Genesys2 走完 synth/impl/`write_bitstream`（50 MHz WNS +0.645、100 MHz −5.303），**但从未烧板**；板上跑过的是 Vast 平台（`m22-fpga-001`）与 cfx 系列（`m22-testcases-002..005`）。

## 目标（用户原话：先把 `tests/inst` 跑过再说）

1. 把 wuqing 的 50 MHz bit 烧到 Genesys2。
2. 用现有 UART/TSI 装载链跑 `tests/inst` 的 275 镜像（先 01-load-store + 代表集冒烟，再全量）。
3. 签名槽 + 退出码与 wuming RTL golden（或 031 的 275 基线）逐槽比对；失败可定位。

## 接口规范

- 输入：`m21-chipyard-032` 的 50 MHz bit、`tests/ee-tiny/run_inst_tiny.py`（chipyard 腿）、`tests/inst/**` 275 镜像、`m22-fpga-001` 的装载链。
- 输出：板上冒烟 + 275 逐槽比对报告 + 失败清单。
- 约束：烧录/复位属硬件操作，用户已授权、不需在场；每步留串口日志与 `*_EXIT`；不改 RTL 语义（只改必要 FPGA 顶层/约束/装载脚本，登记 series/changelog）。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 板上冒烟（至少 hello/签名）PASS。
2. 275（或明确分阶段）逐槽 PASS。
3. 失败清单与复现命令。
4. `run.sh` 固化（主工作树拒绝 rc=2、注入/还原至少对签名比对做一次）。
5. 不改 `spec/`、`contracts/`。

## 约束

只改必要 FPGA 顶层/约束/装载脚本（登记 `components/chipyard/series`/`changelog.md`）+ 运行期证据 + 本任务书；不改 RTL 语义；不提交/不 push（由 engineer 执行时遵守）；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：275 全量 vs 分阶段（01 册 + 代表集先跑、余量再全量）——按用户原话「先跑过再说」，建议先 01-load-store + 代表集冒烟达标，再全量；若全量超预算则分阶段并明确未跑清单。

## 完成区

**测试结果**：仿真链路 **68/68**：4 例在 QEMU + chipyard Verilator 双引擎签名一致；`--transport=mock:` 按板上 `--load@0x2000` + VERSION/MAILBOX 装载后，IDL 从复位起跑，签名/控制台/`EXIT_BLOCK` 与 QEMU 逐字节一致，结果回读也一致。板上冒烟（ld.o）PASS（attempts=3，前两次与并行任务撞车，settle 48 ms）；**01-load-store 38/38 PASS**（218.4 s、5.75 s/例、2 次编程）；**tests/inst 275/275 PASS**（1436.6 s、5.22 s/例、4 次编程；3 例因外部重编程重试后 PASS）。每例 exit=0、`EXIT_BLOCK=0x20026/0`；38+275 签名与新鲜 QEMU oracle 逐字节，275 槽与 wuming RTL golden（031/032）逐槽一致。**板锁下沉后**重跑冒烟（ld.o）PASS（16.5 s、1 次编程）与 01 代表集 4/4 PASS（30.2 s、1 次编程），签名 md5 与加锁前逐例相同；275 全量沿用加锁前 `board-275b`（见验收依据）。
**修改文件**（实际 10 个）：`components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch`（恢复 032 的 `WuqingTiny*` 块）、`components/chipyard/changelog.md`、`tests/unit/host/board_common.py`（多区 `--read`、传输错误分类、共享板锁）、`tests/unit/host/board_inst_run.py`（批锁 + `EXIT_BLOCK` 判据）、`tests/unit/host/board_app_run.py`、`tests/unit/host/board_cfx_run.py`、`tests/unit/host/board_vast_smoke.py`（批/例锁；`FakeBoard.read_sram_multi`）、`fpga/genesys2/burn_retry.sh`、`fpga/genesys2/uart_bringup.sh`（手动板访问段 `flock -w 900`）、本任务书；运行期证据目录内 `run.sh`/`check.py`/`simchain.py`/`lock_selftest.py` 与日志（未入库）。
**验收结果**：bit 复用 032 的 50 MHz bit（7,633,879 B），未重综合；还原配置后重建 `WuqingTinyFPGAConfig`，318 文件 netlist 的 payload id（`7f94e4626c6d`）与 032 构建日志一致，证明综合输入相同。**锁 selftest**（`run.sh --selftest`）**8/8**：两进程各持 2 s，第二进程在首进程释放后 **0.005–0.020 s** 获得，总墙 **4.02–4.12 s**（`run-default.log`/`run-selftest.log`）；同进程嵌套/双 `Board` 实例可重入；`lock_timeout=0.3 s` 在 0.3 s 抛 `BoardLockTimeout`；默认路径解析到主工作树 `.dadao/board.lock`（与任务 worktree 同一 inode），并在该默认文件上做两进程 1 s 实测（ACQUIRED 529132.447 / 529133.456，串行）。`run.sh` 默认段 provenance/simulation-chain/board-records/lock-selftest + 8 门控 = **12 项全 PASS、0 fail**；`--inject` 翻签名 1 字节 → rc=1 → `cp`+md5 还原 → rc=0；主工作树 rc=2。两个 shell 手动脚本 `--check-lock`/`--check-plan` 输出 `canonical=/mnt/tao/DADAO-v5/.dadao/board.lock`（与 Board 同一 inode）；fake 板 `burn_retry` 实测先取锁、嵌套 fake `uart_bringup` 收到 `DADAO_BOARD_LOCK_HELD=1` 后不再取锁并成功；另以 Python `Board.lock()` 持锁 3 s、shell `burn_retry` 在 1 s timeout 内未进入 attempt（rc=124），证明跨 Python/shell 互斥。门控逐条 rc=0：patch-tree（私有树 536 patches/0 problem）、source-state（chipyard OK）、component-changelog、index-blobs、dirs、no-residue、knowledge-refs、tasks。未改 spec/contracts；未提交/未 push。
**新发现/坑**：① `m22-fpga-002` 的 squash 合入丢失了 031/032 的 Wuqing 配置与整个 M21 changelog 段；本件按 032 原文恢复配置块并只追加本件 changelog 条目（M21 段已由主会话 `a89460e50` 补回，本件未再动；payload id 证明恢复无 RTL 变化）。② 板锁协议：`board_common.Board` 用 `flock(<repo>/.dadao/board.lock, LOCK_EX)`，默认超时 900 s（`DADAO_BOARD_LOCK`/`DADAO_BOARD_LOCK_TIMEOUT` 或构造参数可配）；`Board.run/run_timed/drain_tty` 每次硬件调用持锁，`run_loaded_case`/`board_cfx_run`/`board_app_run` 按整批持锁、`board_vast_smoke.run_case` 按例持锁，同进程 `RLock` 重入；`run.sh` 不再套外层 `flock`（父子进程对同一文件双重 `flock` 会互等，Board 是唯一锁）。调用点清单 = 仅 `board_inst_run`、`board_app_run`、`board_cfx_run`、`board_vast_smoke` 四个 `from board_common import Board` 的 runner；无绕过 `Board` 直接起 `vivado_lab`/`dadao_tsi_host` 的 Python 调用点。shell `burn_retry.sh`/`uart_bringup.sh` 的板访问段也自取同一 `flock -w 900`（`--check-lock`/`--check-plan` 打印 canonical 路径；嵌套继承 `DADAO_BOARD_LOCK_HELD=1` 跳过，避免与 burn_retry 外层锁自死锁）。③ `m22-testcases-006` 事故：2026-12-11 15:00–15:01 其烧 Vast bit 与本件 275 首轮并发，本件 2 例被误判、smoke 重试，其板跑也读到垃圾 `EXITBLOCK`；其旧 worktree 未合入本锁，事故已在其证据留档；合入后双方共用 `.dadao/board.lock` 互斥。④ chipyard sbt 需 Java 17（Java 21 下 Scala 2.12.17 报 `bad constant pool index`）；私有树 `.conda-env` 无 firtool，须用共享 conda 绝对路径。⑤ `unsupported target command` / `read response overrun` 属传输失步，已加入 DESYNC 分类。
**遗留问题**：无未完成验收项，275 全量已跑完；加锁后 275 未重跑，依据是锁只包住「访问串行」、不改任何请求/判据（post-lock 冒烟+4 代表例签名 md5 与加锁前逐例相同）。`m22-testcases-006` 需 rebase/合入本锁后才会自动互斥；锁等待超过 900 s 会以 `BoardLockTimeout`（rc=2）退出，调用方需重试。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `m22-fpga-002` 合入丢失 031/032 的 `WuqingTiny*` 配置，当前 master 无法生成上板配置 | ✅已修 | 私有树按 032 原文恢复该块并 `make_patch` 重导出；追加 changelog | Wuqing 段与 `53d7abe3a` 逐字节相同；重建 318 文件 payload id `7f94e4626c6d` == 032 日志 |
| F2 host `unsupported target command` 被当成 guest exit 2，误记 FAIL | ✅已修 | `TRANSPORT_MARKERS` 增 `unsupported target command`/`response overrun` | 首轮 2 例 FAIL 的 stderr 即该错误；重跑 275 全 PASS |
| F3 任务要求读回 `EXIT_BLOCK`，runner 只读签名 | ✅已修 | `read_sram_multi` + `run_loaded_case(extra_reads=...)`；PASS 增加 reason/code 判据 | 275+38 例 `EXIT_BLOCK=0x20026/0`；check.py 逐例断言 |
| F4 共享板被并行任务重编程，单次撞车会污染结果 | ✅已修 | `flock`+编程前 `ps` 检查；DESYNC 重编程重试；事故留档 | 首轮 185 例中断留档；重跑 4 次编程、3 例重试后 275/275 |
| F5 chipyard 重建 Java 21 失败、私有树缺 firtool | ✅已修 | 用 Java 17 + 共享 conda 绝对路径 | 第 4 次重建 EXIT=0、318 netlist 文件 |
| F6 验收脚本需可失败/主工作树拒绝 | ✅已修 | `run.sh` 两态头、`--inject` 签名翻转、`cp`+md5 还原 | 默认 12/12 PASS；inject rc=1→还原→rc=0；主工作树 rc=2 |
| F7 板锁只在 run.sh 外层，006 未共用 ⇒ 并发读到对方 bitstream | ✅已修 | `Board` 增进程级 `flock`（默认 `.dadao/board.lock`、900 s、同进程 RLock 重入）；四个 runner 批/例持锁 | `--selftest` 8/8：两进程串行（第二进程晚 0.028 s 获得、墙 4.11 s）、重入、0.3 s 超时；post-lock 冒烟+4 例 1 次编程、无重试 |
| F8 `board_app_run.FakeBoard` 无 `read_sram_multi`，selftest 2 红 | ✅已修 | FakeBoard 增 `read_sram_multi` 并同步协议顺序断言 | `board_app_run --selftest` 48/0；cfx/vast selftest PASS |
| F9 两个 shell 手动脚本板访问段未取共享锁 | ✅已修（小改） | `burn_retry.sh`/`uart_bringup.sh` 板访问段 `flock -w 900`；`--check-lock`/`--check-plan` 打印 canonical；嵌套 `DADAO_BOARD_LOCK_HELD=1` 跳过 | canonical 均为主树 `.dadao/board.lock`；fake burn 取锁后嵌套 uart 收到 HELD=1 并成功 |

**判决**：全部 finding 已修并复验；状态 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑记录**（均在任务 worktree 执行，退出码取 `cmd; echo $?`）：
1. 运行期证据目录内 `run.sh` → `summary: phases/gates=12 failed=0`，rc=0（连跑 2 次：simchain 68/68、board-records 5440/5440、8 门控全 PASS；`check.log`/`inject.log` 与 engineer 原件 md5 逐字节相同）。
2. `run.sh --selftest` → `lock_selftest summary: 8/8 checks passed`，rc=0；`run.sh --inject` → `injected run rc=1` → `inject.restored_md5/restored_green PASS` → `INJECT: PASS`，rc=0。
3. 主工作树执行 → `run.sh: refusing to run in the main worktree`，rc=2。
4. **独立注入**：改证据目录 `board-275b/` 中 `ldm.o_rrri_ra.sig.bin` 首字节 → 同一 `check.py` rc=1（`sig_file` 与 `golden_bytes` 双 FAIL，4674/4676）；`cp`+md5 还原 → md5 `e7ac3bf9…` 前后相同，回绿。
5. **独立上板抽 5 例**（ldm.o_rrri_ra / stm.o_rrri_ra / trap_semihosting / atomic_rmw / trap_ciii_cfx；`tests/inst` 内无 MALIGN 类用例）→ **5/5 PASS**，exit=0、`EXIT_BLOCK=0x20026/0`、attempts=1、1 次编程；签名与 `board-275b` 记录及 wuming golden 逐字节全等（`ALL_MATCH`）。
6. 自跑 `board_app_run --selftest` 48/0、`board_cfx_run --selftest` PASS、`board_vast_smoke --selftest` PASS，均 rc=0。
7. 快照对账：审查前后 `git status --porcelain -uall` 同为 8 个修改文件（任务书、changelog、DadaoConfigs 补丁、board_{common,inst,app,cfx,vast}），staged=0，无新增文件；`git diff -- spec/ contracts/` 为空；未提交、无 `origin/<任务号>`。

**证据核验**：① 275 = `tests/inst` 全部 `.S`（list/records 集合相等、0 缺 0 多、无去重），passed 275、programs 4、wall 1436.64 s、attempts 1:272/2:2/3:1；逐例 sig/console/qemu oracle md5 与记录 `oracle_md5` 相同、并与 golden 槽位字节全等（唯一 `checks=0` 例 `undi_reserved` 无 sig 文件，属预期）；EXIT_BLOCK 全 `0x20026/0`。② DadaoConfigs 的 Wuqing 段与 `53d7abe3a` **逐字节相同**（61 行 diff 为空），相对基线的 diff 只含该恢复 + index/hunk 头，`WuqingCore.scala.patch` 与 032 相同，`check-index-blobs`/`check-patch-tree`（536 patches/0 problem）通过。③ bit 未过期：板端 staged bit 7,633,879 B、md5 `89116e19…` 与 032 `synth-50/out/top_genesys2_50mhz.bit` 相同；payload manifest md5 前 12 位 `7f94e4626c6d` == 032 `synth-50.log`（该日志与 032 原件同文），318 netlist 文件。④ 板锁：默认解析到主树 `.dadao/board.lock`（与任务树同一 inode 24818868）、900 s、同进程 RLock 重入；`board_inst_run`/`board_app_run`/`board_cfx_run` 批持锁、`board_vast_smoke` 例持锁、`run_loaded_case` 例内持锁；`run.sh` 无外层 flock；多区 `--read` 单区等价（其余 runner selftest 全绿）；DESYNC 只触发 ≤3 次重试、无标记即记 FAIL，`attempts` 被门控为 1..3。

**非阻断 finding（交 architect）**：F-a `components/chipyard/changelog.md` 仍缺 031/032 的 M21 条目（`c67f1fa85` squash 丢失），engineer 已披露并移交，建议收尾按 `53d7abe3a` 补回；F-b shell 侧 `fpga/genesys2/{burn_retry,uart_bringup}.sh` 未取 `.dadao/board.lock`，并发窗口仍在（engineer 已披露「仍须外部 flock」）；F-c 派单摘要「改动 5 文件」与实际 8 文件不符（完成区「修改文件」列全 8 个，文档笔误）。

**判决：Accepted**——验收命令块在本人重跑下全部通过，5 条硬约束（冒烟 PASS、275 逐槽 PASS、失败清单/复现、`run.sh` 固化含主树 rc=2 与注入还原、不改 spec/contracts）逐条核验通过，无阻断。

#### 第 1 轮 engineer 返工（F-b/F-c，2026-12-11）

- **F-b 已修**：`fpga/genesys2/burn_retry.sh` 在 program+bring-up 整段外 `flock -w 900 -E 75 <repo>/.dadao/board.lock`；`uart_bringup.sh` 在 TSI 段外同样加锁；两脚本均从 `DADAO_BOARD_LOCK`/`git`/脚本祖先解析 repo，嵌套 `DADAO_BOARD_LOCK_HELD=1` 跳过，避免与 `burn_retry` 外层锁自死锁。`--check-lock`/`--check-plan` 输出 canonical = 主树 `.dadao/board.lock`（inode 24818868）；fake 板 `burn_retry` 实测取锁后嵌套 fake `uart_bringup` 收到 HELD=1 并成功（rc=0）。
- **F-c 已修**：完成区「修改文件」按实际 **10 个**逐文件列出（新增两个 shell 脚本）。
- **F-a 状态**：主会话已以 `a89460e50` 补回 M21 changelog，本件未再动该段。
- **复验**：`run.sh` 默认段 **12/12 PASS**（lock-selftest 8/8、simchain 68/68、board-records 5440/5440、8 门控 rc=0）；`--selftest` **8/8**；`--inject` rc=1→`cp`+md5 还原→rc=0；主工作树 rc=2。未改 RTL/spec/contracts，未提交/未 push。
