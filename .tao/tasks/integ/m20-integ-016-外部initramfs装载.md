# m20-integ-016: 外部 initramfs（ramfs）装载（QEMU/gem5 外部 cpio + 内核 initrd 注册 + suite/K6 接线）

**模块**：integ
**项目里程碑**：M20
**依赖**：无（`spec/Kaiwu §5` 已冻结 `initramfs_base`/`initramfs_size` 装载口径，本任务不改 spec）
**可并行分片**：按组件（qemu / gem5 / kernel 三引擎实现面文件不相交、可并行）；suite/K6 接线与端到端验收须待三引擎实现后串行收口
**预估**：1–1.5 天（三引擎 + 内核 + suite/K6 接线 + 端到端/注入验收，跨组件）
**档位**：大改（复核 ≤60 min；三引擎同语义 + 内核 initrd 注册 + suite 接线 + 注入反例）
**状态**：待开始
**执行环境**：本地（组件补丁在私有树 apply/导出/构建，共享树只读；端到端多平台冒烟按需派节点）

## 背景（用户 2026-12-04 裁定）

**停止「单一大 initramfs + cmdline 切片」方案**（每 shard 重链 vmlinux，没意义）；改为实现**外部 initramfs（ramfs）装载**：每个 qemu 用独立 cpio、共享同一内核，彻底去掉「每 shard 重链 vmlinux」。

`spec/Kaiwu §5`（`spec/Kaiwu-测试机运行环境.md`）已定义装载口径（本任务只做实现面，不改 spec、不升版本号）：

- 内核窗口 `[2 TiB, 3 TiB)`，窗口内 `VA = PA + 2 TiB`；initramfs 区 = VA `[0x0200_0400_0000, 0x0200_0800_0000)`（64 MiB）。
- **`INITRAMFS-BASE`**：装入 VA `0x0200_0400_0000`（= `initramfs_base`；PA = `0x400_0000`）。
- **`INITRAMFS-LIMIT`**：长度 ≤ 64 MiB；实际字节数写入 boot info `initramfs_size`（`0` ⇒ 无 initramfs）。
- **`FAIL-HOST`**：initramfs 超限 ⇒ loader 非零退出；不得静默降级/截断/改址装载。
- boot info 结构（VA `0x0200_0001_0000`，`size=0x60`，大端）：`+0x28` = `initramfs_base`、`+0x30` = `initramfs_size`。

## 现状（已核，逐条溯源）

1. **QEMU**：`hw/riscv/boot.c` 有 `riscv_load_initrd()`（`.work/source/qemu/hw/riscv/boot.c:223`），但它走 fdt `/chosen/linux,initrd-*`，**不适用 DADAO**；`dadao-machine.c`（`components/qemu/patches/hw/dadao/dadao-machine.c.patch`）的 `dadao_k0_write_boot_info()` 硬写 `initramfs_size=0`（`bi+0x30`），未读 `machine->initrd_filename`（`-initrd` 无效，boot info size 恒 0）。VA→PA 已有 `dadao_k0_pa()`、基址常量 `DADAO_K0_INITRAMFS_BASE_VA`。
2. **gem5**：`RiscvFsWorkload` 有 `initrd_filename/initrd_addr`，但 `DadaoFsWorkload`（`components/gem5/patches/src/arch/dadao/{DadaoFsWorkload.py,fs_workload.hh,fs_workload.cc}.patch`）**没有** initrd 参数；`fs_workload.cc` 的 `writeBootInfo()` 硬写 `initramfs_size=0`（`putBe64(bi+0x30, 0)`），PA 侧写回 = `p_ram_base + (VA - kBootWindowVa)`。
3. **kernel**：`arch/dadao/kernel/setup.c` 只打印 `initramfs_base/size`（`dadao_report_boot_info`），**未注册** `initrd_start/initrd_end`；现依赖 `CONFIG_INITRAMFS_SOURCE` 内嵌（`CONFIG_BLK_DEV_INITRD=y` 已开，`components/linux/patches/arch/dadao/configs/defconfig.patch`）。通用 `init/initramfs.c` 的 `do_populate_rootfs()`：先解包内嵌（`__initramfs_start`），再在 `initrd_start != 0` 且 `!CONFIG_INITRAMFS_FORCE` 时解包外部 initrd（外部文件**同名覆盖**内嵌）；`initrd_start/initrd_end` 为 `unsigned long`（VA），extern 于 `include/linux/initrd.h`。
4. **suite/K6**：`tools/linux/suite/run_suite.py` 的 `build_kernel()` 用 `CONFIG_INITRAMFS_SOURCE` 指向 suite cpio、`restore_default_initramfs()` 回 K6 镜像（**换 cpio 即重链 vmlinux**）；`tools/linux/make_initramfs.py` 产 `initramfs.cpio`（K6 默认镜像）。启动点：`run_suite.py` 的 QEMU `-M kaiwu-vast -kernel <vmlinux>`（约 L205）、`tools/linux/boot_busybox.py`（约 L214）。

## 范围

① **QEMU `dadao-machine`**（`components/qemu/patches/hw/dadao/dadao-machine.c.patch`）：
   - 接受 `-initrd <file>`（标准 `machine->initrd_filename`，无需新参数面）；
   - 校验大小 ≤ 64 MiB（**fail-closed**：超限 ⇒ `error_report` + 非零退出，不得截断/改址），按 `dadao_k0_pa(DADAO_K0_INITRAMFS_BASE_VA)`（= PA `0x400_0000`）装入 cpio 原始字节；
   - 把实际字节数写入 boot info `initramfs_size`（`bi+0x30`）；未提供 `-initrd` ⇒ `initramfs_size=0`（保持现有内嵌 fallback 行为）。
   - `dadao_k0_write_boot_info()` 需拿到 `MachineState`（或新增 initramfs 装载步骤），不得破坏既有 `FAIL-HOST` 校验链。

② **gem5 `DadaoFsWorkload`**（`DadaoFsWorkload.py` + `fs_workload.hh` + `fs_workload.cc`）：
   - 新增 `initrd` 参数（文件路径 + 可选 `initrd_base`，默认 VA `0x0200_0400_0000`），仿 `RiscvFsWorkload` 的 `initrd_filename/initrd_addr` 命名；
   - 装载到 `p_ram_base + (initrd_base - kBootWindowVa)`（= PA `0x400_0000`），校验 ≤ 64 MiB（fail-closed），`writeBootInfo()` 写真实字节数到 `+0x30`；无参数 ⇒ 行为不变（size=0）。
   - `fs.py`（`components/gem5/patches/configs/dadao/fs.py.patch`）加对应接线，使 `--initrd <file>` 可传。

③ **kernel**（`components/linux/patches/arch/dadao/kernel/setup.c.patch`，或等价 arch 文件）：
   - 解析 boot info 后，当 `boot_info.initramfs_size > 0` 时，把 `initrd_start = boot_info.initramfs_base`、`initrd_end = initrd_start + initramfs_size`（VA；内核窗口 `VA = PA + 2 TiB`，loader 已按此映射写 PA，内核以 VA 直接读）注册为通用 initrd，使 `CONFIG_BLK_DEV_INITRD` 的 `do_populate_rootfs()` 解包生效；
   - 内嵌 `CONFIG_INITRAMFS_SOURCE` **保留为 fallback**：`initramfs_size=0` ⇒ 只走内嵌路径（现行为不变）。
   - **优先级要写明并测**：`do_populate_rootfs()` 先解包内嵌、再解包外部（外部同名覆盖内嵌）；`CONFIG_INITRAMFS_FORCE` 置位则跳过外部。本任务须实测并记录「内嵌 + 外部同时存在」时的实际优先级（预期：外部覆盖内嵌），并把该口径写进完成区/契约说明。

④ **suite/K6 接线**（`tools/linux/suite/run_suite.py` + `tools/linux/make_initramfs.py` + `tools/linux/boot_busybox.py`）：
   - 支持「外部 cpio」模式：内核**只链一次**（内嵌 fallback 镜像），运行期按 shard 传不同 cpio（QEMU `-initrd`、gem5 `--initrd`），不再按 cpio 改 `CONFIG_INITRAMFS_SOURCE` 重链；
   - K6 与 suite **各至少一条**用外部 initrd 的端到端用例（复用现有 `initramfs.cpio` 产物即可，不必新增镜像内容）；
   - **不改契约语义、不升版本号**（spec 已定义；`make_initramfs.py` 的镜像布局/确定性约定不动，仅新增「导出/复用为外部 cpio」入口）。

⑤ **验收（详见下节）**：同一 cpio 内嵌 vs 外部装载 → K6/suite 的 verdict 与关键输出一致；换 cpio 时**内核不重链**（给构建时间对比）；未提供 initrd ⇒ 旧行为不变；注入（size 写错/越界/超 64 MiB）⇒ 明确失败（fail-closed）；证据 `run.sh`。

## 验收

1. **内嵌 vs 外部等价**：同一 cpio，走内嵌 `CONFIG_INITRAMFS_SOURCE` 与走外部 `-initrd`/`--initrd`，K6 与 suite 端到端 verdict（退出码 / 关键 console 输出 / 签名）一致（逐项对齐，不得「大致相同」）。
2. **内核不重链**：换不同 cpio 时，给出「同内核二进制 + 换外部 cpio」vs「旧方案改 `CONFIG_INITRAMFS_SOURCE` 重链」的构建耗时对比（`vmlinux` mtime / sha 不变，仅装载介质变化）。
3. **无 initrd 旧行为不变**：不传 `-initrd`/`--initrd` ⇒ `initramfs_size=0`，走内嵌 fallback，与改前基线输出一致（diff 逐行相同）。
4. **注入反例（fail-closed）**：① boot info `initramfs_size` 写错（如减 1 / 越界到 `base+64 MiB` 之外）② cpio > 64 MiB ③ cpio 装入越界 ⇒ loader/内核**明确失败**（非零退出 + 明确报错，不得静默降级/截断/崩溃后继续）。给「注入 → FAIL → `cp`+md5 还原 → 回绿」真实输出。
5. **门控 rc=0**：`check-patch-tree`（私有树 **0 problem**，qemu/gem5/linux 三组件段）、`check-k6`（或 suite 代表集）rc=0，贴真实输出 + 退出码。
6. **优先级实测**：内嵌 + 外部同时存在时，实测并记录解包优先级（预期外部覆盖内嵌）；`CONFIG_INITRAMFS_FORCE` 置位时外部被跳过。
7. **证据 = 运行期证据目录内固定名 `run.sh`**：包含上述等价/不重链/无 initrd/注入/门控/优先级各步；日志命名 `<TASK-ID>-<purpose>.log`（如 `m20-integ-016-embedded-vs-external.log`）。

## 约束

- **跨组件（qemu/gem5/linux 三引擎）**：改 `components/**` 补丁在私有树 apply/导出/构建（`tools/infra/private_source.sh`），共享树只读；每个引擎改动导出补丁后 `check-patch-tree` 该组件段 0 problem。
- **独立 worktree（分支 `m20-integ-016`）、不提交 git**（由 architect 收尾显式 staging 提交）；还原一律 `cp`+md5（还原后重建，禁假绿）；禁 `git checkout/restore/stash`、禁 `pkill -f`。
- **不改 spec、不改契约语义、不升版本号**（`spec/Kaiwu §5` 已定义；`make_initramfs.py` 镜像布局/确定性约定不动）。
- 完成区 ≤30 行、审阅记录每轮 ≤40 行；任务书无运行期路径；证据脚本固定「运行期证据目录内的 `run.sh`」。
- 术语红线：`bank` 仍指寄存器组（禁「银行」）；initramfs 区按 spec 称「initramfs 区 / `initramfs_base`」，不新造术语。

## 说明（边界）

1. **外部 initrd 解包后的内存处置需核实 spec 一致性**：通用 `do_populate_rootfs()` 解包后默认 `free_initrd_mem(initrd_start, initrd_end)` 释放 initrd 区；但 `spec/Kaiwu §6.3` 明确「启动保留区与 initramfs 区在内核接管后**须保留**，不得被页分配器回收或复用」。实现须核实 DADAO arch 的 `free_initrd_mem` 实现 / memblock 预留口径，确保解包后 initramfs 区不被回收（或确认该 spec 表述针对装载阶段、解包后释放不冲突——**若存在语义冲突，停下问用户，不得自行裁决**）。
2. **VA vs PA**：boot info 的 `initramfs_base` 是 **VA**（`addr[41:0]`）；loader 写内存用 PA（`VA − 2 TiB`）。内核注册 `initrd_start/end` 用 **VA**（内核 PTW 已开、窗口映射 `VA = PA + 2 TiB`）。qemu 用 `dadao_k0_pa()`、gem5 用 `p_ram_base + (VA - kBootWindowVa)` 换算，不得混用。
3. **`-initrd` 是 QEMU 标准选项**：直接读 `machine->initrd_filename` 即可，无需新增自定义参数面（与 `-kernel` 对称）。
4. **内嵌 fallback 保留**：本次不删 `CONFIG_INITRAMFS_SOURCE` 路径，仅新增「外部 initrd」为装载的第二来源；`initramfs_size=0` 时行为与改前逐字节一致。
5. **优先级口径落在哪**：外部 initrd 覆盖内嵌的实测结论，若属「结论固化/跨模块口径」，按 `AGENTS.md §5` ADR 判据提醒主会话是否立 ADR；否则写入任务书完成区即可，不擅自新建文档。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
