# m22-linux-004: FPGA Linux 基本命令板级回归与证据

**模块**：linux
**项目里程碑**：M22
**依赖**：`m22-linux-003`（已验证：最终 bit + minifs 外部 initramfs 启动到 shell）
**可并行分片**：否（板级 runner/单板）
**预估**：4–8 h
**档位**：中改（板级回归/证据，复核 ≤40 min）
**状态**：已验证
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

**测试结果**：运行期证据目录内 `run.sh` 默认段 rc=0（60/60 checks）：`board_linux_run.py --selftest` 19/19 rc=0；`--core wuming --preflight` PASS；`fpga_linux_shell.py --print-plan` rc=0（CONTROLLER COMMAND / SCP STAGING / FIRE PROGRAM / FIRE HOST / CONTROLLER TTY BRIDGE / board_lock / remote+tty+baud / bit+image+initramfs 路径与 md5）；`make fpga-linux-shell CORE=wuming` 的 `--print-plan` rc=0、`--help` rc=0、`--core wuqing --print-plan` rc=2 且清晰报缺 Wuqing bit；11 门控 rc=0；`git diff --check` rc=0。
**测试结果（板级固定脚本）**：新 attempt（Board 锁，未重建 bit）20/20 用例 PASS、guest exit=7、attempts=1、bit 本地=板端 md5 `d05fb2a58b29e40ed00bbd4e6115c6ef`、vmlinux md5 `61f85ccce2401f5cf2813445a8f0b226`、initramfs md5 `77b655f6ebd3ed20710efa93173ff97e`；覆盖 echo/ls /bin/cat /proc/mounts/grep/cp/mv/mkdir/rm/tmpfs/mount/df/ps/busybox --list/425 applets/失败码/exit 7；load `total_write_s=938.11`（kernel 739.18+initramfs 193.06+bootinfo 5.87，wall 1835.8 s）。
**测试结果（交互）**：真实 pty 会话经 `fpga_linux_shell.py --core wuming` 经 `ssh -tt fire` 进入 guest `/bin/sh`：prompt/回显/`echo DADAO-LINUX-SHELL-OK` 输出、`busybox --list | grep -x sh` 输出 `sh`，`exit 7` 返回 guest rc=7（pty 与脚本 rc 均 7）；transcript 含 bit/image/initramfs md5 与 `entering guest /bin/sh`。
**测试结果（注入）**：`run.sh --inject` rc=0：篡改期望输出与篡改 guest-exit 均 selftest rc=1→`cp`+md5 还原→rc=0；篡改 bit md5 rc=1→还原→rc=0；截断 initramfs rc=1（`INITRAMFS-FORMAT`）→还原→rc=0；各注入用独立 phase 目录。`run.sh --verify` rc=0（60/60）。
**修改文件**：`Makefile`；`tdd/unit/host/README.md`；`tdd/unit/host/board_linux_run.py`；`tdd/unit/host/fpga_linux_shell.py`；`tdd/unit/host/linux_cmd_suite.txt`。
**验收结果**：固定命令板级回归 20/20 PASS 且 guest rc=7；交互 shell 真实 pty 会话 rc=7；`--print-plan`/`make fpga-linux-shell CORE=wuming` 可用，Wuqing 入口预留并清晰报告缺 bit/支持显式参数；四路注入红→cp+md5 还原→绿；selftest 19/19、11 门控与门控相关 `check-tests-index`/`check-dirs`/`check-no-residue`/`check-knowledge-refs`/`check-manifests-guard` rc=0。
**新发现/坑**：1) 板上 guest busybox `printf '%s%s\n' ...` 输出异常（marker 变 `.*.*`），suite 改为 `echo 'a''b'` 邻接引号拼接生成 marker；`ls` 输出含 ANSI 色码，判据统一剥离。2) 板级 semihost 控制台输出慢：固定 suite 输出约 19 KB 使 wall 从 load 938 s 增至 1836 s，后续大输出套件需预估。3) 共享默认 `dadao_tsi_host` 曾缺 semihost 标志，脚本按已绑定 md5 动态发现产物并在缺宿主时显式报错（`--host` 或 `hdl/host/build.sh`）；QEMU 验证需用当前源码重建的 BootROM（默认安装根旧 BootROM 会挂）。
**遗留问题**：1) Wuqing Vast Linux bit 及 `CORE=wuqing` 默认产物/md5 pin 由 Wuqing Linux bring-up 接通，当前需 `--bit/--expect-bit-md5` 显式传入；2) `board_linux_run.py --mode interactive` 与 shell 入口共用同一 pty 桥接实现，本轮板上交互实际通过 shell 入口一次会话验证；3) `check-temp-dirs`/`check-private-dirs` 当前报告的陈旧目录属其它已验证任务残留（非本任务产生，未清理）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `board_linux_run.py` 含未使用 `plan_board_dir` 与 `shlex` 导入 | ✅已修 | 删除死代码与未用导入 | `py_compile` rc=0；`--selftest` 19/19 rc=0 |
| suite marker 用 guest `printf '%s%s\n'` 输出变 `.*.*`，判据无法解析 | ✅已修 | `build_script` 改 `echo 'a''b'` 邻接引号拼接生成 marker/end | 同镜像 QEMU 20/20；板上固定脚本 20/20 PASS |
| `ls` 在 tty 上带 ANSI 色码导致期望行不匹配 | ✅已修 | `judge_script` 逐行剥离 ANSI 转义后再判 | 板上 `ls-bin`/`ls-tmp` PASS；20/20 |
| selftest 篡改 guest-exit 复用同一 Suite 拷贝，未隔离输出篡改 | ✅已修 | 输出篡改与退出码篡改各用独立 `Suite` 副本 | `--selftest` 19/19（含 tampered expected guest exit FAIL） |
| `--print-plan` 的 fire `cd` 对 `~/...` 单引号引用不展开 tilde | ✅已修 | 新增 `_remote_cd` 输出 `cd "$HOME"/...` | plan rc=0；make plan rc=0；`verify` 60/60 |
| 证据 verifier 有一处 `... or True` 恒真断言 | ✅已修 | 改为检查真实入口 banner + `entering guest /bin/sh` | 交互 evidence-check shell 组 11/11 |
| 证据 `run.sh` 远端 bit md5 命令未去 `~/` 前缀，路径变 `$HOME/~/...` | ✅已修 | Python 解析 `board_dir` 并去掉 `~/` 前缀 | 修复后 `--verify` 60/60 rc=0；默认段重跑 rc=0 |

结论：全部 finding 已修，无未修项；状态置待验收。

### 第 1 轮 reviewer 验收

**重跑记录**（均在任务 worktree 根执行；长输出落运行期日志目录，此处只贴摘要/rc）：

- `python3 tdd/unit/host/board_linux_run.py --selftest` → rc=0，`board_linux_run selftest: 19/19 checks passed`。
- `python3 tdd/unit/host/board_linux_run.py --core wuming --preflight` → rc=0，`preflight: PASS`（含 `initramfs accepted by host loader (newc/mock)`）。
- `python3 tdd/unit/host/fpga_linux_shell.py --core wuming --print-plan` → rc=0；输出含 `core=wuming`、`remote=fire`、`tty=/dev/ttyUSB0`、`baud=115200`、`board_lock=.dadao/board.lock`、bit/vmlinux/initramfs 路径+md5、`CONTROLLER COMMAND`/`SCP STAGING`/`FIRE PROGRAM COMMAND`/`FIRE HOST COMMAND`/`CONTROLLER TTY BRIDGE`。
- `python3 tdd/unit/host/fpga_linux_shell.py --core wuqing --print-plan` → rc=2，`PLAN ERRORS: bit: no artifact and no md5 pin for core wuqing (the Wuqing Vast FPGA Linux bring-up delivers this bit; pass --bit <path> --expect-bit-md5 <md5>)`；`bit=MISSING (unbound: no md5 pin for this core)`，未用 Wuming bit 冒充。
- `python3 tdd/unit/host/fpga_linux_shell.py --help` → rc=0，Examples 含 `make fpga-linux-shell CORE=wuming`、`CORE=wuqing`、`--print-plan`。
- `make -s fpga-linux-shell CORE=wuming FPGA_LINUX_SHELL_ARGS="--print-plan"` → rc=0；`make -s help | grep -c fpga-linux-shell` → 1。
- 运行期证据目录 `run.sh --verify` → rc=0，`SUMMARY: 60/60 checks passed, 0 failed`。
- 运行期证据目录 `run.sh --inject` → rc=0，`INJECT SUMMARY: PASS`（suite-output/suite-exit/bit-bind/bad-initramfs 四路红→cp+md5 还原→绿）。
- 主工作树保护：在主工作树执行运行期证据目录 `run.sh` → rc=2，`run.sh: refusing to run in the main worktree`。
- `make -s check-patch-tree` → rc=0（14 patch set(s), 548 patches OK）；`make -s check-source-state` → rc=0（musl/picolibc/libc-test/busybox/buildroot 全 OK）。
- 板端独立核对：`ssh fire md5sum .../top_genesys2_vast_50mhz.bit` → `d05fb2a58b29e40ed00bbd4e6115c6ef`，与本地 bit md5 一致；本地 vmlinux `61f85ccce2401f5cf2813445a8f0b226`、initramfs `77b655f6ebd3ed20710efa93173ff97e` 与完成区一致。
- 证据 JSON 核对：`status=PASS`、`guest_exit=7`、`attempts=1`、`wall_s=1835.8`、`total_write_s=938.11`（kernel 739.18 + initramfs 193.06）、`verdict PASS checked 20 failed 0`、`problems=[]`。
- 交互 transcript 核对：`fpga_linux_shell: core=wuming remote=fire board_dir=~/fpga/fpga-linux-shell-wuming-1-2026-12-17`、`entering guest /bin/sh`、`echo DADAO-LINUX-SHELL-OK`→`DADAO-LINUX-SHELL-OK`、`busybox --list | grep -x sh`→`sh`、`exit 7`；`interactive.rc`/`pty.rc` 均 7。
- 门控：`check-patch-tree`/`check-source-state`/`check-component-changelog`/`check-index-blobs`/`check-dirs`/`check-no-residue`/`check-knowledge-refs`/`check-tasks`/`check-manifests-guard`/`check-tests-index`/`check-root-entries` 全部 rc=0；`git diff --check` rc=0；`check_task_number_refs.py --root .` → PASS (0 hits)。

**约束核验**：

- 独立 worktree、未提交 git：`git status --porcelain -uall` 仅 6 项（任务书、Makefile、4 个 `tdd/unit/host/` 新文件），与完成区「修改文件」一致；无 RTL/内核/minifs 改动，bit 未重建（md5 仍 `d05fb2a5…`）。
- 显式入口/运行位置：`fpga_linux_shell.py` 从主控机执行，持 `.dadao/board.lock`，scp stage host/bit/program.tcl/vmlinux/initramfs 到 fire，`ssh -tt fire` 透传真实终端；`--print-plan` 分列主控机/scp/fire program/fire host/tty bridge 命令，与实现一致。
- 固定命令 runner：`board_linux_run.py` 复用 `board_vast_linux_boot`/`board_vast_linux`/`board_common` 的 loader/锁/semihost，无第二套 loader；`linux_cmd_suite.txt` 期望独立固定，非自证。
- 证据脚本仓库根判据：`run.sh` 以 `git rev-parse --show-toplevel` 推根并与 `git worktree list` 主树比较，主树执行 rc=2 拒绝；注入阶段用独立 phase 目录（`inject/<label>`），未复用默认段目录。
- 完成区 ≤30 行、无运行期路径/宿主绝对路径；`CORE=wuqing` 明确报缺 bit，不误导。

**判决**：Accepted。无阻断 finding。非阻断 finding：完成区「修改文件」未列任务书自身（任务书属任务本体，非阻断）；`CORE=wuqing` 默认 bit/md5 pin 待 005 接通，当前需显式 `--bit/--expect-bit-md5`，已在遗留问题记录。
