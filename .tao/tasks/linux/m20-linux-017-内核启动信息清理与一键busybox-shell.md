# m20-linux-017: 内核启动信息清理与一键 busybox shell

**模块**：linux
**项目里程碑**：M20
**依赖**：无（独立于 m20-linux-016；只读复用 check_k6.py 现有构建链）
**可并行分片**：A‖C（A 改 `components/linux/**` 内核私有树，C 改 `tools/linux/**`+`Makefile`，文件不相交）；B 依赖 A（先清完打印才能写 fail-closed 清单）
**预估**：4–6 h（A 约 2.5–3.5 h 逐打印门控 + 重建验证；B 约 1 h；C 约 1–1.5 h）
**档位**：中改（复核 ≤40 min）
**状态**：待验收
**执行环境**：本地（内核私有树 + qemu Vast；`tools/infra/private_source.sh linux m20-linux-017` 或经 `DADAO_LINUX_SOURCE` 指向自建重放树）

## 背景（用户 2026-12-04 原话）

1. **清理 Linux 内核启动过程的信息**：各种 K0–K6 的测试信息、以及正常运行所需的打印信息要整理清楚；
2. **在 `tools/` 生成一个命令脚本，一条命令就能启动到 busybox shell**（把启动命令也提供好）。

## 调查证据（本任务书必须自包含；所有结论回溯到下面的 file:line）

### E1. 配置面：K0–K6/M45 探针与阶段边界符号已全部落在 `Kconfig.debug`，默认 `n`

- `arch/dadao/Kconfig.debug` 定义 23 个 `config DADAO_*`，全部 `default n`（int 型 `default 0`）：
  `K1_EARLY_STOP`(11) / `K2_EARLY_STOP`(24) / `K2_TIME_STOP`(39) / `K2_TIME_CASE`(51) / `K2_IRQ_TEST`(73) /
  `K2_TRAP_SELFTEST`(89) / `K2_SELFTEST_{REENTRY,CFXTRAP,CFXESC,UNKNOWN}`(103/113/122/131) /
  `K4_{STACK,COW,SELFTEST,SWITCH,KTHREAD}_SELFTEST`(142/182/208/224/240) /
  `K5_{SYSCALL,CLONE,FUTEX,SIGNAL,CLOCK,PAGESZ}_SELFTEST`(275/298/323/368/400/427) /
  `M45_ENTRY_SELFTEST`(346) / `MEMRAS_SELFTEST`(455)。
- `arch/dadao/Kconfig:115` `config DADAO_K6_SHELL`（默认 n，`depends on ARCH_SEMIHOSTING_CONSOLE`）——K6 交付镜像 = 继续到 `/init`。
- `tests/unit/linux/check_k6.py:96-125` `CONFIG_PINS` 把 `Kconfig.debug` 的**每个** `CONFIG_DADAO_*` 钉 `n`/`0` + `CONFIG_DADAO_K6_SHELL=y`；S 组（`check_k6.py:591-593`）判「所有探针/阶段边界符号关」。
- **结论**：`*_selftest.c` / `*_irq_test.c` / `k4_switch_asm.S` 里的打印经 `arch/dadao/kernel/Makefile:21-53` 的 `obj-$(CONFIG_...)` 已经随配置关断，**交付镜像里不会出现**；这批不是本任务目标。

### E2. 真问题：交付镜像仍打印一批「无门控」的 K0–K6/M45 里程碑诊断（关键证据）

以下 `dadao_early_printf` 在 K6 交付镜像（`K6_SHELL=y`、全部探针 off）**仍执行**，因为它们在无条件启动路径上、没有 `#ifdef` 包裹：

| 打印（file:line） | 所在函数（无条件调用点） | 谁拿它当判据（grep 真源） |
| --- | --- | --- |
| `K1 bootinfo magic/version/size/hart`(setup.c:158) 及 kernel_base/ram_base/initramfs 两行(161/166) | `dadao_report_boot_info`(setup.c:156)，`dadao_start_kernel` 无条件调(setup.c:184) | `k1_boot_probe.py:210-214` |
| `K1 stack sp=…`(setup.c:191) | `dadao_start_kernel`(setup.c:177) | `k1_boot_probe.py:215` |
| `K1 ptw vec  supv_excp_vector=…`(traps.c:757) | `dadao_supv_vector_install`(traps.c:752)，无条件调(setup.c:201) | `k1_pt_probe.py:207` |
| `K1 ptw map/pte/pte2/va2pa text,boot/mark/ids/pre/old/post/new/done`（约 12 行，`mm/k1_pt.c:153/176/181/270/275/288/303/306/312/329/335/341`） | `dadao_k1_pt_init`(k1_pt.c:294)，无条件调(setup.c:202) | `k1_pt_probe.py:208-209` 等 |
| `K4 boundary: alloc=%lu zero=%#lx mm=%#lx`(setup.c:392) | `dadao_k4_boundary`(setup.c:379)，`init/main.c:1192` 无条件调 | k4_fork/amb_window 探针需核实 |
| `K2 time_init: freq/hz/period/n_ticks/first`(time.c:679) | `dadao_time_init`（`time_init` 钩子） | K2 time 门控需核实 |
| `K5 time: cs=/ce=`(time.c:711/716)、`K5 time: clocksource register rc=`(705) | 同上，`#ifndef CONFIG_DADAO_K2_TIME_STOP` 分支内(683-722) | `check_k5.py:644/1120-1123`（T 组） |
| `K2 irq: vec …`(irq.c:78)、`K2 irq: mask …`(irq.c:167) | `init_IRQ`(irq.c:63)，无条件 | K2 门控需核实 |

**对照**：`early_console.c:133-164` `dadao_flog_report`（`K4 flog/supv/pf last`）已被 `#ifdef CONFIG_DADAO_K4_SWITCH_SELFTEST` 门控；`fault.c:344/533`、`fault.c:844/870`、`mmu.c:135` 等已按各自 selftest 门控——它们是「门控打印」的**现有范式**，本任务照此把 E2 表里的无门控打印补齐。

### E3. 判据依赖：这些打印**不能简单删**，只能**门控**

- `check_k0/k1/k2/k5` 与各探针脚本（`k1_boot_probe.py:210-216`、`k1_pt_probe.py:207-209`、`check_k5.py:644/1120`）用**精确正则** grep 这些行作为里程碑判据；删掉即门控红。
- 每个 K1/K2/K5 门控镜像用**各自的 `CONFIG_DADAO_K*`** 构建（`check_k2.py:105-114` K2 镜 `K1_EARLY_STOP=n`/`K2_EARLY_STOP=y`；`check_k5.py:115` T 组 `K5_CLOCK_SELFTEST=y`）。故正确做法是**把每条打印门控到「grep 它的那个里程碑门控镜像会开启的 config」**，交付镜像（全部 off）静默、各门控镜像仍输出其判据行。

### E4. K6 交付镜像启动路径与 qemu 参数（一键脚本复用真源）

- 启动链：`dadao_start_kernel`(setup.c:177) → `start_kernel`(`init/main.c:977`，`K1_EARLY_STOP` 门控) → `setup_arch` → `time_init`→`dadao_time_init` / `init_IRQ` → … → `dadao_k4_boundary`(init/main.c:1192) → `K6_SHELL` 时 `return`(setup.c:396-402) → `rest_init`→`kernel_init`→`execve("/init")`→ busybox `sh`。
- qemu 参数真源 `check_k6.py:558-562`：
  `qemu-system-dadao -machine kaiwu-vast,bootrom-image=<firmware> -display none -serial none -chardev stdio,id=semi -semihosting-config enable=on,target=native,chardev=semi -kernel <vmlinux>`；
  固件由 `tools/qemu/k0_boot_probe.py`（`load_contract`+`build_firmware`）生成（check_k6.py:540-548）。
- 交付镜像构建真源 `check_k6.py:506-508`：`make_defconfig.apply_config_lines(pins.config_lines(CONFIG_PINS) + [K6_SHELL_LINE, …])`。
- initramfs 产物：`tools/linux/make_initramfs.py`（`/init` 脚本 `INIT_SCRIPT`、`PS1='k6# '`、`dev/console`(c 240,0)、`bin/busybox`+applet 链接）；busybox：`tools/linux/build_busybox.py`；vmlinux：`tools/linux/make_vmlinux.py`。
- 交付镜像「应有输出」现有 S 组判据（`check_k6.py:638-651`）：`Run /init as init process`、生成器 marker `DADAO initramfs: /init -> busybox sh`（恰一次）、`BusyBox v… built-in shell (ash)` 横幅（按 QUIET 口径 0/1 次）、`PS1` 提示符（`len(COMMANDS)+1` 次）。

## 接口规范

### A. 测试信息清理（`components/linux/**`，内核私有树）

- 目标：把 E2 表的**无门控里程碑诊断打印**逐条门控到「grep 它的那个里程碑门控镜像会开启的 `CONFIG_DADAO_K*`」，交付镜像（全部 off）不再出现任何 `K[0-6]`/`M4[56]` 探针行。
- 规则（Do One Thing）：
  1. 对 E2 每一条，先 grep `tests/unit/linux/*.py` 精确锁定判据正则，再确定门控 config（K1 打印→`CONFIG_DADAO_K1_EARLY_STOP`；K2 打印→`CONFIG_DADAO_K2_EARLY_STOP`/`_TIME_STOP`；K5 打印→`CONFIG_DADAO_K5_CLOCK_SELFTEST`；`K4 boundary` 核实后归相应 K4 selftest 或新门控）。**判据不清晰的不得猜**，记「待裁定」。
  2. 只包裹打印语句本身，**不动打印内容/格式**（判据是精确正则，改动即门控红）。
  3. `K4 boundary` 行若被 k4_fork/amb_window 探针 grep，则门控到对应 selftest；若无探针 grep 且是纯调试，按「无门控调试 pr_info」处理（见下）。
- **保留（正常运行需要，不得删）**：
  - 泛型内核 `Linux version …` 版本横幅（`CONFIG_PRINTK=y`，init/main.c）；
  - 内存/initramfs 汇总（`Run /init as init process` 等 kernel_init 输出）；
  - `show_regs`/`dadao: cause=… die …` 崩溃转储（traps.c:292-308/786-812，故障路径，非测试输出，前缀是 `dadao:` 而非 `K[0-6]`/`M4[56]`）。
- 无门控调试 `pr_info`/`dadao_early_printf`（`setup.c:306` 等 `K2 setup_arch: …` 失败提示）逐条判定：属失败/告警路径且正常运行需要 → 保留；属纯调试 → 删或门控，理由记完成区。
- **不改** `check_k0.py`/`check_k1.py`/`check_k2.py`/`check_k5.py` 的判据正则；只改内核打印的门控。改完跑 `make check-linux-k0/k1/k2/k5` 与 `make check-linux-k6` 验证不回归。

### B. 正常启动信息 + fail-closed 判据（`tests/unit/linux/check_k6.py`，必要时 `check_boot_contract.py`）

- 产出「交付镜像应有输出」可断言清单：版本横幅、内存/initramfs 行、`Run /init as init process`、marker、ash 横幅、PS1——在 A 完成后的真实交付镜像输出上**现场派生**，不写死条数。
- 加 fail-closed 判据：交付镜像启动文本中出现 `^K[0-6]`、`^M4[56]`、`^K[0-6]P ` 等里程碑探针前缀行 ⇒ 红（`rep.check` 期望 `[]`）。
- 反向证据：某探针镜像（如 `K1_EARLY_STOP=y`）出现对应探针行——由既有门控承担，不重复实现。
- 注入自检：把某条探针打印放回交付镜像（临时树）⇒ 新判据红；还原 ⇒ 回绿。证据 `run.sh`。

### C. 一键脚本（`tools/linux/boot_busybox.py` + `make linux-shell`）

- 一条命令确保 kernel+initramfs+busybox+固件产物，起 `qemu-system-dadao` 到 busybox `sh`：
  - 复用 `tools.linux.paths`（qemu 路径）/`make_defconfig`/`make_vmlinux`/`make_initramfs`/`build_busybox` + `tools.qemu.k0_boot_probe`（固件），同 check_k6.py 链。
  - `--build` 时按依赖序补齐产物（缺件硬报错，不静默回退）；默认复用已有产物。
  - 默认**交互**：console 直连（stdio 透传，非 capture），用户直接敲命令；`--command "echo hi; …"`（或 `-c`）非交互喂 stdin 并透传退出码（供证据/CI）。
  - qemu 参数照 E4（`-machine kaiwu-vast,bootrom-image=… -chardev stdio,id=semi -semihosting-config … -kernel …`）；退出码透传 qemu rc。
- `Makefile` 加 `linux-shell` 目标别名（文档一行用法：`make linux-shell [--build] [-- --command "..."]`）。
- **不破坏** `check-linux-k6`（`GATE_LOCKED_TARGETS` 不动；脚本不写共享安装根）。

## 验收标准

1. A：交付镜像（`K6_SHELL=y`、全部探针 off）启动文本**无任何** `K[0-6]`/`M4[56]` 探针行；某探针镜像（K1/K2/K5）仍有其判据行。双态证据贴真实输出。
2. A：`make check-linux-k0/k1/k2/k5/k6` 全绿（rc=0，不回归）；`check-config-pins` 绿（未新增未钉符号，若新增门控符号须同步 `CONFIG_PINS` 与 `Kconfig.debug`）。
3. B：`check_k6`（或新增判据）对「交付镜像出现探针行」fail-closed；注入⇒红、还原⇒回绿（`run.sh` 输出）。
4. C：一条命令真实进入 busybox shell 并跑一条命令（贴输出与 rc）；`--command` 模式退出码透传；`make linux-shell` 可用。
5. 证据落 `run.sh`（运行期证据目录内）；日志 `<TASK-ID>-<purpose>.log`；完成区 ≤30 行；不提交 git（本件只建任务书）。

## 完成区

**测试结果**：证据 `run.sh` 27/27 PASS（rc=0）；重放私有树（`m20-linux-017-verify`，base+1、干净）门控 k0/k1/k2/k5/k6 与 check-config-pins 全 rc=0；check_k6 --selfcheck PASS；注入 probe-line-back 红→cp+md5 还原→回绿。
**修改文件**：`Makefile`、`components/linux/README.md`、`components/linux/patches/arch/dadao/{kernel/{setup,traps,time,irq,process}.c,mm/{fault,k1_pt}.c}.patch`（7 份补丁重导）、`tests/unit/linux/check_k6.py`、新增 `tools/linux/boot_busybox.py`；证据 = 运行期证据目录内的 `run.sh`（非入库）。
**master 同步（squash 后 no-op，不随本件提交）**：`git merge master` 因本树未提交 `Makefile` 被拒（唯一重叠，本件 `linux-shell` 与 master `check-inst-headers` 落在不同区域，squash 三方合并自动保留双方）；按「同步未触碰组件」路径 `git archive master components/chipyard | tar -x` 同步 master 前进的 chipyard（m19-chipyard-024，6 补丁 + changelog，`check-patch-tree` 485/0 所需）；其余 master 前进文件（ISS-m20-699/milestones/tests/tools）本件未触碰，squash 三方合并自动保留 master 版本。
**验收结果**：
- A 交付镜像（K6_SHELL=y、全探针 off）启动控制台段（`Linux version` 起）62 行，`grep -cE '^(K[0-6]|M4[56])'` = **0**（证据日志整文件含构建输出，口径见遗留）；仍打印 `Linux version`/`Memory:`/`Run /init as init process`/marker/`dadao# ` 且 shell 真执行命令。
- A 反向：K1 探针镜像（check-linux-k1 PASS 119/119）控制台 25 条 `^K1 ` 行（bootinfo/stack/ptw/…），K1 判据未丢。
- B：check_k6 新增「版本/内存/initmem 输出 + 无里程碑探针行（^K[0-6]/^M4[56]）」fail-closed；注入 K4 boundary 打印 ⇒ `S 交付镜像无里程碑探针行` 红（实际=`['K4 boundary: alloc=0 zero=0x6a0000 mm=0x0']`），还原 md5 `a203b39c…` 一致、回绿。
- C：`boot_busybox.py --command 'echo shell-ok; exit 0'` rc=0 输出 `shell-ok`；`--command 'false; exit 7'` rc=**7**（透传）；`make linux-shell LINUX_SHELL_ARGS="--command 'echo make-ok'"` rc=0。
**新发现/坑**：
- E2 表外还有两条无门控打印：`K3 pf:`（交付启动 602 行）、`K4 umon fault:`（486 行），一并按消费者门控（K2_TRAP/K4_SELFTEST/K4_COW/M45；K4_SELFTEST）。
- int 符号陷阱：`defined(CONFIG_DADAO_K4_COW_SELFTEST)` 对 `=0` 为真，必须写 `#if CONFIG_...`；bool 才可用 `defined()`。
- k5 探针不 pin `CONFIG_INITRAMFS_SOURCE`，私有树首次跑 exec `/init.musl` 得 ENOENT：先 `boot_busybox --build`（cpio 存在后 make_defconfig）再跑 k5。
- 工具链 cfx 别名表在并发 `install-host` 窗口瞬时不可读（回退到工具链构建前缀路径），重试 1 次（第 1/3）通过；非本任务改动。
- GNU make 不能把 `-- --command` 透传进 recipe（`--build` 会被当 make 选项），别名用 `LINUX_SHELL_ARGS="..."`。
**第 1 轮返工处置**（reviewer Needs Revision，均在重放树 `m20-linux-017-verify` 上复验）：
- ① `K3 pf:` 漏 `k4_stack_probe`（镜像 `K4_STACK_SELFTEST=1`）：`fault.c` 门补 `|| CONFIG_DADAO_K4_STACK_SELFTEST`（int 裸用）；重导补丁。`k4_stack_probe --cases 1` **14/14 rc=0**（S1 want=2 got=2；case1 控制台 4 条 `K3 pf:` 证明门已开）。
- ② `K4 umon fault:` 只门 `K4_SELFTEST` 使 `mode_switch_probe` S9 恒真：`traps.c` 门补 `|| CONFIG_DADAO_K4_STACK_SELFTEST`；case-9 镜像 `strings vmlinux` 含该判据串，`mode_switch_probe` **PASS(22)**、S9「no umon fault」重新可达。
- ③ 完成区「修改文件」含具体 `.work/**`：改为「运行期证据目录内的 `run.sh`」；`check-knowledge-refs` **PASS rc=0**。
- ④ 回归：证据 `run.sh` **27/27 rc=0**、check_k6 **111/111** + `--selfcheck` PASS、check-linux-k1 **119/119**、check-config-pins PASS；`k4_cow`/`k4_fork`/`k2_trap` 与**改前同树基线逐项同红**（见遗留），非本任务回归。
**遗留问题**：
- `make check-linux-k6` 被其它会话 `gate.lock`（arch-smoke）拒绝 rc=75，未重跑 make 包装；同一脚本经证据直跑全绿，k6 R 组校验 Makefile 接线。共享源树未改动（`a45f57be5`、clean）。
- 既有 KNOWN-RED（非本任务，改前同树基线逐项相同）：`k4_cow_probe` rc=1（spec §6.1.1 parse 0 bitmap bits）、`k4_fork_probe` rc=1（`cause-sub.h` 无 `DADAO_SUB_PERM_MASK`，探针/补丁集漂移）、`k2_trap_probe` 92/93（C4 rc2/rc3）；三者均不在 `make` 门控内。
- 非阻断（reviewer）：`tests/ee-system/run_llvm_ts_system.py` 的 `KERNEL_FAULT_RE` 仍列 `K3 pf:`/`K4 umon fault` 作噪声（交付镜像已不打印，正则待收窄）；`run.sh` 未显式导出 `K6G_TMP`（依赖 check_k6 默认）；交付日志行数口径含构建输出（控制台段自 `Linux version` 起单独统计）。
**复核**：第 1 轮 Needs Revision（K3/K4 门控漏消费者）→ 第 2 轮 Accepted（2026-12-04；27/0、k4_stack 14/14、check_k6 111/111、check-linux-k1 119/119）

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| E2 表外 `K3 pf:`/`K4 umon fault:` 仍刷屏 | ✅已修 | fault.c/traps.c 打印门控到其探针消费者 | 交付控制台 141 行、0 条探针行 |
| 用 `defined()` 判 int 符号（=0 仍为真） | ✅已修 | fault.c 改 `#if CONFIG_DADAO_K4_COW_SELFTEST` | 交付镜像 K3 pf=0；k4 探针配置仍编译 |
| `sp` 仅供被门控打印，交付编译告警 unused | ✅已修 | setup.c 把声明移入同一 `#if` | kernel.log 新增告警 0 |
| 门控 K1 bootinfo 后，R 组 `kernel_text_base` 失去来源 | ✅已修 | check_k6 改从被测 vmlinux ELF `e_entry` 取 kernel base | check_k6 111/111 + 注入回绿 |
| 注入只断言「S 变红」，须确认红在 fail-closed 判据 | ✅已验 | —（现日志逐字给出红因） | `red=["S 交付镜像无里程碑探针行…K4 boundary…"]` |
| k5 在私有树首跑 ENOENT（非本改动） | ⏸延后 | 不改 k5；证据先跑 boot_busybox --build 再跑 k5 | k5 150/150（证据 rc=0） |

### 第 1 轮 reviewer 验收（2026-12-04，reviewer 独立重跑，不采信完成区）

**重跑记录（我自己的命令 + 真实输出/退出码）**
1. 仓库根执行运行期证据目录内的 `run.sh`（全量）跑两次：第 1 次 `现场统计：检查 27 项，失败 0 项`；第 2 次同上并捕获退出码 `RC=0`。
2. `make check-linux-k6`（`DADAO_LINUX_*` 指重放树）rc=0 → `check_k6: S 21/21 C 49/49 E 4/4 R 37/37 items=111 commands=9` + `111/111 passed`；`check_k6 --selfcheck` rc=0（含新增「里程碑探针行」翻转项）。
3. 自跑 `tools/linux/boot_busybox.py --command 'echo shell-ok; exit 0'` rc=0（日志含 `shell-ok`）；`--command 'false; exit 7'` rc=**7**；`make linux-shell` 由 run.sh 实测 rc=0。未指重放树时它 fail-closed 退 2（拒绝非交付镜像），行为正确。
4. A 实测：交付日志 115 行（其中 `Linux version` 起的控制台 62 行），`grep -cE '^(K[0-6]|M4[56])'`=0，`Linux version`/`Memory:`/`Run /init as init process`/initramfs marker/`dadao# ` 各 1；K1 探针镜像 `^K1 ` =**25**（bootinfo3+ptw16+stack1+stage3+start_kernel1+done1），`check-linux-k1` **119/119**。
5. B 我独立注入（`cp`+md5 备份后把 K4 boundary 的门改成 `#if 1`）：`check_k6 --only S` rc=1，红因逐字 `S 交付镜像无里程碑探针行 … 实际=['K4 boundary: alloc=0 zero=0x6a0000 mm=0x0']`；`cp` 还原 md5 `a203b39c…` 相等 → rc=0、21/21。`kernel_text_base` 已改从被测 vmlinux ELF `e_entry` 派生（R 组 37/37）。

**门控归属（E2 逐条 + 两条刷屏）**
- K1 bootinfo/stack/ptw 全族 → `K1_EARLY_STOP||K2_EARLY_STOP`：check_k1、k1_boot_probe、k1_pt_probe（K1=y）、k2_trap_probe（K2=y）全覆盖 ✅
- K2 setup_arch → `K2_EARLY_STOP`（k2_trap）✅；K2 irq → `K2_IRQ_TEST`（全仓无 grep 消费者，不回归）✅；K2 time_init + K5 time cs/ce → `K5_CLOCK_SELFTEST`（k5_clocksource C1、check_k5 T 组，镜像 K5_CLOCK=y）✅
- K4 boundary / umon vec,irq,ctx / umon fault / fork → `K4_SELFTEST`：k4_fork F3/F5（镜像 K4=y）✅；mode_switch 期望 0，见阻断 2
- `K3 pf:` → `K2_TRAP||K4_SELFTEST||K4_COW||M45`：k2_trap ✅ k4_cow ✅ k4_fork ✅ amb_window(M45，判据为「无」) ✅ check_k5(`pf_rows` 从未被调用) ✅ check_k6(判据为「无」) ✅ **k4_stack_probe ❌**

**阻断（Needs Revision）**
1. `K3 pf:` 门漏消费者 `tests/unit/linux/k4_stack_probe.py`（其镜像钉 `K4_STACK_SELFTEST=1`、四个门控符号全 off）：我实跑 `k4_stack_probe --cases 1` → **13/14、rc=1**、`[FAIL] S1 通道报出的 vma 起点 == 故障页，且恰好两次（现场读值）: want='2' got='0'`、`case 1: rc=0 pf=0`；把该门临时改 `#if 1` 后同命令 → **14/14、rc=0、pf=4** ⇒ 回归由本任务引入，非基线红。改法：`components/linux/patches/arch/dadao/mm/fault.c.patch` 条件加 `|| CONFIG_DADAO_K4_STACK_SELFTEST`（int 符号必须裸用、禁 `defined()`），重导补丁后复跑 k4_stack/cow/fork/trap 与五门控。
2. `K4 umon fault:` 门到 `K4_SELFTEST` 使 `mode_switch_probe` 的 `S9 no umon fault` **恒真**（其镜像 `K4_STACK_SELFTEST=9`、`K4_SELFTEST=n`，该行永不编译）⇒ 断言失去可达 FAIL。改法：`traps.c.patch` 该门同样加 `|| CONFIG_DADAO_K4_STACK_SELFTEST`。
3. 门控 `make check-knowledge-refs` **rc=2**（基线 master 同命令 rc=0 PASS）：其 ISS-352 判据「具体运行期证据目录引用不可复现」命中本任务书完成区「**修改文件**」句末的**具体运行期证据目录路径**（任务书自包含红线：不得写运行期路径；本任务引入，HEAD 版无此引用；我写入的审阅段无任何运行期路径）。改法：该处改「运行期证据目录内的 `run.sh`」措辞，改后重跑该门控回绿。

**记录（不阻断，交 architect 定夺）**
- ee-system `run_llvm_ts_system.py` 的 `KERNEL_FAULT_RE` 含 `K3 pf:`，而其镜像按 `check_k6.CONFIG_PINS`（交付镜像）构建 ⇒ 该分类信号失效，建议记遗留。
- 完成区「控制台 141 行」与我实测 115 行（同命令、增量构建）不一致，差额来自 `--build` 的 make 输出；判据行全一致（按文档数字处理）。基线 1256 行需重建改动前镜像，本轮**采信未复核**。
- `run.sh` 注入段未设临时目录变量 ⇒ 落到 `check_k6` 的既有默认目录（HEAD 既有行为，非本件改动）；建议补本任务专属值。

**判决**：**Needs Revision** —— 阻断 1 = `K3 pf:` 门控归属漏既有消费者 `k4_stack_probe`（实测 13/14 rc=1，门打开即 14/14，回归由本件引入）；阻断 2 = `K4 umon fault:` 门控使 `mode_switch_probe` 的 S9 断言恒真；阻断 3 = 门控 `make check-knowledge-refs` rc=2（基线 rc=0）。其余核验在我自己的重跑下成立：A 双态、B fail-closed（独立注入红→还原绿）、C 一键（rc=0/7）、五门控与证据脚本（27/27×2、`make check-linux-k6` 111/111、check-config-pins rc=0）、范围（未动 spec/契约/check_k0,k1,k2,k5 判据、无正则删除、注入前后 `git status` 12 行逐行相同）。

### 第 2 轮 reviewer 验收（2026-12-04，reviewer 独立重跑，不采信返工完成区）
1. **阻断 1 已闭合**：我自跑 `k4_stack_probe --cases 1` → **rc=0、14/14**、`case 1: rc=0 pf=4`、`[PASS] S1 通道报出的 vma 起点 == 故障页，且恰好两次: want='2' got='2'`、case1 控制台 `^K3 pf:` **4 条**；`fault.c.patch` 门 = `… || CONFIG_DADAO_K4_COW_SELFTEST || CONFIG_DADAO_K4_STACK_SELFTEST || defined(M45)`（int 裸用，全仓无 `defined(CONFIG_DADAO_K4_STACK_SELFTEST)`）。
2. **阻断 2 已闭合**：`traps.c.patch` 门 = `#if defined(CONFIG_DADAO_K4_SELFTEST) || CONFIG_DADAO_K4_STACK_SELFTEST`；我自跑 `mode_switch_probe` → **PASS (22 checks)**、`S9: no umon fault: want=0 got=0`；case-9 镜像 `strings vmlinux` 含 `K4 umon fault: frame=%#lx cause=%#lx`（**1** 处）⇒ 判据在该镜像内可达、非恒真。
3. **阻断 3 已闭合**：`make check-knowledge-refs` **rc=0**（`0 具体运行期证据目录引用`）；`check_k6 --selfcheck` **rc=0**。
4. **回归（全部我自己的重跑）**：运行期证据目录内 `run.sh` → **27/27、RC=0**；`check-linux-k1` **119/119**、`check-linux-k6` **111/111**、`check-linux-k0` PASS、`-k2` 88/88、`-k5` 150/150、`check-config-pins` PASS（88 项 0 失败）。三处遗留红**逐项与记录相同**：`k4_cow` rc=1 `§6.1.1 parsed 0 bitmap bits, expected 16: []`；`k4_fork` rc=1 `cause-sub.h has no DADAO_SUB_PERM_MASK`；`k2_trap` **92/93** 仅 `C4 … 期望=cfxHA,ip=rc2 实际=cfxHA,ip=rc3`（其余 92 项绿 ⇒ K1/K2 判据行仍打印，非本件回归）。
5. **范围**：`git status` 仍 **12 项** = `Makefile` + `components/linux/{README.md,7 份补丁}` + `tests/unit/linux/check_k6.py` + 新增 `tools/linux/boot_busybox.py` + 任务书；未动 spec/契约/check_k0,k1,k2,k5；私有树注入备份残留 **0**、我无遗留进程。
**第 2 轮判决**：**Accepted** —— 三项阻断均在我自己的重跑下闭合；A/B/C 与五门控全绿；`k4_cow/fork/k2_trap` 三红为既有 KNOWN-RED（逐项同记录、与本件门控无关）；ee-system 正则收窄、`run.sh` 临时目录变量等非阻断项已如实入遗留。本记录不提交 git，留 architect 终审。
