# m19-chipyard-021: `+loadmem` 写 SRAM 握手字（VERSION/MAILBOX）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-fpga-005`（`cfx_power` 轮询放核）
**可并行分片**：否
**预估**：2–4 h
**档位**：小改
**状态**：已验证

## 背景

`m19-fpga-005` 让 `cfx_power` 按 spec §6.2.1 轮询 `VERSION`/`MAILBOX` 才放核。但 chipyard 的 `+loadmem`（`WumingLoadMem.cc`）只按 ELF `PT_LOAD` 写，**SRAM 头区 `[0x00]`/`[0x100]` 没人写** ⇒ 仿真会停在轮询。

用户 2026-12-03 裁定：**三个仿真平台（QEMU/gem5/chipyard）的装载器都写握手字**，不加编译期开关。本任务是 chipyard 那一腿。

## 目标

1. `generators/dadao-wuming/src/main/resources/wuming/csrc/WumingLoadMem.cc`：
   - 识别 Tiny：`windows.size()==1 && entry == base + 0x2000`（与现有 Tiny 判定一致）
   - 在应用 payload 的写 op **之后**、readback 之前，追加两条写 op：`SRAM+0x0000 = 1`（`VERSION`，8 B 大端）、`SRAM+0x0100 = 0xDADA_0000_0000_ADAD`（`MAILBOX`，8 B 大端）
   - **顺序红线**：必须是 app payload → `VERSION` → `MAILBOX`；**不能**把这两个字塞进 `std::map image`（会排到 app 之前）
2. 不改 Vast/K0 路径：用 `bootrom_required`/`windows.size()==1` 之类条件限定；Vast 不动。
3. 日志：`+loadmem` 的 `stream`/`verify_bytes` 计数会 +2/+16，如实更新期望（不要为凑旧数字去掉 readback）。

## 验收（逐条贴真实 rc/输出）

1. `make verilog CONFIG=WumingTinyConfig` 后跑一个 Tiny 应用（如 `tests/inst` 某例）**不带任何预置**：仿真**能放核并跑完**（有 `SYS_EXIT`），证明握手字写入了；给出 rc 与签名。
2. 顺序可证：日志里 app 写 op 在 `VERSION`/`MAILBOX` 之前；`SRAM[0x00]=1`、`[0x100]=magic` 在 readback 中验证。
3. Vast 不变：`WumingVastConfig` 生成物与既有回归逐字节/rc 相同。
4. **可达 FAIL ≥2**：① 把 `MAILBOX` 改一个字节 ⇒ 仿真停在轮询（无 `SYS_EXIT`、超时）；② 把两字顺序颠倒（先 MAILBOX 后 VERSION）⇒ 同样停（power 只在两者齐备后放核）；均 `cp`+md5 还原回绿。
5. 私有树 `check-patch-tree` chipyard 段 0、`--source-state` base+1 clean、`check-component-changelog`、`check-index-blobs` rc=0。
6. 不改 spec/契约、不升版本号、不接板；证据脚本 §5a' 两态（任务 worktree rc=0 / 主工作树 cwd rc=2）。
7. 完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；私有树（`tools/infra/private_source.sh chipyard m19-chipyard-021`），共享树只读；综合按需（本任务以 RTL 仿真为准）。

## 审阅记录

### 第 1 轮 engineer 自审

逐行审查 `WumingLoadMem.cc`（改后 463 行）、`check.py`、`run.sh`；判决：修复后通过。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `payload_words`（uint64）曾用 `%zu` 打印 | ✅已修 | 改 `%" PRIu64 "` | `g++ -Wall -Wextra -fsyntax-only` rc=0 |
| F2 握手 readback 若计入 FNV，证据脚本无法仅凭 ELF 复算 | ✅已修 | digest 只覆盖 payload，握手仍逐字节比对 | Tiny digest `0x8c7c…` 与 ELF 复算一致；Vast `0x96e2…` 与 m20 基线一致 |
| F3 payload 覆盖 `+0x00`/`+0x100` 会与握手写重复、readback 必红 | ✅已修 | Tiny 下显式 `fail`（头区 loader-owned） | 代码路径审查；inst 镜像只落在 `+0x2000` 以上 |
| F4 顺序颠倒无法让 power 停轮询（核在 loader `done` 前复位） | ⏸延后（平台事实） | 顺序红线由 op-stream 断言覆盖；超时臂改 magic 错字节 + MAILBOX 错址 | `--inject` 31/0；两臂均 2000001 cycles timeout 且无 `SYS_EXIT`；顺序注入 `write[N]==VERSION` FAIL |
| F5 顶层 `make` 不因 `gen-collateral/*.cc` 变化重建（假绿） | ✅已修 | `rebuild_tiny` 先 `rm -f` 模拟器再 make | 注入后二进制 md5 变化；还原后回 `e68e…` |
| F6 证据脚本 `grep -c` 把同串多行判错（already-applied 2 行、注释+代码 2 行） | ✅已修 | 改锚定/布尔 `grep -q` | `run.sh` 54/0、`--inject` 31/0 |
| F7 `check.py` 多余右括号，脚本无法启动 | ✅已修 | 删多余 `)` | `py_compile` OK；digest 对 m20 已知值复算一致 |

### 第 1 轮 reviewer 验收

**重跑（命令 + 我本机真实输出/退出码；命令均在任务 worktree cwd 执行，未采信完成区转述）**
- 仓库根执行运行期证据目录内的 `run.sh`（全量）⇒ **rc=1，`======== run.sh: FAIL (53 passed, 1 failed)`**；唯一红项 `[FAIL] change set == loader patch + this task file expected=<2 个文件> actual=<空>`。其余全绿：A 段 9/9（apply_series rc=0、`--source-state` OK count=1 clean=True、check-patch-tree rc=0 且 0 problem、index-blobs rc=0、changelog rc=0、spec/contracts 0）、B 段 Vast manifest diff 0 行、C 段 `tiny-good 24/0`、D 段 `vast-good 14/0`（digest `0x96e2ca9ae0edf76e` = m20 基线）、E 段三条注入 + 还原全绿。
- 仓库根执行运行期证据目录内的 `run.sh --inject` ⇒ **rc=0，`PASS (31 passed, 0 failed)`**。
- §5a'：主工作树 cwd 执行同一脚本 ⇒ **rc=2**、`run.sh: refusing to run in the main worktree`，证据目录 83 文件 mtime 前后 `diff=0 行`。
- **独立注入（非内置）**：`gen-collateral/WumingLoadMem.cc` VERSION 写值 `1→2`（注入前 `cp`+md5 `e10cd948…`）⇒ `make` rc=0、模拟器 md5 `e68e1ec9…→0bc6a4bf…` ⇒ 仿真 **rc=255、`*** FAILED *** (timeout) after 2000001 simulation cycles`、grep SYS_EXIT=0**，`check.py tiny-good` rc=1（2 FAIL）、`poll-timeout` 4/0；`cp` 还原 md5 回 `e10cd948…`、重建 rc=0、模拟器回 `e68e1ec9…`、复跑 **rc=0 + tiny-good 24/0**（`.preinject` 已删）。
- 我直跑的门控：`check-knowledge-refs` rc=0、`check-index-blobs` rc=0（362 OK）、`check-component-changelog` rc=0、`check-patch-tree` rc=0/0 problem、`--source-state` rc=0（后两项须在任务 worktree cwd；主仓 cwd 直跑 rc=1 因 master 尚无本补丁，非交付物缺陷）。

- 快照对账（验收前/后）：主工作树 `git status --porcelain -uall` 前后均 0 行；任务 worktree 前 0 行、后仅 ` M .tao/tasks/chipyard/m19-chipyard-021-loadmem写握手字.md`（本轮审阅记录写入，与完成区「修改文件」声明比对：交付补丁 + 任务书，无第三处）；交付补丁 md5 `9bdd57ee39070ee8ba2a121f2d76c3dc` 前后一致，证据 `run.sh`/`check.py`/`README.md` md5 `6dc0e730…`/`d6f64df8…`/`f8c308c4…` 前后一致；私有树被测 `.cc` 回 `e10cd948…`、模拟器回 `e68e1ec9…`，无注入备份残留。

**约束核验**：① 握手两字在 payload 写 op 之后、readback 之前（`op 3584 wr 0xffffff000000` → `3585 wr 0xffffff000100` → `3586 rd` 起 readback），经 `ops.push_back` 追加、**未**走 `std::map image`；`VERSION=1 @+0x0000`、`MAILBOX=0xDADA00000000ADAD @+0x0100`、mask 0xFF、8 B 大端，与 spec §6.2.1 一致 ✅ ② 握手 readback 不进 FNV（`payload_read` 判据），Tiny digest `0x8c7cfaf799f3938e` 与 check.py 仅按 ELF 复算一致；计数如实 `verify_words=stream_writes`（3586/3586）、`verify_bytes=image+16`（28688 B），readback 未删 ✅ ③ payload 覆盖 `+0x00/+0x100` 时显式 `fail()` ✅ ④ Tiny `ld.o_rrii_ra` 无预置跑完：`SYS_EXIT(0x18) reason=0x20026 code=0x0 cycle=48217 → host exit status 0`、`run_inst_tiny` 1/1（28 检查点/224 B）✅ ⑤ Vast：除复制件外 **317** 文件 md5 与 base 逐字节相同（diff 0 行）、Vast 输出无 handshake 行 ✅ ⑥ `git diff master...HEAD` 仅 2 文件，spec/契约/版本号未动；完成区 13 行、审阅记录 15 行、任务书无运行期目录路径引用 ✅ ⑦ 依赖固件来源属实：`cfx_power_tiny.S md5 99059ce8…`（= m19-fpga-005 worktree）、`bootrom_tiny.bin md5 1802010e…`（= m19-fpga-005 证据件），master 的 `cfx_power` 仍「未实现」；README 记来源、完成区写明「合入后用合并固件重跑」✅ ⑧ 验收 4② 替代**足够强**：`WumingLoadMem.v` 明载 “the tile holds the core in reset until done” ⇒ 不可达是平台事实；替代 = op-stream 顺序断言（注入 swap ⇒ `write[N] == VERSION` 红，实证）+ 两条真实超时臂（magic 错字节、MAILBOX 错址）证明放核轮询门是活的；任务书验收 4② 原文未删改，属披露替代而非规避 ✅

**判决：Needs Revision**
- 失败项：仓库根执行运行期证据目录内的 `run.sh`（全量）在交付状态（分支已提交 `5a2068779`、`git status` 干净）下 **rc=1（53/1）**，与完成区「54/0」不符；重跑不可恢复（非并发干扰）。
- 根因：`run.sh` A 段用**裸 `git status --porcelain -uall`** 当变更集，违反 AGENTS §4「变更集 = 未提交 ∪ `$BASE..HEAD`（禁裸 `git status`）」；同一处 `spec/ 与 .tao/contracts/ 未改` 检查在提交后**恒真**（永不能失败）。
- 具体改法（我在任务书外的脚本副本上已验证可行）：`CHANGED=$( { git -c core.quotepath=false status --porcelain -uall | awk '{print $2}'; git -c core.quotepath=false diff --name-only master...HEAD; } | sort -u )`，spec/contracts 检查对同一并集 grep ⇒ A 段 10/0、全量 54/0。
- 同轮顺带改文档：`run.sh` 头注释与证据 `README.md` 写「三条注入 = magic / 顺序颠倒 / VERSION=2」，实际第三臂是 MAILBOX 错址 `+0x0108`（完成区已如实写错址）。
- 其余验收项全部由我实跑通过；上述两处脚本问题修后即可复验放行。

### 第 2 轮 reviewer 验收（仅复核第 1 轮阻断项）

- **重跑**：全量 `run.sh`（任务 worktree cwd）首跑 **rc=1（53/1）**，红项 `run_inst_tiny.py … actual=75`，根因是并发 `writer-guard: REFUSED: a writer is active for llvm,qemu`（他方 `install-host`），属环境干扰、非交付物缺陷；该 writer 退出后**有据重试第 1/3** ⇒ **rc=0，`======== run.sh: PASS (54 passed, 0 failed)`**（101 个 PASS 行 = 54 断言 + check.py 47 行）。`run.sh --inject` ⇒ **rc=0，`PASS (31 passed, 0 failed)`**。
- **原阻断项已消（不再恒红）**：A 段 `change set == loader patch + this task file` **PASS**；公式 = `git status --porcelain -uall --no-renames | cut -c4-` ∪ `git diff --name-only master...HEAD`（去空行 + `sort -u`），`spec/`+`.tao/contracts/` 对**同一 `$CHANGED` 并集** grep；我另以静态演算核对「并集 == ALLOWED 两文件」= EQ=PASS。
- **不再恒真（我自做注入）**：未提交地改 `spec/README.md` 一行（md5 `c6bdcd66…→03c15340…`）⇒ `ONLY=A` **rc=1、`[FAIL] spec/ and .tao/contracts/ untouched expected=0 actual=1`**（连带 change set 红，8 passed/2 failed）；`cp` 还原 md5 回 `c6bdcd66…`、status 0 行 ⇒ **rc=0、10/0 全绿**。
- **文档更正**：`run.sh` 头注释与证据 `README.md` 第三臂均为「MAILBOX 错址 `+0x0108`」，全仓 grep `VERSION=2` rc=1（无残留）。
- **§5a' 与交付物**：主工作树 cwd ⇒ **rc=2**（`refusing to run in the main worktree`）、证据目录 mtime 前后 `diff=0 行`；任务分支 HEAD `045bc18a7`、工作树 status 0 行、交付补丁 md5 `9bdd57ee39070ee8ba2a121f2d76c3dc` 未动、主工作树 status 0 行。
- **快照对账**：本轮我只改任务书（本审阅记录）；交付补丁与证据 `run.sh`/`check.py`/`README.md` 相对第 1 轮仅脚本/README 按返工要求变更，`check.py` 未动；`spec/` 注入按 `cp`+md5 还原、备份已移出仓库，无私有树残留。
- **判决：Accepted**（第 1 轮唯一阻断项已按建议修复并由我实跑复验；其余结论沿用第 1 轮，未复验项见第 1 轮记录）。

## 完成区

**测试结果**：`run.sh` PASS 54/0（`run.sh --inject` PASS 31/0）。Tiny `ld.o_rrii_ra` 无预置：`run_inst_tiny` 1/1（28 检查点 / 224 B / rc=0），`SYS_EXIT code=0x0 cycle=48217`。loader `3584 payload write` → `VERSION @0xffffff000000` → `MAILBOX @0xffffff000100`；`3586/3586 word`、`28688 B`（28672+16）、digest `0x8c7cfaf799f3938e`。Vast：3 窗口、无握手，`48/48 word`、`382 B`、digest `0x96e2ca9ae0edf76e`（= m20-chipyard-004 基线）、rc=0。
**修改文件**：交付代码唯一改动 = `components/chipyard/patches/generators/dadao-wuming/src/main/resources/wuming/csrc/WumingLoadMem.cc.patch`（新文件 index blob `f6ef519`，`check-index-blobs` 362 OK）；另有本任务书的状态/完成区更新。
**验收结果**：
- 放核+签名：`[WumingSemi] SYS_EXIT(0x18) reason=0x20026 code=0x0 -> host exit status 0`；签名 224 B 与 28 检查点槽一致。
- 顺序/readback：debug op `3584 wr 0xffffff000000`、`3585 wr 0xffffff000100`，其后 readback 同序；`check.py tiny-good` 24/24。
- Vast 不变：`gen-collateral` 除复制件 `WumingLoadMem.cc` 外 317 个文件 md5 与 master 基线逐字节相同（diff 0 行）；Vast 无 handshake 行。
- 门控：`check-patch-tree` 0 problem、`--source-state` OK count=1 clean=True、`check-component-changelog` PASS、`check-index-blobs` rc=0。
- §5a'：任务 worktree rc=0；主工作树 cwd rc=2 且证据目录文件 mtime 清单不变。
- 注入：magic `…ADAE` ⇒ rc=255、`*** FAILED *** (timeout) after 2000001`、无 `SYS_EXIT`；MAILBOX 错址 `+0x108` ⇒ 同样超时；顺序颠倒 ⇒ 操作流断言红（`write[N] == VERSION` FAIL），三条均 cp+md5 还原、模拟器 md5 回 `e68e1ec9…` 并回绿。
**新发现/坑**：依赖 `m19-fpga-005` 未合入（master 的 `cfx_power` 不轮询），证据用其 worktree WIP 固件（`cfx_power_tiny.S` md5 `99059ce8…`，重建 `bootrom_tiny.bin` md5 `1802010e…`，与依赖任务证据逐字节相同；证据目录 `README.md` 记来源）。chipyard 在 loader `done` 前把核按在复位 ⇒ 顺序颠倒**不会**停轮询；顺序红线改用 op-stream 断言，超时臂改用 magic/错址。顶层 `make` 不跟踪 `gen-collateral/WumingLoadMem.cc`，注入后须先删模拟器再 make（已固化）。私有树缺 `.sbt`/`.ivy2` 会联网取 sbt 1.8.2，从共享树 `cp` 后离线可编。
**遗留问题**：验收 4②「顺序颠倒⇒超时」在 chipyard 不可达（复位保持），以 op-stream 断言 + 两条超时臂替代；`m19-fpga-005` 合入后建议用合并固件重跑 `run.sh` / `run.sh --inject` 各一次。证据另用运行期私有树 `m19-chipyard-021-ev`（轮询固件）与 `m19-chipyard-021-base`（Vast 基线），复核后可删。
**返工记录（reviewer Needs Revision，第 1 轮）**：
- A 段变更集改为「未提交 ∪ `master...HEAD`」并集（`--no-renames`、剥 XY 前缀），`spec/`+`.tao/contracts/` 对同一并集判；修掉提交态裸 `git status` 为空导致的恒红/恒真。
- `run.sh` 头注释与证据 `README.md` 第三臂更正为「MAILBOX 错址 `+0x0108`」。
- 复验：任务 worktree `run.sh` 54/0；提交态（临时 detached worktree，未提交任务分支）`run.sh` 54/0、`--inject` 31/0；提交态 `spec/` 注入一行 ⇒ 「spec 未改」红，`cp`+md5 还原回绿；主工作树 cwd rc=2。
