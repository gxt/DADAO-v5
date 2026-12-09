# m20-gem5-028: gem5 SE 回归（popen/spawn 子进程 SIGSEGV、fcntl 锁失效）

**模块**：gem5
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否
**预估**：3–5 h（含多次私有树重建）
**档位**：大改
**状态**：已验证
**执行环境**：本地

## 背景（第八轮 longrace，2026-12-09-21）

同一批用例在第七轮（2026-12-08，gem5 二进制 18:56 版）全 PASS，第八轮（2026-12-09，二进制 22:49 版）全红：

- `libc-test functional/popen`：gem5 atomic/timing 均 FAIL；子进程 `/bin/sh` 被 **signal 11** 打死，父进程随后 SIGPIPE（`fgets` 失败）；
- `libc-test functional/spawn`：同因 FAIL；
- `libc-test functional/fcntl`：guest exit 1，`fcntl.c:36: status==0 failed: lock failed to work`（本机复现；长跑记 BLOCKED）。

QEMU 侧同用例全 PASS；`/bin/sh`、`/bin/echo` 是 069 提供的最小静态 DADAO 程序，qemu 下运行正常 ⇒ **是 gem5 SE 侧回归**。

## 候选提交（第七轮之后合入的 gem5 变更）

- `m20-gem5-025`（SE timing 数据读改 `translateAtomic`，改 `inst.cc::accessMem`）
- `m21-gem5-012`（SE `statvfs` + `syscallRetry`，改 `se_workload.cc`）
- `m21-gem5-013`（SE 未对齐 MALIGN 投 SIGBUS，改 `faults.hh`/`process.hh`）
- `m21-gem5-014`（FS semihosting 写方向 + `SyscallRetry`，改 `inst.cc`/`semihosting.cc`）

## 范围

1. 用私有树 + `make_patch` 逐个回退/前进补丁集（至少二分出第一个引入回归的提交），每次重建跑这 3 例（各 3–5 s）；
2. 修根因（或确认是 M21 语义变更导致、需要对齐用例/引擎）；不得用「把用例标 known-fail」掩盖；
3. 覆盖验证：3 例在 gem5 atomic/timing PASS；`check-inst-asm` 275/275 不回归；抽 5 例 libc（basename/stat/fdopen/utime/lseek-large）两引擎 PASS。

## 验收

- 3 例两引擎 PASS，附修前/修后日志与 rc；
- 根因说明 + 最小复现（能单独触发 SIGSEGV/锁失效的探针）；
- 注入：回退修复 ⇒ 复现原失败；`cp`+md5 还原后回绿；
- `check-patch-tree --source-state gem5`、`check-component-changelog` PASS。

## 约束

组件补丁按 `docs/Process-01`（私有树）；不改 `spec/`、契约、版本号；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。

## 完成区

**测试结果**：修后 gem5-SE `functional/{popen,spawn,fcntl}` atomic 3/3、timing 3/3 PASS（qemu 同 3/3）；抽样 basename/stat/fdopen/utime/lseek-large：qemu 5/5、gem5-SE 5/5；最小探针修后 4/4、修前 0/4（4 例 child `status=7`）。
**根因**：`BaseSimpleCPU::curMacroStaticInst` 是 **CPU 级**状态，而 `ldm`/`stm` 宏操作（m21-gem5-001 引入）属于正在执行的线程。SE fork(2) 后多线程轮转时，子线程用**自己的 PC/寄存器**执行父线程遗留的微操作 → 元素有效地址未对齐 → MALIGN（m21-gem5-013 起投 guest SIGBUS=7；回退到 m21-gem5-003 时点的补丁集则仍为模拟器 MALIGN panic（m21-gem5-013 之前 MALIGN 直接 panic））。gdb 实测：child ctx=1、`curStaticInst`=`ldm.o` element 0、PC 落在 `add.si`、fault 地址 `0xfffffffefcef`/宽度 8。
**修改文件**：`components/gem5/patches/src/cpu/simple/base.cc.patch`（新增；真正换线程时清空 `curMacroStaticInst`，恢复线程按自己 PC 的 microPC 重新解码）、`components/gem5/series`（119→120）、`components/gem5/changelog.md`、本任务书。
**验收结果**：默认段：运行期证据目录内 `run.sh` rc=0（`RESULT: PASS`：探针 4/4 + libc atomic/timing 各 3/3 + 四道门控 ok）。注入段：`run.sh inject` rc=0（回退 `base.cc` 重建 ⇒ 探针 0/4、`PROBE-FAILURES=4`；`cp`+md5 还原重建 ⇒ 4/4）。`check-inst-asm` 275/275 PASS；`check-patch-tree --source-state gem5` → `OK HEAD=31b7c81d count=1 clean=True content=OK`；`check-component-changelog`、`check-knowledge-refs` PASS。
**新发现/坑**：① 回归窗二分（私有树重建）：m20-gem5-025 时点的补丁集 PASS；m21-gem5-003 时点的补丁集 MALIGN panic（同地址 `0xfffffffefcef`、同指令字 `ldm.o`）⇒ 引入者为 m21-gem5-001 的 `ldm`/`stm` 宏操作（026/027 只加 syscall/生成物）；② 修前 `fcntl` 的 `lock failed to work` 同根因（子进程没跑到 `fcntl`，`waitpid` 拿到 signal 7）；③ 全量 `check-patch-tree`（对照未重放的共享树）当前 2 problem（均为 `base.cc` 补丁），属合并前预期，`replay_source.sh gem5` 后应消失；④ Minor 引擎修后 fork 子进程仍 SIGSEGV（PC 0x22ce4、SEGV_MAPERR、随后 `syscall 73` fatal），与 m21-gem5-008 记录的 Minor SE 缺陷同类，**不在本件范围**（验收为 atomic/timing）。
**遗留问题**：本件验收项全部达成；④的 Minor SE fork 缺陷建议 M21 侧另立任务。

## 审阅记录

### 第 1 轮 engineer 自审

**审查方式**：逐行审查 `base.cc` 补丁（线程切换判定、宏操作恢复路径）与证据 `run.sh`；对修前/修后/注入三态重跑探针与 libc 用例，并核对 gdb 现场。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 同线程轮转不应清空宏操作指针 | ✅已修 | `if (nextThread != curThread)` 才清 | 探针 4/4、libc 两模式各 3/3 |
| F2 清空后父线程执行进度是否丢失 | ❌不修（已核实无问题） | — | 恢复线程按 `pcState.microPC()` 重新 decode（`base.cc` preExecute 分支），UPCState 携带元素号；探针与 3 例无丢指令 |
| F3 是否影响 FS（单 hart 不切换） | ❌不修 | 仅 `numThreads > 1` 且线程真换时生效，FS 单 hart 不进该分支 | 代码路径 `swapActiveThread` 仅在多上下文轮转执行 |
| F4 探针能否真的失败 | ✅已修 | 先跑修前二进制 | 4 例全 `status=7`、`PROBE-FAILURES=4` |
| F5 是否把用例标 known-fail 掩盖 | ❌不修（未标） | — | 3 例 `exit=0`、json `klass=pass` |
| F6 Minor 失败是否本件引入 | ❌不修（范围外） | — | 修前同样失败；m21-gem5-008 已登记同类 |

### 第 1 轮 reviewer 验收

**判决：Accepted**（大改/组件档，用时约 18 min，未超 50 min 时限）

**重跑记录（下列命令与输出均为本人执行，非采信完成区）**
1. 仓库根执行运行期证据目录内 `run.sh`（默认段）→ `rc=0`、`RESULT: PASS`：`ck|default/probe-pass-count|expected=4|actual=4|ok`、`ck|atomic/libc-3of3|expected=3|actual=3|ok`、`ck|timing/libc-3of3|expected=3|actual=3|ok`、`gate/check-inst-asm expected=0 actual=0` + `gate/check-inst-asm-ratio expected=275/275 actual=275/275`、`gate/source-state OK HEAD=31b7c81d2b6c count=1 clean=True content=OK`、changelog 与 knowledge-refs `rc=0`。
2. 探针引擎自证：默认段 `config.ini` = `type=BaseAtomicSimpleCPU`（atomic 4/4）；本人另跑同二进制 `--cpu-type timing --cycle-table <cycle 表>` → `rc=0`、`PROBE-FAILURES=0`、`type=BaseTimingSimpleCPU` ⇒ 两引擎各 4/4。
3. 注入：本人重跑 `run.sh inject` → `rc=0`、`RESULT: PASS`。回退 `base.cc` 重建 ⇒ 4 例全 `FAIL status=7`、`PROBE-FAILURES=4`、`ck|inject/probe-fails-again|expected=lt-4|actual=lt-4|ok`；`cp`+md5（`ed30336d…`→`cf8d1056…`，`ck|restore/md5 ok`、`ck|restore/tree-clean ok`）重建 ⇒ 4/4。
4. 抽样 5 例（basename/stat/fdopen/utime + lseek-large）本人重跑：qemu 5/5 PASS、gem5-SE 5/5 PASS（两次 `rc=0`）。
5. 真 MALIGN 未被吞：修后 gem5-SE 跑 `regression/flockfile-list` → `exit=135`、guest SIGBUS 7（判据为 corpus MALIGN），仍 fault。
6. 门控：`make check-index-blobs` `rc=0`（368 new-file OK）；`DADAO_SOURCE_ROOT=<私有树> make check-patch-tree` `rc=0`（12 patch set(s)、499 patches OK）；共享树全量 `rc=1`、`2 problem(s)`（⑨⑥ 均 `src/cpu/simple/base.cc`）＝完成区③已披露的合入前已知红，与披露逐行一致。

**根因链核验（代码与 gdb 自洽）**：`base.hh:105` `curMacroStaticInst` 是 CPU 级成员；pre-fix `swapActiveThread()`（`base.cc:135`）轮转 `curThread` 不清指针 ⇒ `preExecute()`（`base.cc:397-399`）用**当前线程** `pcState.microPC()` 对**父线程**宏操作 `fetchMicroop()`。gdb 记录：ctx=1、`curStaticInst`=`ldm.o` element 0、8 B 越界、指令字 `0x38801945`（`&0xff000000=0x38000000` 正是 decode 表 `ldm.o_rrri_rd`，该字在探针 ELF 内出现 2 次）⇒ 自洽。引入者二分：私有树 b1（有 025 标记、无 `fetchMicroop`）3/3 PASS；b2（有 025 与 `fetchMicroop`、无 013 标记）0 PASS（popen 141、spawn 1、fcntl blocked）+ 探针 MALIGN panic；`git log -S fetchMicroop` 唯一命中 `577112e68`（m21-gem5-001 合入）⇒ 引入者确为 m21-gem5-001。

**「不丢元素」代码依据**：清空只在 `nextThread != curThread`（同线程轮转不清）；`DadaoISA::PCState : UPCState<4>`（`pcstate.hh:20`）按线程携带 `_upc`，`DadaoInst::advancePC` 每微操作 `uAdvance()`、末微操作 `uEnd()`；恢复时 `base.cc:366/379/390-393` 重解码自身 PC 后 `fetchMicroop(pc_state.microPC())` 续到同一元素（`inst.cc:1112` 越界 panic）。timing 每 tick 只执行一个微操作、同线程内不清指针 ⇒ 跨 tick 的宏操作恢复不受影响；`advancePC` 在 fault 时本就清指针（`base.cc:534`），宏操作从不跨 fault 恢复。

**Minor 判定（范围外、非本件引入）**：修后 `--cpu-type minor` 探针 → `status=11`、`signal 11 terminates the guest`、`fatal: syscall 73 not implemented (pc=0x22de4)`；**二分时点 b2（不含本补丁）同症状**（`status=11`、`pc=0x22de4`）；且 `MinorCPU : public BaseCPU`（`cpu/minor/cpu.hh:84`）不继承 `BaseSimpleCPU`，`swapActiveThread` 仅被 atomic/timing 调用 ⇒ 本补丁对 Minor 不可见。验收口径为 atomic/timing，范围外成立。

**约束核验**：改动集合＝完成区「修改文件」4 项（新增 `base.cc.patch`、`series` 119→120 且 `sort -c` 通过并与 `patches/` 双向一致、`changelog.md`、本任务书），与 `git status -uall` 逐项对上；无 `spec/`、契约、版本号改动；分支无新提交（HEAD 仍 `0b0d58e3d`，改动全部未提交）；主工作树对本件 0 行（仅他任务 `m22-fpga-001` 任务书既有改动，审前审后快照一致）；未用 `pkill`；证据全在运行期证据目录。

**Finding（文档级，不阻断，交 architect 收尾改）**：F1 完成区/changelog 写「gdb 实测 fault `0xfffffffefcef`」，gdb 记录实为 `0xfffffffefc7f`（`0xfffffffefcef` 只出自 b2 修复前探针 panic 行，两次运行 EA 不同）；F2 完成区 Minor「PC 0x22ce4」在证据目录查无，本人两跑均 `pc=0x22de4`；F3 `run.sh inject` 断言强度弱于声称值（`lt-4`/`nonzero` 而非 `=0`/`=4`，有可达 FAIL 路径，现场实测 0/4、`PROBE-FAILURES=4`），建议收紧；F4 gdb 记录只有 `$1..$9` 输出、无 `print` 命令，变量名靠上下文推断（数值与 panic 行、ELF 内容自洽）；F5 合并后须 `replay_source.sh gem5` 并让共享树全量 `check-patch-tree` 回绿（当前 2 problem 为已知红）。
