# m20-chipyard-015: 共享 chipyard sim（Tiny/Vast）重建与 TLROM 一致性校验

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m20-chipyard-013`（cfx0 无 SRAM，RTL 变）、`m20-chipyard-014`（签名 dump flush，RTL 变）——二者 RTL 落定（合入 master + 共享树 `replay_source.sh chipyard`）后执行
**可并行分片**：否（共享 chipyard 源树/共享 sim 单写者；重建 → 校验 → 节点同步须一个写者串行）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（主控机**共享** chipyard 源树 `.work/source/chipyard/` + 共享 sim `sims/verilator/`；`RISCV`/`firtool`/`openjdk-20` 环境见 `.tao/knowledge/nodes.md` §11）

## 背景（ISS-m20-200 / ISS-429）

`m20-chipyard-013`（cfx0 无 SRAM，RTL 变）与 `m20-chipyard-014`（签名 dump flush，RTL 变）合入后，主控机**共享** chipyard Verilator sim（Tiny/Vast）内嵌 RTL 已变，必须重建。

`m20-testcases-054` 合入 TLROM guard（`tools/testcases/lib/bootrom_guard.py`，ISS-429）：guard 在每次 chipyard 跑批前把「仿真器内嵌 BootROM 有效窗口 == canonical 固件」做成 fail-closed 判据。当前 shared Vast sim 内嵌 ROM 与 canonical `bootrom_vast.bin` 窗口内差 **39 B**（内嵌 `70aa1568…` vs canonical `fd44fbfdcc292a9470131262a9043717`，差异集中在 smon ELF 的 LLVM `.comment` 路径串），Vast 用例会被 fail-closed 拦下；shared Tiny 当前绿。节点只同步主控机已验证 sim（ISS-429 裁定 A）。

> **hex 资源陈旧（规划期实测，2026-12-04）**：chipyard 树的 bootrom 由**签入的文本 hex 资源**经 `build.sbt` `resourceGenerators` 在 elab 时解码进 `/dadao/bootrom/*.img`（非直接读 `bootrom_vast.bin`）。共享树内资源 `.work/source/chipyard/generators/dadao-wuming/src/main/resources/dadao/bootrom/bootrom.vast.hex` 现为 md5 `92603236…`（12-03 18:00），而 canonical `make build-bootrom` 产物（`.dadao/tests/bootrom/step5/bootrom.vast.hex`）为 `3ddbb052…`（12-04 01:11），二者**不一致**；Tiny 同理（树内 `e218120e…` vs canonical `a56b7b90…`）。故**只重建 sim 会再次嵌入陈旧 hex、guard 仍 39 B 红**——须先同步 hex 资源（见「待裁定」）。工程师开工第一步先核此 md5，勿盲重建。

## 范围


## 主会话补充（2026-12-04，hex 同步与 ISS-m20-200 归属）

**事实（architect 现场核）**：chipyard 树内 bootrom 来自**签入的文本 hex 资源**（`bootrom.{vast,tiny}.hex`），由 `build.sbt` 的 `resourceGenerators` 在 elab 时解码进 `/dadao/bootrom/*.img`，**不直接读 `bootrom_vast.bin`**。共享资源当前陈旧：

- Vast：共享 `bootrom.vast.hex` `92603236…`（12-03 18:00） vs canonical `make build-bootrom` 产物 `3ddbb052…`（12-04 01:11）；
- Tiny：共享 `e218120e…` vs canonical `a56b7b90…`。

⇒ **只重建 sim 不够**，必须先把 canonical hex 同步进共享树资源目录、`make_patch` 重导出对应 `bootrom.{vast,tiny}.hex.patch`，再 `make verilog` + `make`，guard 才会绿。

**归属裁定**：hex 同步 + `make_patch` 重导出归**本件**（`m20-chipyard-015`），并承接 **`ISS-m20-200`**（Vast ROM 漂移）；`m20-chipyard-018` 不再做 200。hex 属**固件数据**，不是 RTL/契约语义，不违反「不改 RTL/契约」。

**追加验收**：`make build-bootrom` 产出的 canonical hex 与共享树资源逐字节一致（md5 相等）；`check-patch-tree` 该组件 0 problem；重建后 `bootrom_guard.py --sim <Tiny/Vast>` rc=0 且窗口内 md5 == canonical（Vast `fd44fbfd…`）；`ISS-m20-200` 关闭（`resolved_by: m20-chipyard-015`）。
### 第 1 件：重建共享 Tiny/Vast sim（共享 chipyard 源树内）

在 `.work/source/chipyard/` 内对两套配置各执行：

```
rm -rf generated-src/chipyard.harness.TestHarness.Wuming<Tiny|Vast>Config .classpath_cache/chipyard.jar
make verilog CONFIG=<cfg> -j32
make CONFIG=<cfg> -j32
```

`<cfg>` = `WumingTinyConfig` 与 `WumingVastConfig`。记录每套 elab/Verilator 耗时与 `%Error`（须 0）。

### 第 2 件：TLROM guard 校验（Tiny/Vast 均 rc=0）

```
python3 tools/testcases/lib/bootrom_guard.py --sim .work/source/chipyard/sims/verilator/simulator-chipyard.harness-Wuming<Vast|Tiny>Config
```

- Vast：rc=0，窗口内 md5 == canonical `fd44fbfdcc292a9470131262a9043717`（== `bootrom_vast.bin` 窗口内 md5）。
- Tiny：rc=0，窗口内 md5 == canonical（`bootrom_tiny.bin` 窗口内 md5）。

### 第 3 件：Vast 冒烟（守卫通过、无 39 B 红）

跑 `arch-ptw`/`arch-umon` 的 Vast 冒烟（如 `tests/arch/run_arch.py --platforms chipyard --level smoke`，或 `--case arch-ptw-015`/`--case arch-umon-001` 代表集）：guard 通过（无 fail-closed `PlatformError`、无 39 B 红），用例 rc=0。

### 第 4 件：节点同步

`tools/infra/sync_node_artifacts.sh <host>` 同步 sim（含成对 gen-collateral `TLROM.sv`/`SparseTLROM.sv` 与 canonical 固件）。节点跑批前 guard 须绿。若节点无窗口（正跑他人任务），写明命令与判据并保留后续步骤（不得强行占用）。

### 第 5 件：关闭

本件只关「sim 重建完成」这一交付；若 `ISS-m20-200`（Vast ROM 漂移）在重建后转绿，在完成区注明并建议主会话关闭（本件不自行改 issue 状态）。

## 接口规范

- **判据（independent oracle）**：`bootrom_guard.verify(sim)` 的 `ok=True`（`diff_in_window==0`）；Vast 窗口内 md5 `fd44fbfdcc292a9470131262a9043717`。guard 是唯一判据真源（`tools/testcases/lib/bootrom_guard.py`，ISS-429），不从实现反推。
- **canonical 固件**：guard 的 `default_bootrom` 按配置名派生（Vast → `bootrom/step5/bootrom_vast.bin`，Tiny → `bootrom/tiny/bootrom_tiny.bin`，根由 `tools/infra/paths.py::test_artifacts_dir()` 解析）；不改。
- **不改**：`spec/`、`.tao/contracts/`、RTL 语义（`components/chipyard/patches/**` 的 Scala/RTL）、`bootrom_guard.py` 判据口径、qemu/gem5 生产代码、版本号。

## 验收标准

1. 两套配置 `make verilog` + `make` rc=0、`%Error`=0，记录 elab/Verilator 耗时。
2. Vast guard rc=0、窗口内 md5 == `fd44fbfdcc292a9470131262a9043717`；Tiny guard rc=0（贴真实 rc 与两侧 md5）。
3. Vast 冒烟：guard 通过、无 39 B 红、`arch-ptw`/`arch-umon` 代表集 rc=0（贴真实输出与退出码）。
4. 节点同步：`sync_node_artifacts.sh <host>` rc=0（或写明无窗口原因 + 命令 + 判据，保留后续步骤）。
5. 无 `spec/`/契约/RTL/版本号改动；不提交 git；证据 `run.sh`；完成区 ≤30 行。

## 约束

- 本任务**任务书/提交**在独立 worktree（分支 `m20-chipyard-015`）；**共享 sim 重建本身在主控机共享 chipyard 源树 `.work/source/chipyard/`**（共享树单写者，本任务即该单写者；不使用 `private_source.sh` 私有树）。
- 重建前核共享树无其它写者（`git worktree list` + 台账「进行中」名单）；`rm -rf generated-src/...` 只删本任务两套配置的生成目录，禁越界。
- 证据脚本 = 运行期证据目录内 `run.sh`；不提交 git（工程师）；完成区 ≤30 行、无运行期路径、无 `.work/**` 具体路径（`.work/source/**` 属豁免形）。
- 术语 `bank` = 寄存器组；还原一律 `cp`+md5；禁 `pkill -f`；禁 `git add -A`。

## 待裁定

1. **hex 资源同步归属（规划期发现，需主会话/用户裁定）**：共享树 bootrom hex 资源陈旧（Vast `92603236…` vs canonical `3ddbb052…`），只重建 sim 不能消除 39 B 漂移。须先重出 hex 资源（`make build-bootrom` 已产 canonical，把 `bootrom.vast.hex`/`bootrom.tiny.hex` 同步进共享树资源目录）并 `make_patch` 重导出组件补丁 `bootrom.{vast,tiny}.hex.patch` 后再重建。该动作改组件补丁（数据面，非 RTL 语义），与 `m20-chipyard-018` 组 1 `ISS-m20-200`（「回灌 hex 到补丁树 + 重建两 sim」）**重叠**——归本件还是归 018，需裁定。本任务书按「只重建 + 校验」落笔，若裁定归本件，工程师据此补做 hex 同步 + `make_patch`（记入完成区「修改文件」）。

## 边界

1. **39 B 漂移根因**（`m20-testcases-054` 新发现 ②）：窗口含 smon ELF 非加载段 `.comment`（LLVM 路径串），跨工具链构建会因路径不同而红、语义无差。若重建后 guard 仍红，先核 hex 资源 md5（见背景），确认是否陈旧后按「待裁定」处置，**不得强行改判据或放宽窗口**。
2. **依赖**：本件在 `m20-chipyard-013/014` RTL 落定（合入 master + 共享树 `replay_source.sh chipyard`）后执行；共享树未重放则先由主会话完成，本件不代做重放。
3. **节点**：只同步主控机已验证 sim；节点无窗口时不得占用，写明命令与判据后保留。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
