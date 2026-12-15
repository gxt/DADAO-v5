# m22-linux-002: Vast FPGA semihosting 宿主通道（guest ABI 不变）

**模块**：linux
**项目里程碑**：M22
**依赖**：`m22-linux-001`（TSI→DDR 装载与 k0 启动链）、`m22-chipyard-021`（Vast 去系统 LLC + L1 RocketChip 形 64 KiB + 唯一 Linux BootROM FPGA 配置）均已合入
**可并行分片**：否（host/固件/BootROM/chipyard 单写者）
**预估**：8–16 h
**档位**：大改（semihosting 实现 + 宿主 + 板上，复核 ≤90 min）
**状态**：待开始
**派发条件**：无

## 背景

- 用户口径（2026-12-15）：**模拟仿真与 FPGA 板上的 semihosting 实现可以不同，但对应用和内核 ABI 必须一致**——统一走 `trap cfx_hmon`（`cfxha=3`、`immu18[17:8]=0x3FF`），服务号 `rd16`、参数 `rb16`、返回 `rd8`；**不建议把 `tohost`/`fromhost` 直接带入应用/内核**。
- `contract-semihosting` 的统一 guest ABI 已存在：Linux 的 `arch/dadao/kernel/early_console.c`、`semihost_tty.c`、`traps.c` 通过该 trap 输出 printk、读 stdin、发 `SYS_EXIT`；QEMU/gem5 由实现层直答。
- 板上现状：`hdl/board-genesys2/dpi_stubs.sv` 把 `WumingSemiBlackBox` 的 `resp_valid` 恒 0，Vast FPGA 配置（`semiHostDirect=true`）的 semihosting trap 在板上无应答；Tiny 的 board 路径走 hmon 转发 + TSI 宿主轮询。
- 当前 master 已合入 `m22-chipyard-021`：Vast 全 profile pass-through（无系统 LLC）、L1 I/D 64 KiB RocketChip 形、唯一 `WumingVastFPGAConfig` 用 `bootrom.vast.linux.fpga.img`（`power → hmon_k0 → smon_k0 → kernel`，含 `hmon+0x2000` legacy 测试兼容入口），已无 `WumingVastFPGALinuxConfig`；semihosting 在板级仍是 stub，需要在本任务实现；新 bit 必须绑定本任务后的 RTL（021 bit `904063c4…` 作旧基线）。
- 任务 3/4 需要同一份内核/应用在 QEMU/gem5 与 FPGA 上跑固定脚本与交互式 shell，因此这里只解决**实现层**的应答，不改 guest ABI。

## 目标

1. **保持 guest ABI 完全不变**：应用与内核看到的仍是同一 `trap cfx_hmon` semihosting 约定（服务号/参数/返回寄存器、IP 步进/返回、`SYS_EXIT` 语义均与 `contract-semihosting` 一致）；**不新增** guest 可见的 `tohost`/`fromhost` 驱动或 mailbox 接口，不为 FPGA 分叉 Linux `semihost_tty`/`early_console`；同一份内核/应用二进制须能在 QEMU/gem5/FPGA 通用。
2. **FPGA 实现层通过 TSI 应答**：在 Vast FPGA 的硬件/固件实现层接住 semihosting trap，经 TSI-over-UART 与宿主交换控制台字节与退出码；至少覆盖内核/应用实际使用的服务（`SYS_WRITEC`、`SYS_WRITE0`、`SYS_READC`、`SYS_EXIT`/`SYS_EXIT_EXTENDED`，其余按契约表列明并 fail-closed）；服务执行语义（如读 guest 内存、退出码回传）与模拟器/规范一致。
3. **宿主侧双模式**：在 `dadao_tsi_host`/板级宿主工具中提供 semihosting 服务：
   - **固定脚本模式**：宿主把固定 stdin 脚本喂给 guest，收集 stdout 并按 guest 退出码返回，适合自动回归；
   - **交互式模式**：连接终端 stdio，实时收发字符，支持正常退出、EOF、超时与断链（DESYNC）分类；与现有 `Board` 锁/重编程协议兼容。
4. **内部握手隐藏**：如为实现选择使用内部 mailbox/协议（可复用现有 Tiny 的宿主通道机制或等价实现），只允许存在于实现层（硬件/固件/宿主之间），不得进入应用/内核 ABI、驱动或契约语义；实现须在任务书完成区说明握手位置与边界。
5. **验证**：同一 semihost 探针（复用或新增 `tdd/ee-vast` 探针）在 QEMU/gem5 与 FPGA 上输出/返回码一致；FPGA 上脚本模式与交互式模式各跑通一轮；至少一路可达 FAIL（如禁用应答器/篡改服务结果 ⇒ 超时或明确 FAIL；`cp`+md5 还原回绿）。
6. 若需新 bit：记录 bit 绑定、WNS/TNS/资源/md5/payload；与 001/003 的 bit 构建协调，避免无谓重复综合。

## 验收（逐条贴真实 rc/输出）

1. guest 二进制/内核路径无 FPGA 专用分支；QEMU/gem5 与 FPGA 对同一探针的 stdout 字节、退出码一致；`trap cfx_hmon` 入口判定与服务分派可 grep/测试验证。
2. 板上（新 attempt，Board 锁）：固定脚本模式 PASS（包括 `SYS_WRITEC`/`SYS_WRITE0`/`SYS_READC`/`SYS_EXIT`）；交互式模式可输入一行并看到回显/输出，`exit` 码正确；超时/断链有明确状态。
3. 可达 FAIL ≥1 路（注入 → 红 → `cp`+md5 还原 → 绿）及原始日志。
4. 新增/修改 host 测试 rc=0；`check_dadao_tsi_host`、`check_semihost_tohost`（Tiny 不回归）等门控 rc=0；bit 证据（如重建）完整。
5. 门控 9 项 + manifests rc=0；完成区 ≤30 行、不写运行期路径；不提交 git。

## 约束

- 独立 worktree；chipyard 补丁用 `private_source.sh chipyard m22-linux-002` + `make_patch`；host/固件直接改；不提交 git。
- 不改 `sdd/spec`/`sdd/contracts` 语义与版本号；若契约正文需要补实现说明，须保持 guest ABI 语义不变，任何版本号升级先停下请示用户。
- 禁用 `tohost`/`fromhost` 作为应用/内核接口；若实现层内部使用，不得出现在 guest 驱动/内核补丁/用户态头文件里。
- 板级按 `Process-07`：JTAG 烧录可远程自动，上下电/拔插/复位须用户确认；板锁走 `Board`；当前唯一 `WumingVastFPGAConfig`（Linux BootROM）单 bit 同时承担 Linux/cfx 回归，不新增第二 config。
- 新文件落点：host 服务/测试在 `hdl/host/` 与 `tdd/unit/host/`（如 `check_semihost_fpga.py`）；探针在 `tdd/ee-vast/`（如 `semihost_vast.S`/`.lds`，可复用现有 `semihost_tohost_probe.*` 思路）；固件/chipyard 变体沿现有 `firmware/` 与 chipyard 补丁树；不新建无关目录。
- 完成区不写运行期路径。

## 待裁定

- 无（用户已定 guest ABI 统一走 `trap cfx_hmon`，实现层经 TSI；若实现中发现需要改契约语义，停下请示）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
