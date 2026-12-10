# m20-gem5-007: gem5 Vast 不实现 cfx1（jmon）——访问返回 CFXREG

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-testcases-020`（矩阵已把 cfx1 Vast 收口 `not-applicable`，作为本件期望口径；非阻塞）
**可并行分片**：否（gem5 组件写者）
**预估**：≤1 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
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

**测试结果**：证据脚本 normal 24/24 PASS；`--inject` 13/13 PASS（红→绿）。门控 rc=0：`check-module COMPONENT=gem5 TASK_ID=m20-gem5-007`、`check-gem5-decode`（263/263 + 391/391 + 30/30）、`check-tiny-hmon`、`check-patch-tree`（0 problem）、gem5 补丁 `check-index-blobs`（94 new-file、0 失配）。
**修改文件**：`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch`、`.../node_cfx.hh.patch`、`.../isa.cc.patch`、`tools/gem5/check_node_cfx_m20.py`、`components/gem5/README.md`、`components/gem5/changelog.md`、本任务书。
**验收结果**：
- 探针 `check_node_cfx_m20.py` 3/3 body PASS（`reserved` 含新增 cfx1 读 `cg0 rc0` / 写 `cg0 rc1` ⇒ cause `0x4`）。
- 运行期 dump：9 行 `CFX{00,02,03,04,15,32,61,62,63}`，每行 `ID` 等于该行 cfxha（255 个 dump 块），无 `CFX01`/`CFX05`。
- 三方 legs（gem5）：Vast `jmon` 64 行 / 90 采样点 / 270 状态槽全 `CFXREG`、fatal 0；Tiny 同（64/90/270，引擎未改）⇒ ISS-m20-023 的两侧口径闭合。
- 注入（`kCfxhaMap` 加回 `1`、`NodeNumCfx`=11）重建 ⇒ 探针 `reserved: expected=0 actual=91`（f5k）红；`cp`+md5 还原（`node_cfx.cc 67d2ab62…`、`node_cfx.hh 682ebff5…`）、源树 clean、重建 ⇒ 24/24 回绿。
**新发现/坑**：
- 仓库级 `make check-index-blobs` 在 master 上 KNOWN-RED（3 处 chipyard new-file 补丁 index 过期，与本件无关）；本件只对 gem5 段断言 0 失配。
- jail（run mode 1）下同步异常因目标 cfx1 缺失按 `cause_ip+4` 跳过，回 jail 的 `escape` ⇒ `CFXESC`，jail 的 async 不投递——三条均与 QEMU 逐字同口径；jail 在 Vast 用例不可达（`tests/arch/modes.yaml` 只有 hmon/smon/umon）。
- `min_rom_probe_044t/045t` 的 `CFX01` 解析无门控影响：二者自 `m16-testcases-007` 起不被 `check-arch` 调用；QEMU dump 自 `m18-qemu-007` 起本就无 `CFX01`；gem5 承载的 arch 用例只解析 `MODE:`/`CFXCODE:`。
**遗留问题**：
- 跨模块（范围外，随 `m20-integ-003`）：`tools/integ/cfx3/run_probe.py` 的 jmon 白名单 2 条（vast/qemu、vast/chipyard，已 stale 但不再命中）与「结论 1.」/注释仍写「gem5 完整实现 cfx1」。
- 仓库级 `check-index-blobs` 的 3 处 chipyard baseline red（非本件，未改）。
- 本件无未完成项。

## 审阅记录

### 第 1 轮 engineer 自审

**判决**：可交付（findings 全部已修，无未修项）；状态「待验收」与判决对账一致。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 新文件补丁 hunk 计数随注释增行失效 | ✅已修 | `node_cfx.cc.patch` 头 `+1,1963` | `apply_series` 106/106 applied |
| 新文件 index blob 哈希过期（`check-index-blobs`） | ✅已修 | 3 个补丁 `--fix` 重写 index 行 | gem5 段 94 new-file 0 失配 |
| 注入无 FAIL 路径风险：写断言若选 HW/RO 槽（如 cg7 rc2）恢复 cfx1 后仍 CFXREG | ✅已修 | 写断言改 `cg0 rc1`（RW） | 注入实测 `actual=91`（f5k） |
| dump 对齐只有静态判据 | ✅已补 | `run.sh` 增运行期 dump 行集 + 每行 ID==cfxha | 9 行全对齐 PASS |
| 证据脚本 grep 过宽、index 门控取到他人 baseline | ✅已修 | 锚定 `^constexpr`；index 只跑 gem5 段 | normal 24/24 PASS |

### 第 1 轮 reviewer 验收

**判决：Accepted**（2026-11-29，小改档；下列均为 reviewer 本人重跑输出）。

**重跑记录**（任务 worktree 仓库根执行运行期证据目录内的 `run.sh`）：
- `REPO=$PWD bash <run.sh>` → `m20-gem5-007 evidence: PASS (24 checks)`，`RC=0`，0 条 `[FAIL]`（跑 2 次，注入前后各 1 次）。
- `REPO=$PWD bash <run.sh> --inject` → `RC=0`，12 条 `[PASS]`、0 `[FAIL]`：`probe red under injected cfx1 expected=1 actual=1`、`restore md5 node_cfx.cc 67d2ab62… == 67d2ab62…`、`restore md5 node_cfx.hh 682ebff5… == 682ebff5…`、`source tree clean 0`、`probe green after restore 0`。
- **reviewer 独立注入**（非采信工程师自检）：`cp -p` 备份并记 md5/mtime（cc `67d2ab62…` / hh `682ebff5…`，mtime 15:08:10）→ 手改私有源树 `kCfxhaMap` 加回 `1`、`NodeNumCfx=11` → 重建 rc=0 → 跑同一 `run.sh` → **`RC=1`**，红行含 `[FAIL] probe[normal] failures: expected=0 actual=1`（日志 `[FAIL] reserved: expected=0 actual=91` = f5k）、`[FAIL] dump rows + index alignment`、`[FAIL] run_probe[vast] rc`、静态 2 条；`cp -p` 还原后 md5/mtime 与注入前逐字节相等、私有源树 `git diff` 0 → 重建 → 同脚本 `RC=0` 24/24 回绿。

**约束核验**：
1. 改动正确：私有树 post-apply 实测 `kCfxhaMap={0,2,3,4,15,32,61,62,63,5}`（10 项、cfx5 殿后）、`NodeNumCfx=10`、`kTraceCfxha[9]={0,2,3,4,15,32,61,62,63}`、dump 循环 `i<9` 恰 1 处；补丁 diff 与任务书一致。
2. 探针：`reserved` 体 3/3 PASS，新增 f5k `cfx2rd(cfx1,cg0,rc0)` / f5l `cfx2rc(cfx1,cg0,rc1)` ⇒ 期望 `0x4`（写断言取 RW 槽，恢复 cfx1 后必红）；注入实测 `actual=91` 红 ⇒ 可达 FAIL 成立。
3. dump：本次重跑 9 行 `{0,2,3,4,15,32,61,62,63}`、2295 行（=255 块×9）每行 `ID==cfxha`、mismatched=0。
4. 影响评估抽查（成立）：`tests/arch/modes.yaml` modes 仅 hmon/smon/umon；`ARCH_CFX_PROBES` 在 Makefile 只定义无调用方（1862 注释「不再被 check-arch 调用」）；`tests/arch/run_arch.py` 无 `CFX\d` 行解析 ⇒ 044t/045t 与 gem5 承载 arch 用例不受影响。
5. 副作用无回归：`node_cfx.cc:1657` `monitorCfx(targetMode)<0` ⇒ `CauseCfxEsc`（回 jail 的 escape = CFXESC）；`:1499` `mon<0 ⇒ mask=~0` ⇒ jail async 不投递；QEMU 侧 `helper.c.patch` 有 `mci<0` 分支注释「jail: cfx1 jmon is not implemented」、`dadao_cfxha_map={0,2,3,4,5,15,32,61,62,63}` 无 1 ⇒ 逐字同口径。
6. 门控（重跑）：`check-gem5-decode` `positive 263/263, negative 391/391, legality 30/30`；`check-tiny-hmon`、`check-module COMPONENT=gem5 TASK_ID=m20-gem5-007`、`check-patch-tree` rc=0（0 problem、gem5 106 patches、466 patches OK）；gem5 段 `check-index-blobs` 94 new-file 0 失配。
7. 范围：`git status -uall` 恰 7 项 = 3 补丁 + 探针 + README/changelog + 任务书；无 spec/契约/qemu/RTL；完成区 19 行 ≤30；任务书无运行期路径（grep 无命中）。
8. 证据脚本审核：逐条断言均有可达 FAIL（静态 grep、各 gate rc、probe failures、dump 行集、jmon 槽位现场计数），无恒真、无两支同果；注入路径先校验源恰 2 处改动、还原以 md5 相等判定。

**发现（不阻断，交 architect 收尾改）**：完成区「`--inject` 13/13 PASS」实测为 **12/12**（脚本 inject 模式共 12 条断言，本次 `RC=0`、12 个 `[PASS]`）；其余数字（normal 24/24、255 块、64/90/270、`actual=91`）与实测一致，判为计数笔误。

**采信与未采信**：采信 = 我本人重跑的全部命令输出/退出码；未采信 = 工程师完成区的转述（仅作对照，差异已如上指出）。不提交 git。
