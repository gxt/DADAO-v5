# m20-gem5-017: gem5 FS 无 boot info 交接（ISS-m20-121）

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-gem5-016`（`components/gem5` 单写者；016 的 PA 直通是 K0 首条 `SYS_WRITEC`/`SYS_EXIT` 可观测的前提）
**可并行分片**：否（`components/gem5` 单写者，与 016/018 串行）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min；组件 fs_workload 改动 ~60 行 + K0 boot 验证）
**状态**：待开始
**执行环境**：本地（私有 gem5 树 + qemu 对照 oracle）

## 背景（ISS-m20-121，P2）

gem5 FS `FsWorkload::initState` 只写 BootROM + 内核镜像，`src/arch/dadao` 无任何 `boot_info` 写入（0 命中），Linux 期望的寄存器/hart id/启动参数无人设置。PA flat 镜像绕过 ELF 装载后，K0 固件跑到 smon 的 boot info 校验并以 semihosting 退出 `GEM5_EXIT_CODE=193`（0xC1）、console 0 B。qemu 对应实现在 `hw/dadao/dadao-machine.c` `dadao_k0_write_boot_info` 写 PA `0x10000` 的 0x60 B（`contract-linux-boot §4`）。

## 范围

1. `fs_workload.cc::initState`（或等价落点）按 `contract-linux-boot §4` 写 PA `0x10000` 的 0x60 B boot info，对齐 qemu `dadao_k0_write_boot_info`：`magic 0x4442494E` / `version 1` / `size 0x60` / `ram_base 0x020000000000` / `ram_size 0x40000000` / `kernel_base 0x020000100000` / `kernel_size`（运行期） / `initramfs_base 0x020004000000` / `initramfs_size 0` / `cmdline_base 0` / `cmdline_size 0` / `ptbr 0` / `page_size_log2 16` / `hart_id 0` / `flags 0x1`，多字节字段全部大端；`fs.py` 参数若需补（如 `--k0-bootinfo` 开关）。
2. 不改 `contract-linux-boot`、不改 qemu/RTL；boot info 由宿主 loader 写、固件只读的归属不变。

## 验收

1. K0 能过 smon 的 boot info 校验（不再 `GEM5_EXIT_CODE=193`）；console 非 0 B（配合 016 的 PA 直通）。
2. `check-patch-tree`（私有树）gem5 段 0 problem；私有树 base+1；不提交 git；证据 `run.sh`；完成区 ≤30 行。
3. 注入：不写 boot info（回退）⇒ `GEM5_EXIT_CODE=193` 复现（红）；`cp`+md5 还原 ⇒ K0 过校验（绿，贴真实 rc）。

## 约束

独立 worktree（分支 `m20-gem5-017`，从 016 起 stacked）；私有 gem5 树；`cp`+md5 还原；不写共享源树；不提交 git；证据脚本固定名 `run.sh`；新 issue 号段 `ISS-m20-630`–`639`（派单口径）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
