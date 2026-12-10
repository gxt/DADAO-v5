# m20-chipyard-009: Vast RTL 的 cfx_power cg6 块 1（SRAM）

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m21-chipyard-007`（已完成）、`m20-spec-006`（几何/口径已定）
**可并行分片**：**是（用户 2026-12-02 裁定）**：私有 `private_source.sh chipyard <task>` 树、**不综合/不跑 Vivado**，可与 `m21-chipyard-009` / `m20-chipyard-010` 并行；合并顺序由主会话串行
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地（chipyard 私有树 + Verilator）

## 背景

`m20-spec-006` 已把机型几何收敛：`cfx0` 无内部空间（umon 是内存窗口保留区）、`machine.yaml` 的 `cfx_sram` 不含 umon、Vast 的 `cfx_power` 有 **8 KiB SRAM**（块 1，`start 0x3ff_0000_0000`、`size 0x2000`、`R|W|X`、`desc 0x3`）。QEMU/gem5 与 `arch-power-001` 已按此对齐；**Vast RTL 还只描述了块 0（BootROM）**，`WumingParams.scala` 注释仍写「how to describe both windows awaits the spec ruling」——裁定已下，需落地。

## 范围

1. `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch`（及 `WumingCoreParams`/`GewuCfxParams` 如只支持单块）：为 `cfx_power` 增加**块 1 = SRAM**（`powerBase/powerSize` 已有；`start=0x3ff_0000_0000`、`size=0x2000`、`attr=R|W|X`、`desc=0x3`）；块 0 保持 BootROM（`desc=0x5`、`attr=R|X`）。Tiny 不设 power SRAM（1–15 全 0）。
2. 若 `GewuCfxParams` 只支持一个空间块，按最小改动支持两块（只给 power 用），不动其它 cfx。
3. 验证：
   - 用 chipyard 私有树构建 Vast 仿真器；跑 `arch-power-001` 的 chipyard 腿（若 `ISS-m20-303` 的 180 s 超时仍在，改用一个最小 cg6 探针读 power 块 0/1 并断言 8 个字段）；
   - 与 `machine.yaml`/Kaiwu §3 逐字段核对；不改 `arch-power-001` 的期望（那是 `m20-spec-006` 的 F 已定的 39 槽）。
4. 不改 spec/契约/QEMU/gem5/测试期望；不修 `ISS-m20-303` 的超时（另行）。

## 验收

- RTL 的 power cg6：块 0 = BootROM、块 1 = SRAM（字段与 machine.yaml/Kaiwu 一致）；Tiny 全 0；
- 至少一个可复查的 RTL 证据（`arch-power-001` chipyard 腿 PASS，或最小 cg6 探针 PASS + 注入撤块 1 ⇒ 红、`cp`+md5 还原 ⇒ 绿）；
- `check-patch-tree`（私有）chipyard 段 0 problem；`check-knowledge-refs` rc=0。

## 约束

- 独立 worktree（分支 `m20-chipyard-009`）；不提交 git；组件构建用 `private_source.sh chipyard m20-chipyard-009`；共享树只读；Vivado/综合不入本件。
- 还原 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内 `run.sh`。
- 新 issue 用 `ISS-m20-440`–`449`。

## 完成区

**测试结果**：证据 `run.sh` 默认段 **25/25 PASS**、`--inject` 段 **10/10 PASS**（均 rc=0）。
**修改文件**：`components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch`（新增 `GewuCfxSpace`、`GewuCfxParams.space1`、cg6 块 1 读取）、`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch`（Vast `cfx_power` 填 `space1 = powerBase`，块 0 仍 BootROM；Tiny 无 `powerBase` ⇒ 块 1–15 全 0）、`components/chipyard/changelog.md`、本任务书。
**验收结果**：
- 构建：私有树 Vast/Tiny `make verilog` + Verilator 均 rc=0、`%Error`=0（证据日志）。
- RTL 行为：Vast 探针 dump `cfx_power cg6` 10 槽 = `0x5/0x3ff_ffff_0000/0x10000/0x5` + `0x3/0x3ff_0000_0000/0x2000/0x7` + 块2/15=0，与 `contracts/machine.yaml`/`spec/Kaiwu §3` 现场派生值 **10/10** 一致；Tiny 探针块 0=`0x5/0x3ff_ffff_0000/0x2000/0x5`、块 1–15 **全 0**（10/10）。
- `arch-power-001` chipyard 腿仍受 `ISS-m20-303`（180 s/900 s 超时）阻断，按任务书改用最小 cg6 探针；同表 `check_power_rtl.py --selfcheck` PASS（39 槽期望含块 1 四字段）。
- 注入：私有源 `space1` 撤成 `None`（md5 变、`git diff` 非空）⇒ 重建后块 1 槽 `0/0/0/0`（4 槽红，6/10）；`cp`+md5 还原（回 `7e594918…`）重建 ⇒ **10/10** 回绿。
- 门控：私有 `check-patch-tree` rc=0（12 set / 472 patches，chipyard 段 **0 problem**；`problem` 计数为全表 grep，rc=0 时等价）；`check-knowledge-refs` rc=0；`check-index-blobs` rc=0（362 new-file）；`check-component-changelog` rc=0。
- 范围：`git status -- spec contracts tests qemu gem5` 为空；未改 `WumingFP`。
**新发现/坑**：① 私有树须先 `git commit --amend` 收敛为 base+1 才能过 `check-patch-tree` ⑦⑧⑨ 与 `make_patch`；② 运行期 worktree 无 `.cache`，需软链主仓 `.cache` 才能跑 `private_source.sh`；③ 探针只 dump 不判红，红绿由 host 侧逐槽比对判定（注入态 4 槽实值 0 可见）。
**遗留问题**：`arch-power-001` chipyard 腿的超时仍归 `ISS-m20-303`（本件未修，按任务书用探针取证）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 `space1` 调用的右括号少数一个，`WumingParams.scala` 编译报 `')' expected` | ✅已修 | `0x7)` → `0x7)))`（GewuCfxSpace/map/GewuCfxParams/Seq 四层） | 重建 elab rc=0、`%Error`=0 |
| F2 `SKIP_BUILD=1` 时 B 段仍断言构建日志存在，误报 2 项 FAIL | ✅已修 | 日志不存在时改为「复用已构建模拟器」通过项 | 默认段 23/23 PASS |
| F3 探针若在字段不等时提前退出，注入态只能看到首个错槽 | ✅已修 | 改为先读完 10 个字段再经 `SIG_DUMP` 输出，host 逐槽比对 | 注入态打印块 1 四槽实值 0、6/10 |
| F4 `cg6` 块 1 的 `exists=0` 语义只对块 0 有门控 | ✅已核 | `space1` 未配置/desc bit0=0 时四字段均返回 0（`space1()` 的 Some/None 分支） | Tiny 探针块 1–15 全 0；Vast 块 2/15=0 |
| F5 任务书未列 changelog，但 L1 `check-component-changelog` 需要条目 | ✅已加 | `components/chipyard/changelog.md` 增 `2026-12-02 m20-chipyard-009` 条目并披露 | `check-component-changelog` rc=0 |

### 第 1 轮 reviewer 验收

**重跑记录**（判决全部基于本人命令输出与退出码；命令 = 仓库根执行运行期证据目录内的 `run.sh` 及其参数）：
- 默认段（A 静态 + B 双配置重建 + C 双探针）：`======== run.sh: PASS (25 passed, 0 failed)`、`rc=0`；Vast `10/10 slots match`、Tiny `10/10`；现场派生期望 `[0x5, 0x3ffffff0000, 0x10000, 0x5, 0x3, 0x3ff00000000, 0x2000, 0x7, 0, 0]`；两配置 `elab rc=0 verilator rc=0`、`%Error`=0。
- `--inject`：`PASS (10 passed, 0 failed)`、`rc=0`；撤块 1 ⇒ `slot4..7 actual=0x0`、`Vast-inject: 6/10 slots match`（红）；`cp` 还原 md5 `7e594918c7156739f8771f8c46dd6e09` 相等 ⇒ `Vast-restore: 10/10` 回绿。
- 本人另选点独立反例（`cp` 备份交付补丁 `WumingParams.scala.patch` 后改 `space1` 接线，重跑 `ONLY=static`）：`FAIL (10 passed, 4 failed)`、`rc=1`——`checked-in WumingParams patch wires power block 1 1→0`、`check-index-blobs 0→1`、`check-patch-tree rc/problems 0→1`；`cp` 还原 md5 `bad786ee5ce1bd9be68fa5b3d1de8370` 相等 ⇒ `PASS (14 passed, 0 failed)`、`rc=0`。
- 主工作树执行同脚本：`refusing to run in the main worktree`、`rc=2`（仓库根判据有效）。
- 门控（本人重跑）：私有 `check-patch-tree` `12 patch set(s), 472 patches OK`、chipyard 段 0 problem、rc=0；`check-index-blobs` `362 new-file patch(es) OK`、rc=0；`check-knowledge-refs` `结果: PASS`、rc=0；`check-component-changelog` `PASS`（chipyard 73 条）rc=0；`check_power_rtl --selfcheck` `PASS`（`arch-power-001` 39 槽含块 1 四字段 `0x3/0x3ff00000000/0x2000/0x7`）。
**约束核验**：分支 `m20-chipyard-009` 无新提交（HEAD 仍为派单 `81ff5ae5a`）✅；改动仅完成区声明的 4 文件，`git status -- spec contracts tests qemu gem5` 空、未动 `WumingFP` ✅；私有树 `6b39682`（base+1）`git status` 干净 ✅；验收前后 `git status --porcelain -uall` 与 4 文件 md5 逐项相等（本人注入已还原）✅；未综合、未跑 Vivado ✅；`ISS-m20-303` 仍 `open` ⇒ 按任务书改用最小 cg6 探针取证 ✅；实现读检：只有 Vast `cfx_power` 填 `space1`（`desc 0x3/start 0x3ff_0000_0000/size 0x2000/attr 0x7`）、块 0 仍 BootROM、块 2–15 恒 0，且无 `space1` 时 `cg6Rdata` 与改前表达式逐位等价（其它 cfx 与 Tiny 不受影响）✅。
**非阻断 finding**：F-r1 完成区「默认段 23/23」与本人现场 25 项不符（推测其末次为复用已构建模拟器的跑法 14+2+7=23；`--inject` 10/10 属实）⇒ 文档数字，请 architect 收尾改；F-r2 A 段 `check-patch-tree chipyard problems` 用全表 `grep -c problem` 而非只取 chipyard 段（rc=0 时全表无该行，等价）。
**判决：Accepted**——验收命令块在本人重跑下全绿、硬约束无违反；最终接受权在 architect。

