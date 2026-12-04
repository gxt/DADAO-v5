# m20-chipyard-019: canonical hex 回灌与共享 sim 重建（env 批后 hmon/smon ELF 变更）

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m20-chipyard-015`（同一流程：canonical hex 回灌 + `make_patch` 重导出 + 共享 Tiny/Vast sim 重建 + TLROM guard 校验 + 节点同步）
**可并行分片**：否（共享 chipyard 源树/共享 sim 单写者；回灌 → 重建 → 校验 → 节点同步须一个写者串行）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
