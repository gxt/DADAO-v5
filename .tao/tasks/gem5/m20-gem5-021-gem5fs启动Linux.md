# m20-gem5-021: gem5 FS 启动 Linux 并跑部分 LTP 用例

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-integ-016`（外部 initramfs 装载：gem5 `--initrd` 已接线、`validateElf` 接受 +2 TiB 内核窗、boot info `+0x30` 写真实字节数）、`m20-linux-021`（LTP 镜像环境补全：loop/config.gz/argv/OOM，suite 镜像与 runner 可复用）
**可并行分片**：否（原因：`components/gem5` 单写者；启动打通→console→用例跑通→平台接入是同一组件/同一工作链，逐段依赖，不能拆）
**预估**：6–8 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树 apply/导出/构建；qemu-system-dadao 作对照 oracle；长跑 >10 min 后台 + 落 PID/日志；分钟级以上/多镜像按需派节点）

## 背景

目标：**验证并打通「gem5 FS 启动 Linux，再跑部分 LTP 用例」**，作为夜跑 Vast 平台 Linux 套件的前置。gem5 目前只验证过裸机 inst/arch（`run_parity.py`），FS 启动 Linux 尚未打通。

已核实事实（现码证据，勿重复查证）：

- `configs/dadao/fs.py` 已支持：`--profile vast`（1 GiB PA RAM、`kernel_base` 1 MiB）、`--kernel`（ET_EXEC vmlinux）、`--bootrom`（Vast 64 KiB）、`--initrd`（外部 cpio，PA `0x400_0000`）、`--semihost on|off`、`--cpu-type atomic|timing`、`--console-out`、`--max-ticks`/`--max-insts`。
- 主会话 2026-12-05 实测：`gem5.opt fs.py --profile vast --kernel <vmlinux> --bootrom <bootrom_vast.bin> --semihost on --max-ticks 50000000000 </dev/null` ⇒ `simulate() limit reached`、**console 0 字节**（未启动到打印）。未加 `</dev/null` 时 gem5 进「stdin 非终端」交互等待（EOF/非 TTY 处理需注意，参照 m20-qemu-010 的 console_stdin 教训）。
- 对照：QEMU 与 chipyard（Vast RTL）都能跑同一 Linux；gem5 是三者中唯一未打通的。
- Linux 侧已有 `tools/linux/suite/run_suite.py`（LTP/kselftest 套件），**qemu 专用**（`boot()` 硬编 `-machine kaiwu-vast,bootrom-image=...`）；gem5 接入需新增平台参数或独立驱动。

前期已打通的地基（均已合入 master，本任务在此之上）：

- `m20-gem5-016`：FS semihosting 服务指针 PA 直通（`physProxy`，不再走页表翻译）。
- `m20-gem5-017`：FS 按 `contract-linux-boot §4` 写 boot info（PA `0x10000` 的 0x60 B，大端）。
- `m20-gem5-018`：`SYS_WRITE(handle 1)` 落 `--console-out`。
- `m20-integ-016`：外部 initramfs 装载 + `validateElf` 改为 node 接受 identity 与 +2 TiB 两种布局（`e_entry` 必须是 `kernel_base` VA）。

即：BootROM→boot info→页表→`start_kernel` 的**模型侧前置**（ELF 装载、boot info、semihosting 路由、外部 initrd）均已就位，但端到端仍停在「console 0 字节」。本任务从该状态出发，定位并补上剩余缺口，把链走通。

## 范围

1. **启动打通**：确认 Vast 的 bootrom→boot info→页表→`start_kernel` 链在 gem5 上成立；逐段比对 QEMU 的 boot 日志与 gem5 的 tick 轨迹（或 `--dump-mem`/受限 `--debug-flags` 窗口），定位第一处偏差——候选偏差点：boot info 字段、页表装载、`-kernel` 装载地址、semihosting console 路由。每段给「过/不过 + 证据」，若偏差在模型侧给出改法（`components/gem5/**` 组件补丁），在参数/镜像侧给出正确命令。
2. **console 通路**：内核 `dev/console`（c 240 0）→ semihosting `SYS_WRITEC` → gem5 `--console-out`，确保出 `start_kernel` 日志（首条 printk / `Linux version` 行），且与 qemu 同镜像输出一致（关键行或逐字节）。
3. **跑通用例**：起 Linux 到 busybox shell（提示符），跑 **≥3 个 LTP 用例**（含 1 个需 `/proc` 的，如读 `/proc/config.gz` 或 `/proc` 下节点的用例），取 verdict（PASS/FAIL/TCONF/TBROK），与 QEMU 同一镜像同一用例 verdict 一致；记录**单例墙钟**。
4. **tick 预算**：给出 Linux 启动到 shell 所需 tick 量级与墙钟；若过慢（>30 min），给出加速选项（`gem5.fast`、`--cpu-type atomic`、减少设备/裁剪镜像）并**逐一注明断言取舍**（timing 档数据访问 functional、周期数不作证据）。
5. **平台接入**：为 `run_suite.py` 增加 `--platform gem5`（或等价独立驱动），复用现有 suite 镜像与外部 initrd（`--initrd`，内核不重链）；K6 与 suite 各至少一条端到端用例走 gem5 路径。
6. **验收**（见下节）：gem5 FS 启动 Linux 出 shell；3 个 LTP 用例 verdict 与 QEMU 一致；`check-arch-smoke`/`check-linux-k6` 不回归；证据 `run.sh`；不改 spec/契约/版本号。

## 接口规范

- 输入：
  - `configs/dadao/fs.py`（gem5 FS 配置脚本，已支持 vast/`--kernel`/`--bootrom`/`--initrd`/`--semihost`/`--console-out`/`--cpu-type`/`--max-ticks`/`--max-insts`）。
  - 内核 vmlinux（`make linux-vmlinux` 产物：+2 TiB VA、64 KiB 页、大端、内嵌 fallback initramfs）。
  - Vast BootROM（`tools/testcases/arch/build_step5_bootrom.py` 产出的 `bootrom_vast.bin`，64 KiB）。
  - 外部 initrd（`tools/linux/make_initramfs.py` 产物 cpio，≤64 MiB；`m20-integ-016` 已接线）。
  - `tools/linux/suite/run_suite.py` + `tools/linux/suite/{suite_cases,make_image}.py` + `tools/linux/boot_busybox.py`（平台接入面）。
  - gem5 模型源（`components/gem5` 补丁；`tools/infra/private_source.sh gem5 <task-id>` 私有树）。
  - QEMU（`qemu-system-dadao`）作对照 oracle。
- 输出：
  - gem5 FS 启动 Linux 到 shell 的完整可复现命令 + console 日志。
  - 启动链逐段比对结论（第一处偏差 + 证据 + 改法）。
  - LTP ≥3 用例 verdict 与 QEMU 对照 + 单例墙钟。
  - tick 预算量级与加速选项评估。
  - `--platform gem5`（或等价）平台接入实现 + 端到端用例。
  - 证据 `run.sh`（运行期证据目录内，固定名）。
- 约束：
  - **独立 worktree（分支 `m20-gem5-021`）**；实现阶段不提交 git（由 architect 收尾显式 staging 提交）。
  - 组件改动（若命中 `components/gem5/**`）只在私有 gem5 树 apply/导出/构建，共享树只读；导出补丁后 `check-patch-tree` 该组件段 0 problem。
  - **不改 spec/契约/版本号**；不改 qemu/RTL 语义（qemu 仅作 oracle）。
  - 还原一律 `cp`+md5（还原后重建，禁假绿）；禁 `git checkout/restore/stash`；禁 `pkill -f`。
  - 完成区 ≤30 行、审阅记录每轮 ≤40 行；任务书无运行期路径；证据脚本固定「运行期证据目录内的 `run.sh`」；日志 `<TASK-ID>-<purpose>.log`（如 `m20-gem5-021-boot.log`）。
  - 长跑（>10 min）必须后台 + 落 PID/日志；跑前查磁盘与负载（`remote.py status`/`make check-disk`）。
  - 术语红线：`bank`=寄存器组；initramfs 区按 spec 称「initramfs 区」。

## 验收标准

1. **启动链**：gem5 FS 走到 `start_kernel`（console 现首条 printk / `Linux version`）；逐段比对 QEMU boot 日志 vs gem5 tick 轨迹，定位第一处偏差并给证据（每段「过/不过 + 证据」，模型侧偏差给改法、参数侧偏差给正确命令）。
2. **console 通路**：`SYS_WRITEC`/`SYS_WRITE(1)` 落 `--console-out`，内核 early console 输出非 0 B，与 qemu 同镜像输出一致（关键行或逐字节）。
3. **用例**：gem5 FS 起 Linux 到 busybox shell（提示符）；≥3 个 LTP 用例（含 1 个需 `/proc` 的）verdict 与 QEMU 同一镜像同一用例一致；贴单例墙钟。
4. **tick 预算**：给启动到 shell 所需 tick 量级与墙钟；>30 min 时给加速选项并逐一注明断言取舍。
5. **平台接入**：`run_suite.py --platform gem5`（或等价）复用 suite 镜像与外部 initrd、内核不重链；K6 与 suite 各至少一条端到端用例走 gem5 路径。
6. **门控**：`make check-arch-smoke`、`make check-linux-k6` 不回归（rc=0，贴真实输出 + 退出码）；若改组件则 `check-patch-tree`（私有树）0 problem。
7. **注入反例**：至少一条注入（如关掉 semihosting console 路由 / 写错 boot info）⇒ 明确失败（红），`cp`+md5 还原 ⇒ 回绿（贴真实 rc，禁恒真、禁两支同结果）。
8. **证据**：一条 `run.sh` 跑完全部验收项；日志 `<TASK-ID>-<purpose>.log`；`run.sh` 在主工作树执行须拒跑（rc≠0）。

## 待裁定 / 说明

1. **模型侧 vs 参数侧**：启动链第一处偏差若在模型侧（ELF 装载地址、页表、semihosting console 路由），须改 `components/gem5/**`（私有树 + 补丁导出 + `check-patch-tree`）；若纯参数/镜像侧，不改组件。两者证据门槛不同，工程师先定位再定。
2. **加速取舍属语义裁定**：若启动 >30 min 须加速，加速选项（`gem5.fast`/atomic/裁剪镜像）会改变「周期数不作证据」与「设备覆盖」的口径——涉及断言取舍的，先落「待裁定」交主会话，不自行降低验收口径。
3. **平台接入形态**：`--platform gem5` 侵入 `run_suite.py`（共享 runner，被 linux 系列任务使用）与「独立驱动」二选一；若 `run_suite.py` 改动侵入过大/与在跑 linux 任务冲突，允许走独立驱动并写明理由。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

按轮次追加，每次返工新增一轮。

#### 第 1 轮 engineer 自审

#### 第 1 轮 reviewer 验收
