# m23-kernel-003: semihost 控制台支持 termios 与作业控制

**模块**：kernel
**项目里程碑**：M23
**依赖**：无
**可并行分片**：否
**预估**：16–24 h
**档位**：HDL/长跑（复核 ≤90 min）→ 本任务为内核补丁+QEMU 探针，按大改（≤60 min）复核
**状态**：待开始

## 背景

`kernel/linux/patches/arch/dadao/kernel/semihost_tty.c.patch` 的 `/dev/console`（c 240:0）目前是固定规范模式自回显的字符设备：

- `TCGETS` 返回写死的 termios；`TCSETS/TCSETSW/TCSETSF` 静默返回 0（不保存、不切换模式）；
- `semihost_console_read()` 自己按行拼装、自己回显、自己解释 `^C/^D/BS/DEL`，一次 `read()` 至少在换行才返回；
- `TIOCGPGRP` 返回 `task_pgrp(current)`（永远等于自己），`TIOCSPGRP` 接受并忽略（源码注释写明 `No job control`）。

用户 2026-12-15 要求支持交互式 shell：busybox 行编辑（`FEATURE_EDITING`）需要真 termios（非规范逐字节读、回显开关、窗口大小），作业控制（`ASH_JOB_CONTROL`）还需要前台 pgrp 与 `SIGTSTP/SIGTTIN/SIGTTOU`。本任务只改内核侧；busybox 侧由 `m23-userland-010` 承接（依赖本任务）。

## 目标

1. 在私有源树重做 `semihost_tty.c`（按 Process-01 用 `make_patch` 重导出补丁，不手改 `.patch`），实现最小但正确的终端语义：
   - **termios 状态**：每设备保存一份 `struct termios`；`TCGETS` 读回当前值；`TCSETS/TCSETSW/TCSETSF` 保存（`TCSETSF` 清输入队列）；初始值保持现状（`ICANON|ECHO|ISIG|ECHOE|ECHOK|ECHOCTL|ECHOKE|IEXTEN`、`ICRNL|IXON`、`OPOST|ONLCR`、`CS8|CREAD|B9600`、`VMIN=1/VTIME=0`）。
   - **读路径**：`ICANON` 置位时保留现行按行拼装、行编辑（`VERASE`/`VKILL`/`VEOF`/`VINTR`/`VSUSP` 按 `c_cc` 取，支持 `ECHO/ECHOE/ECHOCTL` 控制回显，行尾 `ICRNL` 转换）；`ICANON` 清除时按 `VMIN/VTIME` 语义返回可用字节（busybox lineedit 会设 `VMIN=1/VTIME=0` 且每次 `read(1)`），**不**自己回显（`ECHO` 清除时），ESC 序列原样交给读者。
   - **输出**：`OPOST|ONLCR` 时做 `\n→\r\n` 转换（是否做需按现状兼容性决定：若现状所有输出依赖原样透传，须保证非终端/现状行为不回归）。
   - **ISIG**：`INTR`(^C)→`SIGINT`、`QUIT`(^\ )→`SIGQUIT`、`SUSP`(^Z)→`SIGTSTP`，发给**前台进程组**；被回显为 `^C` 等（`ECHOCTL`）。`ISIG` 清除时这些字节作为普通输入交给读者。
   - **前台 pgrp**：`TIOCGPGRP` 返回保存的前台 pgrp（无则取打开者/当前 pgrp 初始化）；`TIOCSPGRP` 按标准规则校验并保存（调用者会话/进程组合法、不得任意提升）；`TIOCGWINSZ` 保持 24×80；`TCFLSH`/`FIONREAD` 按语义实现或保持安全值。
   - **后台访问信号**：非前台 pgrp 读终端 → `SIGTTIN`（默认停住）；非前台 pgrp 写且 `TOSTOP` 时 → `SIGTTOU`；`tcsetpgrp` 来自后台 pgrp 且 `TOSTOP` 时同理（至少覆盖 ash 需要的 `SIGTTIN`/`SIGTSTP`）。
   - 保持 `/dev/console` 的既有对外约束：单读者按需阻塞读（QEMU `SYS_READC` 阻塞语义）、`isatty` 为真、`/dev/console` 为 240:0、开机脚本与 K6 用例不回归。
2. 作业控制所需的停止/继续语义（`SIGTSTP` 默认停、`SIGCONT` 恢复、`waitpid WUNTRACED/WCONTINUED`）以现场实测为准；若内核核心已支持则直接验证并记录，若有缺口须修并说明根因。
3. 若 ash 的 `/dev/tty` 回退不足或需要 `TIOCSCTTY`/`/dev/tty`，记录在案并给出最小补齐（不预先做）。
4. 不改 `semihost_tty.c` 之外的无关内核代码；不改 busybox 侧。

## 验收标准（逐条贴真实 rc/输出）

1. 补丁重导出合规：`check-patch-tree` 该组件 0 problem；`replay_source.sh linux` 后 `--source-state` 通过；补丁 diff 只含 `semihost_tty.c` 的相关改动。
2. 新增内核探针（落 `kernel/tests/unit/linux/`，静态 C 程序经现有 QEMU 路径跑，驱动用 Python `pty` 控制）验证并逐项给输出：
   - 默认规范模式（未改 termios）：逐行回显/退格/`^C`/`^D` 行为与迁移前一致（回归对照）；
   - 非规范模式：`TCSETS` 清 `ICANON|ECHO|ISIG` 后，单字节 `read(1)` 立即返回、无回显、ESC 序列字节完整；恢复 `initial` 后回到行模式；
   - `TIOCGPGRP`/`TIOCSPGRP`：setpgid 子进程组后 `tcsetpgrp` 生效、`tcgetpgrp` 返回新前台 pgrp；
   - `^C` → 前台 pgrp 收到 `SIGINT`；`^Z` → 前台作业 `WIFSTOPPED`；`SIGCONT` 后 `WIFCONTINUED`/恢复；后台读触发 `SIGTTIN` 停住。
3. 回归：`make check-linux-k5`、`make check-linux-k6` rc=0；相关内核门控（`check-patch-tree`、`check-config-pins`）rc=0；`make check` rc=0（环境红按基线错误集逐行 diff 证明）。
4. 注入：把 `TCSETS` 改回静默忽略 ⇒ 非规范模式探针 FAIL；把 `TIOCSPGRP` 改回 no-op ⇒ pgrp 探针 FAIL；`cp`+md5 还原回绿。
5. 完成区 ≤30 行、不写运行期路径；证据脚本放运行期证据目录。

## 约束

- 只改 `kernel/linux/patches/arch/dadao/kernel/semihost_tty.c.patch`（经私有源树重导出）并新增/修改 `kernel/tests/unit/linux/` 探针；不改 busybox、不改 `sdd/spec`、`sdd/contracts`。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-kernel-003/`；私有源树/构建树按 `kernel/tools/linux/paths.py` 与 Process-01。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
