# m22-linux-004: FPGA Linux 基本命令板级回归与证据

**模块**：linux
**项目里程碑**：M22
**依赖**：`m22-linux-003`（已验证：最终 bit + minifs 外部 initramfs 启动到 shell）
**可并行分片**：否（板级 runner/单板）
**预估**：4–8 h
**档位**：中改（板级回归/证据，复核 ≤40 min）
**状态**：待开始
**派发条件**：`m22-linux-003` 合入后派单

## 背景

- `m22-linux-003` 已能在板上启动 minifs（完整 busybox）到 `/bin/sh`；本任务把“测试基本命令”从一次性冒烟固化为**可复跑的板级回归 runner 与证据**。
- minifs 现状：`/init` 挂 `/proc /sys /tmp /dev`，`busybox --install -s /bin`，busybox 全量 applet；`/dev/console` 为 `c 240 0` semihost 控制台。
- 现有板级 runner 在 `tdd/unit/host/board_*.py`，统一走 `board_common.Board`（`.dadao/board.lock` 串行、bitsream 绑定、TSI/重烧/超时/DESYNC 分类）；本任务新增 Linux 专用 runner，不重复造协议。
- 用户口径（2026-12-15）：自测阶段用固定脚本，同时要支持交互式 shell；只做 kernel + initramfs 经 TSI 放 DDR 后的命令执行，不做 rootfs/SD。
- 当前 master 已有 003 产物与脚本：bit md5 `d05fb2a58b29e40ed00bbd4e6115c6ef`（payload `3d51bd1a8419`）、外部 initramfs 内核 vmlinux md5 `61f85ccce2401f5cf2813445a8f0b226`、minifs cpio md5 `77b655f6ebd3ed20710efa93173ff97e`（425 applets）；已有 `tdd/unit/host/board_vast_linux_boot.py`、`board_vast_linux.py`、`board_vast_semihost.py`、`hdl/host/dadao_tsi_host --semihost-vast` 等路径。004 应复用这些装载/semihost/Board 协议实现，不重复造第二套 loader；显式 shell 入口 `fpga_linux_shell.py` 可与它们共享代码。

## 目标

1. **板级 Linux runner**：新增 `tdd/unit/host/board_linux_run.py`（复用 `board_common.py`/`Board` 锁/TSI 装载/semihosting 宿主通道），支持：
   - 固定脚本模式：加载 kernel + minifs initramfs + boot info，喂入命令脚本，收 stdout 与 guest 退出码，按判据给出 PASS/FAIL；
   - 交互式模式：把宿主终端经 TSI semihosting 接到 guest `/bin/sh`，可交互输入并退出；
   - bit 绑定（md5/RTL 来源）、新 attempt、超时/DESYNC/重烧上限、日志落盘；
   - `--selftest` 用假板/脚本输入验证判据与错误分支（不依赖真板）。
1a. **显式可查看的 Linux+交互式 shell 入口**（用户 2026-12-16 要求，wuming/wuqing 共用）：
   - 新增 `tdd/unit/host/fpga_linux_shell.py` 与可见 Makefile 目标 `fpga-linux-shell`（`make fpga-linux-shell CORE=wuming`；`CORE=wuqing` 由 `m22-linux-005` 接通），默认桥接本地终端到板上 guest `/bin/sh`（真交互 stdin/stdout，不是一次性 pty 命令脚本）；
   - 支持 `--print-plan`（不碰硬件，打印完整可核对的命令：board/bit/bit md5、image/initramfs 路径、TSI host 参数、Board 锁、tty/remote、shell 模式）与 `--help`；支持 `--bit/--image/--initramfs/--board-dir/--remote/--tty/--no-program` 等显式覆盖；
   - 必须持 `Board` 锁、先检查/可选 program bit、用 `dadao_tsi_host --linux-kernel --linux-initramfs --semihost-vast --semihost-interactive`（经 ssh -tt 或等价真实终端）进入交互 shell，退出返回 guest exit code；README/Makefile help 列出 wuming/wuqing 两条命令与 `--print-plan` 示例；
   - **运行位置固定为主控机**（仓库检出机）：命令在主控机执行；Board 锁在本地（`.dadao/board.lock`）持有；脚本用 ssh/scp 把 host、bit、program.tcl、镜像等 stage 到烧录机（`fire`）并在 fire 上跑 Vivado Lab 编程 + `dadao_tsi_host`（UART `/dev/ttyUSB0`），主控机本地终端通过 `ssh -tt fire ...` 透传交互；不要求在 fire 上直接运行仓库命令（fire 只是烧录/板卡执行机）。`--print-plan` 必须分别打印主控机侧 command、scp staging 清单、fire 上的 program/host 命令、board 锁、remote/tty/baud；
   - 该入口与证据 runner 共享协议代码，不复制第二套装载/锁逻辑；不在文档/脚本硬编码运行期临时路径。
2. **固定命令脚本**：覆盖 minifs 基本命令的固定用例集（确定性输出，独立预期，不拿 guest 输出自证），建议至少包括：`echo`、`ls /bin`、`cat /proc/mounts`、`grep`、`cp/mv/mkdir/rm`（`/tmp` 下）、`mount`、`df`、`ps`、`busybox --list`、shell 退出码（`exit N`）；用例集放在 `tdd/unit/host/linux_cmd_suite.txt`（或同类数据文件）并与 runner 加载路径对齐。
3. **交互式 shell 冒烟与显式入口**：通过交互模式喂入 `echo interactive-ok` 与 `exit 0`（或等价脚本），核对 prompt/输出与退出码；验证 `fpga_linux_shell.py --core wuming --print-plan` 打印的完整命令/路径/bit md5 与 `make fpga-linux-shell CORE=wuming` 帮助可见；真实终端交互（本地 tty）能进入 guest shell、执行命令并退出返回码；说明当前 busybox `config.min` 无行编辑/作业控制（按行输入输出已支持）。Wuqing 的 `CORE=wuqing` 参数/接口由 004 预留并在 005 接通。
4. **证据与可达 FAIL**：运行期证据目录内 `run.sh` 默认段跑 runner（新 bit/新 attempt，Board 锁），`--inject` 至少两路可达 FAIL：① 篡改期望输出/退出码 ⇒ runner 红；② 旧 bit/未绑定 RTL 的 bit 或损坏 initramfs ⇒ 绑定/装载红；`cp`+md5 还原回绿，贴真实 rc。
5. **门控与文档**：相关门控与 `check-tests-index`/`check-dirs` 等 rc=0；README（若新增 runner 需说明用法）最小更新；完成区 ≤30 行、不写运行期路径；不提交 git。

## 验收（逐条贴真实 rc/输出）

1. 板上固定脚本：新 attempt、bit md5 绑定、逐命令/PASS 计数、guest 退出码、原始日志；全部 PASS。
2. 交互式 shell：喂入命令/退出有真实输出与退出码证据；`fpga_linux_shell.py --core wuming --print-plan` 可查看完整命令且 `make fpga-linux-shell CORE=wuming` 可用；真实 tty 交互会话至少一次（贴 transcript/rc）。
3. 可达 FAIL ≥2 路：注入 → 红 → `cp`+md5 还原 → 绿。
4. `board_linux_run.py --selftest` rc=0；相关 L1 门控（`check-tests-index`、`check-dirs`、`check-no-residue`、`check-knowledge-refs` 等）rc=0。
5. 完成区 ≤30 行、不写运行期路径；不提交 git。

## 约束

- 独立 worktree；不提交 git；板级按 `Process-07`：烧录/JTAG 可远程自动，上下电/拔插/复位须用户确认；板锁走 `Board`。
- 只改 `tdd/unit/host/` 与必要说明/台账；不改 RTL/内核/minifs 语义；若发现内核/驱动缺陷另立任务，不在本任务顺手修。
- 新文件落点：`tdd/unit/host/board_linux_run.py`、`tdd/unit/host/fpga_linux_shell.py`、`tdd/unit/host/linux_cmd_suite.txt`（或 `.sh`）、`tdd/unit/host/README.md`（如已有则改）、`Makefile` 的 `fpga-linux-shell` 目标与 help、根/相关 README（最小说明）；运行期日志按运行期证据目录约定；不新建无关目录。
- 完成区不写运行期路径/宿主绝对路径。

## 待裁定

- 无。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
