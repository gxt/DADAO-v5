# m19-chipyard-022: TSI-over-UART 失帧后的重同步（ISS-548）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-fpga-006`（板级闭环）
**可并行分片**：否
**预估**：4–8 h
**档位**：中改
**状态**：已验证
**派发条件**：`m19-fpga-008`（全量 274）完成后再派（用户 2026-12-03）

## 背景

`ISS-548`：TSI-over-UART 接收路径**没有重同步**——一次失帧（波特率失配、噪声、上游乱字节）就让 UART→TSI 接收 FSM 永久卡死，之后所有事务超时，只能重烧 bitstream。实测：烧后 `uart_bringup.sh` **10/10**；不重烧再跑 **7/3**（失配负例锁死链路）。

## 目标（用户 2026-12-03：先查根因，再定方案）

**第一步必须是根因分析**：失帧为什么会让接收 FSM 永久停住（缺超时？状态机无 idle 兜底？TL 侧等响应？），给出现场（寄存器/FSM 状态）+ 代码定位；**根因没定之前不要选方案**。

### 候选方案（根因确认后再选）

1. **接收超时丢弃 + 重同步**（RTL）：在 `TSI` 接收侧加「帧超时/非法状态」复位到空闲，代价是少量 LUT/FF。
2. **帧头/长度校验 + 丢弃策略**（协议层）：给 TSI-over-UART 的包加校验，坏包整包丢弃并回空闲。
3. **宿主侧重试 + 明确要求重烧**（最省，不改 RTL）：只把「失步」变成可诊断错误并自动重烧（当前 `burn_retry.sh` 已是这个思路）。

选 1/2 需评估对时序与资源的影响（50 MHz 有 0.674 ns 余量，改 RTL 后必须复测）；选 3 只需文档与脚本。

## 验收（逐条贴真实 rc/输出）

1. 选定方案的证据：① 若改 RTL——复现「失帧后卡死」的现场，改后同一注入能自动恢复（贴前后）；50 MHz 综合 WNS 与 0.674 对比。② 若选 3——把「失步」与「用例失败」区分写进宿主工具/脚本，并给出诊断输出。
2. **可达 FAIL**：注入乱帧/错波特率 ⇒ 改前卡死、改后恢复（或选 3 时给出明确 DESYNC 与重烧建议）。
3. 门控：私有树 `check-patch-tree`、`--source-state`、`check-component-changelog` rc=0；不改 spec/契约；不升版本号。
4. 关闭 `ISS-548`（或降级为「已知限制」并说明）；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用私有树；综合按 `Process-07 §5c`；板级验证按 §5d（自动重烧 ≤3 次，上下电须用户在場）。

## 方案修订（用户 2026-12-05：宿主优先，① 暂停）

用户二次裁定：**先让宿主环境符合 TSI 假设（连续、无错、合法帧），不先做 RTL 恢复**。① 保留为可选保险，是否实施由本轮的「正常环境是否仍 wedge」判定。

**先核实的事实**（与派单描述不同，按现场写）：`tools/host/tsi_transport.cc` 在 master 上**已是整帧一次 `write`**（`m19-chipyard-025` 的 `append_word` 组包），并不存在「每 4 B 一次 write + `tcdrain`」的活动路径；但文件里仍留着未调用的 `send_word`/`send_addr_len`/`read_word` 死代码、**帧末没有 `tcdrain`**、也没有响应余量/DESYNC 分类——这些是本次补齐的。

**改动（宿主/runner，无 RTL）**：
- `tsi_transport.cc/.h`：删除死代码；`write_frame()` 整帧一次 `write` + 帧末一次 `tcdrain`；打开时 `tcflush(TCIOFLUSH)`（清上一次会话/上一 bitstream 的残留字节，消掉「首次事务假 DESYNC」）；读响应整段读并校验长度、`FIONREAD` 余量检查（多出字节 ⇒ DESYNC；TSI 读响应无地址字段，地址校验在请求侧 `check_range`/`require_sram`）；超时/tty closed/EIO 抛 `desync_error`，**不重试半帧**，进程退出码 **4**。
- `dadao_tsi_host.cc`：`desync_error` → stderr `dadao_tsi_host: DESYNC: ...` + rc=4；`--settle-probe` 每轮重开 tty（等 USB 重新枚举）。
- `board_common.py`：`TRANSPORT_MARKERS` 加 `DESYNC`（rc=4 也归 DESYNC）；写入批次禁令：**禁** toggle `/sys/bus/usb/.../authorized`（10:42 断开即由此触发，恢复只靠重烧 + 重新枚举）。
- `check_dadao_tsi_host.py`：新增 `uart-desync`（pty）：超时/响应余量 ⇒ rc=4 DESYNC、正常帧 rc=0、请求确实是**单次 20 B 写**。全量 **117/117**。

**环境符合性（板上，025 的 50 MHz bit `52c3692c…`）**：
- **50 例连续 guest 用例**（`board_inst_run.py --list cases50.txt`，**一次烧录**、逐例 `--rearm`）：**50/50 PASS、0 UART DESYNC**；唯一重试是首例 JTAG 烧录 rc=1（runner 自动重烧，非链路事件）。
- 另一会话 **16/16 PASS**（同一 bit、一次烧录）。
- **51 帧单进程**（1 次 256 B 写 + 25×256 B + 25×8 B 读）：50/50 READ 长度正确、25/25 模式逐字节相同、25 个 VERSION 字完全一致；`frames=51 frame_gap_ms min=0.062 p50=36.110 max=38.178 lt_1ms=1`（帧内 gap≈0，远小于 8 字节时间的空闲阈值）。**0 字节丢失**。

**DESYNC 注入（同一板，故意错波特率）**：9600 发帧 ⇒ host **rc=4** + `DESYNC: uart: receive timed out`；随后 115200 再读仍 **rc=4**（RTL 未改 ⇒ 链路仍 wedge，证明「只靠宿主不能自恢复」）；按策略重烧（第 1 次 JTAG rc=3、第 2 次 `PROGRAM OK`，≤3 次）⇒ `SETTLE 4 0000000000000000`、`READ 0x…0000 8 000…0` **rc=0**。

**对 ① 的判断（依据）**：正常环境（无 USB 断开、无故意注入）在 **66 例/帧**上 **0 DESYNC、0 丢字节**；唯一 wedge 只出现在**故意错波特率**之后，且可由宿主**诊断（rc=4）+ 重烧**在 ≤3 次内恢复。故 ①（RTL 自动重同步）**降级为可选保险**：不实施，不占时序/资源；若将来出现「正常环境仍 wedge」或「不允许重烧」的场景再启用（已保存未导出的 RTL 草案于运行期证据目录）。

## 完成区

**测试结果**：宿主单测 **117/117**；板上 50 例 **50/50 PASS**（一次烧录，0 UART DESYNC）+ 16 例 16/16；51 帧 **0 丢字节**；9600 注入 **rc=4 DESYNC**、重烧后 **rc=0**。证据脚本 `m19-chipyard-022/run.sh` rc=0（27 检查，含注入翻红→还原→回绿）；根因复现脚本 `run-rtl-repro.sh` rc=0。

**修改文件**：`tools/host/tsi_transport.{cc,h}`、`tools/host/dadao_tsi_host.cc`、`tests/unit/host/board_common.py`、`tests/unit/host/check_dadao_tsi_host.py`、本任务书、`.tao/knowledge/issues-m19.yaml`（ISS-548）；**无 RTL/补丁/spec/契约改动**；新增运行期证据目录 `m19-chipyard-022`（不入库）。

**验收结果**：
- 宿主改法：整帧一次 `write`+帧末 `tcdrain`、打开 `tcflush`、响应 `FIONREAD` 余量校验、失败抛 `desync_error`→rc=4、`--settle-probe` 每轮重开；死代码 `send_word` 删除。pty 用例：超时/余量 ⇒ rc=4，正常 ⇒ rc=0，请求单次 20 B。
- 50 例：`SUMMARY: PASS=50/50 FAIL=0 wall=242.6s avg=4.9s/case`、`programs=1/50`、`settle_ms=20`；JSON `desync_events` 仅 1 条 `bitstream program failed`（JTAG，非 UART）。
- 51 帧：`tx50_rc=0`、50 READ、25/25 模式一致、`frames=51 … p50=36.110 max=38.178 lt_1ms=1`。
- 注入：`inj9600_rc=4`（`DESYNC … timed out`）、`after_rc=4`（仍 wedge）、`program: attempt1 rc=3/attempt2 rc=0 PROGRAM OK`、`settle_rc=0`、`recovered_rc=0` + VERSION=0。
- 门控：`check-knowledge-refs`/`check-tasks`/`check-index-blobs`/`check-component-changelog`/`check-patch-tree`/`check-source-state`/`check-dirs`/`check_issues` 均 rc=0（日志在运行期证据目录 `logs/gates/`）。

**新发现/坑**：① 派单前提「每 4 B 一次 write+tcdrain」与 master 不符（025 已整帧写），真正缺的是 `tcdrain`/清残留/余量校验/DESYNC 分类；② 首例 `attempts=2` 是 JTAG 烧录 rc=1/rc=3 的瞬态，不是 UART 事件——统计时必须拆开；③ 正常 51 帧的 p50 帧间 gap≈36 ms（FTDI 16 ms latency + 响应），帧内 gap≈0；④ `tcflush` 消掉了「新 bitstream 首事务读到旧字节」的假 DESYNC。

**遗留问题**：① 未实施（降级为可选保险，RTL 草案未导出、已存档）；未做 50/100 MHz 综合（无 RTL 改动）；板级载荷目录留在烧录机（按 §5d 不回收；主控机证据目录有权威副本）。

## 审阅记录

### 第 2 轮 engineer 自审（宿主优先）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 注入描述与源码不符，盲目照做会白改 | ✅已修（澄清+补齐） | 删死代码、补 `tcdrain`/余量/DESYNC；任务书写明事实 | 117/117；pty 用例 |
| 首事务可能读到旧字节 ⇒ 假 DESYNC | ✅已修 | 打开时 `tcflush(TCIOFLUSH)` | 50 例仅剩 JTAG 重试，0 UART DESYNC |
| 半帧重试会把一次故障放大成整批 | ✅已修 | I/O 失败即 `desync_error`（rc=4），不重试；`settle` 重开 | 注入 rc=4；重烧后 rc=0 |
| 响应多余字节被下一帧吞掉 | ✅已修 | `FIONREAD` 余量检查 | pty overrun 用例 rc=4 |
| 证据脚本会被从主工作树误跑 | ✅已修 | `ROOT!=MAIN` 守卫 | 主树执行 rc=2、不写产物 |
| 根因复现脚本被新 run.sh 覆盖 | ✅已修 | 恢复为 `run-rtl-repro.sh` | 重跑 rc=0（5 场景 + 注入自检） |

### 第 1 轮 engineer 自审（根因阶段）

逐行审查 `run.sh`/`tb_top.sv`/`tb_main.cpp`/`README.md`：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 计数器/捕获跨场景残留会让 `tx.size()` 误判 | ✅已修 | 新增 `scenario_begin()` 清零 `tx_capture`/`rx_bytes`/`tx_bytes`/`a_count`/`d_count` | 5 场景连跑 rc=0；`baud9600` 用增量 `tx_bytes-tx1` 不再依赖全局累积 |
| 只证据非法命令一条路径，未覆盖「TL 等响应」 | ✅已修 | 新增 `tlunmapped` 场景（假地址 `a_ready=0`） | `tlunmapped.fsm_state expected=3 actual=3 rc=0` |
| `garbage_bytes_copied` 用 `"nonzero"` vs `"1"` 字符串比会假红 | ✅已修 | 改成 `garbage?"nonzero":"zero"` 两侧同口径 | 连跑 rc=0 |
| `logf` 与 libm `logf` 重名编译失败 | ✅已修 | 改名 `g_log` | `build.baseline rc=0` |
| `lenm1>>32`（uint32 移位 UB） | ✅已修 | 先转 `uint64_t` | 编译无该警告 |
| 证据脚本可能被从主工作树误跑 | ✅已修 | `ROOT!=MAIN` 守卫 + 明确调用提示（`ISS-left-019`） | 在主树/证据目录直接跑均 rc=2 且不写产物 |
| `run.sh` 结尾用 `tee` 吞码 | ❌不修（无此写法） | 全脚本用 `rc=$?` 捕获；仅重定向文件 | `run.log` 记录后 `RUN_RC=0` |

### 第 1 轮 reviewer 验收（2026-12-05，判决：Accepted）

**重跑记录（全部为我自跑，未采信完成区转述）**
- 证据脚本：仓库根执行运行期证据目录内的 `run.sh` ⇒ `rc=0`、`SUMMARY checks=27 failed=0`；`run.sh --inject` ⇒ `rc=0`，注入段 `inject.flips rc=1`、`originals_untouched md5 3ec4f904… 两侧相等`、`green_again rc=0`。
- 独立注入（我先 `cp` 备份+md5，再把 `inst50.json` 的 passed 50→49）：`run.sh` ⇒ `rc=1`、`SUMMARY checks=27 failed=1`、`[FAIL] artifacts`；`cp` 还原后 md5 `88443a0c…` 相等，重跑 ⇒ `rc=0` 回绿。
- 主工作树执行同一脚本 ⇒ `rc=2` 拒跑（`ROOT!=MAIN` 守卫，ISS-left-019）。
- 根因脚本 `run-rtl-repro.sh` ⇒ `rc=0`（5 场景全绿 + 注入自检 `badword.fsm_state expected=2 actual=1 rc=1` 翻红 → 还原回绿；`rtl/MD5SUMS` 10/10 OK）。
- 宿主单测 ⇒ `summary: 117/117 checks passed, 0 failed`。
- 8 门控我自跑全 `rc=0`：check-knowledge-refs / check-tasks / check-index-blobs / check-component-changelog / check-patch-tree（`12 patch set(s), 486 patches OK`）/ check-source-state / check-dirs / check_issues（`2 open, 211 closed`、`resolved_by / closed_in 约束 OK`）。

**数据独立重算**：inst50 = 50 records / 50 PASS / `bitstream_programs=1` / UART desync 0（唯一 `desync_events` 是首例 JTAG `rc=1`，`attempts=2` 者 1 例）；tx50 = 50 READ（25×256 与 `pat256.bin` 逐字节全等、25×8 唯一值 `0000000000000001`）、`frames=51 min=0.062 p50=36.110 max=38.178 lt_1ms=1`；`inj9600.rc=4`+`DESYNC … timed out`、`after.rc=4`、program `attempt1 rc=3 / attempt2 rc=0`、`settle.rc=0`、`recovered.rc=0`+VERSION=0。日志原文 `SUMMARY: PASS=50/50 FAIL=0 wall=242.6s avg=4.9s/case`、`BITSTREAM: programs=1/50 settle_ms=20` 与完成区逐字一致。

**约束核验（逐条成立）**：整帧一次 `write`+帧末一次 `tcdrain`（`write_frame`，读写两路径均走它）· 开链 `tcflush(TCIOFLUSH)` · 响应整段读 + `FIONREAD` 余量校验 · 超时/tty closed/EIO ⇒ `desync_error` ⇒ main `rc=4`、不重试半帧 · `--settle-probe` 每轮重开 tty 等枚举 · rc=4 的唯一出口必打印 `DESYNC:`，`desync_from` 命中 `TRANSPORT_MARKERS`（含 `DESYNC`）⇒ `DesyncError`（按标记分类，与 rc=4 等价）· 「禁 toggle USB authorized」落 `board_common` 文档串，全仓 `grep authorized` 无任何 toggle 代码。变更集 = `git status` 空 ∪ `merge-base..HEAD`（2 提交）= **8 文件**：tools/host 3（tsi_transport.cc/.h、dadao_tsi_host.cc）+ board_common + check_dadao_tsi_host + 任务书 + issues + lock；无 RTL/补丁/spec/契约/版本号改动。主工作树开审/收审 `git status --porcelain -uall` 均 **0 行**（快照对账一致）。

**派单前提更正（如实记）**：`git log/show` 证实 master 自 `403a8c4ac`（025）起已是 `append_word` 整帧一次写，逐 4 B `send_word` 只存在于 025 之前 ⇒ 我先前派单前提「master 每 4 B 一次写」**错了**；它删的 `send_word/send_addr_len/read_word` 在 master 上确无调用者（真死代码），补的 `tcdrain`/`tcflush`/余量校验/DESYNC 分类属实，任务书「方案修订」已如实写明。

**ISS-548 关单**：关单在验收第 4 条授权内（关闭或降级二选一），锁为 Process-07 要求的配套 ⇒ **不算越权**；关闭理由核过源码与现场：`TSIToTileLink.scala:137` 的 `otherwise` 只 `assert(false.B)` 不赋 state、生成 SV 该段包在 `` `ifndef SYNTHESIS `` 内、`Adapter.scala:17` `narrow_beats` 无 idle 复位 ⇒ 与 `resolved_by` 逐点一致，`check_issues` rc=0 ⇒ **理由成立**。

**§5d**：原文是「**不回收**：烧录机上的目录由用户决定何时删除；主控机保留权威副本」，并非「用完即清」——载荷目录 `m19-chipyard-022-3-2026-12-05`（README+MD5SUMS、命名合 §5d）保留 **不违规**，且主控机证据目录有权威副本。

**对 ① 的判断：成立**——正常环境 66 例 + 51 帧 0 DESYNC、0 丢字节；wedge 只在故意 9600 注入后出现，可 rc=4 诊断、≤3 次重烧恢复，RTL 未改时 115200 仍 rc=4（根因脚本亦复现卡死）⇒ ① 降级为可选保险（草案未导出、不占时序/资源）符合用户 2026-12-05 口径，重启用判据已写入 `resolved_by`。

**findings（不阻断，交 architect 收尾处理）**：① 完成区「修改文件」漏列 `manifests/issues-counts.lock.toml`（实际已改，Process-07 要求随改动提交）；② `tsi_transport.cc` 留下本改动产生的孤儿：无调用者的 `write_all()`、从未读取的成员 `tty_`；③ `tools/host/README.md`「失败语义」未补 rc=4 DESYNC；④ `run.sh` 注释写「corrupt one value」实际改了全部 25 条 pattern 行，且 pty 用例「单次 20 B 写」只断言总字节数、不证单 syscall（原子性由 `write_frame` 代码核验）。

**判决：Accepted**——验收命令块在我自己的重跑下全绿，四类阻断面（代码行为/门控退出码/断言计数/语义）无违反；上述 4 条 findings 记录在案。


