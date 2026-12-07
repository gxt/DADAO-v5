# m20-chipyard-010: RTL 按 ADR-0065 重排 cfx 现场寄存器与进入屏蔽

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m20-spec-008`（ADR-0065 已合入）、`m20-chipyard-009`（power 块 1，可并行）
**可并行分片**：**是（用户 2026-12-02 裁定）**：私有 `private_source.sh chipyard <task>` 树、**不综合/不跑 Vivado**，可与 `m21-chipyard-009` 并行；合并顺序由主会话串行
**预估**：1–2 天
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（chipyard 私有树 + Verilator 功能仿真；**不做综合**）

## 目标（ADR-0065 D1–D6，Vast + Tiny 涉及的部分）

1. **寄存器布局**（`WumingParams`/`WumingCore`/`Gewu` 的 cfx 寄存器实现）：
   - `cg4`：rc2 prev intr mask / rc3 excp cause ip；
   - `cg5`：rc2 escape intr mask / rc3 escape ip；
   - monitor `cg15 rc2` = async mask；rc3 读 0；
   - `cfx_hart cg15`：rc2 prev intr mask / rc3 async cause ip；
   - `cfx_hart cg8`：rc0 current run mode / rc1 current cfx / rc2 保留读 0 / rc3 hart id / rc4 cycle / rc5 insn；全 RO。
   - Tiny 侧同布局；Tiny 若没有 `cfx_hart`，cg8/cg15 访问按未实现/`CFXREG`，与 spec/Kaiwu §2 一致。
2. **进入即屏蔽**：同步异常、`trap`、异步进入：保存进入前模式 mask 到入口记录；把进入后运行模式 monitor 的 `cg15 rc2` 全置 1；`escape` 按 cg5 rc2 整字恢复、IP 取 cg5 rc3。
3. 不改 `cg6`/`cg16`/异步 pending/ack 语义；不改 `power cg6`（那是 009 的）。

## 验收

1. **功能性 RTL 探针**（Verilator，不综合）：用数值 `cfx2rd/cfx2rc` 读写 cg4/cg5/cg15/cg8；cg8 RO/rc2 读 0、monitor mask rc2、`cfx_hart cg15` rc2/rc3；Vast 与 Tiny 各一份（Tiny 若未实现 hart 则断言 `CFXREG`）。
2. **进入屏蔽**：Vast 的 sync fault / `trap` / timer 异步各一次，进入后 mask 全 1、入口记录=前值；`escape` 恢复目标 mask、IP=cg5 rc3。Tiny 的 `trap`/同步进入同理（其实现范围内）。
3. 注入：撤“置全 1”、cg5 rc2↔rc3 各 ⇒ 红；`cp`+md5 还原 ⇒ 绿。
4. 私有 `check-patch-tree` chipyard 段 0 problem；`check-knowledge-refs` rc=0；不改 spec/契约/qemu/gem5/Linux/`tests/arch` 期望。
5. **不跑综合/Vivado**；不改 `WumingFP`（018 的文件）；若与 018 同文件（`WumingCore`）冲突，按“两边语义合并、保留 018 的 done/flags 对齐”处理，并在完成区披露。

## 约束

- 独立 worktree（分支 `m20-chipyard-010`）；不提交 git；私有树 `private_source.sh chipyard m20-chipyard-010`；**不综合、不接板**；共享树只读。
- 还原 `cp`+md5；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。
- 新 issue `ISS-m20-480`–`489`。

## 完成区

**测试结果**：运行期证据目录 `run.sh`：`--rebuild` B 6/6 PASS；`SKIP_BUILD=1` 默认 A/C/D 31/31 PASS；`--inject` E 30/30 PASS；均 rc=0。
**复核**：第 1 轮 reviewer 验收 **Accepted**（2026-12-02；1 条非阻断 finding，见「审阅记录」第 1 轮 reviewer 验收）。
**修改文件**：`GewuFile.scala.patch`、`WumingCore.scala.patch`（注释）、`WumingParams.scala.patch`（注释）、`bootrom.{tiny,vast}.hex.patch`、`components/chipyard/changelog.md`、本任务书。
**验收结果**：
- 数值探针（`m20cfx65.S` + 宿主 oracle）：Vast 69/69 槽、Tiny 46/46 槽 PASS；覆盖 cg4 rc2/rc3、cg5 rc2/rc3、monitor cg15 rc2/rc3、cfx_hart cg15 rc2/rc3、cg8 rc0–rc5（全 RO、rc2=0）；Tiny `cfx_hart cg8/cg15` ⇒ `CFXREG`。
- 进入屏蔽：Vast 同步 `trap`、一般同步故障（CFXREG）、timer 异步各一次；进入后 monitor mask 全 1、入口记录=前值（`0x0F0F`），escape 恢复 `cg5 rc2`、IP=`cg5 rc3`；Tiny `trap`+同步故障同理；Tiny `tiny_hmon.S` guest exit `0x21`（33）。
- 注入：撤“置全 1” ⇒ 红（rc=1）；cg5 rc2↔rc3 ⇒ 红（rc=8）；`cp`+md5 还原（`5b9d83df…`）重建 ⇒ 两路回绿、私有树 clean。
- 门控：私有 `check-patch-tree` rc=0、0 problem；`check-knowledge-refs`/`check-index-blobs`/`check-component-changelog` rc=0。
- 构建：Vast sim md5 `ec56b128…`、Tiny `f46e5ab2…`；elab/Verilator `%Error`=0；未综合/Vivado。
**新发现/坑**：① `m20-gem5-013` 更新 `cfx_hmon_tiny.S` 后 RTL 的 `bootrom.{tiny,vast}.hex` 仍是旧帧布局；本件按新固件重出（Vast RTL 腿的 hmon ELF 用 `llvm-strip --strip-all` 从 7248→5656 B 才放进 `0x2800`–`0x4420` 窗口）。② 新 hmon 段 +8 B（0x53c→0x544）；`make build-bootrom` 的 canonical RTL 腿仍因**未 strip 的 ELF 文件长**报错（基线红，本件以入库 hex 绕过，登记 ISS-m20-480）。③ `tests/shared/asm/perm_hypv.inc` 仍是 0065 前写法；本件未改 tests，探针内联 0065 版放行/escape（ISS-m20-481）。④ `check_hart_rtl arch-hart-001` 在本机 600 s 超时（Vast sim ≈2.4k cycles/s，8M 上限 ≈55 min）；未纳入本件证据，归 testcases-027 B/性能复核（ISS-m20-482）。
**遗留问题**：本件范围无未完成项；外部遗留：ISS-m20-480（canonical build-bootrom RTL 腿 strip/布局）、ISS-m20-481（shared asm/tools chipyard 探针迁移）、ISS-m20-482（hart suite 运行时限）。reviewer 非阻断：探针只读「进入后目标行」的 `cg15 rc2`，未断言 Vast `smon`/`umon` 的 `cg15 rc2` 保持前值；建议 m20-testcases-027 B 补一条。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| RTL BootROM 固件仍是旧 cg4/cg5 顺序，新布局下 power→hmon→测试体无法移交 | ✅已修 | 按新 `cfx_hmon_tiny.S` 重出 Tiny/Vast hex；Vast RTL 腿 hmon 用 strip-all 收进窗口 | 两机数值探针均 boot 并 PASS；Tiny `tiny_hmon` exit 0x21 |
| 进入屏蔽未覆盖 `trap`/async；coincident escape 的顺序 | ✅已修 | sync mask set 放在 escape restore 之后；async 按 `cg15 rc14` 置后模式 mask | Vast 69 槽含 trap/CFXREG/timer；注入撤置全 1 ⇒ 红 |
| `perm_hypv.inc` 旧布局，改 tests 会越界 | ✅已修 | 不改 tests；探针内联 0065 版放行块（cg5 rc3） | A/C/D 31/31；私有树/patch tree 干净 |
| cg8 rc2 保留读 0 / rc0–rc5 全 RO、cfx_hart cg15 rc2/rc3 顺序 | ✅已修 | 行解码 + 读 mux + `anyWrite` | Vast 69/Tiny 46 槽；写 cg8 rc0/1/2 ⇒ `CFXREG` |
| `tools/chipyard/cfx` 旧探针仍期望 cg15 rc3 mask | ⏸延后 | 未改（testcases-027 B 范围） | 登记 ISS-m20-481 |
| `make build-bootrom` canonical 腿红（基线） | ⏸延后 | 未改 Makefile/tool；入库 hex 绕过 | 登记 ISS-m20-480 |

#### 第 1 轮 reviewer 验收

**重跑**（均在本任务 worktree 执行运行期证据目录内 `run.sh`，判据取我自己的输出/退出码）：
- `SKIP_BUILD=1 bash …/run.sh` ⇒ `run.sh: PASS (31 passed, 0 failed)`，exit=0：Vast 探针 **69 槽**（签名 552 B）、Tiny **46 槽**（368 B）、`tiny_hmon` sim rc=**33** 且 `host exit status 33`；A 段门控 5 项 + 静态行解码 12 项全 PASS。
- `bash …/run.sh --inject` ⇒ `PASS (30 passed, 0 failed)`，exit=0：撤“进入置全 1”⇒ 红 rc=1；cg5 rc2↔rc3 ⇒ 红 rc=8；两路均 `cp`+md5 还原 `5b9d83df3f52492d9a4fcfa321b020c3`、私有树 `git status` 空、重建回绿 rc=0。
- `bash …/run.sh --rebuild` ⇒ `PASS (6 passed, 0 failed)`，exit=0：Vast/Tiny elab+Verilator rc=0、`%Error`=0；sim md5 `ec56b128a5c675aa0d859a16659ea28d` / `f46e5ab2d402240ca4f1937f32308ec6`（与完成区逐字一致）。
- **reviewer 独立注入**（自选点，非工程师注入点）：monitor `cg15 rc3` 保留读 0 改成读 async mask ⇒ 红（checker rc=1：`cg15_rc3_reserved` 期望 0 实得 `0xffffffffffffffff`、`cg15_rc3_after_write` 实得 `0xfedcba9876543210`）；`cp`+md5 还原、私有树干净、重建后 sim rc=0/checker rc=0 回绿（12 PASS/0 FAIL，exit=0）。
- 主工作树执行同一 `run.sh` ⇒ `refusing to run in the main worktree`，rc=2（仓库根判据有效）。

**门控（本人重跑）**：私有树 `check-patch-tree` rc=0、`12 patch set(s), 472 patches OK`、problem 行 0；`check-index-blobs` rc=0（362 new-file OK）；`check-knowledge-refs` rc=0（0 具体 `.work/**` 引用）；`check-component-changelog` rc=0（11 文件×4 断言=44 项）。注：我首轮与注入并发跑出 2 problem（注入使私有树脏），属我方并发，还原后重跑即 0。

**布局核对**（对照 ADR-0065 D1–D6 与 `spec/DADAO-12` §3.5/§3.6/§4.7/§5.2/§5.4）：cg4 rc2=prev intr mask、rc3=excp cause ip；cg5 rc2=escape intr mask、rc3=escape ip；monitor `cg15 rc2`=async mask、rc3 读 0（`isAsyncReserved` 只在 `readBase`、不在 `writeBase` ⇒ 写 CFXREG）；`cfx_hart cg15` rc2/rc3=async prev mask/cause ip；`cfx_hart cg8` rc0–rc5 全 RO（`anyWrite` 不含任何 cg8 行 ⇒ 写 CFXREG，rc2 读 0）。RTL 解码/读写 mux 与 spec 逐行一致，探针 69/46 槽全绿。

**进入屏蔽**：同步/`trap` 走 `when(io.excp.valid && postEntryMode.pad(6) === c.id)`、异步走 `when(r.asyncSwitch.pad(6) === c.id)`，按 cfx id **单行**命中（umon=0/smon=2/hmon=3/id 唯一），且置于 `escape` 恢复之后；前模式 mask 先存 `cg4 rc2`/`cg5 rc2`（异步入 `cfx_hart cg15 rc2`），escape 按 cg5 rc2 整字恢复、IP 取 cg5 rc3。探针读侧：进入后 `cg15 rc2` 全 1、escape 后回 `0x0F0F`、入口记录=`0x0F0F`。

**范围**：工作树改动仅 7 文件（本任务书/changelog/`GewuFile`/两 bootrom hex/`WumingCore`/`WumingParams`），未动 `tests/`、`spec/`、契约、qemu/gem5/Linux、`WumingFP`；`WumingCore`/`WumingParams` 非注释改动 **0 行**（12/2 行全为 `//`/scaladoc）；证据内无 Vivado/综合痕迹；vast hex hmon=5656 B（`0x2800`+5656=`0x3E18` ≤ `0x4420`，表项 `0x1618`）、tiny hmon 段 `0x548` 落 `0x0800`–`0x1400` 窗口内。

**外部遗留核实（陈述属实，不计本件失败）**：① canonical `make build-bootrom` 报 `step5: FAIL: hmon ELF is 7248 bytes; it passes the smon offset 0x4420`（未改 Makefile/tool，独立于本件；已入 `ISS-m20-480`）；② `perm_hypv.inc` 仍按 `cg5 rc2` 放行、`moderows.S`/`check_moderows.py` 仍按 `cg15 rc3`（`ISS-m20-481`）；③ `check_hart_rtl arch-hart-001` 首行 `RTL 超时（600s）`、124 槽全 missing（`ISS-m20-482`，与 master 同红，testcases-029 已记）。三 issue 已在 master 台账 `issues-m20.yaml` 落档。

**与 m21-chipyard-009 合并**：018 现只改 `WumingFP.scala.patch`（其任务书亦声明文件面不相交），本件对 `WumingCore`/`WumingParams` 仅注释 ⇒ 无语义冲突。建议**先合 010、后合 018**：010 已 Verilator 取证、复核成本低；018 若把 `io.done/flags` 对齐改到 `WumingCore`，只需在该 `.patch` 的 `index` 行与注释 hunk 上 rebase（区域不重叠，保留 018 的 done/flags 对齐）。

**finding（不阻断）**：探针只读“进入后那一行”的 `cg15 rc2`，从未读 Vast `umon`/`smon` 行 ⇒ “不是所有行”目前由 RTL 单行 guard + id 唯一性证明；建议 testcases 后续补一条“进入后读 `smon`/`umon cg15 rc2` 保持前值”的断言。

**判决：Accepted**
