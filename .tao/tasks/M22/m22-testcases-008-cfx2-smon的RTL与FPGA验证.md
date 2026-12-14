# m22-testcases-008: cfx2 smon 的 RTL/FPGA 验证（S 态进入链）

**模块**：testcases
**项目里程碑**：M22
**依赖**：`m22-testcases-006`（cfx4 ptw 已验证：页表/PTW）、`m22-testcases-003`（cfx3 hmon 进入链已验证）
**可并行分片**：否（板级单板 + 用例单写者）
**预估**：8–16 h
**档位**：大改（S 态进入链 + 板级，复核 ≤60 min）
**状态**：待开始
**派发条件**：无（用户 2026-12-14：可与 007/009 并行）

## 背景

- **并行口径（用户 2026-12-14）**：与 `m22-testcases-007`、`009` 并行；板级共用 `fire`，靠 `.dadao/board.lock` 串行，不得绕过 `Board` 锁。

按 M22「逐个 cfx」，cfx0/cfx2 是仅剩的 Vast monitor cfx（cfx61 跳过）。`cfx2 smon` 是 **S 模式 monitor**，也是 U 态（cfx0 umon）的前置：启动链 `hmon → smon → 应用`，smon 建首张页表、开 PTW 后交给 U。

现状：
- RTL 已实现（cfxha 2）：`cg0–cg3` supv 模式行、`cg4/5/6/8` 共享面、64 KiB smon SRAM（入口 `base+0x2000`、栈 16 KiB）、S 态向量、`cg15 rc3` 异步源掩码。
- `tdd/arch` 没有 `arch-smon-*` 专属用例（盘点 G3；只有进入路径间接覆盖）；`board_cfx_run` 目前只 hypv。
- `cfx4 ptw` 已验证（页表/TLB/PTWFAULT）；`cfx3 hmon` 已验证（hmon→power/应用）。

## 目标

1. **cfx2 对账**：按 `DADAO-12 §4.3` 与 `Kaiwu §1.1/§6.2`（smon 64 KiB SRAM、入口 `+0x2000`、栈、向量）核对 RTL 寄存器面/模式行/共享面。
2. **RTL 用例**：新增 `arch-smon-*`（寄存器面/模式行/共享面/向量），登记 `tdd/arch.yaml` 与 `rtl-coverage.yaml`；`run_arch --cfx 2 --platforms qemu,chipyard` 逐槽一致。
3. **板级 S 态进入链**：在 `tdd/unit/host/board_cfx_run.py` 加 smon case：
   - 从 hmon 进入 smon（`trap cfx_smon`/`escape` 路径，按 `sdd/spec/Kaiwu §6.2`）；
   - smon 建页表、写 PTBR、`ptw_enable=1`（复用 cfx4 的页表播种/DMA）；
   - 在 S 态访问 smon 寄存器面/向量/共享面；
   - 签名与仿真逐字节（或关系判据）。
4. **可达 FAIL ≥2 路**：① smon 入口/SRAM 布局错 ⇒ 红；② 模式行/共享面寄存器语义错 ⇒ 红；`cp`+md5 还原后绿。
5. **注册表回归**：power/hmon/time/hart/ddr/ptw 回归 PASS；`--list`/`--selftest` 覆盖。

## 验收（逐条贴真实 rc/输出）

1. RTL：`run_arch --cfx 2 --platforms qemu,chipyard` rc=0；`arch-smon-*` 两平台签名逐字节；关键槽（模式行/共享面/向量）贴值。
2. 板上：`tdd/unit/host/board_cfx_run.py --case arch-smon-*`（新 attempt）rc=0；贴 `PROGRAM OK`、`EXITBLOCK`、S 态签名；hmon→smon 进入/返回 trace。
3. 注册表回归与 `--list`/`--selftest`。
4. 可达 FAIL ≥2 路（见目标 4）；注入/还原 `cp`+md5。
5. 门控：`check-arch-self-test`、`check-tests-index`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0；`check-patch-tree` 分支落后/基线红按主树 master 对照说明。
6. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-testcases-008`；补丁只 `make_patch`。
- 板级按 `Process-07 §5d`：`fire:~/fpga/m22-testcases-008-<n>-<日期>/`、最小载荷、`--max-reburn` ≤3；烧录/JTAG 可远程自动，上下电/拔插/复位须用户确认。
- 不改 spec/ADR；不依赖 `+loadmem`（板上 DMA/核 store 播种页表）。
- 完成区不写具体运行期路径。

## 待裁定

- 板级 S 态进入用「hmon 固件 `trap cfx_smon`」还是「hmon 内直接 `escape`/jump」；默认按 `sdd/spec/Kaiwu §6.2` 的 power→hmon→smon 路径。
- S 态探针的入口/结果槽（smon SRAM `+0x2000`、`EXIT_BLOCK`/签名区）；若与现有 hmon 探针冲突，先写待裁定。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
