# M23 归档（Archive）

> **归档日期**：2026-12-17 ｜ **范围**：M23 里程碑（**2026-12-17 达成**）的全部任务书与相关记录
> **达成日口径**：该里程碑最后一个任务完成日 = 2026-12-17（`m23-hdl-005`，23:38）
> **归档判据**：任务书字段 `**项目里程碑**：M23` 且状态 ∈ {`已验证`,`里程碑`}（**63** 册 = firmware 1 / gem5 3 / hdl 5 / infra 6 / integ 1 / kernel 3 / linux 2 / llvm 7 / qemu 2 / sdd 4 / sim 2 / spec 5 / tdd 5 / testcases 6 / toolchain 1 / userland 10）；任务流水冻结 **63** 条；`MEMORY.md` 纯 M23 行 0 行（混合行摘录入 §4）；`issues-*.yaml` 中 `closed_in: M23` 共 **0** 条。
> **自归档说明**：本归档由主会话直接执行（用户 2026-12-17 授权），未立归档任务。
> **说明**：本目录是**历史归档**，不再活跃；权威摘要见 `m23-retrospective.md`，后续路线见 `.tao/knowledge/milestones-m24.md`。

## 1 任务清单（63 个，按模块）

| 模块 | 数量 |
| --- | --- |
| firmware | 1 |
| gem5 | 3 |
| hdl | 5 |
| infra | 6 |
| integ | 1 |
| kernel | 3 |
| linux | 2 |
| llvm | 7 |
| qemu | 2 |
| sdd | 4 |
| sim | 2 |
| spec | 5 |
| tdd | 5 |
| testcases | 6 |
| toolchain | 1 |
| userland | 10 |

> 任务书位于同目录下模块子目录（`git mv` 保留 `R` rename 历史）。

## 2 任务流水（冻结）

> **冻结日期**：2026-12-17。63 条「已验证」行按活台账 `.tao/knowledge/milestones-m23.md`「已验证」表**原值**搬入（倒序同活册）。

| 编号 | 状态 | 完成时间 | 开始时间 | 实际运行时间 | 一句改动 |
| --- | --- | --- | --- | --- | --- |
| m23-hdl-005 | 已验证 | 2026-12-17 23:38 | 2026-12-17 22:39 | 59 min | 重导出 chipyard 补丁 3 处 tools/host 注释 |
| m23-sdd-005 | 已验证 | 2026-12-17 23:14 | 2026-12-17 22:39 | 35 min | 修复 check_contract_spec_facts --self-test 18/19（19/19） |
| m23-tdd-005 | 已验证 | 2026-12-17 23:08 | 2026-12-17 22:20 | 48 min | 按当前树刷新 cfx 覆盖矩阵语义（67/3/2） |
| m23-infra-006 | 已验证 | 2026-12-17 22:59 | 2026-12-17 22:39 | 20 min | 清理 check_dead_refs 9 缺失 + M23 台账旧口径 |
| m23-sdd-004 | 已验证 | 2026-12-17 22:39 | 2026-12-17 21:33 | 1 h 6 min | 余下 infra 迁入 sdd/flow，去掉顶层 tools/（59 rename） |
| m23-sdd-003 | 已验证 | 2026-12-17 20:12 | 2026-12-17 18:03 | 2 h 9 min | 规范/契约域检查迁入 sdd/tools（8 文件） |
| m23-tdd-004 | 已验证 | 2026-12-17 17:59 | 2026-12-17 17:30 | 29 min | 测试域检查迁入 tdd/tools（3 脚本 + 8 待派任务书路径） |
| m23-hdl-004 | 已验证 | 2026-12-17 10:28 | 2026-12-17 09:42 | 46 min | 修复 hdl/fesvr/apply.sh 的 manifest commit 解析 |
| m23-hdl-003 | 已验证 | 2026-12-17 09:42 | 2026-12-17 09:06 | 36 min | 重导出 3 份补丁 4 行旧 fpga/ 注释（changelog 追加） |
| m23-userland-010 | 已验证 | 2026-12-15 12:50 | 2026-12-15 11:32 | 1 h 18 min | busybox 交互式 shell：行编辑 + 补全 + 作业控制（pty 门控 28/28） |
| m23-kernel-003 | 已验证 | 2026-12-15 11:12 | 2026-12-15 10:21 | 51 min | semihost 控制台 termios + 作业控制（K5/K6 回归） |
| m23-tdd-003 | 已验证 | 2026-12-13 21:27 | 2026-12-13 20:54 | 33 min | 更新 cfx 覆盖矩阵里的旧路径 |
| m23-tdd-002 | 已验证 | 2026-12-13 16:35 | 2026-12-13 16:10 | 25 min | 修复 ee-system/system_lib 的 build_musl 旧导入 |
| m23-kernel-002 | 已验证 | 2026-12-13 16:29 | 2026-12-13 16:02 | 27 min | 修复 build_musl 导入失效（kernel 两处） |
| m23-hdl-002 | 已验证 | 2026-12-13 16:04 | 2026-12-13 15:25 | 39 min | tools/host → hdl/host（9 rename） |
| m23-tdd-001 | 已验证 | 2026-12-13 15:22 | 2026-12-13 13:56 | 1 h 26 min | tests→tdd；测试脚本并入 tdd/tools（707 rename） |
| m23-infra-005 | 已验证 | 2026-12-13 13:46 | 2026-12-13 13:05 | 41 min | .tao/tasks 按里程碑 M21–M24 分子目录 |
| m23-sdd-001 | 已验证 | 2026-12-13 12:42 | 2026-12-13 11:29 | 1 h 13 min | 建立 sdd/（spec/data/contracts/tools/process） |
| m23-hdl-001 | 已验证 | 2026-12-13 10:50 | 2026-12-13 09:54 | 56 min | components→hdl；chipyard 工具；fpga→board-genesys2/fesvr |
| m23-sim-002 | 已验证 | 2026-12-13 09:03 | 2026-12-13 08:14 | 49 min | gem5 SE 引擎适配迁入 sim/（reviewer Accepted） |
| m23-sim-001 | 已验证 | 2026-12-12 10:19 | 2026-12-12 09:36 | 43 min | 建立 sim/ 并迁移 QEMU/gem5（245 rename） |
| m23-toolchain-001 | 已验证 | 2026-12-11 22:45 | 2026-12-11 21:45 | 1 h | 建立 toolchain/ 并迁移 LLVM/musl/picolibc（875 项） |
| m23-kernel-001 | 已验证 | 2026-12-11 22:16 | 2026-12-11 21:09 | 1 h 7 min | 建立 kernel/ 并迁移 Linux/LTP 代码、测试与脚本 |
| m23-firmware-001 | 已验证 | 2026-12-11 20:28 | 2026-12-11 20:00 | 28 min | 建立 firmware/ 并迁移 BootROM 代码与构建脚本 |
| m23-userland-009 | 已验证 | 2026-12-11 15:55 | 2026-12-11 15:02 | 53 min | 目录归属迁移：build.py 与 userland/tests/ |
| m23-llvm-007 | 已验证 | 2026-12-11 14:07 | 2026-12-11 13:48 | 19 min | 重生成 ISA 覆盖矩阵（006 行号位移 +22） |
| m23-llvm-006 | 已验证 | 2026-12-11 13:39 | 2026-12-11 12:21 | 1 h 18 min | DADAO BlockAddress PIC 修复（PIE 本地 label 走 GOT） |
| m23-userland-008 | 已验证 | 2026-12-11 13:09 | 2026-12-11 11:57 | 1 h 12 min | 镜像瘦身 71→30 MB（拆 coremark-pro perl 依赖） |
| m23-userland-007 | 已验证 | 2026-12-11 09:35 | 2026-12-11 07:48 | 1 h 47 min | 撤掉 -fno-builtin-log* workaround（series 16） |
| m23-llvm-005 | 已验证 | 2026-12-11 07:41 | 2026-12-11 07:16 | 25 min | DADAO 后端补 LOG10/LOG2 f128 libcall |
| m23-userland-004 | 已验证 | 2026-12-11 06:58 | 2026-12-11 01:04 | 5 h 54 min | 工具集+基准入 rootfs（可复现、镜像 71 MB） |
| m23-llvm-004 | 已验证 | 2026-12-11 03:49 | 2026-12-11 03:16 | 33 min | DADAO 后端补 LOG10_F32 libcall |
| m23-llvm-003 | 已验证 | 2026-12-11 03:04 | 2026-12-11 00:39 | 2 h 25 min | 复现/定位/修复 lld DADAO scanTLSSlot 并发堆损坏 |
| m23-userland-006 | 已验证 | 2026-12-11 00:32 | 2026-12-10 22:54 | 1 h 38 min | 镜像产物落 .dadao/images（构建树留运行期目录） |
| m23-testcases-006 | 已验证 | 2026-12-11 00:27 | 2026-12-11 00:17 | 10 min | lit MC 期望值对齐 DADAO 机器名与 cfx_blk 别名 |
| m23-llvm-002 | 已验证 | 2026-12-11 00:09 | 2026-12-10 23:33 | 36 min | DADAO 后端补 LOG2_F32/F64 libcall（含 lit 用例） |
| m23-userland-005 | 已验证 | 2026-12-10 23:20 | 2026-12-10 21:26 | 1 h 54 min | perl/python3 交叉编译可行（4 补丁，未进主线 defconfig） |
| m23-gem5-003 | 已验证 | 2026-12-10 21:48 | 2026-12-10 20:09 | 1 h 39 min | 归因：非 gem5 缺陷（内核 fork_stack 误标脏，无补丁） |
| m23-llvm-001 | 已验证 | 2026-12-10 21:22 | 2026-12-10 20:47 | 35 min | llvm-readelf 显式显示名 DADAO + Buildroot 同步 |
| m23-linux-002 | 已验证 | 2026-12-10 19:36 | 2026-12-10 18:42 | 54 min | switch_root 后 PID1 exec 新镜像 PTWFAULT（内核） |
| m23-integ-001 | 已验证 | 2026-12-10 17:16 | 2026-12-10 15:50 | 1 h 26 min | user 直挂 + Vast SD 启动 rootfs 端到端（同一产物） |
| m23-userland-003 | 已验证 | 2026-12-10 15:45 | 2026-12-10 13:44 | 2 h 1 min | erofs 只读镜像 + /init + tmpfs overlay + SD 原始布局 |
| m23-testcases-005 | 已验证 | 2026-12-10 15:32 | 2026-12-10 15:10 | 22 min | 恢复 hmon_k0_vast.S 的 cfx_blk 权限 + 永久门控 |
| m23-userland-002 | 已验证 | 2026-12-10 13:18 | 2026-12-10 11:36 | 1 h 42 min | Buildroot 外部树/外部工具链/最小 rootfs（busybox+动态 musl+负载） |
| m23-infra-004 | 已验证 | 2026-12-10 11:00 | 2026-12-10 09:31 | 1 h 29 min | userland 迁移 busybox + Buildroot 锁/补丁树/fetch 接入 |
| m23-infra-003 | 已验证 | 2026-12-09 19:19 | 2026-12-09 19:00 | 19 min | profile-ranges 从并集收紧为逐文档一致（Kaiwu/contract-see 各自 vs 矩阵） |
| m23-spec-005 | 已验证 | 2026-12-09 18:52 | 2026-12-09 18:43 | 9 min | Kaiwu §3 补 cfx33（blk，无 SRAM 窗口）+ manifest sha |
| m23-infra-002 | 已验证 | 2026-12-09 18:39 | 2026-12-09 18:25 | 14 min | profile 实现范围门控：Kaiwu/contract-see ↔ 矩阵 applied 集合 |
| m23-testcases-004 | 已验证 | 2026-12-09 18:36 | 2026-12-09 18:28 | 8 min | cfx-coverage 快照定位：标注历史快照（基线 ebee64362） |
| m23-spec-004 | 已验证 | 2026-12-09 18:12 | 2026-12-09 17:53 | 19 min | Vast 的 cfx1/jmon 实现范围对齐（Kaiwu §3 + contract-see §3） |
| m23-linux-001 | 已验证 | 2026-12-09 17:43 | 2026-12-09 14:51 | 2 h 52 min | 内核 cfx_blk 块设备驱动：INFO/读写/错误/defconfig（QEMU+gem5 Vast） |
| m23-testcases-003 | 已验证 | 2026-12-09 16:22 | 2026-12-09 15:26 | 56 min | BootROM hmon_k0_vast.S 向 smon 开放 cfx_blk（内核驱动前置） |
| m23-qemu-002 | 已验证 | 2026-12-09 14:34 | 2026-12-09 14:07 | 27 min | integ049t 探针旧 cfx33 未实现对照改 cfx1（ISS-465 阻塞实跑） |
| m23-infra-001 | 已验证 | 2026-12-09 14:03 | 2026-12-09 13:43 | 20 min | A7 异步源门控补 BLK=33（contract-see 已列，门控未覆盖） |
| m23-testcases-002 | 已验证 | 2026-12-09 13:52 | 2026-12-09 13:41 | 11 min | cfx33 平台状态翻转：Vast implemented + cfx61 note 修正 |
| m23-spec-003 | 已验证 | 2026-12-09 13:39 | 2026-12-09 13:23 | 16 min | contract-see 补 cfx33 与 BLK 异步源；修 cfx61 旧 note；版本号不变 |
| m23-gem5-002 | 已验证 | 2026-12-09 13:09 | 2026-12-09 12:07 | 1 h 2 min | gem5 FS cfx_blk（Vast）：寄存器面/DMA/中断/探针，与 QEMU 同语义 |
| m23-qemu-001 | 已验证 | 2026-12-09 11:30 | 2026-12-09 10:01 | 1 h 29 min | QEMU cfx_blk（Vast）：INFO/READ/WRITE/FLUSH、DMA、cg16 中断、探针 |
| m23-spec-002 | 已验证 | 2026-12-09 11:30 | 2026-12-09 11:19 | 11 min | DADAO-12 §5.4 补测试机 escape 例外注记（Tiny 未实现 cfx ⇒ ILLI） |
| m23-gem5-001 | 已验证 | 2026-12-09 09:24 | 2026-12-09 08:51 | 33 min | gem5 生成物刷新：cfx_alloc.inc/decode-assertions 随 cfxha 33 分配重生成 |
| m23-testcases-001 | 已验证 | 2026-12-09 09:08 | 2026-12-09 08:52 | 16 min | cfx_blk 寄存器矩阵补行 + 覆盖检查（不新增 L1 门控） |
| m23-spec-001 | 已验证 | 2026-12-09 08:46 | 2026-12-09 07:08 | 1 h 38 min | cfx_blk（cfxha 33）契约与寄存器表：cg8/cg15/cg16、错误双位段、版本升 0.8.5-rc |
| m23-userland-001 | 已验证 | 2026-12-08 23:00 | 2026-12-08 22:27 | 33 min | userland/ 骨架 + minifs 迁移：脚本迁家、活引用改指向、镜像字节不变 |

## 3 终局证据

| 套件 | 结果 |
| --- | --- |
| 收尾门控 | 63 册 `已验证`；`make check`（L1）rc=0；`check-archive` rc=0；`check-patch-tree` 14 sets / 550 patches OK（`replay_source.sh chipyard` 后 `--source-state` OK）；`check-tests-index` 517 条（tdd 328 / toolchain 188 / sim 1）；`check-config-pins` 92 项；`check-dead_refs` 0 missing；`check-temp-dirs`/`check-private-dirs` PASS；`issues-*.yaml` 无 M23 活册（0 条 closed_in: M23） |
| 内核与交互 | `check-linux-k5` 133/133、`check-linux-k6` 90/90、`check-linux-k6-interactive` 28/28（busybox 行编辑/补全/历史 + `^C`/`^Z`/`jobs`/`fg`/`bg`/`kill %1`/`wait`）；semihost 控制台 termios + 作业控制（K5/K6 回归）+ 孤儿 pgrp 判定修复 |
| userland/镜像 | minifs 与 Buildroot rootfs（只读 erofs + tmpfs overlay）端到端；`userland/tests/check_userland.py` 与 `m23-integ-001` 同产物在 user 模式与 Vast SD 路径验证；busybox 交互式 shell 开关与 pty 门控（`check-linux-k6-interactive` 28/28） |
| 目录与基础设施 | `sdd/`（spec/data/contracts/tools/process/flow）、`tdd/`（tests→tdd + tdd/tools）、`hdl/`、`sim/`、`kernel/`、`toolchain/`、`firmware/`、`userland/` 归位；顶层 `tools/` 消除；`.tao/tasks/` 按里程碑 M21–M24 分目录；`m23-tdd-001` 707 rename、`m23-sdd-004` 59 rename |
| L2/L3 全量 | 归档前未重跑全量 L2/L3（各任务自带抽样/证据；K5/K6/交互门控按上表在合入时复跑）；按 M21/M22 先例如实记录 |

## 4 MEMORY 摘录（M23 时期）

| 项目 | 状态 |
| --- | --- |
| M23 定位 | userland（用户态软件包与镜像）：组装层 `userland/`；两产物 minifs（ramfs/initramfs）与 rootfs（Buildroot + 只读 erofs + tmpfs overlay）；user 模式直挂宿主目录；Vast 走 SD + `cfx_blk`（cfxha 33），FPGA SD 通道后置 |
| M23 收口 | 63 任务全部「已验证」；无 M23 issue 册（0 条 closed_in: M23）；`m23-tdd-005` 刷新 `tdd/arch/cfx-coverage` 矩阵语义为 `implemented 67 / missing 3 / n-a 2` |
| 交付里程碑 | `sdd/` 重建（spec/data/contracts/tools/process/flow）；测试树迁 `tdd/`；硬件/工具/内核/仿真/固件层目录归位（`hdl`/`sim`/`kernel`/`toolchain`/`firmware`/`userland`）；busybox 交互式 shell（行编辑/补全/作业控制）与 semihost 控制台 termios；Buildroot rootfs（erofs + overlay）与 minifs；`cfx_blk` 规范/QEMU/gem5/Linux 驱动 |
| 遗留/待裁 | `tdd/arch/cfx-coverage` 仍 missing 3 格（Vast cfx5 board、cfx61 tests-arch/board）；13 处注记性旧区间仅 `--strict-comments` 报（默认不判红）；跨里程碑待裁见 `.tao/knowledge/discussing.md` |

## 5 指针

- 里程碑定义/达成：`.tao/knowledge/milestones-m23.md`（已随归档删除；历史见本目录）
- 里程碑回顾：本目录 `m23-retrospective.md`
- 关闭 issue 快照：本目录 `issues-closed.md`（0 条）
- 遗留台账：`.tao/knowledge/discussing.md`（当前无活 `issues-*.yaml` 分册；M24 未决项见 discussing）
- 归档规范与门控：`sdd/process/Process-04-里程碑归档规范.md`、`sdd/flow/check_archive.py`
