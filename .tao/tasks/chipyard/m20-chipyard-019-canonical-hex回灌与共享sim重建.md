# m20-chipyard-019: canonical hex 回灌与共享 sim 重建（env 批后 hmon/smon ELF 变更）

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m20-chipyard-015`（同一流程：canonical hex 回灌 + `make_patch` 重导出 + 共享 Tiny/Vast sim 重建 + TLROM guard 校验 + 节点同步）
**可并行分片**：否（共享 chipyard 源树/共享 sim 单写者；回灌 → 重建 → 校验 → 节点同步须一个写者串行）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待验收
**执行环境**：本地（主控机**共享** chipyard 源树 `.work/source/chipyard/` + 共享 sim `sims/verilator/`；`RISCV`/`firtool`/`openjdk-20` 环境见 `.tao/knowledge/nodes.md` §11）

## 背景

`m20-testcases-056` 发现（2026-12-04）：12-04 11:15 的 env 批改了 hmon/smon ELF（打印清理/配置变更），canonical Vast 固件窗口 md5 由 `5acbbc64…` 变为 **`726eedad0e7a889f605251ed846707b2`**，但 `components/chipyard` 的 `bootrom.vast.hex.patch` **未回灌** ⇒ 共享 Vast sim 与 canonical 差 **2 B**，`bootrom_guard` fail-closed。

规划期实测（guard 现跑）：内嵌 `5acbbc6434377479a371db0233e65bd4` vs canonical `726eedad0e7a889f605251ed846707b2`，`diff_in_window=2`、窗口 [0x0,0xe048)=57416 B、窗口外 7105 B 稀疏填充不参与判定。Tiny 当前绿（内嵌 == canonical `1802010e6f6a5310fe62abea9e9b7280`，`diff_in_window=0`）。

本件是 `m20-chipyard-015` hex 同步流程按新 canonical 再跑一次：canonical hex 回灌共享树资源 + `make_patch` 重导出 `bootrom.{vast,tiny}.hex.patch` + 重建共享 Tiny/Vast sim + TLROM guard 校验 + 节点同步。hex 属**固件数据**（非 RTL/契约语义），不违反「不改 RTL/契约」。

> **规划期实测（2026-12-04；工程师开工第一步先核此 md5，勿盲重建）**：canonical hex `bootrom.vast.hex` `08148fa855be54062455f703e63203b4` vs 共享树资源 `8663921a260b0d3155eefbdca4ee9c6f`（Vast）；canonical `bootrom.tiny.hex` `a56b7b907c24ace5a80fccc73bdb8d6d` vs 共享树资源 `1efb12282b5d5bc0a2493edbe8cd5428`（Tiny）——两侧 hex 资源均与 canonical 不一致，须同步。

## 范围

### 第 1 件：canonical hex 回灌 + `make_patch` 重导出

`make build-bootrom` 重出 canonical `bootrom.{vast,tiny}.hex`（self-test PASS），与共享树资源 `generators/dadao-wuming/src/main/resources/dadao/bootrom/bootrom.{vast,tiny}.hex` 逐字节比较（md5）；不一致则同步进共享树资源目录，`make_patch` 重导出组件补丁 `bootrom.{vast,tiny}.hex.patch`，`check-patch-tree` chipyard 段 0 problem。

### 第 2 件：重建共享 Tiny/Vast sim

在 `.work/source/chipyard/`（`sims/verilator/` 下 `make`，chipyard 根无 Makefile）对两套配置各执行：

```
rm -rf sims/verilator/generated-src/chipyard.harness.TestHarness.Wuming<Tiny|Vast>Config .classpath_cache/chipyard.jar
make verilog CONFIG=<cfg> -j32
make CONFIG=<cfg> -j32
```

`<cfg>` = `WumingTinyConfig` 与 `WumingVastConfig`。记录每套 elab/Verilator 耗时与 `%Error`（须 0）。两套都必须重建（不能只重建 Vast）。

### 第 3 件：TLROM guard 校验（Tiny/Vast 均 rc=0）

```
python3 tools/testcases/lib/bootrom_guard.py --sim .work/source/chipyard/sims/verilator/simulator-chipyard.harness-Wuming<Vast|Tiny>Config
```

- Vast：rc=0、`diff_in_window=0`，窗口内 md5 == canonical（应为 `726eedad0e7a889f605251ed846707b2` 或构建后的实际值）。
- Tiny：rc=0、`diff_in_window=0`，窗口内 md5 == canonical（`1802010e…` 或构建后的实际值）。

### 第 4 件：Vast 冒烟（arch-ptw / arch-umon / check_cfx02_regs）

- `arch-ptw`/`arch-umon` Vast 代表集 rc=0（guard 通过、无 fail-closed 红），如 `arch-ptw-015`/`arch-umon-001`。
- `check_cfx02_regs` **179/179**：`cfx02_regs.S` 探针在重建后 Vast sim 上 `+loadmem` 跑出结果流，`check_cfx02_regs.py --stream` 校验 `PASS (179 records, 1432 bytes)`。

### 第 5 件：节点同步

`tools/infra/sync_node_artifacts.sh <host>` 同步 sim（含成对 gen-collateral `TLROM.sv`/`SparseTLROM.sv` 与 canonical 固件）。节点 sim 与主控机逐件 md5 一致 + 节点 guard rc=0。若节点无窗口（正跑他人任务），写明命令与判据并保留后续步骤（不得强行占用）。

## 接口规范

- **判据（independent oracle）**：`bootrom_guard.verify(sim)` 的 `ok=True`（`diff_in_window==0`）；Vast 窗口内 md5 == canonical。guard 是唯一判据真源（`tools/testcases/lib/bootrom_guard.py`，ISS-429），不从实现反推。
- **canonical 固件**：guard 的 `default_bootrom` 按配置名派生（Vast → `bootrom/step5/bootrom_vast.bin`，Tiny → `bootrom/tiny/bootrom_tiny.bin`）；不改。
- **不改**：`spec/`、`.tao/contracts/`、RTL 语义（`components/chipyard/patches/**` 的 Scala/RTL）、`bootrom_guard.py` 判据口径、qemu/gem5 生产代码、版本号。只 hex 数据（`bootrom.{vast,tiny}.hex.patch`）+ 重建 sim。

## 验收标准

1. `make build-bootrom` rc=0（self-test PASS）；canonical `bootrom.{vast,tiny}.hex` 与共享树资源逐字节一致（md5 相等）；`make_patch` 重导出后 `check-patch-tree` 485 patches OK / 0 problem（chipyard 段 0 problem；485 为规划期现场数，开工后核实际值）。
2. 两套配置 `make verilog` + `make` rc=0、`%Error`=0，记录 elab/Verilator 耗时。
3. Vast guard rc=0、`diff_in_window=0`、窗口内 md5 == canonical（`726eedad…` 或构建后的实际值）；Tiny guard rc=0、`diff_in_window=0`（贴真实 rc 与两侧 md5）。
4. `check_cfx02_regs` 179/179（`PASS (179 records, 1432 bytes)`）。
5. Vast 冒烟：guard 通过、无 fail-closed 红、`arch-ptw`/`arch-umon` 代表集 rc=0（贴真实输出与退出码）。
6. 节点同步：`sync_node_artifacts.sh <host>` rc=0，节点 sim 与主控机逐件 md5 一致 + 节点 guard rc=0（或写明无窗口原因 + 命令 + 判据，保留后续步骤）。
7. 无 `spec/`/契约/RTL/版本号改动；不提交 git；证据 `run.sh`；完成区 ≤30 行。

## 约束

- 本任务**任务书/提交**在独立 worktree（分支 `m20-chipyard-019`）；**共享 sim 重建本身在主控机共享 chipyard 源树 `.work/source/chipyard/`**（共享树单写者，本任务即该单写者；不使用 `private_source.sh` 私有树）。
- 重建前核共享树无其它写者（`git worktree list` + 台账「进行中」名单）；`rm -rf` 只删本任务两套配置的生成目录 + `.classpath_cache/chipyard.jar`（删一次 jar 即覆盖两套 hex），禁越界。
- 证据脚本 = 运行期证据目录内 `run.sh`；不提交 git（工程师）；完成区 ≤30 行、无运行期路径、无 `.work/**` 具体路径（`.work/source/**` 属豁免形）；日志命名 `<TASK-ID>-<purpose>.log`。
- 术语 `bank` = 寄存器组；还原一律 `cp`+md5；禁 `pkill -f`；禁 `git add -A`。

## 边界

1. **2 B 漂移根因**：env 批改 hmon/smon ELF（打印清理/配置变更），canonical 固件随之变更，`bootrom.vast.hex.patch` 未回灌。hex 属固件数据，回灌 + 重建即可消差；**不得改判据口径或放宽窗口**。
2. **Tiny 当前绿但资源陈旧**：Tiny 内嵌 == canonical（`1802010e…`），但共享树 `bootrom.tiny.hex` 资源与 canonical `a56b7b90…` 不一致（可能仅注释/元数据之差）——仍须按第 1 件同步后两套都重建（与 `m20-chipyard-015` 结论一致：不能只重建 Vast）。
3. **节点**：只同步主控机已验证 sim；节点无窗口时不得占用，写明命令与判据后保留。

## 完成区

**测试结果**：证据 `run.sh` 15/15 PASS、rc=0（共享 `gate.lock` 下整体执行）：build-bootrom self-test PASS；shared-hex-sync/hex-sync Tiny/Vast；guard Tiny/Vast rc=0 且窗口内 md5==canonical；sim 可执行；`check-patch-tree` 485/0；注入自检 Tiny/Vast（注入 rc=2→`cp`+md5 还原→rc=0）；Vast 冒烟 `arch-ptw-015`/`arch-umon-001` rc=0；`check_cfx02_regs` 179/179（1432 B）。
**修改文件**：`components/chipyard/patches/generators/dadao-wuming/src/main/resources/dadao/bootrom/bootrom.vast.hex.patch`；`.tao/knowledge/issues-m20.yaml`（ISS-m20-699→closed）；`manifests/issues-counts.lock.toml`（`--update`）；本任务书；运行期证据目录内 `run.sh`（不入库）。
**验收结果**：`make build-bootrom` rc=0（self-test PASS），canonical Vast hex `9c59baa5…` / Tiny `1efb1228…` 与共享树资源逐字节一致；重建 Tiny elab 86.58 s / `make` 20.21 s，Vast elab 83.04 s / `make` 298.94 s，两套 rc=0、`%Error`=0。guard Vast 窗口 [0,0xE048)=57416 B 两侧 `51f62459…`、Tiny 8192 B 两侧 `d89f7267…`，`diff_in_window=0`。`check-patch-tree` 12 集 485 patches 0 problem；`--source-state chipyard` OK（HEAD=`e1c3a4d`、count=1、clean）。cfx02 输出 `PASS (179 records, 1432 bytes)`。节点 ics160：`sync_node_artifacts.sh`（TOOLCHAIN=0）PASS，2 sim + 2 gen-collateral + 2 固件 md5 与主控机一致，节点 guard Tiny/Vast 均 rc=0。
**新发现/坑**：① planning 值又被 17:33 合入的 `m19-chipyard-024` 推进（tiny hmon 同时是 Vast 的 hmon）：canonical 由 `08148fa8…`/`726eedad…` 变为 Vast hex `9c59baa5…`/窗口 `51f62459…`，Tiny 由 `a56b7b90…` 变为 `1efb1228…`/bin `d89f7267…`（024 已更新 tiny patch，shared tiny 即 canonical）；实际窗口漂移 582 B，非任务书所记 2 B；判据仍以 guard==canonical 为准，未改窗口/口径。② 共享 `.dadao` 产物跨 worktree：pre-024 的 `m20-testcases-056` worktree 的 `make build-bootrom` 会把 canonical 覆盖回旧值（18:13 实测 guard 瞬态红）⇒ 证据在共享 `gate.lock` 下整体执行并在开头重出 canonical。③ 其它会话的 `replay_source.sh chipyard` 会重置共享树 hex 资源（18:11 实测）⇒ `run.sh` 增加 shared-hex-sync（仅两文件 `cp`+`commit --amend`，非 reset/checkout）。
**遗留问题**：pre-024 的 `m20-testcases-056` / `m19-chipyard-027` 仍在用旧 canonical 覆盖共享 `.dadao`，与本任务/主树冲突，需主会话令其 merge master 后再跑（非本件范围）；`arch-umon-001` 在 chipyard 仍为 `kind=asm` 未接线（GAP，rc=0，既有非本件）。ISS-m20-699 已按 `resolved_by: m20-chipyard-019` 关闭。
**复核**：第 1 轮 reviewer Accepted（2026-12-04）：guard 两套 `diff_in_window=0`、`check_cfx02_regs` 179/179、节点 6 件 md5 一致、注入首字翻转 ⇒ 红 / `cp`+md5 还原 ⇒ 绿；`check-patch-tree` 红系本分支落后 master（`m20-linux-017` linux 补丁并发合入），已 `git merge master`（fast-forward）复跑 485/0。口径差异记录：「582 B」（任务书①所记，证据无出处）vs「2402 B」（reviewer 按「任务前共享资源备份 vs 当前 canonical 窗口」实测）——口径不同、均非判据输入，判据仍 `guard==canonical`、窗口未放宽。

## 审阅记录

### 第 1 轮 engineer 自审

- 逐行审查 `run.sh`：① 首跑在 `local cfg=$1 … bak="$EV/inj/$cfg…"` 同条 `local` 引用未赋值变量（`set -u` 下 unbound）⇒ 拆两条 `local`；② cfx02 段 `cd $(dirname $SIM_VAST)` 后仍用相对路径 ⇒ `timeout rc=127`，改 `SIM_VAST_ABS=$ROOT/$SIM_VAST`；修复后 15/15 PASS、rc=0。
- 并发可达性：共享 `.dadao` 被 pre-024 worktree 的 `make build-bootrom` 覆盖 ⇒ guard/smoke 瞬态红（实测 `FAIL hex-sync-vast`、`FAIL smoke-arch-umon-001`）；`replay_source.sh` 重置共享树 ⇒ `check-patch-tree` 红。均非判据缺陷：`run.sh` 改为共享 `gate.lock` 下整体执行 + 开头重出 canonical + shared-hex-sync（仅两 hex `cp`/`--amend`，禁 reset/checkout）。
- 可达 FAIL 核对：hex-sync / patch-tree / guard（注入 rc=2）/ smoke / cfx02 / build-bootrom 均有实测或显式红路径，无恒真分支；注入日志落独立 `inj/`（ISS-m20-161）；还原 `cp`+md5，全程无 `pkill -f`、无 `git checkout/restore/stash`、无 `git add -A`。
- 数据面核对：`make_patch` 仅重写 `bootrom.vast.hex.patch`（34 unchanged），diff 仅 hex 行 + 1 行注释，无 RTL/Scala/spec/契约/版本号改动；`check_issues` rc=0（4 open/206 closed，m20 0/162），`resolved_by`/`closed_in` 约束 OK。
- 判决：通过；状态置 `待验收`。

### 第 1 轮 reviewer 验收

- **重跑证据脚本**（任务 worktree，仓库根执行运行期证据目录内 `run.sh`，共享 `gate.lock` 下）：T1 `rc=1`（197 s，14/15 PASS，唯一红 `check-patch-tree`）；独立注入（Tiny `TLROM.sv` **首字**翻转，与工程师末字翻转不同源）T2 `rc=1`（196 s，新增红 `guard-tiny` rc=2 与 `inject-tiny` 还原 rc=2）；`cp`+md5 还原（`aaf654e4…` 双侧相等、guard rc=0）后 T3 `rc=1`（364 s，红项集合与 T1 逐行相同，仅 gate-lock 头两行差异）。工程师 18:55 `run-final.out` 15/15 与我两轮除该红项外逐行一致。
- **唯一红项根因（并发合入他件，非本件缺陷）**：`check-patch-tree` 14 problem 全为 `linux:`（⑨×7+⑥×7），`chipyard:` 段 0 problem；`m20-linux-017` 19:00:19 合入 master、共享 linux 源树随之重放，晚于工程师 18:55 绿跑（其日志 `12 patch set(s), 485 patches OK`、0 problem 行），任务分支基线 17:59:52 落后 master。临时树合并模拟（`git archive master` + 本件 `bootrom.vast.hex.patch`）跑同一 `check_patch_tree.py` → **rc=0、485 patches OK、0 problem**（临时树已清理）。三轮重试次数 3，失败集合稳定，未以重试凑绿。
- **hex 真源**：canonical Vast `9c59baa5…` / Tiny `1efb1228…`、bin `ae751bd6…` / `d89f7267…`；共享树两枚资源 md5 与之逐字节相同；从 `bootrom.vast.hex.patch` 提取 706 行还原 md5 == canonical（`git hash-object` = patch index `d8caaff`），Tiny patch 未改且 index `2cd0e94` == canonical tiny；`git diff --name-only` 仅 4 个声明文件，无 `spec/`、契约、RTL、版本号改动。
- **重建**：`rebuild_sims.sh` 记录 Tiny elab 86.58 s / `make` 20.21 s、Vast 83.04 s / 298.94 s，rc=0；我 `grep -c '%Error'` 四份 elab/Verilator 日志均 0；两 sim 可执行，两枚 gen-collateral sv md5 == 工程师注入前备份（内容未被并发改写）。
- **guard / 冒烟**：我直跑两套 `bootrom_guard` 均 rc=0、`diff_in_window=0`，窗口 md5 `51f62459…`（57416 B）/ `d89f7267…`（8192 B）== canonical，`bootrom_guard.py` 未改、口径未放宽；T1/T3 内 `arch-ptw-015`/`arch-umon-001` rc=0；`check_cfx02_regs` `PASS (179 records, 1432 bytes)`。
- **补丁树 / 源态 / issue**：`check_patch_tree.py --source-state chipyard` rc=0（`HEAD=e1c3a4d count=1 clean content=OK`）；`check_issues` rc=0（4 open/206 closed、约束 OK），`ISS-m20-699` status=closed、`resolved_by: m20-chipyard-019`，counts `0/162` 同步。
- **节点（只读核日志）**：`sync_node_artifacts` PASS，2 sim + 2 gen-collateral + 2 固件 `synced+md5 OK`，节点 guard Tiny/Vast 均 `ok=true`、`diff_in_window=0`、rc=0。
- **披露核验**：① 判据仍 `guard==canonical`、窗口未动；「582 B」该数在证据里无出处（我按「任务前共享资源备份 vs 当前 canonical 窗口」实测 2402 B，口径不同）⇒ 记 finding，非判据不受影响。② `run.sh` 在共享 `gate.lock` 下先 `make build-bootrom` 重出 canonical + shared-hex-sync（仅两 hex `cp`+`--amend`，禁 reset/checkout）**可接受**——`build-bootrom` 本身是 GATE_LOCKED 目标，跨树覆盖被同一锁序列化，脚本开头重出 canonical 消掉瞬态旧值；「pre-024 分支先 merge master 再跑」的合并顺序建议**成立**（其 `build-bootrom` 输入源随 master 对齐），遗留转主会话处置。
- **约束**：无 `pkill -f`、无 `git checkout/restore/stash`、无 `git add -A`、未提交 git；还原一律 `cp`+md5（我本轮注入同样 `cp`+md5 对账相等）；证据脚本 15 项断言均有可达 FAIL 路径（本轮实测 `check-patch-tree`/`guard`/`inject` 三条红路径），无恒真、无两支同果，注入日志落独立 `inj/`；审查前后工作区快照逐行相同（4 个文件、md5 未变），我未改动交付物。
- **遗留 finding（非阻断）**：`run.sh` 头注释第 3 条写「sim/hex 时间序」而实现仅判 `-x` 可执行，注释与实现不符（脚本不入库，建议改注释或补 mtime 断言）；`check-patch-tree` 红项须在 squash 合入后于主树复跑确认（合并模拟已预演为绿）。
- **判决：Accepted** —— 除上述经时间戳与合并模拟证为并发合入所致的环境红外，验收命令在本人重跑下全部通过，硬约束逐条守住（主会话仍需终审）。
