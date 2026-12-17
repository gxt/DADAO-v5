# m22-linux-005: Wuqing Vast FPGA 启动 Linux 到 busybox shell

**模块**：linux
**项目里程碑**：M22
**依赖**：`m22-chipyard-023`、`m22-chipyard-024`、`m22-testcases-010`、`m22-linux-003`、`m22-linux-004` 均已合入 master
**可并行分片**：否（Wuqing FPGA bit 板上/运行期单写者）
**预估**：8–16 h
**档位**：大改（板级 Linux bring-up + 证据，复核 ≤90 min）
**状态**：已验证
**派发条件**：无

## 背景

- Wuming Vast 已通过 `m22-linux-001/002/003/004` 打通「TSI→DDR 装载 + Linux BootROM + semihost 宿主通道 + minifs 外部 initramfs + busybox shell」；Wuqing Vast 在 023/024/010 后应复用同一套 Linux 镜像、minifs、BootROM、semihost ABI 和板级工具，只换 Wuqing core 配置。
- 重点风险是 Wuqing 在 Vast/Linux 下的实机行为：用户态定时器中断入口/`GewuFile` 异步边界、I/D cache + PTW/页表维护与 semihosting D-cache clean、TSI/DDR 大流装载、S/U 模式切换及 `cfx_cache` supv 权限；这些需要 Wuqing 新 bit 上板实测，不能只用 Wuming 结果替代。
- 当前 master 已交付 Wuqing Vast 50 MHz bit：md5 `a0d2203e7f7ed5f6fcdc307007f36eed` / payload `befe1d0d37d7` / 8,977,892 B（50 MHz 核组 WNS +1.925、全设计 +0.126、0 failing）；024 板上已过 Linux k0 marker、Vast semihost script（`semihost-vast\n!hello\nOK\n` rc=0）、`arch-power-001`、`arch-hmon-001`。`tdd/unit/host/board_linux_run.py` 的 `wuqing` profile 当前 `bit_md5=None`（交本任务填 pin）；`fpga_linux_shell.py --core wuqing` 当前缺默认 bit 报 rc=2，支持 `--bit/--expect-bit-md5` 显式传入。

## 目标

1. **复用 Linux 镜像/宿主链**：使用 003 的外部 initramfs 内核 + minifs（完整 busybox 425 applets，不 fork/裁剪）与 `bootrom.vast.linux.fpga.img`；通过 TSI 将 kernel/minifs/boot info 装入 DDR、放核，跑 `power → hmon_k0 → smon_k0 → Wuqing kernel` 到 `/init` → busybox shell；不新建第二镜像链/minifs 配置，默认只写装载（记录 wall time 在 6–25 min 口径内）。
2. **Wuqing FPGA Linux 启动**：基于 024 Wuqing Vast 50 MHz bit（或本任务为修 Wuqing 特定 RTL 缺陷重建的 bit，须记录 md5/payload/WNS/资源）；板上新 attempt（Board 锁）看到 `/init` 挂载、`busybox --install`、`dadao#`/shell；执行最小固定脚本（如 `echo ...; exit 7` 或与 003 相同）并收到 guest 退出码；交互式 shell 喂一行命令看到回显/输出。
2a. **显式可查看的 Wuqing Linux+交互式 shell 命令**：接通 `tdd/unit/host/fpga_linux_shell.py --core wuqing` 与 `make fpga-linux-shell CORE=wuqing`（复用 004 的脚本/Makefile 目标与 Board 锁/TSI/semihost 交互实现）；与 004 一致，入口在**主控机**运行，经 ssh/scp 驱动 `fire` 上的 Vivado Lab/`dadao_tsi_host`，主控机终端经 `ssh -tt` 进入 guest `/bin/sh`；`--print-plan` 打印 Wuqing bit md5/payload、image/initramfs、主控机侧命令/scp staging/fire 侧 program+host 命令/Board 锁/remote+tty；真实本地 tty 能进入 Wuqing guest `/bin/sh` 交互执行并退出返回码；README/Makefile help 同时列出 `CORE=wuming` 与 `CORE=wuqing` 两条显式命令及 `--print-plan`/`--help` 用法。
3. **跨平台参照**：同一 vmlinux+minifs 镜像在 QEMU/gem5 Vast 跑相同命令（既有 003 已证明同一 ABI；本任务确认 Wuqing 镜像未分叉、记录 QEMU/gem5 参照输出/rc）。
4. **失败语义/可达 FAIL**：坏/截断 initramfs、坏 boot info、旧/未绑定 Wuqing bit 等至少两路失败/注入（红→`cp`+md5 还原→绿）；板上失败保留日志/JSON。
5. **Wuqing 特定缺陷处置**：如板上暴露 Wuqing 异步中断/cache/PTW/semihost 组合缺陷，最小修复并回归；涉及共享 Gewu 语义/接口改动转 023 或停下请示，不改 ISA/ABI/sdd 语义；若需重建 bit 记录新 bit 绑定。
6. **基本命令/交互回归与显式入口**：至少固定脚本命令（echo/exit 码、至少覆盖 004 的最小命令集或调用 004 runner 的 Wuqing 参数）与交互式 shell 冒烟；验证 `fpga_linux_shell.py --core wuqing --print-plan` 与 `make fpga-linux-shell CORE=wuqing` 的可见输出，并完成一次真实本地 tty 交互会话（transcript/rc）；完整命令集若由 004 runner 覆盖则贴 rc/输出（可把 Wuqing 选择参数加入 runner 的最小改动）。
7. **证据/门控**：运行期证据目录内 `run.sh` 覆盖镜像/bit 绑定、板上 boot/脚本/交互/失败语义、门控、注入；9 门控+manifests rc=0；更新相关 README/doc/changelog 最小事实；完成区 ≤30 行、不写运行期路径；不提交 git。

## 验收（逐条贴真实 rc/输出）

1. 镜像/bit：复用 003 vmlinux/minifs 的 md5/大小；Wuqing bit md5/payload/大小（本地=板端）、WNS/TNS/资源；若重建 bit 给原因/差异。
2. 板上：boot 日志 `/init → busybox sh`、shell 提示符、固定脚本输出/guest rc、交互 transcript、装载 wall time；所有记录 bit md5 绑定。
3. QEMU/gem5 同镜像参照输出/rc；坏 boot info/截断 initramfs 失败语义；至少一路注入红→还原绿。
4. 基本命令/交互回归（004 runner 或本任务最小集）rc/输出；`make fpga-linux-shell CORE=wuqing`/`--print-plan`/真实 tty 交互证据；门控+manifests rc=0；完成区≤30 行、无运行期路径、不提交 git；变更集对账与遗留。

## 约束

- 独立 worktree；chipyard 若需改补丁用 `tools/infra/private_source.sh chipyard m22-linux-005` + `make_patch`；不提交 git。
- 不改 `sdd/spec`/`sdd/contracts` 语义与版本；不改 guest ABI/minifs busybox 全量口径；不新增第二 FPGA config（唯一 WuqingVastFPGAConfig 由 024 提供；若需临时 boot payload 仅用于诊断，不作为第二 config）。
- 板级按 `Process-07`：JTAG 烧录可远程自动，上下电/拔插/复位须用户确认；Board 锁；server208/fire 与其他任务串行；临时目录 `/tmp/opencode/m22-linux-005/`。
- 新文件落点沿现有 `tdd/unit/host/`、`kernel/tools/linux/`、`Makefile` 的 `fpga-linux-shell` 目标或 004 runner；完成区不写运行期路径。

## 待裁定

- 若 Wuqing Linux 启动必须改共享 BootROM/semihost ABI 或 add 新平台差异，先停下说明，不私自改契约；板上若需降频/改容量按既有口径请示。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 rc=0：122/122 checks（`board_linux_run --selftest` 22/22；wuqing/wuming preflight PASS；`--core wuqing --print-plan` rc=0、`make fpga-linux-shell CORE=wuqing` plan rc=0、wuqing 拒绝 Wuming bit 覆盖 rc=2；QEMU/gem5 同镜像 15/15 rc=7 且 post-`/init` 101 B 相等、QEMU 截断 rc=10；11 门控 + manifests rc=0；`git diff --check` rc=0；主工作树执行 rc=2 拒绝；9 变更文件与完成区对账）。`run.sh --inject` rc=0：suite-output/suite-exit/bit-bind/old-wuqing-bit/bad-initramfs 五路红→`cp`+md5 还原→绿（24/24 checks）。`--verify` 清空临时/私有树后重建仍 rc=0（122/122）。
**测试结果（板上）**：新 bit 新 attempt（Board 锁、PROGRAM OK，bit 本地=板端 md5 `de5bffeafec4608bb76693b4bf80e262`）固定命令套件 20/20 PASS、guest exit 7、load `total_write_s=936.96`（kernel 738.21+initramfs 192.89+bootinfo 5.86）、wall 1785.04 s；真实 tty 经 `fpga_linux_shell.py --core wuqing`→`ssh -tt fire`→`dadao_tsi_host --semihost-interactive` 进入 guest `/bin/sh`，`echo DADAO-LINUX-SHELL-OK` 回显/输出、`busybox --list | grep -x sh`→`sh`、`exit 7` 返回 rc=7；截断 initramfs `host_rc=2`/`INITRAMFS-FORMAT`/`trace_writes=0`/`released=false`；坏 boot info `wait_rc=3`；读码探测旧 bit `R10-FAIL`（host_rc 0xE3）、新 bit `R10-OK`（rc 0）。
**测试结果（bit）**：为修 Wuqing 特定 RTL 缺陷重建唯一 `WuqingVastFPGAConfig` 50MHz bit（server208，payload `65597914ade8`/manifest `65597914ade83a6b7e3cc523e845e044`，synth runtimeoptimized/place ExtraTimingOpt/route RuntimeOptimized，8903 s，EXIT 0/FLOW_OK）：50MHz 核组 WNS `+1.693`/TNS 0/0 failing（373846 端点）；全设计/200MHz 组 WNS `-0.182`/TNS `-1.186`/11 failing（均 `clk_pll_i` MIG/AXI，非 50MHz 核组；50MHz 口径按板上通过接受）；LUT 154647/FF 136420/BRAM 205/DSP 38；DRC 0 error/0 critical；bit 8,950,608 B md5 `de5bffeafec4608bb76693b4bf80e262`；payload gen 较 024 仅 `WuqingId.sv`/`WuqingExecute.sv`/`WuqingCore.sv` 变化。复用 003 vmlinux md5 `61f85ccce2401f5cf2813445a8f0b226` / 9,397,904 B、minifs cpio md5 `77b655f6ebd3ed20710efa93173ff97e` / 2,156,588 B（425 applets）；BootROM/镜像链未分叉。
**修改文件**：`Makefile`、`tdd/unit/host/{README.md,board_linux_run.py,fpga_linux_shell.py}`、`docs/core-wuqing-microarch.md`、`hdl/chipyard/changelog.md`、`hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/{WuqingId,WuqingExecute,WuqingCore}.scala.patch`、本任务书。
**验收结果**：① 复用 003 镜像/BootROM/minifs 与 004 工具链，未 fork/裁剪；wuqing profile pin 与 bit 产物解析接通，默认入口可用且缺产物/错 bit 显式失败。② 板上新 bit 启动 `/init→busybox sh`、固定套件 20/20 PASS 且 guest exit 7、真实 tty 交互 rc=7、失败语义（截断/坏 bootinfo）与旧/新 bit 探测差异均实测；所有记录绑定 bit md5 且本地=板端。③ 显式入口 `--print-plan`/`--help`/Make help 同时列 wuming/wuqing，真实 tty 会话已抓 transcript/rc。④ QEMU/gem5 参照 rc=7、输出一致；五路注入红→还原→绿；11 门控 + manifests + patch-tree/source-state rc=0；完成区 ≤30 行、无运行期路径。⑤ 发现并最小修复 Wuqing Vast 直连 semihost `rd8` 目的声明缺陷（仅 Wuqing `WuqingId`/`WuqingExecute`/`WuqingCore`），未改共享 Gewu/ABI/BootROM/镜像/sdd 语义；重建 bit 绑定已记录。不提交 git。
**新发现/坑**：1) Wuqing Vast `trap cfx_hmon, 0x3FF00` 在 MEM SEMI 写回 `rd8`，但 ID `dstInfoNow` 与 EX 重算的 `out.dstInfo` 均无目的；`dadao_semihost_readc` 的 `trap; cmp.si rd4, rd8, 0` 在应答前锁存旧 `rd8`，busybox 行编辑把输入全渲染 `?` 并挂到 60 min 超时；既有 `semihost_vast.S` 因 trap 与 `rd8` 消费间有 2 条无关指令未暴露，且 `rd2rd` 源在 MEM 读所以也掩盖；探测须用紧跟 trap 的 `cmp` 读 `rd8`。2) 只在 ID 声明目的不够：`WuqingExecute` 会按 `c.wbEn/isLoad/...` 重算 `out.dstInfo`，EX/MEM/WB 阶段冒险与 WB scoreboard 必须同口径声明；首次仅改 ID 的 bit md5 `dda7402a…` 在板上仍失败。3) 仿真里 WumingSemi 直答延迟短，hmon 探测对新旧冒险不敏感；板上 UART/TSI 慢应答才稳定复现。4) `run.sh` 门控 `check-patch-tree`/`check-source-state` 须对任务私有 chipyard 源树（`DADAO_SOURCE_ROOT`）执行，共享源树滞后于任务补丁会假红；已加私有树自动重建并实测清理后 `--verify` rc=0。5) `board_vast_linux.py marker-bad-bootinfo` JSON 不含 bit_md5 字段，证据以独立板端 md5 与 README 绑定核验。6) Wuqing 板上固定套件 20/20 总耗时约 30 min（load 937 s + suite ~848 s，guest 较 Wuming 略慢）。
**遗留问题**：全设计/200MHz 组 WNS `-0.182`/TNS `-1.186`/11 failing 记录在案（全部在 200MHz `clk_pll_i` MIG/AXI，50MHz 核组 `+1.693`/0/0，按用户“50MHz 板上通过即接受”口径放行；如需 200MHz 闭合另立任务）；旧 024 bit（`a0d2203e…`）作为此前基线与注入反例保留在其运行期证据中；无未修自审 finding；未提交 git。

## 审阅记录

### 第 1 轮 engineer 自审

逐行审查三处 RTL 声明改动、`board_linux_run.py`/`fpga_linux_shell.py` profile/证据脚本与文档，核对 bit 绑定、失败语义、注入还原、注释（无任务号/辩解型）与完成区。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 仅声明 ID `dstInfoNow` 的 bit 上板 Linux 仍超时，`WuqingExecute` 重算 `out.dstInfo` 覆盖为无目的 | ✅已修 | `WuqingExecute(useVM)` 对 semihost trap 在 `outDstEn`/`dstInfo.grp0/idx0` 声明 RD8，`WuqingCore` 传参 | 读码探测旧 bit `R10-FAIL`/新 bit `R10-OK`；Linux 固定套件 20/20 PASS |
| F2 读码探测证据缺 `new-bit.rc`，check.py probes 断言恒假 | ✅已修 | 由 `run.sh --failures/--probe` 统一产出 json/rc/remote md5 | probes 5/5 PASS；旧 bit FAIL/新 bit PASS |
| F3 坏 bootinfo JSON 无 bit_md5 字段，证据误要求 JSON 字段 | ✅已修 | check.py 改核独立板端 md5 与 `wait_rc=3` | failures 组全 PASS |
| F4 门控默认拿共享源树校验任务 chipyard 补丁致 patch-tree/source-state 假红 | ✅已修 | run.sh `ensure_private` 自动重建私有源树并对两门控设 `DADAO_SOURCE_ROOT` | 清空临时/私有树后 `--verify` 122/122 rc=0 |
| F5 文档/README 需更新新 bit md5/payload/根因与限制 | ✅已修 | 更新 host README、`docs/core-wuqing-microarch.md`、chipyard changelog | 文档无任务号入正文规则冲突；门控 rc=0 |

**自主审查结论**：改动限定在 Wuqing 核 `WuqingId/WuqingExecute/WuqingCore` 声明与主机 runner/入口/文档；未改共享 Gewu/ABI/BootROM/镜像/sdd 语义；证据默认段、注入段、门控、清理后重建、主树拒绝均真实执行；完成区 ≤30 行且无运行期路径；未提交 git；状态置待验收。

## 审阅记录

### 第 1 轮 reviewer 验收

**重跑记录**（仓库根执行运行期证据目录内的 `run.sh`）：
- `run.sh --verify`：122/122 checks passed, 0 failed, rc=0（selftest 22/22、preflight wuqing/wuming、plan wuqing/make/wuming/help/wrong-bit rc=2、private-source rc=0、11 门控 rc=0、git-diff-check rc=0、evidence-check rc=0）
- `run.sh --inject`：INJECT SUMMARY: PASS, rc=0（suite-output/suite-exit/bit-bind/old-wuqing-bit/bad-initramfs 五路红→cp+md5 还原→绿）
- 独立反例注入（bit 追加 1 字节）：red_rc=1（`bit: md5 5dc937e897a1d83f2d37ca4b77edaab5 != expected de5bffeafec4608bb76693b4bf80e262`）→ cp+md5 还原（de5bffeafec4608bb76693b4bf80e262）→ green_rc=0
- `fpga_linux_shell.py --core wuqing --print-plan` rc=0（bit md5/payload、image/initramfs、主控机命令、scp staging、fire program/host、Board 锁、remote/tty 齐全）
- `fpga_linux_shell.py --help` rc=0（列 wuming/wuqing）；`make -s help` rc=0（列 `fpga-linux-shell CORE=wuming|wuqing`）
- `fpga_linux_shell.py --core wuqing --bit <vmlinux> --print-plan` rc=2（`bit: md5 61f85ccce2401f5cf2813445a8f0b226 != expected de5bffeafec4608bb76693b4bf80e262`）
- `fpga_linux_shell.py --core wuming --print-plan` rc=0（Wuming bit pin 不回归）

**RTL 修复核验**：`WuqingId` `semiWin` 条件与 `WuqingMemory.semiWindow` 一致（`useVM` 门控）；`dstInfoNow` 对 `semiWin` 置 `en=true, grp0=RD, idx0=8, single=false, block=false, two=false, load=false, blkCount=0`。`WuqingExecute` `isSemiTrap` 同条件；`outDstEn` 含 `isSemiTrap`；`out.dstInfo.grp0/idx0` mux 到 RD/8。`WuqingCore` 传 `params.useVM`。链路 ID `dstInfoNow`→`phaseDstInfo`→`id2ex.dstInfo`；EX `out.dstInfo`→`ex2mem.dstInfo`→MEM `cur.dstInfo`→WB scoreboard `wbDst`；`single=false` 阻止前递（`exBlk=true`），`en=true` 启用 WAW 冒险。Tiny 不回归（`useVM=false` 时恒 false）。未改共享 Gewu/ABI/BootROM/Linux 镜像/sdd。

**输入绑定核验**：bit md5 `de5bffeafec4608bb76693b4bf80e262` 本地=板端，8,950,608 B；payload `65597914ade8`/manifest `65597914ade83a6b7e3cc523e845e044`，EXIT 0/FLOW_OK，8903 s；50MHz 核组 WNS +1.693/TNS 0/0 failing（373846 端点）；全设计/200MHz 组 WNS -0.182/TNS -1.186/11 failing（均 `clk_pll_i` MIG/AXI）；资源 LUT 154647/FF 136420/BRAM 205/DSP 38；DRC 0 error/0 critical。板上：固定套件 20/20 PASS、guest exit 7、total_write_s=936.96（kernel 738.21+initramfs 192.89+bootinfo 5.86）、wall 1785.04 s；真实 tty `DADAO-LINUX-SHELL-OK`、`busybox --list | grep -x sh`→`sh`、`exit 7` rc=7；失败语义截断 initramfs host_rc=2/INITRAMFS-FORMAT/trace_writes=0/released=false、坏 boot info wait_rc=3；探针旧 bit R10-FAIL（host_rc 0xE3）、新 bit R10-OK（rc 0）；QEMU/gem5 同镜像 15/15、guest exit 7、post-/init 101B 相等、QEMU 截断 rc=10。

**约束核验**：变更集 10 文件（9 实现 + 任务书），与完成区一致；无 spec/contracts 改动；完成区 7 行 ≤30 行；无运行期路径（`check-knowledge-refs` rc=0）；无任务号/辩解型注释入正文；无遗留板级进程/Board 锁占用（`fuser .dadao/board.lock` rc=1，无进程）。

**判决**：Accepted

**非阻断 finding**：① 全设计/200MHz 组 WNS -0.182/TNS -1.186/11 failing（均 200MHz `clk_pll_i` MIG/AXI），50MHz 核组 +1.693/0/0 且板上通过；建议另立任务闭合 200MHz 时序。② 完成区「修改文件（11）」与实际 10 文件（9 实现 + 任务书）不符，属文档级笔误，不影响验收。
