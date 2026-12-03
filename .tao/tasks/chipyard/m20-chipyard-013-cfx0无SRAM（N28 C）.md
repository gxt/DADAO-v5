# m20-chipyard-013: cfx0（umon）无 SRAM——RTL 归零 cfx0 cg6 + Kaiwu 笔误更正（N28=C，ISS-m20-540）

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m20-chipyard-004`（候选 A 先行实现，本件回退其 umon SRAM）；`m20-spec-003`（spec 侧候选 A）；`m20-testcases-050`（check_cfx02_regs 期望重派生，第 4 件验证依赖其全 0 期望）
**可并行分片**：否（同改 `spec/Kaiwu` + chipyard 补丁，均为单写者；spec 笔误更正与 RTL 修正同一语义面，需同批落）
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：待验收
**执行环境**：本地（主控机私有 chipyard 树 + 私有 sim；`RISCV`/`firtool`/`openjdk-20` 环境见 `.tao/knowledge/nodes.md` §11）

## 背景（ISS-m20-540，P2）

`m20-testcases-050`（check_cfx02_regs 期望表按 ADR-0065 重派生）发现：RTL 的 `cfx0 cg6` 块 0 读回非零（`desc=3`、`start=0x3ff_0000_0000`、`size=0x1_0000`、`attr=7`），而权威口径规定 `cfx0`（umon）无 42 位内部空间、`cg6` 16 块全 0。根因：`discussing.md` N28「cfx0 SRAM 地址归属」A/B/C 未裁时，实现按候选 A（`m20-spec-003`/`m20-chipyard-004`/`m20-qemu-004`）给 cfx0 配了 64 KiB SRAM。

**2026-12-03 用户裁定 N28 = C：`cfx0` 没有 SRAM。** 权威依据：
- `spec/DADAO-12 §2.1/§3.7`：`addr[47:42]=0` 属内存窗口、不属于任何 cfx；`cfx0` 没有 42 位内部空间。
- `contract-see`（cg6 条）、`spec/Kaiwu §3`、`contracts/machine.yaml`：均记 `cfx0` cg6 16 块全 `exists=0`，umon 64 KiB（`0x03ff_0000_0000`）是**内存窗口顶部的 umon 保留区（VA，经 PTW）**，不是 cfx0 核内 SRAM。
- 用户补充：`spec/Kaiwu` Vast 地址空间表把 `umon SRAM` 写成 cfxha 0 / `umon` 的 64 KiB SRAM 是**当年笔误**；U 态测试的 umon 保留区仍按 VA 内存窗口使用（不是 cfx 内部空间）。

## 范围（Kaiwu 笔误更正 + RTL 修正 + 复核）

### 第 1 件：`spec/Kaiwu-测试机运行环境.md` 笔误更正（版本 0.4.9 → 0.4.10）

1. 删 Vast 地址空间表（§1.1）的 `| **umon SRAM** | 0x03ff_0000_0000 | 64 KiB | 0 / umon | … |` 行。
2. 表下/§1.1 增说明：`0x03ff_0000_0000` 的 64 KiB 是**内存窗口顶部的 umon 保留区（VA，经 PTW）**，不属任何 cfx 核内空间（与 §1.1 现有「umon 保留区不属 cfx0」一致）。
3. §3 的「所有已实现 cfx 的 SRAM 块」措辞改为「除 `cfx0` 外的已实现 cfx」。
4. grep `umon SRAM`、`cfx0.*SRAM` 检查其它把 umon 当 cfx0 SRAM 的表述并逐条订正（如 §1.1「64 KiB mode SRAM 内部布局（umon/smon/hmon）」与「三个 mode SRAM 各一份」、§1.1「U 态测试 → umon SRAM」等——不再称 umon 为「cfx0 的 SRAM」，措辞以「umon 保留区 = 内存窗口顶部保留区」为准，不引入新语义）。
5. 版本号 `0.4.9 → 0.4.10`：册头「状态」行 + 附录「版本与变更记录」新增 `### 0.4.10（未发布）` 段（笔误更正条目）；重算 `spec/.manifests.toml` 的 `[files."Kaiwu-测试机运行环境.md"]` sha256。
6. `contract-see` 若引用该表同步：现状 line 57 已记 `cfx0` cg6 全 `exists=0`、umon 64 KiB 属内存窗口保留区，**已正确**；`contracts/machine.yaml` 已正确（cfx0 不列 SRAM 表）——核实无需改，不动。

### 第 2 件：RTL 移除 cfx0 的 SRAM/内部空间（chipyard 补丁）

1. `WumingParams.scala.patch`（`generators/dadao-wuming/.../WumingParams.scala`）：cfx0 umon 的 `GewuCfxParams` 移除 SRAM 描述——`spaceDesc`/`spaceSize`/`spaceAttr` 归零（或移除该空间项），使 `cfx0 cg6` 16 块全 `exists=0`（读 0）。`vectorBase` 与 qemu/gem5 的 umon 异常向量初值核对对齐（见「边界」第 1 条）。
2. `DadaoConfigs.scala.patch`：`WumingVastAddressMap` 删 `umonBase`/`umonSize` 常量；`WithDadaoVastAddressMap` 的 `BankedScratchpadKey` 移除 umon SRAM（10 SRAM → 9 SRAM）。
3. `WumingCore.scala.patch`：CFXMEM 核内窗口表移除 umon 项——`0x03ff_0000_0000`（`addr[47:42]=0`）走内存窗口/PTW，不再按 cfx0 内部空间解释；确认 PTW/内存窗口语义不被误伤。
4. `WumingLoadMem.scala.patch`：可装载窗口表移除 umon（`windows` 3 → 2，仅 smon/hmon；`readOnly` 相应减一）。
5. 私有树 apply/导出 + 重建（Vast/Tiny 两机 `make verilog` + `make`）后，`make_patch` 导出补丁；`check-patch-tree` chipyard 段 0 problem。

### 第 3 件：qemu/gem5 复核（已按 C，只核不改）

- qemu：`helper.c.patch` 的 `dadao_cg6_space_reg` 已对 `cfx0` 返回 0（`/* cfx0: no internal space => all blocks 0 */`）；`dadao_cfx_has_sram(cfx0)` = false。核对无候选 A 残留。
- gem5：`node_cfx.cc` 已记 cfx0 无内部空间、cg6 全 0。核对无候选 A 残留。
- 若发现仍按 A（暴露 cfx0 空间），回退到 C；不得照引擎改 spec/期望。

### 第 4 件：测试与注入

1. `check_cfx02_regs` 的 29–32（cfx0 cg6 块 0 的 desc/start/size/attr）期望保持 spec（全 0），修 RTL 后应转绿。
2. 注入：把 cfx0 空间加回（`spaceDesc=0x3`/`spaceSize`/`spaceAttr` 复活）⇒ `check_cfx02_regs` 失败集回到 29–32；`cp`+md5 还原 ⇒ 绿。
3. U 态测试的 umon 保留区仍按 VA 内存窗口使用（不是 cfx 内部空间）——验证 `0x03ff_0000_0000` 走 PTW 而非 cfx0 SRAM。

### 第 5 件：关闭 issue

修后关闭 `ISS-m20-540`（`resolved_by: m20-chipyard-013`）。

## 接口规范

- **期望（independent oracle，从 spec 派生，不照引擎调）**：`cfx0 cg6` 16 块 × 4 rc 全读 0；`spec/DADAO-12 §3.7` 规定 `exists=0` 时 desc/start/size/attr 读 0。
- **RTL 探针**：读 `cfx_umon_space_desc[0]/space_start[0]/space_size[0]/space_attr[0]` 全 0；smon/hmon 的 cg6 块 0 仍 `exists|SRAM`（64 KiB，`0x3ff_0000_0000`，R|W|X）不变。
- **Kaiwu 版本**：0.4.10；附录新增条目；manifest sha 重算。

## 验收标准

1. Kaiwu：`grep -E 'umon SRAM|cfx0.*SRAM' spec/Kaiwu-测试机运行环境.md` 无「把 umon 当 cfx0 SRAM」的表述；Vast 表无 umon SRAM 行；§1.1 有「umon 保留区（VA，经 PTW）」说明；§3 措辞为「除 cfx0 外」；版本 0.4.10 + 附录 + manifest sha 一致（`manifest_check`/`check-spec-drift` rc=0）。
2. RTL：Vast/Tiny 重建 rc=0、`%Error`=0；探针读 cfx0 cg6 全 0；`check-patch-tree` chipyard 段 0 problem。
3. qemu/gem5：静态核对 cfx0 cg6 全 0（贴证据），无候选 A 残留。
4. `check_cfx02_regs` 29–32 转绿；注入加回 cfx0 空间 ⇒ 红（失败集回 29–32），`cp`+md5 还原 ⇒ 绿。
5. `ISS-m20-540` 关闭（`resolved_by: m20-chipyard-013`）。

## 约束

- 独立 worktree（分支 `m20-chipyard-013`）；不提交 git（工程师）；私有 chipyard 源树改补丁 + 私有 sim 重建；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。
- 版本升级 `0.4.9 → 0.4.10` 已由用户授权（笔误更正）；不得擅升其它册版本（`DADAO-12`/`contract-see` 版本不动，仅核引用）。
- **不改** `spec/DADAO-12`、`contract-see`、`contracts/machine.yaml`（均已正确）、qemu/gem5 生产代码（仅复核）。
- 术语 `bank` = 寄存器组；还原一律 `cp`+md5；禁 `pkill -f`；`ISS-m20-540` 关闭，如另需号用预留段。

## 边界

1. **umon `vectorBase`（`cfx_umon_*_excp_vector` 初值）**：候选 A 下 = `0x03ff_0000_0000`（umon SRAM base）。C 下 cfx0 无 SRAM，初值须与 qemu/gem5 对齐——qemu 侧 `dadao_cfx_has_sram(cfx0)`=false ⇒ 非 hypv 模式 `excp_vector=0`（见 `cpu.c.patch`）；RTL 以 qemu/gem5 实测为准对齐，不得自造口径。
2. **umon 保留区「内部布局」措辞**：§1.1「64 KiB mode SRAM 内部布局（umon/smon/hmon）」与「三个 mode SRAM 各一份」是否把 umon 保留区与 smon/hmon 内部 SRAM 混为一谈，按「umon 保留区 = 内存窗口顶部保留区（VA 经 PTW）」口径逐条订正，不引入新语义。
3. **umon 保留区物理承载**：`0x03ff_0000_0000` 是否仍留物理 SRAM（作为内存窗口 carve-out，同 qemu/gem5）还是纯走 PA RAM，以 qemu/gem5 实现为准对齐，不改变内存窗口/PTW 语义。

## 完成区

**测试结果**：`run.sh` 默认段 A/B/C/D/E/F = **47 PASS / 0 FAIL**（`--inject` 现场注入段 6/6 PASS；`--full` 的 `arch-ptw` 22/22 PASS）。
**修改文件**：`spec/Kaiwu-测试机运行环境.md`、`spec/.manifests.toml`、`README.md`、`components/chipyard/{README.md,changelog.md}`、chipyard 补丁 5 份（`DadaoConfigs`、`WumingParams`、`WumingCore`、`WumingLoadMem`、`WumingTile`）、`.tao/knowledge/issues-m20.yaml`、`manifests/issues-counts.lock.toml`、本任务书。
**验收结果**：
- Kaiwu **0.4.10（无 `-rc`）**：册头 + 附录 `### 0.4.10（未发布）`，上一段改记「被 0.4.10 取代」；Vast 表删 umon 行；§1.1 增「内存窗口顶部 umon 保留区（VA，经 PTW）」；§1.1/§3/§6.4 的「mode SRAM」措辞改为 smon/hmon SRAM + umon 保留区；`grep -E 'umon SRAM'` 0 命中；manifest sha 重算一致；根 README Machine 在研列 = 0.4.10。
- RTL：Vast 地址图 **9** 个核内 SRAM、无 `03ff…` 设备；`BankedScratchpadKey` 10 → 9、可装载窗口 3 → 2（smon/hmon，sim 日志两窗）；cfx0 `cg6` 描述归零（`spaceDesc/size/attr = 0`），`WumingParams` 无 `umonBase/Size`。Vast/Tiny `make verilog`+`make` rc=0、`%Error`=0。
- `check_cfx02_regs`：修前基线失败集 **29–32**；本件 RTL **179/179 PASS**（`--stream` rc=0、1432 B），29–32 转绿。
- 注入（源码 `cp` 备份 + md5 `02fcc86a…`）：复活 cfx0 空间（`0x3/0x10000/0x7`）⇒ 重建后 `--stream` rc=1，失败集**恰为 29,30,31,32**；`cp` 还原（md5 回 `02fcc86a…`）重建（sim md5 回 `c84de1d9…`）⇒ rc=0、失败集空。
- qemu/gem5（只核不改）：qemu `cfxha == DADAO_CFXHA_UMON → return 0`、gem5 `sramGeometry case 0: return false`，cfx0 cg6 全 0，无候选 A 残留；二者仍保留 `0x03ff_0000_0000` 的 host-loader 窗口（不暴露 cfx0 空间）。
- 门控 rc=0：`check-spec-drift`/`check-spec-changelog`/`check-spec-numbering`/`check-manifests-guard`/`check_issues`/`check-index-blobs`/`check-component-changelog`/`check-patch-tree`（私有树 0 problem）；`ISS-m20-540` 关闭（`resolved_by: m20-chipyard-013`），counts 锁 `--update`。
- 代表集：`arch-ptw` chipyard **22/22 PASS**；`arch-umon` 2 PASS + 11 GAP（10 条预登记未接线 + 011 登记缺口，与基线同）。
**新发现/坑**：① qemu 的 `dadao_cfx_has_sram(cfx0)` 实为 true（profile SRAM 表仍列 umon host window），其 `cg3 rc15` 复位 = `0x03ff_0000_0000`；gem5 无 SRAM 规则给 `0x03ff_ffff_0000`——两引擎该寄存器不一致（`DADAO-13` 允许平台定义），RTL 取 `0x03ff_0000_0000`（与 qemu 同值），无用例依赖。② `private_source.sh` 必须在任务 worktree 内跑才用本分支补丁集（需 `.cache` 软链）。③ `make_patch` 会顺手刷新 `build.sbt.patch` 的陈旧 index 行（与本件无关），已 `git apply -R` 回退以保持变更面最小。
**遗留问题**：RTL 仍无 U 态承载（`arch-umon-011` 登记 GAP），「`0x03ff_0000_0000` 走 PTW」目前只有地址图/窗口表/规格证据，无反例探针；qemu/gem5 的 umon host-window carve-out 与 spec 措辞「VA 经 PTW」在物理承载上未统一（不影响 cg6 口径）。另 reviewer 文档级 finding（收尾记遗留，不阻断）：② `WumingLoadMem` 注释「smon/hmon plus PA RAM and a spare」与实参 `loadWindows = [smon, hmon]`（2 窗）不符；③ 证据段 E 用写死 sim md5 判等价，与 `ISS-453`「md5 只作记录、身份取行为」口径不一致（本件三次重建均复现该值、行为判据同在，建议改「注入前记录 → 还原后比对」现场口径）。
**合并期注意**：合入 master 后**共享 Vast/Tiny sim 须重建一次**——`tools/infra/replay_source.sh chipyard` → 共享 chipyard 树内 `make verilog CONFIG=WumingVastConfig -j32` + `make CONFIG=WumingVastConfig -j32`（`WumingTinyConfig` 同）；**判据**：`check-patch-tree` chipyard 段 0 problem、两机 rc=0 且 `%Error`=0、`check_cfx02_regs` 179/179、TLROM 镜像 md5 == canonical `bootrom_*.bin`；与 `m20-testcases-054` guard、`m20-chipyard-014` flush 同批重建。
**复核**：第 1 轮 Accepted（2026-12-04；179/179、注入恰 29–32、默认 47/0、`--full` 48/0、10 门控 rc=0）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| cfx0 无 SRAM 后 `cg3 rc15` 复位值仍取 `0x03ff_0000_0000`，是否「自造口径」 | ❌不修 | 由 `WumingParams` 的 `umonVectorBase` 具名常量承载并注明 `DADAO-13` 平台定义；qemu 同值、无用例读取 | 179 条探针全绿；`grep` 两个引擎复位代码的结论见完成区 |
| 删 `umonBase/umonSize` 改了 `WumingVastParams.apply` 签名 | ✅已修 | 同步 `DadaoConfigs` 调用点与 `WumingCore` 引用；全仓无残余引用 | Vast/Tiny elab+Verilator rc=0；`grep -rn umonBase` = 0 |
| `WumingSemi` 的包围区间随窗口表变窄，H/S semihosting 是否被误伤 | ✅已修 | `semiBase/semiEnd` 由 `loadWindows` 现场派生，注释同步；hmon 探针经 semihosting `SYS_EXIT` 退出 | 绿/红探针 guest rc=0、`SYS_EXIT code=0x0` |
| 是否仍有把 umon 当 cfx0 SRAM 的表述（含新写附录） | ✅已修 | 附录条目改为「删除 umon 64 KiB 的 SRAM 条目」；`grep -E 'umon SRAM'` 0 命中 | `run.sh` A 段断言 PASS |
| 证据脚本默认跳 `arch-ptw` 全量，是否静默降级 | ❌不修 | 默认跑 `arch-umon`（RTL 回归主面），`--full` 跑 `arch-ptw` 22 例；SKIP 行显式打印并指向历史日志 | `--full` 历史日志 22/22 PASS；默认输出含 `[SKIP]` 行 |
| 注入还原只比 md5 不问行为 | ✅已修 | 还原后强制重建并复跑绿探针（不依赖 md5 判等价，符合 AGENTS §3） | 还原后 `--stream` rc=0、失败集空 |

#### 第 1 轮 reviewer 验收（2026-12-04）

**重跑**（本任务 worktree 仓库根；证据 = 运行期证据目录内 `run.sh`；未改被测产物、未重建共享 sim）

1. `run.sh` 默认段 → **rc=0，PASS=47 FAIL=0**；`records=179 bytes=1432 umon-cg6-records=29,30,31,32`；`check_cfx02_regs: PASS (179 records, 1432 bytes)` ⇒ **179/179**。
2. `run.sh --full` → **rc=0，PASS=48 FAIL=0**；`arch-ptw PASS=44`（22 case × 2 行 = **22/22**）、`arch-umon PASS=4`（2 case PASS + 11 登记 GAP，与完成区口径一致）。
3. `run.sh --rebuild`（`ONLY=B,C`）→ **rc=0，PASS=24 FAIL=0**；Vast/Tiny 均 `elab rc=0 verilator rc=0 (%Error elab=0 verilator=0)`；重建后 sim md5 仍 `c84de1d9…`、tiny `484cf75a…`。
4. **独立注入** `run.sh --inject`（`ONLY=C,D,E`）→ **rc=0，PASS=25 FAIL=0**；注入段 **6/6 PASS**；红 `--stream` rc=1、失败集**恰 29,30,31,32**（`record 29 … 0x0…03 != 0x0…00`）；`cp`+md5 还原源码回 `02fcc86a…`、私有树 git 变更空、重建后 sim md5 回 `c84de1d9…`、失败集空。
5. 门控独立重跑 **rc=0**：`check-spec-drift` / `check-spec-changelog` / `check-spec-numbering` / `check-manifests-guard`（清单 10·文件 90·sha 36） / `check_issues`（56 open·131 closed，约束 OK） / `check-index-blobs` / `check-component-changelog` / `check-patch-tree`（私有树 12 patch set·479 OK·problem=0，chipyard 35 patch） / `check-knowledge-refs` / `check-tasks` / `check-dirs`。
6. 脚本合规：在主工作树执行 `run.sh` → `refusing to run in the main worktree` **rc=2**；期望表由 spec 现场解析、失败集现场派生，无恒真/两支同果；`tests/` 与期望表**未改**。
7. 静态：Kaiwu 册头 `0.4.10`、附录 `### 0.4.10（未发布）` + `### 0.4.9（未发布，被 0.4.10 取代）`、`0.4.10-rc` 与 `umon SRAM` 均 **0 命中**、Vast 表无 umon 行、§1.1「内存窗口顶部的 umon 保留区（VA，经 PTW）」、§3「除 `cfx0` 外」；manifest sha `1bbcc6d5…` == 现场 sha256；根 README Machine 在研 `0.4.10`。
8. RTL：`umonBase/umonSize` 0 残留、cfx0 `spaceDesc/size/attr = 0`、`BankedScratchpadKey` Vast 段 = 9 SRAM + PA RAM、装载窗口 2、地址图 9 SRAM 且无 `03ff…` 设备；qemu `cfx0: no internal space => all blocks 0`、gem5 `case 0: return false;`（qemu/gem5 **零改动**）。
9. issue：`ISS-m20-540` `status: closed` / `closed_in: M20` / `resolved_by: m20-chipyard-013`；counts 锁 30/113 与 `check_issues` 现场计数一致。

**约束核验**：开工/收尾 `git status --porcelain -uall` 逐行一致（13 项，未提交、无越界改动）；未动 `spec/DADAO-12`、`contract-see`、`contracts/machine.yaml`、qemu/gem5；版本仅 Kaiwu `0.4.9 → 0.4.10` + 根 README 在研列，无其它册/组件号升级；还原一律 `cp`+md5，无 `checkout/restore/stash`、无 `pkill -f`，共享源树与共享 sim 未写。

**合并期注意（本条由本记录补写，任务书正文原缺）**：合入 master 后**共享 Vast/Tiny sim 须重建一次**——`tools/infra/replay_source.sh chipyard` → 共享 chipyard 树内 `make verilog CONFIG=WumingVastConfig -j32` + `make CONFIG=WumingVastConfig -j32`（`WumingTinyConfig` 同），与 `m20-testcases-054` 的 TLROM guard、`m20-chipyard-014` 的 flush 修复同批生效；**判据**：`check-patch-tree` chipyard 段 0 problem、两机 rc=0 且 `%Error`=0、`check_cfx02_regs` 179/179、TLROM/SparseTLROM 镜像 md5 == canonical `bootrom_*.bin`，同步节点后再跑批。

**findings（文档级，按审查规则不阻断，architect 收尾改）**：① 任务书正文未写上条「合入后共享 sim 重建」的命令与判据（第 7 项核验不满足，已由本记录补写）；② `WumingLoadMem` 注释「smon/hmon plus PA RAM and a spare」与实参 `loadWindows = [smon, hmon]`（2 窗）不符；③ 证据段 E 用写死 sim md5 判等价，与 `ISS-453`「md5 只作记录、身份取行为」口径不一致（本件三次重建均复现该值、行为判据同在，建议改「注入前记录 → 还原后比对」现场口径）。

**判决：Accepted**——验收命令在我自己的重跑下全部 rc=0，硬约束无违反；3 条文档级 finding 由 architect 收尾处理。

**收窄复核确认（超时收尾；以已跑出的证据为准，未新增长跑）**
- 必核① `check_cfx02_regs` **179/179**（`PASS (179 records, 1432 bytes)`，`--stream` rc=0）；独立注入回 cfx0 空间 ⇒ rc=1、失败集**恰 29,30,31,32**，`cp`+md5 还原重建回绿。
- 必核② Kaiwu `0.4.10`：`0.4.10-rc` 与 `umon SRAM` 均 **0 命中**、Vast 表无 umon 行、`check-manifests-guard` **rc=0**（清单10·文件90·sha36；manifest sha `1bbcc6d5…` == 现场 sha256）。
- 必核③ RTL 补丁：cfx0 `spaceDesc/size/attr = 0`、`umonBase/Size` **0 残留**、`BankedScratchpadKey` Vast 段 **10 → 9**、可装载窗口 **3 → 2**（smon/hmon，sim 日志无 `03ff…` 窗）。
- 必核④ 证据脚本 `run.sh` 默认段 **rc=0，PASS=47 FAIL=0**。
- 必核⑤ `check-spec-drift`、`check-component-changelog` **rc=0**；`check-patch-tree`（私有树）**rc=0、problem=0**、chipyard 35 patch OK。
- **未验**：修前基线失败集 29–32（采信 `ISS-m20-540` / `m20-testcases-050` 记录，未回退 RTL 重跑基线）；合入后共享 sim 重建（合并期动作，本任务禁重建共享 sim）。
- **已跑完（本轮之前）**：`run.sh --full` rc=0 `PASS=48 FAIL=0`（`arch-ptw` 22/22）、`run.sh --rebuild` rc=0（Vast/Tiny `rc=0`、`%Error`=0）、`run.sh --inject` 注入段 6/6 PASS。
- **判决：Accepted**（收窄范围内必核项全部由本人重跑通过；3 条文档级 finding 见上，architect 收尾处理）。
