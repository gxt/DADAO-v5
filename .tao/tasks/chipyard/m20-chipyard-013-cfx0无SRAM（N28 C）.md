# m20-chipyard-013: cfx0（umon）无 SRAM——RTL 归零 cfx0 cg6 + Kaiwu 笔误更正（N28=C，ISS-m20-540）

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m20-chipyard-004`（候选 A 先行实现，本件回退其 umon SRAM）；`m20-spec-003`（spec 侧候选 A）；`m20-testcases-050`（check_cfx02_regs 期望重派生，第 4 件验证依赖其全 0 期望）
**可并行分片**：否（同改 `spec/Kaiwu` + chipyard 补丁，均为单写者；spec 笔误更正与 RTL 修正同一语义面，需同批落）
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（主控机私有 chipyard 树 + 私有 sim；`RISCV`/`firtool`/`openjdk-20` 环境见 `.tao/knowledge/nodes.md` §11）

## 背景（ISS-m20-540，P2）

`m20-testcases-050`（check_cfx02_regs 期望表按 ADR-0065 重派生）发现：RTL 的 `cfx0 cg6` 块 0 读回非零（`desc=3`、`start=0x3ff_0000_0000`、`size=0x1_0000`、`attr=7`），而权威口径规定 `cfx0`（umon）无 42 位内部空间、`cg6` 16 块全 0。根因：`discussing.md` N28「cfx0 SRAM 地址归属」A/B/C 未裁时，实现按候选 A（`m20-spec-003`/`m20-chipyard-004`/`m20-qemu-004`）给 cfx0 配了 64 KiB SRAM。

**2026-12-03 用户裁定 N28 = C：`cfx0` 没有 SRAM。** 权威依据：
- `spec/DADAO-12 §2.1/§3.7`：`addr[47:42]=0` 属内存窗口、不属于任何 cfx；`cfx0` 没有 42 位内部空间。
- `contract-see`（cg6 条）、`spec/Kaiwu §3`、`contracts/machine.yaml`：均记 `cfx0` cg6 16 块全 `exists=0`，umon 64 KiB（`0x03ff_0000_0000`）是**内存窗口顶部的 umon 保留区（VA，经 PTW）**，不是 cfx0 核内 SRAM。
- 用户补充：`spec/Kaiwu` Vast 地址空间表把 `umon SRAM` 写成 cfxha 0 / `umon` 的 64 KiB SRAM 是**当年笔误**；U 态测试的 umon 保留区仍按 VA 内存窗口使用（不是 cfx 内部空间）。

## 范围（Kaiwu 笔误更正 + RTL 修正 + 复核）

### 第 1 件：`spec/Kaiwu-测试机运行环境.md` 笔误更正（版本 0.4.9-rc → 0.4.10-rc）

1. 删 Vast 地址空间表（§1.1）的 `| **umon SRAM** | 0x03ff_0000_0000 | 64 KiB | 0 / umon | … |` 行。
2. 表下/§1.1 增说明：`0x03ff_0000_0000` 的 64 KiB 是**内存窗口顶部的 umon 保留区（VA，经 PTW）**，不属任何 cfx 核内空间（与 §1.1 现有「umon 保留区不属 cfx0」一致）。
3. §3 的「所有已实现 cfx 的 SRAM 块」措辞改为「除 `cfx0` 外的已实现 cfx」。
4. grep `umon SRAM`、`cfx0.*SRAM` 检查其它把 umon 当 cfx0 SRAM 的表述并逐条订正（如 §1.1「64 KiB mode SRAM 内部布局（umon/smon/hmon）」与「三个 mode SRAM 各一份」、§1.1「U 态测试 → umon SRAM」等——不再称 umon 为「cfx0 的 SRAM」，措辞以「umon 保留区 = 内存窗口顶部保留区」为准，不引入新语义）。
5. 版本号 `0.4.9-rc → 0.4.10-rc`：册头「状态」行 + 附录「版本与变更记录」新增 `### 0.4.10-rc（未发布）` 段（笔误更正条目）；重算 `spec/.manifests.toml` 的 `[files."Kaiwu-测试机运行环境.md"]` sha256。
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
- **Kaiwu 版本**：0.4.10-rc；附录新增条目；manifest sha 重算。

## 验收标准

1. Kaiwu：`grep -E 'umon SRAM|cfx0.*SRAM' spec/Kaiwu-测试机运行环境.md` 无「把 umon 当 cfx0 SRAM」的表述；Vast 表无 umon SRAM 行；§1.1 有「umon 保留区（VA，经 PTW）」说明；§3 措辞为「除 cfx0 外」；版本 0.4.10-rc + 附录 + manifest sha 一致（`manifest_check`/`check-spec-drift` rc=0）。
2. RTL：Vast/Tiny 重建 rc=0、`%Error`=0；探针读 cfx0 cg6 全 0；`check-patch-tree` chipyard 段 0 problem。
3. qemu/gem5：静态核对 cfx0 cg6 全 0（贴证据），无候选 A 残留。
4. `check_cfx02_regs` 29–32 转绿；注入加回 cfx0 空间 ⇒ 红（失败集回 29–32），`cp`+md5 还原 ⇒ 绿。
5. `ISS-m20-540` 关闭（`resolved_by: m20-chipyard-013`）。

## 约束

- 独立 worktree（分支 `m20-chipyard-013`）；不提交 git（工程师）；私有 chipyard 源树改补丁 + 私有 sim 重建；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。
- 版本升级 `0.4.9-rc → 0.4.10-rc` 已由用户授权（笔误更正）；不得擅升其它册版本（`DADAO-12`/`contract-see` 版本不动，仅核引用）。
- **不改** `spec/DADAO-12`、`contract-see`、`contracts/machine.yaml`（均已正确）、qemu/gem5 生产代码（仅复核）。
- 术语 `bank` = 寄存器组；还原一律 `cp`+md5；禁 `pkill -f`；`ISS-m20-540` 关闭，如另需号用预留段。

## 边界

1. **umon `vectorBase`（`cfx_umon_*_excp_vector` 初值）**：候选 A 下 = `0x03ff_0000_0000`（umon SRAM base）。C 下 cfx0 无 SRAM，初值须与 qemu/gem5 对齐——qemu 侧 `dadao_cfx_has_sram(cfx0)`=false ⇒ 非 hypv 模式 `excp_vector=0`（见 `cpu.c.patch`）；RTL 以 qemu/gem5 实测为准对齐，不得自造口径。
2. **umon 保留区「内部布局」措辞**：§1.1「64 KiB mode SRAM 内部布局（umon/smon/hmon）」与「三个 mode SRAM 各一份」是否把 umon 保留区与 smon/hmon 内部 SRAM 混为一谈，按「umon 保留区 = 内存窗口顶部保留区（VA 经 PTW）」口径逐条订正，不引入新语义。
3. **umon 保留区物理承载**：`0x03ff_0000_0000` 是否仍留物理 SRAM（作为内存窗口 carve-out，同 qemu/gem5）还是纯走 PA RAM，以 qemu/gem5 实现为准对齐，不改变内存窗口/PTW 语义。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
