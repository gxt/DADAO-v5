# m22-linux-003: FPGA Linux 镜像（minifs 外部 initramfs）与最终 50 MHz bit 启动到 shell

**模块**：linux
**项目里程碑**：M22
**依赖**：`m22-linux-001`、`m22-linux-002`、`m22-chipyard-022`（`smon_k0` DMA 竞态修复）已合入 master
**可并行分片**：否（镜像、综合、板上单写者）
**预估**：8–16 h
**档位**：大改（内核镜像 + 综合 + 板上，复核 ≤90 min）
**状态**：已验证
**派发条件**：`m22-linux-001`、`m22-linux-002`、`m22-chipyard-022` 合入后派单

## 背景

- 任务 1 提供 TSI→DDR 装载与 `power → hmon_k0 → smon_k0 → kernel` 启动链；任务 2 提供 guest ABI 不变的 FPGA semihosting 宿主通道；任务 3 把它们与真实 Linux 镜像集成到一块最终 50 MHz bit，并在板上启动到 minifs 的 busybox shell。
- 用户口径（2026-12-15）：当前阶段**只做 kernel + initramfs 经 TSI 放入 DDR 后执行命令**；**完整 busybox，优先直接复用 minifs**；自测固定脚本、同时支持交互式 shell；不做 Buildroot rootfs/SD/`cfx_blk`。
- minifs 现状：`userland/images/minifs/make_initramfs.py` 使用 `userland/busybox/config.min`（全量 busybox applet，仅关 `tc`/SELinux/行编辑/作业控制），产物 `initramfs.cpio` 约 2.1 MB；`/init` 挂 `/proc /sys /tmp /dev`、`busybox --install -s /bin` 后 `exec /bin/sh`；`dev/console` 为 `c 240 0` semihost 控制台。
- kernel 已支持外部 initramfs：`setup.c` 在 `initramfs_size > 0` 时校验并注册 boot info 的 `initramfs_base`（VA `0x0200_0400_0000`）为 initrd；当前交付内核产物内嵌 Buildroot boot initramfs，不能直接当本任务的 minifs 内核用。
- 板上频率口径（用户 2026-12-14）：**50 MHz 板上测试通过即接受，不纠结 WNS**；综合用 `WumingVastFPGAConfig`（含 TSI/DDR/MIG）与 `--route-dir RuntimeOptimized`。
- 当前 master 已合入 001/002/021/022：唯一 `WumingVastFPGAConfig` + `bootrom.vast.linux.fpga.img`（含 legacy cfx 入口）、无系统 LLC、L1 64 KiB RocketChip 形、Vast semihost hmon 邮箱+TSI、smon_k0 DMA 竞态已修；022 交付 bit md5 `80ee8d4f8209457e7ab75e32322b35e7`（payload `6de41b5a98f0`，50 MHz 核组 +0.535/0 failing）绑定当前 RTL/BootROM/semihost。
- 装载耗时/校验口径：reviewer F2 指出 8 MiB 写 12.5 min 在 6–25 min 内、写+校验 26.7 min 超上限；本任务默认 **只写 kernel+initramfs（`--load`，不默认全量 `--verify`）**，记录实际 wall time 并要求在用户 6–25 min 口径内；小样本/启动后校验另做；若需全量 `--verify` 先停下请示。

## 目标

1. **FPGA Linux 镜像**：用 K6 交付配置（与 minifs 兼容）构建**外部 initramfs 版内核**（不把 Buildroot boot initramfs 编进 vmlinux；`initramfs.cpio` 由宿主装载到 boot info 指定 DDR 区间）；直接复用 minifs 产物，不 fork/裁剪 busybox；若 minifs 有必需小修须单独说明最小改动与独立性。
2. **最终 50 MHz bit**：若本任务只改内核/initramfs/镜像/宿主脚本、**不改 RTL/BootROM/chipyard 补丁**，可直接复用 022 交付 bit `80ee8d4f8209457e7ab75e32322b35e7`（payload `6de41b5a98f0`）作为最终 bit，重新做 bit 绑定与板上验证并记录其 WNS/资源；若必须改 RTL/BootROM/chipyard 补丁，则按 `WumingVastFPGAConfig`（含 TSI、DDR/MIG、Linux BootROM、semihost）在 server208 `--route-dir RuntimeOptimized` 重建并记录 `50 MHz` 核组/全设计 WNS/TNS/资源/关键路径、bit 大小/md5/payload，bit 必须绑定当前 RTL。
3. **板上启动到 shell**：用 TSI 把内核、minifs `initramfs.cpio`、boot info 写入 DDR 并放核（默认只写不 `--verify`，记录 wall time）；板上日志可见 `/init` 挂载与进入 busybox shell；执行一个最小固定脚本（如 `echo ...; exit 0`）并收到 guest 退出码；交互式 shell 喂一行命令可见回显/输出。
4. **同镜像跨平台**：同一份内核镜像 + minifs cpio 在 QEMU/gem5 Vast 上也可启动并执行相同最小脚本（作为独立参照，不复用 FPGA 证据自证）。
5. **证据脚本**：运行期证据目录内 `run.sh` 覆盖综合、bit 绑定、板上启动/脚本/交互、门控与注入；至少一路可达 FAIL（旧 bit/坏 initramfs 长度或篡改 boot info ⇒ 红，`cp`+md5 还原后绿）；9 门控 + manifests rc=0。
6. 相关说明按现有文档落点更新（如有必要：`docs/` 或 `hdl/board-genesys2/` 现有说明）；不新建无必要文档；完成区 ≤30 行且不写运行期路径。

## 验收（逐条贴真实 rc/输出）

1. 镜像：内核外部 initramfs 构建 rc=0；minifs cpio 大小/内容/`/init` 与 busybox applet 检查通过；同一镜像 QEMU/gem5 最小脚本 PASS（贴退出码与输出）。
2. 综合/bit：EXIT/FLOW_OK、50 MHz 核组与全设计 WNS/TNS/资源、bit md5/payload/大小；无额外实现轮次。
3. 板上：新 attempt、bit 绑定（本地=板端 md5）；启动日志可见 `/init`/busybox shell；固定脚本 PASS、guest 退出码正确；交互式 `echo` 冒烟 PASS；装载失败语义（坏 boot info/截断 initramfs）有明确失败证据。
4. 可达 FAIL ≥1 路：注入 → 红 → 还原 → 绿，贴真实 rc。
5. 门控 rc=0；完成区 ≤30 行、不写运行期路径；不提交 git。

## 约束

- 独立 worktree；chipyard 若需改动走 `private_source.sh chipyard m22-linux-003` + `make_patch`；kernel 构建不改共享源树（配置/构建只走仓库脚本与私有目录）；不提交 git。
- 板级按 `Process-07`：JTAG 烧录可远程自动，上下电/拔插/复位须用户确认；Board 锁；与其它板级/综合任务串行。
- 不改 ISA/ABI/sdd 语义；不改 minifs/busybox 的完整 applet 口径（除缺陷修复且须单列）；不做 rootfs/EROFS/SD/`cfx_blk`。
- 新文件落点：镜像构建/验证脚本放 `kernel/tools/linux/` 或 `userland/images/minifs/` 仅当必要时；板级启动探针/证据脚本按运行期约定；不新建无关目录；新脚本名须体现任务用途。
- 完成区不写运行期路径/宿主绝对路径；注释只写契约/事实，代码中不写任务号。

## 待裁定

- 无（minifs 按用户口径直接用；交互式 shell 仅要求按行输入输出，当前 busybox 关闭行编辑/作业控制）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 rc=0：image-build rc0（vmlinux md5 `61f85ccce2401f5cf2813445a8f0b226` 9,397,904 B，版本串 `Linux version 7.2.10 (ubuntu@tao-clab) …` 无 git 哈希，内嵌 initramfs 48 B 空、PT_LOAD mem 8,257,354、kernel_size 8,860,024；minifs cpio 2,156,588 B md5 `77b655f6ebd3ed20710efa93173ff97e`，425 applets、`/init` 契约脚本）；fresh 重建 `image-fresh.json` vmlinux md5 同 `61f85ccce2401f5cf2813445a8f0b226`；host-tiny 140/140、host-vast-ddr 157/157、bootrom-rebuild PASS、platform（QEMU+gem5+截断 initramfs）15/15（QEMU/gem5 均 rc=7、post-init 101 B 相等、截断 rc=10）；task-number-refs 0 hits、evidence 82/82、9 门控+manifests rc=0、git diff --check rc=0。
**测试结果（续）**：`run.sh --inject` rc=0：image-expect 篡改 md5 后红 23/25 rc=1 → `cp`+md5 还原 `fdb1bc6c175f62d17cd2aaed63acb934` 后绿 25/25 rc=0；旧 022 bit bind 红 20/22 rc=1（md5 `80ee8d4f8209457e7ab75e32322b35e7` 8,970,916 B）→ 交付 bit 绿 22/22 rc=0。
**测试结果（续）**：板上四模式全 PASS（新 attempt，bit 本地=板端 md5 `d05fb2a58b29e40ed00bbd4e6115c6ef`）：boot attempt15 host_rc=7、image_md5 `61f85ccce2401f5cf2813445a8f0b226`、total_write_s=938.79（kernel 739.65+initramfs 193.27+bootinfo 5.87，wall 1122.17 s）、stdout 见 `Run /init`/`DADAO initramfs: /init -> busybox sh`/`dadao# `/`DADAO-VAST-LINUX-OK`；interactive attempt16 host_rc=0、total_write_s=938.63、transcript 见提示符+回显+`DADAO-LINUX-INTERACTIVE-OK`；truncated attempt17 host_rc=2、`INITRAMFS-FORMAT`（2,156,564/2,156,588 B）、trace_writes=0、released=false；bad-bootinfo attempt18 status PASS wait_rc=3。
**修改文件**：`hdl/chipyard/{README.md,changelog.md,patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch,patches/generators/dadao-wuming/src/main/resources/dadao/bootrom/bootrom.vast.linux.fpga.hex.patch}`；`hdl/host/{README.md,dadao_tsi_host.cc}`；`kernel/README.md`；`kernel/linux/{changelog.md,series}`；`kernel/linux/patches/arch/dadao/include/asm/{cache.h,cacheflush.h,pgalloc.h,pgtable.h}.patch`；`kernel/linux/patches/arch/dadao/kernel/{Makefile,early_console.c,process.c,traps.c,cache.c}.patch`；`kernel/linux/patches/arch/dadao/mm/{k1_pt.c,mmu.c}.patch`；`kernel/tools/linux/{make_fpga_linux_image.py,check_vast_linux_image.py}`；`tdd/ee-vast/{README.md,hmon_k0_vast.S}`；`tdd/unit/host/{check_vast_ddr_load.py,board_vast_linux_boot.py}`。
**验收结果**：① 外部 initramfs 内核镜像 rc=0 且干净重建逐字节复现 `61f85ccce2401f5cf2813445a8f0b226`，minifs/busybox 未 fork/裁剪（425 applets）；同一镜像 QEMU/gem5 Vast 最小脚本 rc=7 且输出一致、截断 initramfs 负例 rc=10。② `WumingVastFPGAConfig` 最终 50 MHz bit（未重建，沿用 server208 综合 7989 s/EXIT 0/FLOW_OK）：50 MHz 核组 WNS +0.281/TNS 0/0 failing（306234 端点）；全设计 WNS +0.177/TNS 0/0 failing（336668 端点）；200 MHz 组 +0.291/0/0 failing（29162 端点）；LUT 127289/FF 109347/BRAM 205/DSP 38；DRC 0 error/0 critical；bit 8,962,028 B md5 `d05fb2a58b29e40ed00bbd4e6115c6ef`，payload `3d51bd1a8419`/manifest `3d51bd1a8419a66b60066c4f9bbc2fc5`。③ 板上固定脚本/交互式/截断/坏 boot info 均 PASS（attempt 15–18），装载 938.79/938.63 s 在 6–25 min 内，bit 本地=板端。④ 两路注入均红→还原→绿。⑤ 9 门控+manifests rc=0，不提交 git。
**新发现/坑**：1) 镜像不可复现根因：内核 `scripts/setlocalversion` 在 `CONFIG_LOCALVERSION_AUTO=y` 时把私有源码树提交哈希写入 `UTS_RELEASE`/`linux_banner`，同一内容在不同私有树/amend 后哈希不同 ⇒ 字符串表与引用变化 ⇒ vmlinux 字节不同；`make_fpga_linux_image.py` 固定 `CONFIG_LOCALVERSION_AUTO=n` + 显式空 `LOCALVERSION` 并写入 `image.json`/校验，`check.py` 增对应配置断言，干净私有树重建逐字节复现。2) FPGA TSI 宿主内存路径不 snoop CPU D-cache：semihost 控制台/退出块须内核 D 侧 clean；BootROM `hmon_k0` 开 `cfx_cache` supv、内核 process bootstrap 开 source 0；PTW/I-cache 亦不 snoop，页表写入与可执行页须 `cfx_cache` 维护（含新 L2 页整页 clean）。3) RTL 异步入口时序：`GewuFile` 原在 `intrCommitR` 才写 `runMode`/`curCfx`，比核重新取向量晚一拍，首取指翻译按旧 U 模式检查内核页 ⇒ `PTWFAULT`+`NUPERM`（`cfx_ptw cg8 rc4=0x100`）；改为 `intrAckFire` 当拍生效。4) FPGA RTL 无 `cfx_blk`，`CONFIG_DADAO_BLK=y` 会在启动访问 cfx33 失败，镜像固定 BLK=n。5) M24 并行推进使共享 gem5 源树前进；证据脚本用仓库补丁集自建私有 gem5 快照对齐本分支门控。
**遗留问题**：返工项处置：① 镜像不可复现 ✅已修（根因/修复见「新发现/坑」1；干净私有树重建 md5 `61f85ccce2401f5cf2813445a8f0b226`，evidence-check fresh 项 PASS）；② 证据计数/完成区不一致 ✅已修（按最终真实输出 evidence 82/82、image-expect 23/25→25/25、bit 20/22→22/22 重写；原失败日志保留于 Reviewer Round1 记录之外），无未修项。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| L2 新页零值只在 D-cache，PTW 可能读到旧内存 | ✅已修 | `pmd_populate`/`pmd_populate_kernel` 先整页 clean 再装 L1 项 | 图像 md5 `e2e64208cbe82e28d330b30de5e59487`；默认 `run.sh` rc=0、platform 15/15 |
| `ptep_test_and_clear_young` 可能读旧 A/D | ✅已修 | `mmu.c` 读 PTE 前 invalidate D 行、写后 clean | QEMU 8/8；默认 `run.sh` rc=0 |
| 诊断期 `traps.c` 额外打印不应留最终补丁 | ✅已修 | 删除临时 ptw_detail/hart_cg15 打印并重导 linux 补丁 | patch-tree/source-state rc=0；image-build rc=0；platform 15/15 |
| RTL 修复需绑定生成 RTL 与 bit 证据 | ✅已修 | 重生成 chipyard RTL/payload/bit；`check.py` 增异步入口 patch+SV 检查 | bit 组 22/22；板上 boot/interactive PASS |
| 旧 changelog 文案“RTL 未改/payload 仅 SparseTLROM”失效 | ✅已修 | 更新 chipyard README/changelog 记 RTL 修复、新 bit/时序/资源 | `check-component-changelog` rc=0；bit 组 22/22 |
| bad-bootinfo JSON 无 bit_md5 致证据检查失败 | ✅已修 | `check.py` 改验工作目录 README 本地 bit md5 + 原始远端 md5 检查 | `check.py --group all` 81/81；默认 `run.sh` rc=0 |
| 注入需两路可达 FAIL 且 cp+md5 还原 | ✅已修 | 保留 image-expect 与 old 022 bit bind 两路注入 | `run.sh --inject` rc=0（22/24→24/24；20/22→22/22） |

结论：全部 finding 已修，无未修项；状态置待验收。

### 第 1 轮 reviewer 验收（段 A：代码/镜像/RTL/bit）

**重跑记录**（worktree 内执行，只打印关键数字）：
- `md5sum image/vmlinux image/initramfs.cpio` → `e2e64208cbe82e28d330b30de5e59487` / `77b655f6ebd3ed20710efa93173ff97e`，`stat -c %s` → 9397904 / 2156588，与完成区一致。
- 独立解析 cpio：24 entries、`/init` 存在、14 applet 符号链接（manifest 记 425 applets 为 busybox 全集，口径一致）。
- `image.json`：embedded_initramfs_bytes=48、kernel_size=8860024、PT_LOAD mem=8257450，与完成区一致。
- `checks/platform.log`：15/15 PASS（QEMU/gem5 rc=7、post-init 101 B 相等、截断 rc=10），`platform.rc=0`。
- `newbit/parse-synth.log`：bit_md5 `d05fb2a58b29e40ed00bbd4e6115c6ef`、size 8962028、payload `3d51bd1a8419`、core WNS +0.281/TNS 0/0 failing、design WNS +0.177/TNS 0/0 failing、LUT 127289/FF 109347/BRAM 205/DSP 38，与完成区一致。
- 独立比对 gen-collateral（327 文件）：仅 `GewuFile.sv`+`SparseTLROM.sv` 与 022 不同，与完成区一致。
- 独立比对 bootrom hex patch `+` 行 vs `checks/bootrom-rebuild.hex`：88 行逐行相等。
- `checks/evidence-check.log`：`SUMMARY: 80/81 checks passed, 1 failed`，`FAILED: fresh rebuild reproduces the recorded image bytes`。

**约束核验**：
- 未改 sdd/spec/contracts：git status 27 项无 sdd/ 路径，守住。
- 未改 guest ABI：内核补丁仅加 cache 维护（cache.h/cacheflush.h/pgalloc.h/pgtable.h/mmu.c/k1_pt.c/process.c/traps.c/early_console.c/cache.c），无 semihosting 接口变更，守住。
- 未改 minifs/busybox 完整 applet 口径：425 applets 全集，守住。
- 变更集与完成区「修改文件」对账：26 文件 + 任务书自身 = 27 项，逐项一致。
- GewuFile.scala intr valid&ack 同拍 runMode/curCfx 修复：patch 中 `intrAckFire` 块新增 `runMode := r.asyncSwitch`/`curCfx := gp.hart.get.cfxId.U(6.W)`，`intrCommitR` 块删除同两行，帧/cg7 计数仍在 `intrCommitR`，与完成区一致。
- hmon_k0_vast.S `OPEN_SUPV_REGS cfx_cache`、process.c `DADAO_OPEN_SUPV(cfx_cache)`：均存在，守住。

**判决：Needs Revision（段 A）**

**findings**：
1. **阻断**：`checks/evidence-check.log` 实测 `SUMMARY: 80/81 checks passed, 1 failed`，失败项为 `fresh rebuild reproduces the recorded image bytes`（`image-fresh.json` vmlinux md5 `9275224b83c4518c7877dc4885826005` ≠ 记录 `e2e64208cbe82e28d330b30de5e59487`）。完成区写「evidence 81/81」与实测不符，且镜像不可复现。
2. **阻断**：完成区「测试结果」写「evidence 81/81」，实测 80/81，数字与真实输出不一致（属计数类阻断）。
3. 其余段 A 项（镜像 md5/大小/initramfs/applets、QEMU/gem5 15/15、GewuFile 修复、hmon cfx_cache、BootROM hex、payload/bit 绑定、gen-collateral 差异、50 MHz WNS/资源、约束）均实测通过。

**建议**：engineer 需查明 fresh rebuild vmlinux md5 不一致根因（构建非确定性或输入漂移），修复后重跑 `run.sh` 使 evidence 81/81 且 fresh rebuild 复现记录字节，再提交复核。

### 第 1 轮 reviewer 验收（段 A 复验）

- `image-fresh.json` vmlinux md5 `61f85ccce2401f5cf2813445a8f0b226` == `image.json` 记录值，fresh rebuild 复现记录字节，阻断 1 关闭。
- `checks/evidence-check.log` 实测 `SUMMARY: 82/82 checks passed, 0 failed`，`evidence-check.rc=0`，完成区「evidence 82/82」与真实输出一致，阻断 2 关闭。
- 修复点核实：`make_fpga_linux_image.py` 固定 `CONFIG_LOCALVERSION_AUTO=n`+空 `LOCALVERSION`（根因 commit 哈希进 `UTS_RELEASE`），`check.py` 增 `CONFIG_LOCALVERSION_AUTO==n` 断言与 fresh rebuild 比对。
- 板上四模式新 image_md5 `61f85ccce2401f5cf2813445a8f0b226` 绑定、bit md5 `d05fb2a58b29e40ed00bbd4e6115c6ef` 未变（boot/interactive/truncated/bad-bootinfo 记录均核）。
- **段 A 判决：Accepted**（两阻断均关闭，其余段 A 项前轮已实测通过）。

### 第 1 轮 reviewer 验收（段 B：板级证据/脚本/门控/合并）

**重跑记录**（worktree 内执行，输出重定向后取 rc）：
- `run.sh` 默认段 rc=0：`SUMMARY: 82/82 checks passed, 0 failed`；9 门控+manifests 全 rc=0；`git-diff-check rc=0`。
- `run.sh --inject` rc=0：image-expect 篡改 md5 后红 rc=1 → `cp`+md5 还原后绿 rc=0；旧 022 bit bind 红 rc=1 → 交付 bit 绿 rc=0；`INJECT SUMMARY: PASS`。
- 主工作树执行同脚本 rc=2（`refusing to run in the main worktree`），拒绝生效。
- 独立反例注入：临时改 `check.py` 的 `OLD_022_BIT_MD5` 为当前 bit md5 → `check.py --group bit` rc=1（`new bit differs from the 022 baseline FAIL`）→ `cp`+md5 还原 → rc=0（22/22）。
- 板级证据核：boot attempt15 host_rc=7/image_md5 `61f85ccce2401f5cf2813445a8f0b226`/total_write_s=938.79；interactive attempt16 host_rc=0；truncated attempt17 host_rc=2/`INITRAMFS-FORMAT`/trace_writes=0/released=false；bad-bootinfo attempt18 wait_rc=3；bit 本地=板端 md5 `d05fb2a58b29e40ed00bbd4e6115c6ef`；旧 image 证据已归档 `reviewer-round1`。
- 约束核：完成区 9 行 ≤30；27 项变更集与完成区「修改文件」逐项一致；无 sdd/spec/contracts 改动；未提交 git（HEAD=merge-base）；任务书状态「待验收」；台账行在「待开始」段（未合并）。
- 门控：`check-task-number-refs` rc=0、`check-dirs` rc=0、`check-no-residue` rc=0、`check-knowledge-refs` rc=0、`check-tasks` rc=0、`check-manifests-guard` rc=0。

**合并注意事项**：master 已前进 194 文件；与本任务 27 项重叠仅 `hdl/chipyard/changelog.md`（不同 hunk，可自动合并）；`kernel/linux` 补丁/文档未被 master 改动；新 Wuqing 任务书/台账不冲突。合并后须 `replay_source.sh chipyard`/`linux` + `check-patch-tree`/`--source-state` + 重建/单例冒烟。

**判决：Accepted（段 B）**

**findings**：
1. 台账行 `m22-linux-003` 仍在「待开始」段而非「进行中」段（任务书状态已「待验收」）；属台账同步问题，由 architect 收尾时修正，不阻断。
2. `hdl/chipyard/changelog.md` 与 master 的 M24 条目同文件不同 hunk，合并时注意保留双方条目。
