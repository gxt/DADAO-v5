# 项目里程碑

> **项目里程碑 = M23**（M23 台账的唯一断言；`check-milestones-fresh` 按本断言把任务号路由到本页）

> **本页只维护 M23 任务台账**：历史任务见 `.tao/archive/`；当前讨论/规划见 `.tao/knowledge/discussing.md`。

> **归档授权（用户 2026-12-17）**：M23 所有任务完成后、如无新问题，由主会话按 `sdd/process/Process-04` 直接归档（M22 先例；不另立归档任务）。

> **M23 定位（用户 2026-12-08 裁定）**：**userland（用户态软件包与镜像）**。
> ① **组装层**：仓根 `userland/` 管「把一组组件组装成可启动镜像」——包选择、FHS 布局、init 形态、打包脚本、镜像配方与 manifest；只**引用** `hdl/<c>` 产物，**不复制补丁**。
> ② **两个产物**：**minifs**（ramfs/initramfs，常驻内存，验「核与 ISA 对不对」；Tiny/Vast 均可用）与 **rootfs**（块设备镜像，验「真实程序能不能跑」；仅 Vast）。
> ③ **构建方式**：rootfs 用 **Buildroot**（external toolchain = 本仓 clang + musl sysroot；新增 DADAO 大端 arch）；minifs 沿用现有确定性脚本。
> ④ **rootfs 形态**：**只读 erofs + tmpfs overlay**（掉电安全、无需 fsck；`/tmp`、`/var` 在 overlay 上）。
> ⑤ **载体方向**：QEMU/gem5 **user 模式（linux-user / SE）直接挂载宿主目录**；**Vast 块设备走 SD 卡 + `cfx_blk`**（块设备层，名称已定；**编号 / 寄存器 / 命令语义 / 数据通路均未定**），与 FPGA 对齐；**不采用 virtio**。
> **已定边界（用户 2026-12-08）**：
> - minifs **迁移到 `userland/images/minifs`**，**不新增向量**、保留 4 MiB 上限，`check-linux-k6` 改指向后仍绿。
> - 首个真实负载 = **可自由再分发**（coremark / embench / 自建 C/C++）；SPEC CPU2017 源不可再分发，后置。
> - rootfs 首期只在 **QEMU/gem5**（user 模式 + Vast）验证；**FPGA SD 物理通道不在本册**。
> **`cfx_blk` 已定口径（用户 2026-12-08 逐条裁定）**：
> - 编号 `cfxha = 33`；块设备层（SD 协议在设备侧，QEMU/gem5/FPGA 各自实现）。
> - 扇区大小**由 INFO 上报、可配置**；INFO 返回扇区大小 + 总扇区数 + flags（只读/可移除/写保护）+ 单次最大传输扇区数。
> - 命令集首期 = `INFO / READ / WRITE / FLUSH`，单请求、无队列。
> - **自带 DMA**（改 `sdd/spec/DADAO-12 §4.8` 的「不设 per-cfx DMA」）；DMA 地址 56 位 PA、8 字节对齐，长度 = 扇区数 × 扇区大小。
> - 完成通知 = 状态位（BUSY/DONE/ERROR）+ `cg16` 中断（mask/pending/ack，异步进 `cfx_hart`），与 `cfx_pmem` 同构。
> - 错误 = `ERROR` + `ERR_CODE` **单寄存器双位段**（bit0–7 请求错误 one-hot、bit8–15 介质错误 one-hot）。
> - `cg8 rc0 = exist`；`version` 用 `cg7` 通用寄存器，不另设。
> - 版本号：`DADAO-12` 与 `DADAO-22`（SBI）同升 **0.8.5-rc**（用户 2026-12-08 认可）。
> - **Tiny `escape` 到未实现 cfx ⇒ `ILLI`**（按 `Kaiwu §3/§4.4`，用户 2026-12-09 裁定）；Vast 未实现 cfx 仍 `CFXESC`；`DADAO-12 §5.4` 补测试机例外注记（`m23-spec-002`）。
> - 寄存器布局 = **`cg8`（INFO/几何：exist、扇区大小、总扇区数、flags、最大传输）+ `cg15`（命令/DMA：LBA、扇区数、DMA 地址、命令+START、status/err）+ `cg16`（中断 mask/pending/ack）**，与 `cfx_pmem` 同构。
> - INFO 结果 = **固定字段寄存器**（INFO START 后设备把 4 个值装入 `cg8` 的固定 rc，CPU 直接读）。
> - `FLUSH` = **介质 flush**（之前的写落介质后 DONE；无写缓存可立即 DONE）。
> - LBA = **64 位**（`cg15` 两个 rc：lo/hi）。
> **已定**：Buildroot = 2025.02.20 LTS（GitLab，`ADR-0071` D1），busybox/Buildroot 补丁树落 `userland/`（busybox 已迁 `userland/busybox`）；rootfs = 只读 erofs + tmpfs overlay（`/tmp`、`/var` 在 overlay 上），`/init` 为纯脚本（boot initramfs 在新根完成挂载后校验并 `exec /bin/sh`）；内核配置集含 `CONFIG_DADAO_BLK`、`CONFIG_EROFS_FS`、`CONFIG_OVERLAY_FS`、`CONFIG_TMPFS`；`cfx_blk` 寄存器/命令语义已定稿（`DADAO-12` 0.8.5-rc，`m23-spec-001`）。
> **前置**：M22 Linux 启动级（minifs 启动到 shell）；musl/busybox 组件已跑通；QEMU `kaiwu-vast` / gem5 FS 可用。

本页分三张**任务表**，**表位置 = 任务状态**（不另设状态列）：

| 表 | 收录 | 列 |
| --- | --- | --- |
| 待开始（未开工） | 尚未派单的 `待开始` | `编号` / `预估时间` / `一句改动` |
| 进行中（已派单） | 已派单未合并：`待开始`（实现中）、`待验收`、`待返工` | `编号` / `派单时间` / `开始时间` / `预估时间` / `一句改动` |
| 已验证 | `已验证` | `编号` / `完成时间` / `开始时间` / `实际运行时间` / `一句改动` |

## 待开始（未开工）

| 编号 | 预估时间 | 一句改动 |
| --- | --- | --- |

## 进行中（已派单：待开始 / 待验收 / 待返工）

| 编号 | 派单时间 | 开始时间 | 预估时间 | 一句改动 |
| --- | --- | --- | --- | --- |
| m23-hdl-005 | 2026-12-17 22:39 | 2026-12-17 22:39 | 2–4 h | 重导出 chipyard 补丁 3 处 tools/host 注释 |

## 已验证

| 编号 | 完成时间 | 开始时间 | 实际运行时间 | 一句改动 |
| --- | --- | --- | --- | --- |
| m23-sdd-005 | 2026-12-17 23:14 | 2026-12-17 22:39 | 35 min | 修复 check_contract_spec_facts --self-test 18/19（19/19） |
| m23-tdd-005 | 2026-12-17 23:08 | 2026-12-17 22:20 | 48 min | 按当前树刷新 cfx 覆盖矩阵语义（67/3/2） |
| m23-infra-006 | 2026-12-17 22:59 | 2026-12-17 22:39 | 20 min | 清理 check_dead_refs 9 缺失 + M23 台账旧口径 |
| m23-sdd-004 | 2026-12-17 22:39 | 2026-12-17 21:27 | 1 h 12 min | 余下 infra 迁入 sdd/flow，去掉顶层 tools/（59 rename） |
| m23-sdd-003 | 2026-12-17 20:12 | 2026-12-17 18:03 | 2 h 9 min | 规范/契约域检查迁入 sdd/tools（8 文件） |
| m23-tdd-004 | 2026-12-17 17:59 | 2026-12-17 17:30 | 29 min | 测试域检查迁入 tdd/tools（3 脚本 + 8 待派任务书路径） |
| m23-hdl-004 | 2026-12-17 10:28 | 2026-12-17 09:42 | 46 min | 修复 hdl/fesvr/apply.sh 的 manifest commit 解析 |
| m23-hdl-003 | 2026-12-17 09:42 | 2026-12-17 09:04 | 38 min | 重导出 3 份补丁 4 行旧 fpga/ 注释（changelog 追加） |
| m23-userland-010 | 2026-12-15 12:50 | 2026-12-15 11:32 | 1 h 18 min | busybox 交互式 shell：行编辑 + 补全 + 作业控制（pty 门控 28/28） |
| m23-kernel-003 | 2026-12-15 11:12 | 2026-12-15 10:21 | 51 min | semihost 控制台 termios + 作业控制（K5/K6 回归） |
| m23-tdd-003 | 2026-12-13 21:27 | 2026-12-13 20:54 | 33 min | 更新 cfx 覆盖矩阵里的旧路径 |
| m23-tdd-002 | 2026-12-13 16:35 | 2026-12-13 16:10 | 25 min | 修复 ee-system/system_lib 的 build_musl 旧导入 |
| m23-kernel-002 | 2026-12-13 16:29 | 2026-12-13 16:02 | 27 min | 修复 build_musl 导入失效（kernel 两处） |
| m23-hdl-002 | 2026-12-13 16:04 | 2026-12-13 15:25 | 39 min | tools/host → hdl/host（9 rename） |
| m23-tdd-001 | 2026-12-13 15:22 | 2026-12-13 13:56 | 1 h 26 min | tests→tdd；测试脚本并入 tdd/tools（707 rename） |
| m23-infra-005 | 2026-12-13 13:46 | 2026-12-13 11:23 | 2 h 23 min | .tao/tasks 按里程碑 M21–M24 分子目录 |
| m23-sdd-001 | 2026-12-13 12:42 | 2026-12-13 11:29 | 1 h 13 min | 建立 sdd/（spec/data/contracts/tools/process） |
| m23-hdl-001 | 2026-12-13 10:50 | 2026-12-13 09:54 | 56 min | components→hdl；chipyard 工具；fpga→board-genesys2/fesvr |
| m23-sim-002 | 2026-12-13 09:03 | 2026-12-13 08:14 | 49 min | gem5 SE 引擎适配迁入 sim/（reviewer Accepted） |
| m23-sim-001 | 2026-12-12 10:19 | 2026-12-12 09:36 | 43 min | 建立 sim/ 并迁移 QEMU/gem5（245 rename） |
| m23-toolchain-001 | 2026-12-11 22:45 | 2026-12-11 21:45 | 1 h | 建立 toolchain/ 并迁移 LLVM/musl/picolibc（875 项） |
| m23-kernel-001 | 2026-12-11 22:16 | 2026-12-11 21:09 | 1 h 7 min | 建立 kernel/ 并迁移 Linux/LTP 代码、测试与脚本 |
| m23-firmware-001 | 2026-12-11 20:28 | 2026-12-11 20:00 | 28 min | 建立 firmware/ 并迁移 BootROM 代码与构建脚本 |
| m23-userland-009 | 2026-12-11 15:55 | 2026-12-11 14:58 | 57 min | 目录归属迁移：build.py 与 userland/tests/ |
| m23-llvm-007 | 2026-12-11 14:07 | 2026-12-11 13:47 | 20 min | 重生成 ISA 覆盖矩阵（006 行号位移 +22） |
| m23-llvm-006 | 2026-12-11 13:39 | 2026-12-11 12:21 | 1 h 18 min | DADAO BlockAddress PIC 修复（PIE 本地 label 走 GOT） |
| m23-userland-008 | 2026-12-11 13:09 | 2026-12-11 11:57 | 1 h 12 min | 镜像瘦身 71→30 MB（拆 coremark-pro perl 依赖） |
| m23-userland-007 | 2026-12-11 09:35 | 2026-12-11 07:48 | 1 h 47 min | 撤掉 -fno-builtin-log* workaround（series 16） |
| m23-llvm-005 | 2026-12-11 07:41 | 2026-12-11 07:16 | 25 min | DADAO 后端补 LOG10/LOG2 f128 libcall |
| m23-userland-004 | 2026-12-11 06:58 | 2026-12-10 22:54 | 8 h 4 min | 工具集+基准入 rootfs（可复现、镜像 71 MB） |
| m23-llvm-004 | 2026-12-11 03:49 | 2026-12-11 03:16 | 33 min | DADAO 后端补 LOG10_F32 libcall |
| m23-llvm-003 | 2026-12-11 03:04 | 2026-12-11 00:39 | 2 h 25 min | 复现/定位/修复 lld DADAO scanTLSSlot 并发堆损坏 |
| m23-userland-006 | 2026-12-11 00:32 | 2026-12-10 22:54 | 1 h 38 min | 镜像产物落 .dadao/images（构建树留运行期目录） |
| m23-testcases-006 | 2026-12-11 00:27 | 2026-12-11 00:17 | 10 min | lit MC 期望值对齐 DADAO 机器名与 cfx_blk 别名 |
| m23-llvm-002 | 2026-12-11 00:09 | 2026-12-10 23:33 | 36 min | DADAO 后端补 LOG2_F32/F64 libcall（含 lit 用例） |
| m23-userland-005 | 2026-12-10 23:20 | 2026-12-10 21:26 | 1 h 54 min | perl/python3 交叉编译可行（4 补丁，未进主线 defconfig） |
| m23-gem5-003 | 2026-12-10 21:48 | 2026-12-10 20:09 | 1 h 39 min | 归因：非 gem5 缺陷（内核 fork_stack 误标脏，无补丁） |
| m23-llvm-001 | 2026-12-10 21:22 | 2026-12-10 20:47 | 35 min | llvm-readelf 显式显示名 DADAO + Buildroot 同步 |
| m23-linux-002 | 2026-12-10 19:36 | 2026-12-10 15:45 | 3 h 51 min | switch_root 后 PID1 exec 新镜像 PTWFAULT（内核） |
| m23-integ-001 | 2026-12-10 17:16 | 2026-12-10 13:18 | 3 h 58 min | user 直挂 + Vast SD 启动 rootfs 端到端（同一产物） |
| m23-userland-003 | 2026-12-10 15:45 | 2026-12-10 13:44 | 2 h 1 min | erofs 只读镜像 + /init + tmpfs overlay + SD 原始布局 |
| m23-testcases-005 | 2026-12-10 15:32 | 2026-12-10 15:05 | 27 min | 恢复 hmon_k0_vast.S 的 cfx_blk 权限 + 永久门控 |
| m23-userland-002 | 2026-12-10 13:18 | 2026-12-10 11:36 | 1 h 42 min | Buildroot 外部树/外部工具链/最小 rootfs（busybox+动态 musl+负载） |
| m23-infra-004 | 2026-12-10 11:00 | 2026-12-10 09:25 | 1 h 35 min | userland 迁移 busybox + Buildroot 锁/补丁树/fetch 接入 |
| m23-infra-003 | 2026-12-09 19:19 | 2026-12-09 18:59 | 20 min | profile-ranges 从并集收紧为逐文档一致（Kaiwu/contract-see 各自 vs 矩阵） |
| m23-spec-005 | 2026-12-09 18:52 | 2026-12-09 18:43 | 9 min | Kaiwu §3 补 cfx33（blk，无 SRAM 窗口）+ manifest sha |
| m23-infra-002 | 2026-12-09 18:39 | 2026-12-09 18:25 | 14 min | profile 实现范围门控：Kaiwu/contract-see ↔ 矩阵 applied 集合 |
| m23-testcases-004 | 2026-12-09 18:36 | 2026-12-09 18:28 | 8 min | cfx-coverage 快照定位：标注历史快照（基线 ebee64362） |
| m23-spec-004 | 2026-12-09 18:12 | 2026-12-09 17:45 | 27 min | Vast 的 cfx1/jmon 实现范围对齐（Kaiwu §3 + contract-see §3） |
| m23-linux-001 | 2026-12-09 17:43 | 2026-12-09 14:27 | 3 h 16 min | 内核 cfx_blk 块设备驱动：INFO/读写/错误/defconfig（QEMU+gem5 Vast） |
| m23-testcases-003 | 2026-12-09 16:22 | 2026-12-09 15:26 | 56 min | BootROM hmon_k0_vast.S 向 smon 开放 cfx_blk（内核驱动前置） |
| m23-qemu-002 | 2026-12-09 14:34 | 2026-12-09 14:07 | 27 min | integ049t 探针旧 cfx33 未实现对照改 cfx1（ISS-465 阻塞实跑） |
| m23-infra-001 | 2026-12-09 14:03 | 2026-12-09 13:42 | 21 min | A7 异步源门控补 BLK=33（contract-see 已列，门控未覆盖） |
| m23-testcases-002 | 2026-12-09 13:52 | 2026-12-09 13:41 | 11 min | cfx33 平台状态翻转：Vast implemented + cfx61 note 修正 |
| m23-spec-003 | 2026-12-09 13:39 | 2026-12-09 13:23 | 16 min | contract-see 补 cfx33 与 BLK 异步源；修 cfx61 旧 note；版本号不变 |
| m23-gem5-002 | 2026-12-09 13:09 | 2026-12-09 11:57 | 1 h 12 min | gem5 FS cfx_blk（Vast）：寄存器面/DMA/中断/探针，与 QEMU 同语义 |
| m23-qemu-001 | 2026-12-09 11:30 | 2026-12-09 09:46 | 1 h 44 min | QEMU cfx_blk（Vast）：INFO/READ/WRITE/FLUSH、DMA、cg16 中断、探针 |
| m23-spec-002 | 2026-12-09 11:30 | 2026-12-09 11:19 | 11 min | DADAO-12 §5.4 补测试机 escape 例外注记（Tiny 未实现 cfx ⇒ ILLI） |
| m23-gem5-001 | 2026-12-09 09:24 | 2026-12-09 08:48 | 36 min | gem5 生成物刷新：cfx_alloc.inc/decode-assertions 随 cfxha 33 分配重生成 |
| m23-testcases-001 | 2026-12-09 09:08 | 2026-12-09 08:51 | 17 min | cfx_blk 寄存器矩阵补行 + 覆盖检查（不新增 L1 门控） |
| m23-spec-001 | 2026-12-09 08:46 | 2026-12-09 07:08 | 1 h 38 min | cfx_blk（cfxha 33）契约与寄存器表：cg8/cg15/cg16、错误双位段、版本升 0.8.5-rc |
| m23-userland-001 | 2026-12-08 23:00 | 2026-12-08 22:27 | 33 min | userland/ 骨架 + minifs 迁移：脚本迁家、活引用改指向、镜像字节不变 |

## 本批说明

- **先只做一件**：`userland/` 骨架与 minifs 迁移（范围与验收都明确、不碰内核/spec）；其余任务等设备功能扩展与 Buildroot 口径逐个定下来再立。
- **顺序约束**：设备功能扩展的命名与语义 → 平台模型 → 内核驱动 → 端到端；Buildroot 组装与 user 模式验收可并行。
- **不在本册**：FPGA 侧 `cfx_blk`/SD 物理通道与板级验证（M22 2026-12-09 重定后范围不含 cfx 33，后续里程碑另定）；SPEC 源与许可（后置）。
