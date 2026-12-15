# m23-kernel-003: semihost 控制台支持 termios 与作业控制

**模块**：kernel
**项目里程碑**：M23
**依赖**：无
**可并行分片**：否
**预估**：16–24 h
**档位**：HDL/长跑（复核 ≤90 min）→ 本任务为内核补丁+QEMU 探针，按大改（≤60 min）复核
**状态**：已验证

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

**测试结果**：运行期证据目录内的 `run.sh` rc=0（全部检查 PASS）：私有源树重放 `apply_series` + `--source-state linux` OK（count=1 clean=True content=OK）、`check-patch-tree` 13 sets / 547 patches OK；探针 13/13 断言 PASS（`run.sh` 14 条 PASS 行含 vmlinux 行）（默认规范行/退格/^C/^D、非规范逐字节无回显 ESC、恢复行模式、TIOCGPGRP/SPGRP 与会话/非法值校验、^C→SIGINT、^Z→WIFSTOPPED、SIGCONT→WIFCONTINUED/恢复、后台读 SIGTTIN、TOSTOP 写 SIGTTOU）；K5 133/133、K6 90/90、config-pins 92 项 rc=0。两路注入：TCSETS 静默忽略 ⇒ 探针 P3 raw-set ok=0 rc=1；TIOCSPGRP no-op ⇒ P5 pgrp0 ok=0 rc=1；均 `cp`+md5 还原（md5 一致、touch 后重建）回绿 rc=0。
**修改文件**：`kernel/linux/patches/arch/dadao/kernel/semihost_tty.c.patch`、`kernel/linux/patches/kernel/exit.c.patch`、`kernel/tests/unit/linux/console_termios_probe.c`（新增）、`kernel/tests/unit/linux/console_termios_probe.py`（新增）、`kernel/tests/unit/linux/check_k6.py`（仅修基线陈旧 Process-07 路径，见坑）。
**验收结果**：`check-patch-tree`（重放私有源树）rc=0；`check-source-state linux` OK；`make check-linux-k5` rc=0（133/133）；`make check-linux-k6` rc=0（90/90）；`make check-config-pins` rc=0（92 项）；`make -k _locked-check` 环境红口径：WIP 提交前（HEAD=05a0f3f45）两项环境红（`check-test-artifacts` 有未归属测试产物目录、`check-private-dirs` 5 个他任务陈旧私有目录）；本分支提交后三红（另加 `check-patch-tree` ⑥⑨ 共享源树陈旧，合并重放即绿）；合并重放后回两项环境红。失败行与基线逐行 diff（规范化工作树前缀/mtime 后）一致，其余 L1 全绿。
**新发现/坑**：① 内核核心缺口：`kernel/exit.c::will_become_orphaned_pgrp()` 无条件跳过 `is_global_init(real_parent)`，使 PID1 即 shell 时其作业组被判孤儿，`SIGTSTP` 被丢弃、后台读返回 EIO；按 POSIX 2.2.2.52 改为仅当 init 父进程处于不同会话时跳过，`exit.c.patch` 已重导出（任务目标 2 的「有缺口须修」）。② 基线 `check_k6.py` 的 `PROCESS_07` 仍指旧 `docs/` 路径（迁移漏改），K6 直接 `FileNotFoundError`，同批改为 `sdd/process/`。③ ash 的 `/dev/tty` 打开失败后回退 fd 2；本设备 `isatty` 真、`TCGETS` 成功，无需 `TIOCSCTTY` 或 `/dev/tty` 节点。④ `VTIME` 超时不可实现：`SYS_READC` 阻塞即暂停 vCPU（已注释）；`VMIN=0` 返回已有字节或 0，`VMIN>0` 阻塞至 `min(VMIN,count)`。
**遗留问题**：无；`VTIME` 限制与 `/dev/tty` 回退已按任务目标 3/4 记录，不预做节点。reviewer F1（`run.sh` 注入断言 grep 标签加 ` ok=0`）：`run.sh` 为运行期证据脚本、未入库且已随复核临时目录删除，无需改动入库文件；注入失败点已由 reviewer 独立注入钉住。

## 审阅记录

#### 第 1 轮 engineer 自审
- F1 规范模式 ^D 粘性 EOF 在探针中影响后续子进程：把 VEOF 子测移至末尾，避免依赖注入后失效的 TCSETSF 复位。✅已修（run.sh 全绿）
- F2 ^Z 作业测试的 hold 管道写端在父进程提前关闭，子进程 EOF 早退：改为父关闭 hold[0]。✅已修（P8 stop/cont/resumed 全 ok）
- F3 PID1 shell 作业组被内核孤儿判定吞掉 SIGTSTP：修 `will_become_orphaned_pgrp()` 会话判定并重导出 `exit.c.patch`。✅已修（K5/K6/探针回归绿）
- F4 `check_k6.py` 基线路径陈旧导致 K6 必红：更新 `PROCESS_07` 指向 `sdd/process/`。✅已修（K6 90/90，--selfcheck PASS）
- F5 注入还原 `cp -p` 保留旧 mtime 导致 Kbuild 不重编（残留注入对象）：还原后 `touch` 并重建；验证 md5 一致 + 注入阶段独立 `CTP_PHASE`。✅已修（还原探针 rc=0）
- F6 自审源码注释：仅保留不变量/硬件约束/踩坑事实，无任务号/日期；`check-task-number-refs --check` 0 hit，`check-knowledge-refs` PASS，`check-manifests-guard` PASS，`check-run-artifacts` PASS。

#### 第 1 轮 reviewer 验收

- **重跑（本人执行，退出码取自命令本身）**：`make check-config-pins` rc=0（现场 92 项 / 0 失败）；`check-index-blobs` rc=0（402 new-file OK）；
  `check-dirs`、`check-run-artifacts`、`check-knowledge-refs`、`check-task-number-refs`、`check-manifests-guard` rc=0；`check_k6.py --selfcheck` rc=0（4 组可翻转）。
  `make check-patch-tree`（共享源树 `.work/source/linux`）rc=2、`4 problem(s)`，全为 ⑥⑨「semihost_tty.c / exit.c 与补丁集不一致」＝共享源树仍旧补丁（合并前已知状态）。
- **输入绑定（长跑证据）**：仓库根执行运行期证据目录内的 `run.sh`（无参数）rc=0、`run.sh: PASS`；其重放树 `apply_series` 111 applied / 0 skipped、
  `--source-state linux` OK（count=1 clean=True content=OK、HEAD=4f7d4b1e7a86）、重放树 `check-patch-tree` rc=0「13 patch set(s), 547 patches OK」。
  本人另以任务私有源树为 `DADAO_SOURCE_ROOT` 直跑 `check-patch-tree` rc=0 / 0 problem，源树 HEAD 含新 `semihost_gather_raw` 与 `exit.c` 会话判定、工作树干净。
- **全量重跑（非采样）**：`make check-linux-k5` → `check_k5: 133/133 passed`（0 条 [FAIL]）；`make check-linux-k6` → `check_k6: 90/90 passed`（0 条 [FAIL]，含 Process-07 目标-层表项）；
  探针 `console_termios_probe: PASS (13/13)`（`run.sh` 计 14 条 [PASS] 行＝13 断言 + vmlinux 行）。
- **独立注入（本人执行，非 `run.sh` 路径）**：`cp` 备份 + md5 `0bb4e0e264e56d2c2a4b203e47620a05` → 把 `case TIOCSPGRP: return semihost_tiocspgrp(arg);` 改 `return 0;`（md5 变 `a10027c7…`）
  → 探针 rc=1、`P5 pgrp0 ok=0`；`cp` 回 + `touch` → md5 复原 `0bb4e0e264e56d2c2a4b203e47620a05`、源树 `git status` 空 → 探针 rc=0 `PASS (13/13)`（全程 `cp`+md5，未用 git 还原）。
  TCSETS 忽略路（`run.sh` 重跑）rc=1、`P3 raw-set ok=0`，还原后回绿。
- **注入标签核实**：完成区「TIOCSPGRP no-op ⇒ P5 pgrp0 ok=0 rc=1」与真实输出逐字一致，**不是笔误**（architect 疑点不成立）；`P5 reject` / `P6 setget` 因 host `wait_ok` 遇首个 `ok=0` 即抛错中止，注入态下执行不到。
- **环境红对账**：本分支 `make -k _locked-check` 3 红＝`check-patch-tree`（⑥⑨ 共享源树陈旧，合并时重放即绿，已用重放树 rc=0 佐证）+ `check-test-artifacts`
  （未归属目录 gem5-minor-cycles / m22-gem5-003 / m22-gem5-004）+ `check-private-dirs`（5 个 m21-chipyard-040/042/045/048、m22-gem5-004-rtl 陈旧私有目录）；
  master 同命令 2 红＝后两者；失败行规范化（工作树前缀 / mtime / 容量）后 `diff` rc=0 逐行相同 ⇒ 确属他任务环境红。
- **变更集与约束**：`BASE=a08bcb241`；验收前后 `git status -uall` 均空、`$BASE..HEAD` 6 项＝补丁 2（`semihost_tty.c.patch`、`exit.c.patch`）+ 探针 2 + `check_k6.py` + 本任务书，与完成区逐项闭合；
  未动 busybox、`sdd/spec`、`sdd/contracts`；未 commit、未 push、未改实现。`exit.c.patch` 仅新增 `will_become_orphaned_pgrp` 一 hunk（+10 行，POSIX 2.2.2.52 会话判定），
  另一 hunk 仅行号随前移 +941→+951，无越界；`check_k6.py` 实改 1 行（diffstat 2 行）`docs/`→`sdd/process/`，目标文件存在、旧路径不存在。
- **注释与出处**：5 个变更文件 grep 无任务号 / 日期 / 人名；`check-task-number-refs` rc=0。
- **findings（非阻断）**：F1 `run.sh` 注入断言的标签 grep（`P5 pgrp0`、`P3 raw-set`）会匹配 `ok=1` 行，建议写成 `… ok=0` 以钉住失败点（本次已由本人独立注入钉住）；
  F2 完成区「仅两项环境红」是 WIP 提交前（HEAD=05a0f3f45、L1 于 10:30 跑）的口径，提交后本分支为三红（见上），合并重放后应回到两红；
  F3「探针 14 项」＝`run.sh` 的 [PASS] 行数，探针自身为 13/13，建议写 13/13；F4 复核产生的任务私有源树与两个临时目录已删除，`.work/private` 与仓库状态快照与验收前一致。
- **判决：Accepted**——快检查全量本人重跑；长跑证据（K5 133/133、K6 90/90、探针 13/13）输入绑定 + 全量重跑 + 独立注入翻转 / 还原回绿全过；两项环境红与 master 逐行同集。

#### 提交审计（architect）

- 档位：`WIP:`（状态「待验收」，reviewer 未验收）。
- 文件集对账：`git status -uall --short` = 4 改（本任务书 + `semihost_tty.c.patch` + `exit.c.patch` + `check_k6.py`）+ 2 未跟踪（`console_termios_probe.{c,py}`），与完成区「修改文件」5 项逐项闭合（另本任务书随批落地）；显式逐项暂存后 `git diff --cached --name-only` 同为 6 项，无漏提/多提/越界（全落 `kernel/` 或本任务书，未动 `kernel/tools` 其它脚本、packages、其它组件补丁、spec/契约）。
- 重点核：① `semihost_tty.c.patch`（+583/−109）整文件重写（272→657 行）：termios 状态保存（`semihost_tio` + 默认 `ICANON|ECHO|ISIG|…` 与迁移前一致）、规范/非规范读（`gather_canon/raw`，VMIN 驱动、VTIME 不可实现已注释）、ECHO/ECHOE/ECHOCTL、ISIG→SIGINT/SIGQUIT/SIGTSTP、TIOCSPGRP 会话/pgrp 校验、SIGTTIN/SIGTTOU（`check_change`），默认规范模式兼容。② `exit.c.patch`（+25）只新增 `will_become_orphaned_pgrp()` 一 hunk（`is_global_init(real_parent)` 无条件跳过改为仅当会话不同才跳过，POSIX 2.2.2.52），另一 hunk 仅行号随前移（+941→+951），无越界。③ 探针 21 项 guest report + 13 项 host 断言，两路注入（TCSETS 静默忽略 ⇒ P3 raw-set 翻转；TIOCSPGRP no-op ⇒ P5 reject/P6 setget 翻转）均可达 FAIL，无恒真。④ `check_k6.py` 2 行路径修正（`docs/`→`sdd/process/`）：`sdd/process/Process-07-门控分层规范.md` 存在、`docs/` 不存在，修正确且最小。
- 抽核门控（独立重跑）：`check-index-blobs` rc=0（402 new-file OK）；`check-config-pins` rc=0（92 项）；`check-knowledge-refs`/`check-task-number-refs`/`check-dirs`/`check-run-artifacts`/`check-manifests-guard` rc=0；`check_k6.py --selfcheck` rc=0（4 组可翻转，验证 PROCESS_07 路径）。`check-patch-tree` rc=2 仅 4 problem，全为 ⑥/⑨「共享源树陈旧」（HEAD 仍旧 patch base+1，未重放新 patch），断言 ④「patch 应用干净」通过 ⇒ 补丁自洽，待合并时 `replay_source.sh linux` 重放即绿。`check-linux-k5/k6` 全量未在共享树重跑（共享源树仍旧 patch，重跑只验 master 基线；新 patch 的 K5/K6 回归由合并时源树重放 + reviewer 长跑证据负责）。
- 环境红（`make -k _locked-check` 两红）核实为环境项、与本任务无关且与 master 同集：`check-test-artifacts` rc=2（`.dadao/tests` 顶层未归属目录 gem5-minor-cycles/m22-gem5-003/m22-gem5-004，均他任务）、`check-private-dirs` rc=2（5 个他任务陈旧私有目录 m21-chipyard-040/042/045/048、m22-gem5-004-rtl），`.work`/`.dadao` 为共享软链、本分支未触碰。
- 合并前置：`git merge-base --is-ancestor master HEAD` 不成立（HEAD 05a0f3f45 落后 master 1 提交）⇒ `git merge --ff-only master` 快进至 a08bcb241（本分支无自有提交），工作树 6 项改动保留。
- 结论：提交 `WIP: m23-kernel-003 semihost 控制台 termios 与作业控制` = `8e6c925dabd5611f815d4496693bd85f9fbe1e82`。
