# m20-gem5-007: gem5 Vast 不实现 cfx1（jmon）——访问返回 CFXREG

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-testcases-020`（矩阵已把 cfx1 Vast 收口 `not-applicable`，作为本件期望口径；非阻塞）
**可并行分片**：否（gem5 组件写者）
**预估**：≤1 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景（ISS-m20-023，用户 2026-11-29 裁定）

用户裁定：**Vast 不实现 cfx1（jmon）**。`m20-testcases-020` 已把矩阵/适用性表的 cfx1 Vast 改 `not-applicable`
（`tests/data/cfx/cfx-platform-applicability.tsv`：cfx1 三平台 `not-applicable`、`effect=CFXREG`）；QEMU 与 RTL
本就不实现（访问 ⇒ `CFXREG`）。但 **gem5 仍实现 cfx1**：`node_cfx.cc` 的 `kCfxhaMap` 含 `1`（jmon），访问返回可用值
而非 `CFXREG` ⇒ 三方探针 g0 出现新 fatal（期望 `CFXREG`、实测 ok）。本件把 gem5 Vast 的 cfx1 面按 `not-applicable`
收掉（访问 ⇒ `CFXREG`），并补 gem5 探针断言。`tools/integ/cfx3/run_probe.py` 的 jmon 白名单清理**不在本件**（随
`m20-integ-003` 一并做）。

## 目标

1. gem5 Vast（`node_cfx`）的 cfx1（jmon）任何 cg/rc 的 `cfx2rd`/`cfx2rc` 访问 ⇒ `CFXREG`（cause id `0x4`），非 `ILLI`。
2. gem5 Tiny：cfx1 访问已 ⇒ `CFXREG`（`tinyCfxIndex(1) < 0` → `TinyCauseCfxReg`），**无需改引擎**，仅探针断言佐证。
3. 探针：`tools/gem5/check_node_cfx_m20.py` 增 cfx1 断言；Tiny 侧按现状佐证（见「范围」）。
4. 保持 trace/dump（`kTraceCfxha`）与 `node.cfx[]` 索引对齐，不破坏 QEMU 兼容 dump 的其它行。

## 范围（真源与落点）

真源：用户 2026-11-29 裁定 + `tests/data/cfx/cfx-platform-applicability.tsv`（cfx1 `not-applicable`/`CFXREG`）
+ `spec/DADAO-12 §1`（保留集 cfxha 33–34 ILLI、非 reserved 未实现 ⇒ CFXREG 的分界）。**不从 gem5 实现反推**。

改动点（Vast = `node_cfx`，均为补丁源，改后按 `docs/Process-01` 重导）：
- `components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:46`：`kCfxhaMap[NodeNumCfx]` 去掉 `1`（jmon）：
  `{0, 1, 2, 3, 4, 15, 32, 61, 62, 63, 5}` → `{0, 2, 3, 4, 15, 32, 61, 62, 63, 5}`（10 项；cfx5 仍殿后）。
- `components/gem5/patches/src/arch/dadao/node_cfx.hh.patch:61`：`NodeNumCfx` `11` → `10`。
- `components/gem5/patches/src/arch/dadao/isa.cc.patch:48`：`kTraceCfxha[10]` 去掉 `1` → 9 项
  `{0, 2, 3, 4, 15, 32, 61, 62, 63}`；`:430` dump 循环 `for (int i = 0; i < 10; ++i)` → `i < 9`（保持
  `node.cfx[i]` 与 `kTraceCfxha[i]` 位置一一对齐；dump 不再输出 `CFX01` 行）。
- 探针 `tools/gem5/check_node_cfx_m20.py`：`_reserved_body` 增 cfx1 断言（`cfx2rd`/`cfx2rc` 访问 cfx1 ⇒
  cause id `0x4` = CFXREG，复用现有 `cause_case` 机制，故障 handler 已记 `rd9`）；Tiny 侧佐证见下。
- `components/gem5/{README.md,changelog.md}`、本任务书。

**不改**：Tiny 引擎（已 CFXREG）；QEMU/RTL/spec/`.tao/contracts/`/decode 表；`tools/integ/cfx3/run_probe.py`
（jmon 白名单归 `m20-integ-003`）。

## 约束

1. 独立 worktree（分支 = `m20-gem5-007`）；不提交 git；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。
2. 私有树：`tools/infra/private_source.sh gem5 m20-gem5-007` → 改补丁 → 删源树 → fetch → apply_series → rebuild；
   判据 `check-patch-tree` gem5 段 0 problem、`check-module COMPONENT=gem5 TASK_ID=m20-gem5-007` rc=0。
3. 内容级判据（**不用 md5**——`gem5.opt` 每次 relink 内嵌时间戳 md5 必变，`m20-gem5-005/006` 已证）：以
   `check-gem5-decode`（263/263 正例 + 391/391 反例 + 30/30 legality）、探针、`check-tiny-hmon` 为准，均跑在被测二进制上。
4. 还原一律 `cp`+md5；`git status` 干净不作还原证据。

## 行为影响（工程师须核实并留证）

- `nodeCfxIndex(1) < 0` ⇒ `nodeCfxRead`/`nodeCfxWrite` 对 cfx1 走 `CauseCfxReg`（CFXREG）；`nodeCfxTrap` 对 cfx1 亦
  `CauseCfxReg`（cfx1 非 reserved，不进 `CauseIlli` 分支）。
- `escape` 返回 jail 模式（mode 1）：`monitorCfx(1) < 0` ⇒ 现有 `nodeEscape` 判定 `CFXESC`（fail-closed，预期）。
- jail 模式 async 投递：`nodeDeliverAsync` 取 `nodeCfxIndex(runMode&0x3)` 得 -1 → mask `~0` → 不投递；与 jmon 复位
  `asyncIntrMask=~0` 时行为一致（无回归）。
- dump 少一行 `CFX01`：**跨模块影响**——`tools/testcases/arch/min_rom_probe_*`（`for cfxha in range(4)` 解析 CFX00–03）
  与 `tools/integ/cfx3/run_probe.py`（jmon 白名单）依赖 `CFX01` 行/jmon 实现；二者均**在本件范围外**，须在完成区登记为
  遗留/跨模块影响（后者 ISS-m20-023 已明示随 `m20-integ-003` 清理）。

## 验收（逐条贴真实 rc）

1. gem5 Vast 探针：cfx1 任一 cg/rc 的 `cfx2rd`/`cfx2rc` ⇒ cause id `0x4`（CFXREG）；Tiny 同（佐证，引擎未改）。
2. `make check-module COMPONENT=gem5 TASK_ID=m20-gem5-007` rc=0；`make check-gem5-decode` rc=0（263/263+391/391+30/30）；
   私有 `make check-patch-tree` gem5 段 0 problem。
3. **可达 FAIL ≥1 路**：注入「恢复 cfx1 可用」（把 `1` 加回 `kCfxhaMap`/`NodeNumCfx` 回 11）⇒ 探针红；`cp`+md5 还原、重建 ⇒ 回绿。
4. 证据脚本运行期证据目录内 `run.sh`（normal + `--inject` 红→绿）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

### 第 1 轮 engineer 自审

### 第 1 轮 reviewer 验收
