# m22-testcases-009: cfx0 umon 的 RTL/FPGA 验证（U 态进入链）

**模块**：testcases
**项目里程碑**：M22
**依赖**：`m22-testcases-008`（cfx2 smon 的板级 S 态进入链，可与本件并行，用户 2026-12-14）、`m22-testcases-006`（已验证：cfx4 ptw/页表）
**可并行分片**：否（板级单板 + 用例单写者）
**预估**：8–16 h
**档位**：大改（U 态进入链 + 板级，复核 ≤60 min）
**状态**：待开始
**派发条件**：无（用户 2026-12-14：与 007/008 并行；板级共用 `fire` 靠 `.dadao/board.lock` 串行）

## 背景

- **并行口径（用户 2026-12-14）**：与 `007/008` 并行；板级共用 `fire` 靠 `.dadao/board.lock` 串行；U 态链的语义仍按 hmon→smon→umon，若 smon 链尚未合入则先在 RTL/QEMU 侧验证、板上等 bit/链就绪。

`cfx0 umon` 是 **U（user）模式 monitor**，是 Vast 最后一个未板级验证的 cfx（cfx61 跳过）。启动链 `hmon → smon → umon`：smon 建首张页表、开 PTW 后进入 U；U 态测试载体落在 **umon 保留区**（`0x03ff_0000_0000`，内存窗口顶部 **VA**，经页表映射，不是核内 SRAM）。

现状：
- RTL 已实现（cfxha 0）：`cg0–cg3` user 模式行、`cg4/5/6/8` 共享面、`cg15 rc3` 本模式异步源掩码。
- `tdd/arch/umon/` 已有 `arch-umon-*`（部分 S/U 腿记 GAP）；板级 `board_cfx_run` 目前只 hypv。
- U 态栈 16 MiB + MemRAS 64 KiB（Vast，`sdd/spec/Kaiwu`）；U 态入口 VA 与页表由 smon 建立。

## 目标

1. **cfx0 对账**：按 `DADAO-12 §4.1` 与 `Kaiwu §1.1/§6.2` 核对 RTL 寄存器面/模式行/共享面/`cg15 rc3` 掩码。
2. **RTL 用例**：补 `arch-umon-*` 的 S/U 腿缺口（盘点 G5：`arch-umon-011` 的 S/U RTL gap）；`run_arch --cfx 0 --platforms qemu,chipyard` 逐槽一致。
3. **板级 U 态进入链**：在 `tdd/unit/host/board_cfx_run.py` 加 umon case：
   - `hmon → smon → umon`（复用 `m22-testcases-008` 的 S 态链）；
   - smon 建页表、PTBR/`ptw_enable`；U 态入口/载体落 umon 保留区 VA；
   - U 态访问 cfx0 寄存器面/模式行/掩码；签名与仿真逐字节（或关系判据）。
4. **可达 FAIL ≥2 路**：① umon 入口 VA/页表映射错 ⇒ 红；② user 模式行/掩码语义错 ⇒ 红；`cp`+md5 还原后绿。
5. **注册表回归**：power/hmon/time/hart/ddr/ptw/smon 回归 PASS；`--list`/`--selftest` 覆盖。

## 验收（逐条贴真实 rc/输出）

1. RTL：`run_arch --cfx 0 --platforms qemu,chipyard` rc=0；`arch-umon-*` 两平台签名逐字节；关键槽（user 模式行/共享面/掩码）贴值。
2. 板上：`tdd/unit/host/board_cfx_run.py --case arch-umon-*`（新 attempt）rc=0；贴 `PROGRAM OK`、`EXITBLOCK`、U 态签名；hmon→smon→umon 进入/返回 trace。
3. 注册表回归与 `--list`/`--selftest`。
4. 可达 FAIL ≥2 路（见目标 4）；注入/还原 `cp`+md5。
5. 门控：`check-arch-self-test`、`check-tests-index`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0；`check-patch-tree` 分支落后/基线红按主树 master 对照说明。
6. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-testcases-009`；补丁只 `make_patch`。
- 板级按 `Process-07 §5d`：`fire:~/fpga/m22-testcases-009-<n>-<日期>/`、最小载荷、`--max-reburn` ≤3；烧录/JTAG 可远程自动，上下电/拔插/复位须用户确认。
- 不改 spec/ADR；不依赖 `+loadmem`（板上 DMA/核 store 播种页表）。
- 完成区不写具体运行期路径。

## 待裁定

- U 态入口/载体：umon 保留区 `0x03ff_0000_0000` 的哪一段、栈/结果槽布局；默认沿用 `sdd/spec/Kaiwu` 的 64 KiB 偏移布局。
- U 态 `MemRAS`/`ra0` 处理：默认按 spec（U 态栈 16 MiB + MemRAS 64 KiB），若板上不可用则写待裁定。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
