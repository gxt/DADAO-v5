# m20-integ-016: 外部 initramfs（ramfs）装载（QEMU/gem5 外部 cpio + 内核 initrd 注册 + suite/K6 接线）

**模块**：integ
**项目里程碑**：M20
**依赖**：无（`spec/Kaiwu §5` 已冻结 `initramfs_base`/`initramfs_size` 装载口径，本任务不改 spec）
**可并行分片**：按组件（qemu / gem5 / kernel 三引擎实现面文件不相交、可并行）；suite/K6 接线与端到端验收须待三引擎实现后串行收口
**预估**：1–1.5 天（三引擎 + 内核 + suite/K6 接线 + 端到端/注入验收，跨组件）
**档位**：大改（复核 ≤60 min；三引擎同语义 + 内核 initrd 注册 + suite 接线 + 注入反例）
**状态**：已验证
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

**复核**：第 1 轮 Needs Revision（check-knowledge-refs）→ 第 2 轮 Accepted（2026-12-04；run.sh 45/0、FORCE 臂、私有源 486/0、k6 111/111）

**测试结果**：仓库根执行**运行期证据目录内的 `run.sh`** PASS（45 PASS / 0 FAIL，退出码 0）；逐项日志由脚本写入同一证据目录的 `log/`。私有树构建：qemu `build-qemu` rc=0、gem5 `build-gem5` rc=0、kernel `make_vmlinux` rc=0。
**修改文件**：`components/qemu/patches/hw/dadao/dadao-machine.c.patch`；`components/gem5/patches/{src/arch/dadao/DadaoFsWorkload.py,src/arch/dadao/fs_workload.hh,src/arch/dadao/fs_workload.cc,configs/dadao/fs.py}.patch`；`components/linux/patches/{arch/dadao/kernel/setup.c,arch/dadao/mm/init.c}.patch`；`tests/ee-vast/smon_k0_vast.S`（越界披露：bootrom 的 boot-info 校验必须放行新口径，否则外部 initrd 在 smon 即 0xC4 退出）；`tools/linux/boot_busybox.py`、`tools/linux/make_initramfs.py`、`tools/linux/suite/run_suite.py`；运行期证据：证据目录内的 `run.sh`（不入库）。
**验收结果**：
- 内嵌 vs 外部同 cpio：QEMU 与 gem5 的 C1 marker/rc=0 一致；suite `mm-map-fixed-noreplace` 外部与内嵌 verdict=PASS、rc=0、case output 逐字节相同。
- boot info `+0x30`：QEMU（`-S`+monitor `xp`）与 gem5（`--max-ticks 1 --dump-mem`）实测无 initrd=0、`-initrd c1`=2126408（=cpio 字节数）；base=`0x0200_0400_0000`（PA `0x400_0000`）。
- 换 cpio 不重链：suite external 两次不同 cpio → vmlinux sha256 相同（`63a2936c…`）且日志 `skipped rebuild`；embedded 换 cpio → sha 变化并重链（`8s` vs 外部 `6s`，vmlinux 不变）。
- 无 initrd 旧行为：两引擎 size=0、无 `Unpacking initramfs...`、内嵌 C1 正常启动 rc=0。
- 注入：loader size-1 → kernel `K1 bootinfo invalid … code=0xa` rc=10；>64 MiB → `INITRAMFS-LIMIT` rc=1；64 MiB 边界 loader 接受、kernel format gate rc=10；`cp`+md5 还原后回绿 rc=0。
- 优先级：内嵌 C1 + 外部 C2 实测外部覆盖内嵌（打印 C2）；`CONFIG_INITRAMFS_FORCE=y`（临时解除 `usr/Kconfig` 依赖后构建，`cp`+md5 还原）时外部被跳过、打印 C1、无 `Unpacking initramfs...`，rc=0。
- 门控：`check-patch-tree`（`DADAO_SOURCE_ROOT`=私有源）rc=0「12 patch set(s), 486 patches OK」；`check-knowledge-refs` rc=0（0 具体 `.work/**` 引用）；`check-linux-k6` rc=0（111/111）；`check_issues.py` rc=0（2 open/209 closed）；`tests/unit/linux/check_boot_contract.py` rc=0。
**新发现/坑**：① gem5 `validateElf` 原强制 `p_vaddr==p_paddr`，K0 内核是 +2 TiB；改为 node 同时接受 identity（测试载体）与 +2 TiB（`e_entry` 必须是 `kernel_base` VA），Tiny 不变。② `tests/ee-vast/smon_k0_vast.S` 原先硬拒 `initramfs_size!=0`（0xC4），不改则任何外部 initrd 在 bootrom 阶段即静默退出（实测 rc=196/0xC4）。③ 通用 `free_initrd_mem()` 解包后会释放该区；arch 侧 no-op + `setup_arch` `memblock_reserve`（按 2026-12-04 裁定「保留」处置）。④ 内核侧新增 newc 走查（TRAILER 必须落在 size 内），否则 size 减 1 只打印 unpack 失败后继续用内嵌镜像，不 fail-closed。⑤ LTP 全量 suite cpio 74 MB > 64 MiB，外部 initrd 仅适用 per-shard ≤64 MiB 镜像（kselftest 代表用例通过）。⑥ gem5 `--dump-mem` 在 boot 结束后读到的是被内核复用的页；须 `--max-ticks 1` 在 guest 起跑前 dump，QEMU 用 `-S`+monitor `xp` 同法。
**遗留问题**：默认 `make check-patch-tree`（共享源）rc=1（14 problem，全部为本任务 7 个补丁的 ⑨/⑥「补丁未回放进共享源」，合并前正常态；私有源 `check_patch_tree.py` rc=0、486/0）；**合并后须主会话 `replay_source.sh qemu gem5 linux` → 重建 → install-host**；已按 spec-017 口径（PA `0x400_0000`、上限 64 MiB、`free_initrd_mem` 不适用）实现并核对（`m20-spec-017` 合入 `c926a0c4e`）；启动保留区（页表+boot info）在内核接管后仍会被页分配器复用（dump 实测），属 §6.3.1 另一条，建议另立任务；未提交 git（architect 收尾）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| gem5 原 `p_vaddr==p_paddr` 会使 K0 +2 TiB 内核无法装载 | ✅已修 | node 接受 identity 与 +2 TiB 两种布局，按 `sawBias` 区分入口校验；Tiny 不变 | gem5 embedded/external C1、C2 三次全量启动 rc=0、marker 正确 |
| smon 硬拒 `initramfs_size!=0`（0xC4） | ✅已修 | `smon_k0_vast.S` 改为 size≤64 MiB + base 固定 | 改前实测 rc=196/0xC4 无输出；改后外部 initrd rc=0 |
| `free_initrd_mem()` 释放与「保留」冲突 | ✅已修 | arch `free_initrd_mem` no-op + `memblock_reserve(PAGE_ALIGN(size))` | 外部 initrd 启动后无释放告警、多次启动稳定 rc=0（保留语义见遗留） |
| size 写错未 fail-closed（generic 仅打印后继续） | ✅已修 | setup.c 新增 newc 结构走查（TRAILER 必须在 size 内） | size-1 注入 rc=10 + `code=0xa`；64 MiB 边界 rc=10 |
| run.sh 比较了不同 case、`cp -p` 旧 mtime 致未重编 | ✅已修 | 改用 J1/J3 同 case 比较；还原后 `touch` 源文件 | 整跑 40 PASS / 0 FAIL、`RESULT: PASS` |
| 构建耗时对比仅 8s vs 5s，差异偏小 | ⏸延后 | 判据以 vmlinux sha 不变 + `skipped rebuild` 为主，时间差附注 | 见「验收结果」第 3 条；如需更大差异可另立全量重编基准 |

**判决**：全部 finding 已修/已说明，实现完成，状态置 `待验收`。

### 第 1 轮 reviewer 验收

**重跑（仓库根、相对路径；以下均为我自己的真实输出）**
1. 运行期证据目录内的 `run.sh`（无参数）连跑 2 次：`RESULT: PASS`、`[PASS] 40 / [FAIL] 0`、rc=0；脚本自带「在主工作树拒跑（rc=2）」判据已核。
2. 脚本自带注入全部复现：size-1 → `code=0xa` rc=10；>64 MiB → `INITRAMFS-LIMIT` rc=1；64 MiB 边界 → loader 收、kernel format gate rc=10 且无 LIMIT；`cp`+md5 还原 → 回绿 rc=0。
3. reviewer 独立注入：改 `tools/linux/suite/run_suite.py` 使 `boot()` 不再传 `-initrd` → 同一脚本报 `[FAIL] suite external boot args`、`[FAIL] suite embedded vs external differ`、`RESULT: FAIL (2)`、rc=1；`cp`+md5 还原（md5 与注入前一致）→ 再跑 `RESULT: PASS` 40/0、rc=0。
4. 门控：`make check-linux-k6` rc=0（111/111，65 s）；`tests/unit/linux/check_boot_contract.py` rc=0；`tools/infra/check_issues.py` rc=0（4 open/206 closed）；`DADAO_SOURCE_ROOT=<私有源> python3 tools/infra/check_patch_tree.py` rc=0（12 patch set(s), 485 patches OK）。
5. **`make check-knowledge-refs` rc=2**：2 条命中全在任务书完成区 L84/L85（写了具体运行期证据 `run.sh` 落点）——违反本任务「任务书无运行期路径」硬约束。
6. 补充实测：QEMU 非 K0 路径 `-initrd` 显式拒（rc=1，指名 only supported on the Kaiwu-Vast bootrom-image kernel path）；文件缺失/非 newc → `INITRAMFS-FORMAT` rc=1；`boot_busybox --initrd/--qemu` 传参经 oversize 探针证实（`INITRAMFS-LIMIT` rc=1）、不存在/不可执行 → rc=2；`make_initramfs --external-out` rc=0 且与产物同字节；node ELF identity 回归 `tests/arch/run_arch.py --case arch-ptw-002 --platforms gem5`（私有 gem5.opt/fs.py）rc=0；K6 外部端到端 = 证据脚本 `qemu external c1`（rc=0 + `Unpacking initramfs...` + marker）。gem5 构建未重跑（须 `--build`），以现成 gem5.opt 实测 5 次启动 + 上述用例通过。
7. 优先级/保留：外部 C2 实测覆盖内嵌 C1（QEMU 与 gem5 双引擎 marker）；通用 `free_initrd_mem()` 为 `__weak`，arch no-op + `setup_arch` `memblock_reserve` 与 master 上 spec-017「释放不适用、须预留」逐条一致；无 initrd 时两引擎 size=0、无 `Unpacking initramfs...`、rc=0。

**约束核验**：独立 worktree、未提交（`git status` 12 文件与完成区清单逐条对账，前后 md5 全等、无残留）；未用 `git checkout/restore/stash`、未用 `pkill -f`；组件补丁只在私有树、共享树只读；spec/契约/版本号未动（spec 文件无改动）。分支**未含** `m20-spec-017`（`c926a0c4e` 只在 master）⇒ 我用 `git diff HEAD master -- spec/…` 直接核对实现与修订一致（PA `0x400_0000`、上限 64 MiB、`INITRAMFS-LIMIT`/`FAIL-HOST` 64 MiB、`free_initrd_mem` 不适用），合并前须 `git merge master`。遗留两项（启动保留区仍被页分配器复用、LTP 全量 74 MB > 64 MiB）已写入完成区。

**判决：Needs Revision**
- 阻断：`make check-knowledge-refs` rc=2（任务书完成区 L84/L85 的具体运行期证据路径）。改法：两处改为「运行期证据目录内的 `run.sh`」——我已临时改后实测 `rc=0`（`结果: PASS`），随即按 `cp`+md5 还原现场（md5 与原文件一致），故这是唯一门控阻断。
- 非阻断 finding（交 architect 收尾）：① 完成区遗留「spec 仍写 32 MiB、待 m20-spec-017 修订」已过期（master 已合入该修订），须随 `git merge master` 同步改写；② 验收 6 的 `CONFIG_INITRAMFS_FORCE` 置位「外部被跳过」未实测（该臂在 `init/initramfs.c:726`）；③ 默认 `make check-patch-tree`（共享源）rc=2：14 条是本任务补丁 vs 共享源未同步（未合并的正常态），另 1 条 chipyard `uart.cc` 不属本任务改动面（master 同命令 rc=0、486 patches OK），合并后复核。

### 第 1 轮返工处置（Needs Revision）

| 项 | 处置 | 复验证据（真实输出） |
|----|------|----------------------|
| 阻断：完成区写具体运行期证据路径 → `check-knowledge-refs` rc=2 | ✅已修：两处改为「仓库根执行运行期证据目录内的 `run.sh`」，完成区不再出现具体的证据目录落点 | `python3 tools/infra/check_knowledge_refs.py` rc=0：`结果: PASS (0 具体 .work/** 引用 …)` |
| 过期：完成区称 spec 仍写 32 MiB | ✅已修：`git merge master`（含 `c926a0c4e`）；遗留句改为「已按 spec-017 口径（PA 0x400_0000、上限 64 MiB、free_initrd_mem 不适用）实现并核对」 | `git log --oneline -1` 显示 merge；私有源 `check-patch-tree` rc=0、486/0 |
| 补测：`CONFIG_INITRAMFS_FORCE` 置位时外部被跳过 | ✅已测：因本 arch `usr/Kconfig` 未定义 `CMDLINE_EXTEND/FORCE`，临时解除该 `depends` 构建 test-only force 内核（`cp`+md5 还原，md5 `55af2e25…` 一致）；`-initrd c2` 打印内嵌 C1、无 C2、无 `Unpacking initramfs...`，rc=0 | run.sh 「CONFIG_INITRAMFS_FORCE」6 项全 PASS |
| 全量重跑 | ✅ run.sh（运行期目录内）45 PASS / 0 FAIL、`RESULT: PASS`、rc=0 | `make check-linux-k6` rc=0（111/111）；`check_issues.py` rc=0（2 open/209 closed）；`check_patch_tree.py` 私有源 rc=0（486/0），默认共享源 rc=1（14 条全部为补丁未回放共享源，合并前正常态） |

### 第 2 轮 reviewer 验收

**重跑（我自己的真实输出）**
1. 运行期证据目录内的 `run.sh`（无参数）→ `[PASS] 45 / [FAIL] 0`、`RESULT: PASS`、rc=0；在主工作树执行 → `refusing to run in the main worktree` rc=2（拒跑判据仍在）。
2. FORCE 补测已固化为 run.sh 检查项且可信：`restore usr/Kconfig md5 expected=55af2e258920ef5bc4221403ea13cf82 actual=55af2e258920ef5bc4221403ea13cf82`、`FORCE rc=0`、`keeps embedded C1`、`skips external C2`、`no unpack` 全 PASS；force 构建日志含 `CONFIG_INITRAMFS_FORCE=y`；源与备份 md5 均 `55af2e25…`；源码核对 `usr/Kconfig:27 depends on CMDLINE_EXTEND || CMDLINE_FORCE`（arch 未定义）+ `init/initramfs.c:726` FORCE 分支 ⇒ 临时解除 depends 的测法与「外部被跳过、打印内嵌 C1」结论成立。
3. 门控自跑：`make check-knowledge-refs` rc=0（0 具体 `.work/**` 引用）；`tests/unit/linux/check_boot_contract.py` rc=0；`tools/infra/check_issues.py` rc=0（2 open/209 closed）；私有源 `check_patch_tree.py` rc=0（12 patch set(s), 486 patches OK）。
4. `make check-linux-k6` 前 2 次被并发会话 `m20-linux-018` 的 linux writer 锁拒（环境干扰，第 1/3、2/3），等锁后第 3 次 rc=0（`111/111 passed`）。
5. 回归抽 2 项：QEMU `kaiwu-tiny -initrd` rc=1（`is only supported on the Kaiwu-Vast bootrom-image kernel path`）；`tests/arch/run_arch.py --case arch-ptw-002 --platforms gem5`（私有 gem5.opt/fs.py）rc=0 PASS。
6. 注入复现：size-1 → `K1 bootinfo invalid: initramfs code=0xa`；>64 MiB → `INITRAMFS-LIMIT: 67108865 bytes exceeds …`；64 MiB 边界 → `code=0xa` 且 0 处 LIMIT；`cp`+md5 还原 → `INITRAMFS_C1` 回绿。
7. spec-017 已在本分支（`c926a0c4e` is-ancestor = IN HEAD）；master `spec/Kaiwu §6.3` 逐条对照（PA `0x400_0000`、区 64 MiB、`free_initrd_mem()` 不适用须 memblock 预留）与完成区遗留句一致，完成区已无「32 MiB」旧表述。
8. 默认共享源 `check_patch_tree.py` rc=1、`14 problem(s)`，逐条全部落在本任务 7 个补丁文件的 ⑨/⑥（未提交/未回放）；master 同命令 rc=0（486 patches OK）⇒ 无本任务引入的补丁问题，合并 + 回放后应归零。

**约束核验**：验收前后 `git status --porcelain -uall` 快照逐行相同（12 文件，与完成区「修改文件」清单逐条一致，关键文件 md5 全等）；未提交、未用 `git checkout/restore/stash`、未用 `pkill -f`；spec/契约/版本号未动（spec 无改动）；完成区与本记录均无运行期路径（写入后已重跑 `check-knowledge-refs` rc=0）。

**判决：Accepted** —— 三项返工全部消项（门控 rc=0、过期表述已改、FORCE 补测已固化），全量重跑与回归无失败；非阻断遗留交 architect：共享源 14 条待合并回放、启动保留区仍被页分配器复用建议另立任务。
