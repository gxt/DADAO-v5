# m20-linux-014: ra0/MemRAS 运行时回归（专用 selftest 镜像）

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-linux-013`（内核 asm 已完成：rd2/rd3 退出、switch_to 汇编化、`ra0` 入口清零/出口恢复；本件只补运行时证据）
**可并行分片**：否（同一内核测试镜像/配置面）
**预估**：1–2 天
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（内核私有树 + qemu Vast）

## 背景

`m20-linux-013` 已把内核 `ra0` 处理做完：

- `head.S _start` 置 `ra0=0`；
- trap/async 入口在保存用户 `ra0` 到帧后 `rd2ra ra0, rd0, 1` 清内核 `RACNT/MRPTR`；
- 出口从帧恢复用户 `ra0`；
- `RASOF`/`RASUF` cause 已定义，supv 下进 `cfx_smon`，现有 `dadao_die` 打印 cause/ip。

但**没有运行时证据**证明：

1. 用户用 `rd2ra` 把 `MRPTR` 指到自己的缓冲区后，内核调用不会把 RAS 条目写进用户内存；
2. 内核深度 >63 时确实以 `RASOF` 进 `cfx_smon`，且诊断可定位。

`m20-linux-013` 按用户“代码先做、测试另立任务”的裁定把这两项移交本件。

## 用户裁定（2026-12-02）

**不加新 CONFIG**：在现有 `CONFIG_DADAO_K4_SWITCH_SELFTEST` 镜像里加一个**末端相位**（不改变既有 S1–S7 断言的语义/顺序；新增断言单独编号/单独 `check-*`），把 ra0 A/B 回归放进该相位；不新增 `CONFIG_DADAO_*` 符号、不改 `config_pins.py` 的符号面。

## 目标

### A. 用户 MRPTR 不进内核

- 专用 selftest 镜像里，用户脚本在用户数据页填 pattern，执行 `rd2ra ra0, <rd 指向该页>, 1` 设 `MRPTR != 0`；
- 触发一次足够深的内核调用（若普通 syscall 深度不足 63，用本件 B 的 test-only 深递归入口）；
- 返回用户后断言：① syscall 结果正确；② 用户缓冲区 pattern **逐字节未变**；③ 入口保存用户 `ra0` 后，内核 live `ra0 == 0`（在 C 之前/最早 handler 记录一次）。

### A2. 用户 rd2/rd3 逐位往返（linux-013 复核缺口）

- 复核独立反例：删掉 `entry.h` 里用户 `st.o rd2` 的存帧，`check_k5 --only G` 仍 31/31 ⇒ 当前没有可达断言证明用户 `rd2/rd3` 跨异常/切换逐位往返。
- 在本件的 K4/M46 相位里加一条：用户脚本把 `rd2/rd3` 设成 sentinel → 触发一次 trap/切换 → 返回后读回仍相等；去掉存帧注入 ⇒ 该断言红、还原 ⇒ 绿。

### B. 内核深度 >63 ⇒ RASOF

- 在 `CONFIG_DADAO_K4_SWITCH_SELFTEST` 镜像的末端相位里加 test-only 深递归（不进生产路径），递归到 64；
- 断言：进入 `cfx_smon`（`prev_mode=2` 或等价）；诊断含 `RASOF`（1<<10）与 `cause_ip`；不静默、不写用户缓冲区；
- 若现有 `dadao_die` 输出足够，就解析该行；不足则加最小专门诊断（仍只在 K4 selftest 配置下编译）。

## 验收

- 新 L2 目标（如 `check-linux-ra0`）基线 **rc=0**；
- 注入：去掉入口 `rd2ra ra0, rd0, 1` 的清零（或让入口保留用户 MRPTR）⇒ 目标 **红**；`cp`+md5 还原 ⇒ **绿**；
- `check-config-pins`、`check-linux-k0/k2/k5/k6` 不回归；新 CONFIG 默认 `n` 时生产镜像字节不变；
- 证据 `run.sh`；不改生产路径语义、不改 spec/契约/引擎/RTL。

## 约束

- 独立 worktree（分支 `m20-linux-014`）；不提交 git；私有 linux 源树 + `make_patch` 导出；还原 `cp`+md5；完成区 ≤30 行、无运行期路径。
- 号段 `ISS-m20-520`–`529`。

## 完成区

**测试结果**：`make check-linux-ra0` **rc=0，23/23**（A/A2/B 全绿，S1–S7 不被挤占）；注入轮 `--case RA0` **31/31**（基线 23 + 2×(红+md5 还原+可构建+回绿)）。① 删入口 `rd2ra ra0, rd0, 1`：摘要 `live_ra0=0x3e004000520000 ... pattern_bad=4`、`K4 check ra0-pattern want=0x0 got=0x4 FAIL`、`K4 switch FAIL: ra0-pattern=0x4 code=0x48` ⇒ **pattern 红**（`cp`+md5 还原 ⇒ 回绿）。② 删 entry.h 用户 `st.o rd2`：`ra0-user-rd2 want=0x6d6d000000000002 got=0x0 FAIL` ⇒ 红；还原 ⇒ 绿。B：`dadao: unrecoverable supv exception cause=RASOF(0x400) ip=0x20000157fc4`、`dadao: die mode=2 code=0xea`，guest rc=0xea。
**不回归**：`check-linux-switch-last` 4/4；K0 146/146；K2 170/170；K5 288/288；K6 107/107；`check-config-pins` 101/101；`check-patch-tree --source-state linux` OK；`check-component-changelog` 44/44。
**证据**：运行期证据目录 `run.sh`（本次 **31/31 PASS，rc=0**；含主工作树拒绝 rc=2 自检、注入→红→还原→绿、K 组与静态接线检查）。
**修改文件**：`Makefile`（`check-linux-ra0`，L2、未进 L1 `_locked-check`）；`tests/unit/linux/k4_switch_probe.py`（`--case RA0`/`judge_ra0`/两条注入）；`components/linux/patches/arch/dadao/kernel/{k4_switch_asm.S,k4_switch_selftest.c,process.c,trap.S}.patch`；本任务书。
**私有树**：base `7b20d05fd` + 单 commit `2c2460bbb`（clean）；`make_patch` 导出 4 个变更、总 106 补丁不变；未提交 git。分支已 `--ff-only` 到 master `f0271261d`（原分支落后该 config-pins 修复 1 个 commit、无自有 commit）。
**新发现/坑**：
- SimRISC C2 递归折叠：同一 `call` 返回地址的深自递归只占 1 个 RAS 条目（64 层不溢出）；test-only 深调用改**互递归两个 call site**（A→B→A）才真正压栈。
- `vm_insert_page` 用 `vma->vm_page_prot`（私有可写映射是只读 COW 模板），本 port 只有缺页路径建可写 PTE；RA0 数据页须改 `vm_get_page_prot(VM_SHARED|VM_READ|VM_WRITE)`，否则硬件 MemRAS spill（supv store）以 PTWFAULT 死掉。
- 私有树全量构建顺序：`make_initramfs` 必须先于最后一次 `make_defconfig`，否则 `CONFIG_INITRAMFS_SOURCE` 为空、S7 空 rootfs（本次踩过）。
- 前一轮并发两次构建同一私有 build 树导致 fixdep/llvm-ar 假错；串行重建即绿。
- K4 边界 tick 尚未参与调度：RA0 用户任务报告后须像 S5 一样切回 `init_mm` 并阻塞，否则 boot 任务等不到 completion。
**遗留问题**：无。（`ISS-m20-521` 的用户 rd2/rd3 往返断言已由本件 A2 关闭，待主会话更新 issue/台账。）
**复核**：第 1 轮 Accepted（2026-12-02；1 条非阻断已改）。`ISS-m20-521` 由本件关闭（用户 rd2/rd3 往返已有可达断言 A2）。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-02）

逐行审查（engineer 自审；独立验收由 reviewer 执行）：
- `k4_switch_asm.S`：`dadao_k4_ra0_deep` 只碰 caller-saved（rd16 参数/rd8 返回/rb20 暂存），互递归 A→B→A 规避 C2 折叠；A 的最深层留 1 个空位（RACNT=62），B 用 64 必溢出。
- `k4_switch_selftest.c`：数据页改 shared-RW（坑 2）；report 以 pattern 先行断言（注入①判红点），再 live/rd2/rd3/ret；报告后按 S5 切回 `init_mm` 并阻塞；B 在 exit_group 末端、S1–S7 打印后执行。
- `process.c`/`trap.S`：0x4a00/0x4a01 分派、live-ra0 记录、用户 stub 全在 `#ifdef CONFIG_DADAO_K4_SWITCH_SELFTEST` 内，无新 CONFIG；`k4_switch_selftest.c/.S` 本身由 `obj-$(CONFIG_...)` 决定，生产镜像不编译。
- `k4_switch_probe.py`：`judge_ra0` 期望与内核打印逐字对齐；自审修两处（见下表）。
- `Makefile`：入 phony/GATE_LOCKED_TARGETS，未入 L1 `_locked-check`；未改 `check-modules` 成员（与 013 的 `check-linux-switch-last` 同构）。
- 证据：`run.sh` 含主工作树拒绝（实跑 rc=2）、注入→红→还原→绿、K 组；断言取真实 rc/日志行，未用 `tee`。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 注入失败项用精确成员匹配，永不命中 | ✅已修 | `any(f"RA0: {check}" in line for line in red.failed)` | 注入轮 31/31，两注入 PASS |
| 还原后构建失败未记红 | ✅已修 | finally 增「还原后可构建」rc 断言 | 证据 run.sh 31/31 + 回绿 |
| A 递归深度贴 63 上限、无余量 | ✅已修 | depth 改 `62 - racnt`（最深 62） | 基线 23/23、ret=58 |
| 分支缺 master 的 config-pins 修复，K6_SHELL pin 被误删 | ✅已修 | ff 到 `f0271261d` 并恢复 probe 的 K6_SHELL pin | check-config-pins 101/101 |

### 第 1 轮 reviewer 验收（2026-12-02）

- **重跑（我方执行，仓库根跑运行期证据目录内的 `run.sh`）**：① 基线 `PASS (all checks green)` **rc=0**，逐条 `baseline judge 23/23`、`31/31`、`S2 4/4`、`K0 146/146`、`K2 170/170`、`K5 288/288`、`K6 107/107`、`private tree clean`；② 在主工作树执行 → `refusing to run in the main worktree` **rc=2**；③ 独立反例 → **rc=1**（15 红）；④ 还原后 → **rc=0**。
- **独立反例（reviewer 自选，非 engineer 两条）**：私有树 `k4_switch_selftest.c` 0x4a01 报告分支、`pattern` 计算前，用 `rd2ra` 把**内核** ra0 显式置 `{RACNT=62, MRPTR=用户数据页}`（入口清零保持正确）⇒ `K4 ra0: live_ra0=0x0 ... pattern_bad=2`、`K4 check ra0-pattern want=0x0 got=0x2 FAIL`、`K4 switch FAIL: ra0-pattern=0x2 code=0x48`，`make check-linux-ra0` rc=2 ⇒ pattern 断言有可达 FAIL，且与 live 断言相互独立；`cp`+md5（`9cac8539…`）还原、私有树 clean、重跑 rc=0。
- **A 实证（我方日志）**：删入口 `rd2ra ra0, rd0, 1` ⇒ `live_ra0=0x3e004000520000`（RACNT=62+MRPTR=0x400052000）、`pattern_bad=4`、`K4 check ra0-pattern want=0x0 got=0x4 FAIL`、`code=0x48`；还原 ⇒ `live_ra0=0x0 pattern_bad=0`。
- **A2 实证**：删 `entry.h` 用户 `st.o rd2` ⇒ `ra0-user-rd2 want=0x6d6d000000000002 got=0x0 FAIL`；还原 ⇒ `got=0x6d6d000000000002 ok`（rd3 同绿）。
- **B 实证**：`K4 ra0: overflow begin depth=64` → `cause=RASOF(0x400) ip=0x20000157fc4` → `dadao: die mode=2 code=0xea`，guest rc=0xea；`k4_switch_asm.S` 为 A→B 互递归两 call site（非单点自递归）。
- **门控**：`check-config-pins` **101/101** rc=0；`check-patch-tree --source-state linux` **OK**（`HEAD=2c2460bbb count=1 clean=True`）；K0/K2/K5/K6 见上，均 rc=0。
- **范围/生产**：新增钩子全在 `#ifdef CONFIG_DADAO_K4_SWITCH_SELFTEST`（trap.S 存根与活值记录与 bss、process.c 0x4a00/0x4a01 分派）或 `obj-$(CONFIG_DADAO_K4_SWITCH_SELFTEST)` 文件（`k4_switch_asm.S`/`k4_switch_selftest.c`）；`process.c` 仅多一条无码原型；diff 无新增 `config DADAO_*`；`CONFIG_DADAO_K6_SHELL=n` pin 保留；字面量 `RACNT=62` 仅存在于 K4 selftest 镜像。
- **脚本审核**：逐条断言取被检命令自身退出码（无 `tee` 吞码）、计数由日志现场 grep 派生、无恒真项；主工作树拒绝实跑 rc=2。
- **快照对账**：验收前后 `git status --porcelain -uall` 各 7 行逐行相同、目标文件 md5 逐项相同；`git diff --cached` 为空、分支无自有 commit（HEAD=`f0271261d`）；范围与完成区「修改文件」一致。
- **finding（非阻断，文档级）**：完成区「die code=0x48」实际行为 `K4 switch FAIL: ra0-pattern=0x4 code=0x48`（该注入无 `dadao: die` 行），措辞由 architect 收尾改准。
- **判决：Accepted**（大改档 ≤60 min；未提交 git）。
