# m20-linux-017: 内核启动信息清理与一键 busybox shell

**模块**：linux
**项目里程碑**：M20
**依赖**：无（独立于 m20-linux-016；只读复用 check_k6.py 现有构建链）
**可并行分片**：A‖C（A 改 `components/linux/**` 内核私有树，C 改 `tools/linux/**`+`Makefile`，文件不相交）；B 依赖 A（先清完打印才能写 fail-closed 清单）
**预估**：4–6 h（A 约 2.5–3.5 h 逐打印门控 + 重建验证；B 约 1 h；C 约 1–1.5 h）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（第 1 轮 engineer 自审 / reviewer 验收在此追加，每轮 ≤40 行）
