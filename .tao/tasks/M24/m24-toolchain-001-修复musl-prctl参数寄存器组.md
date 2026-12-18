# m24-toolchain-001: 修复 musl prctl 参数寄存器组

**模块**：toolchain
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（musl 补丁集单组件单写者）
**预估**：30–60 min
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #3（实测，高）：`toolchain/musl/series` 缺少 `src/linux/prctl.c` 的补丁。复现程序 `prctl`（O0/O2，QEMU user）：`PR_SET_NAME` / `PR_GET_NAME` 都返回 `Bad address`（errno=EFAULT），期望 `prctl set=0(Success) get=0(Success) name=hello OK`。原因：上游 `prctl` 用 `unsigned long` 读取所有可变参数，而 DADAO syscall ABI（`contract-syscall` / musl `arch/dadao/syscall_arch.h`）按类型把指针实参放 RB 组、整数放 RD 组；需按 `op` 区分指针和整数参数，做法参照现有 `toolchain/musl/patches/src/fcntl/fcntl.c.patch`。`prctl` 只在 QEMU 上测（gem5 SE 未实现该系统调用）。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh musl m24-toolchain-001` 建私有源树；核对上游 `src/linux/prctl.c` 全部 `op` 分支与参数类型（`PR_SET_NAME`/`PR_GET_NAME` 指针参数，以及其它取指针/整数的 prctl 选项），新增 `toolchain/musl/patches/src/linux/prctl.c.patch` 并在 `toolchain/musl/series` 按字典序登记；用 `sdd/flow/make_patch.py` 从私有树导出（禁手改 `.patch`）。更新 `toolchain/musl/changelog.md`（只写事实）。
2. 在私有源树内构建 musl（`./configure --target=dadao-unknown-elf --disable-shared CFLAGS=-ffp-contract=off` + `make`，使用共享安装根 clang 只读；不写共享源树），用私有 `libc.a`/`crt1.o` 编译链接 `prctl` 复现程序（O0/O2），QEMU user 运行验证 `PR_SET_NAME`/`PR_GET_NAME` 均成功、name 为 `hello`；同时核对整数类 `prctl` 参数（如 `PR_SET_DUMPABLE`/`PR_GET_DUMPABLE` 等现有可用选项）不被误改。
3. 检查是否还有同文件/同族问题：只修用户清单指出的 `prctl`（不扩改其它 musl 文件），但在完成区记录发现。
4. 可达 FAIL 注入：撤掉补丁或将指针分支改回 `unsigned long` 读取，重建私有 musl 后复现程序重新出现 `Bad address`；`cp`+md5 还原后回绿（独立 phase 目录，禁 `git checkout/restore/stash`）。
5. 门控与补丁校验：私有源树 `check-patch-tree --source <私有源根>` / `DADAO_SOURCE_ROOT=<私有源根> check-patch-tree.py` 0 problem；`series` 与补丁文件双向一致；导出的补丁可由 base 重建私有树（E1 干净、base+1）。

## 验收标准

1. 复现程序 O0/O2 QEMU 全绿：`prctl set=0(Success) get=0(Success) name=hello OK`；修复前 `Bad address` 对照留档；整数类 prctl 对照通过。
2. 新补丁由 `make_patch` 导出、非手改，`series` 正确、`check-patch-tree`（私有源根）0 problem；`check-component-changelog`/`check-index-blobs` rc=0。
3. 注入红→还原→回绿证据完整、md5 对账；无共享源树写入。
4. 门控 rc=0：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）。证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅含声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `toolchain/musl/patches/src/linux/prctl.c.patch`（新）、`toolchain/musl/series`、`toolchain/musl/changelog.md`、必要的测试/本任务书；不改 spec/contracts/LLVM/QEMU/gem5/RTL/内核/userland；不升版本号。
- 私有树 `private_source.sh musl m24-toolchain-001`；不写共享源树/构建树；不 commit/push；临时目录按 `AGENTS.md` §8；注释遵循 `AGENTS.md` §9。

## 完成区

**测试结果**：通过 42/42（运行期证据目录内的 `run.sh`，默认+注入）。`prctl` O0/O2 QEMU user 输出 `prctl set=0(No error information) get=0(No error information) name=hello OK`（musl `strerror(0)` 文案为 `No error information`，非审查摘要所写 `Success`；set/get=0 与 `name=hello OK` 语义一致）；修复前基线 O0/O2 为 `set=-1(Bad address) get=-1(Bad address) name=unset BUG`；整数/指针对照 O0/O2 `int_prctl OK`（`PR_GET_DUMPABLE`/`PR_GET_TIMERSLACK`/`PR_SET_SYSCALL_USER_DISPATCH(OFF)` 及指针写回 `PR_GET_PDEATHSIG`/`PR_GET_CHILD_SUBREAPER`）。注入：指针读取改回 `unsigned long` ⇒ O0/O2 `Bad address`/`BUG`，`cp`+md5 还原后回绿。
**修改文件**：`toolchain/musl/patches/src/linux/prctl.c.patch`（新，`make_patch.py` 自私有源树导出）、`toolchain/musl/series`（字典序登记 29→30）、`toolchain/musl/changelog.md`（新增 M24 条）；本任务书。
**验收结果**：`check-patch-tree`（私有源根）0 problem（musl 30 patches、551 patches OK）；`--source-state musl` OK（count=1 clean=True content=OK）；`check-index-blobs` rc=0；`check-component-changelog` rc=0；`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check-task-number-refs --check`/`check-milestone-residue --check` rc=0；`make check`（`DADAO_SOURCE_ROOT=<私有源根>`）其余 L1 全绿，仅既有环境红逐行：`check-temp-dirs` 5 行（`m24-chipyard-004-rev`、`m24-chipyard-003-review`、`m24-infra-014-rev`、`m24-infra-016-review`、`m24-infra-014-review` 陈旧目录）与 `check-private-dirs` 2 行（共享私有区 `m24-chipyard-003`/`004` 陈旧目录），均非本任务、本任务临时目录 0 命中；共享源根直接跑时 `check-patch-tree` 红为补丁未落共享树的跨树预期；证据脚本主工作树拒绝 rc=2；变更集=未提交∪分叉点..HEAD 仅声明文件；共享源树未写（`git status` 干净、无私有标记）。
**新发现/坑**：① 审查摘要期望 `(Success)` 与 musl `strerror(0)` 实际文案 `No error information` 不同，属取证文案差异，不改 libc；② 同族排查：`syscall()`/`fcntl()` 已按掩码/命令修过，`ioctl()` 整型请求是既有登记残留（见 `changelog.md` 既有说明），`open`/`sem_open`/`mq_open`/`mremap`/`ptrace`/`clone`/`exec*` 变参均为固定类型，无新增同类未修项；③ `prctl` 指针槽位覆盖槽 0（`GET_*`/`NAMED` 类）与槽 1–3 的条件分支（`PR_SET_SECCOMP` 过滤模式、`PR_SET_MM_{AUXV,MAP,MAP_SIZE}`、`PR_SET_SYSCALL_USER_DISPATCH` 开启、`PR_SCHED_CORE_GET`、`PR_SET_VMA_ANON_NAME`、`PR_GET_CFI`）；④ `make check` 须带私有源根覆盖跑，否则共享源根 `check-patch-tree` 因补丁集领先共享树而红。
**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审

- 审查范围：`toolchain/musl/patches/src/linux/prctl.c.patch`、`toolchain/musl/series`、`toolchain/musl/changelog.md`、任务书完成区；并核对内核 `kernel/sys.c` `SYSCALL_DEFINE5(prctl)` 穷举与 musl 变参包装同族扫描。
- 逻辑核对：槽 0 按 `op` 选 `void *`/`unsigned long`；槽 1–3 按 `op`+arg2 选型，槽位与内核分支一一对应（指针写回/读入；条件分支覆盖 `SECCOMP_MODE_FILTER`、`PR_SET_MM_AUXV/MAP/MAP_SIZE`、`PR_SET_SYSCALL_USER_DISPATCH` ON、`PR_SCHED_CORE_GET`、`PR_SET_VMA_ANON_NAME`、`PR_GET_CFI`）；整数槽仍读 RD；指针转 `unsigned long` 经 `syscall(SYS_prctl, ...)`（掩码 0x00）送入 RD，与 QEMU/kernel 期望一致。
- 补丁卫生：新补丁由 `make_patch.py` 导出（非手改）；`series` 字典序且与 `patches/**` 双向一致；`check-index-blobs` 校验 index 行；changelog 形态门控通过；注释含契约指针（ADR-0031）、无任务号/日期/人名、无运行期路径。
- 证据自检：默认段与注入段使用独立 phase 目录；注入后断言输出 `Bad address`/`BUG`，`cp` 备份并 md5 对账还原后回绿；脚本拒绝主工作树 rc=2；变更集按分叉点∪未提交统计且只含声明文件；门控与 `make check` 结果见完成区。
- 审判：未发现未修 finding；实现与证据可验收。


### 第 1 轮 architect 提交与文件集审核

- 档位：`WIP:`（reviewer 未验收）。
- 文件集对账：变更集 = 4 文件（新 `toolchain/musl/patches/src/linux/prctl.c.patch`、`toolchain/musl/series`、`toolchain/musl/changelog.md`、本任务书），与完成区「修改文件」逐项一致，无越界/漏提/多提；新补丁为 untracked，已显式 `git add` 单文件（未用 `-A`/`.`）。
- 抽核：`series` 29→30 条、`src/linux/prctl.c.patch` 位于 `src/ipc/…` 与 `src/locale/…` 之间字典序正确；补丁头/内容无任务号、无运行期/宿主路径（`/tmp`/`/home`/`/mnt`/`.work` 均未命中）；changelog 只写事实并附契约指针（ADR-0031）。
- 门控：`check-knowledge-refs.py` rc=0（PASS，0 具体 `.work/**` 引用、0 悬空小节级互指）。
- 提交：H1 = `c05377c43e7ff83bb11f01421b4bcbe844f8fd9e`（`WIP: m24-toolchain-001 修复 musl prctl 参数寄存器组`），提交后 status 空。

### 第 1 轮 reviewer 验收

- **审查范围**：`toolchain/musl/patches/src/linux/prctl.c.patch`（新）、`toolchain/musl/series`、`toolchain/musl/changelog.md`、本任务书完成区；对照上游 `src/linux/prctl.c`、内核 `kernel/sys.c` `SYSCALL_DEFINE5(prctl)` 穷举、musl `fcntl.c.patch` 与 `arch/dadao/syscall_arch.h`。
- **补丁逻辑核对**：`prctl_arg2_is_ptr` 覆盖内核 arg2 为指针的全部 op（`PR_GET_PDEATHSIG`/`PR_GET_UNALIGN`/`PR_GET_FPEMU`/`PR_GET_FPEXC`/`PR_SET_NAME`/`PR_GET_NAME`/`PR_GET_ENDIAN`/`PR_GET_TSC`/`PR_GET_CHILD_SUBREAPER`/`PR_GET_TID_ADDRESS`/`PR_GET_AUXV`/`PR_GET_SHADOW_STACK_STATUS`）；`prctl_rest_ptr_mask` 覆盖 arg3/arg4/arg5 为指针的条件分支（`PR_SET_SECCOMP` FILTER、`PR_SET_MM_{AUXV,MAP,MAP_SIZE}`、`PR_GET_CFI`、`PR_SET_SYSCALL_USER_DISPATCH` ON、`PR_SCHED_CORE_GET`、`PR_SET_VMA_ANON_NAME`）；整数槽仍读 RD；`#ifndef` 回退值与内核 UAPI 一致（`PR_SCHED_CORE=62`/`PR_GET_SHADOW_STACK_STATUS=74`/`PR_GET_CFI=80`/`PR_GET_AUXV=0x41555856`/`PR_SET_VMA=0x53564d41`/`SECCOMP_MODE_FILTER=2`）。
- **补丁卫生**：`make_patch.py` 导出（非手改）；`series` 字典序（`src/ipc/…` 与 `src/locale/…` 之间）且与 `patches/**` 双向一致；`check-index-blobs` 校验 index 行；注释含契约指针（ADR-0031）、无任务号/日期/人名/辩解型注释/运行期路径。
- **重跑记录**（仓库根执行）：
  - `DADAO_SOURCE_ROOT=<私有源根> python3 sdd/flow/check_patch_tree.py` → rc=0，`musl: 30 patch(es)`、`14 patch set(s), 551 patches OK`。
  - `python3 sdd/flow/check_index_blobs.py` → rc=0，`403 new-file patch(es) OK; 148 modification patch(es) skipped`。
  - `python3 sdd/flow/check_component_changelog.py` → rc=0，`check-component-changelog: PASS`（musl 31 条 / 9 节，M24 节序递增）。
  - `python3 sdd/flow/check_knowledge_refs.py` → rc=0，`PASS (0 具体 .work/** 引用; 0 悬空小节级互指)`。
  - 仓库根执行运行期证据目录内的 `run.sh --default` → rc=0，`SUMMARY: pass=28 fail=0 mode=default`（含 `default/prctl-O0/O2` `set=0(No error information) get=0(No error information) name=hello OK`、`default/int-prctl-O0/O2` `int_prctl OK`、`default/baseline-red-O0/O2` `set=-1(Bad address) get=-1(Bad address) name=unset BUG`、`gate/check-patch-tree-private` rc=0、`gate/source-state-musl` `content=OK count=1 clean=True`、`changeset/declared-only` 4 文件）。
  - 仓库根执行运行期证据目录内的 `run.sh --inject` → rc=0，`SUMMARY: pass=14 fail=0 mode=inject`（注入段独立 phase 目录；`inject/red-O0/O2` `Bad address`/`BUG`；`inject/restore-md5` md5 对账；`inject/green-O0/O2` 回绿）。
  - 主工作树执行运行期证据目录内的 `run.sh` → rc=2，`run.sh: refusing to run in the main worktree`。
- **独立注入**（reviewer 自选，非 engineer 指定）：私有源树内 `prctl.c` 的 `prctl_arg2_is_ptr` 改为恒返回 0（指针参数改回整数读）→ 重建私有 musl → PoC O0/O2 输出 `prctl set=-1(Bad address) get=-1(Bad address) name=unset BUG`（红）；`cp` 备份 + md5 对账还原（md5 一致）→ 重建 → PoC O0/O2 输出 `prctl set=0(No error information) get=0(No error information) name=hello OK`（绿）。
- **快照对账**：验收前后 `git status --porcelain -uall` 逐行一致（空）；4 个目标文件 md5 前后一致；共享源树 `git status` 干净、无私有标记（`prctl_arg2_is_ptr` 未命中）。
- **约束核验**：只改 4 文件（新补丁/series/changelog/任务书）✓；不写共享源树/构建树 ✓；不 commit/push ✓；注释遵循 §9 ✓；临时目录按 §8 ✓；补丁由 `make_patch.py` 导出 ✓；`series` 双向一致 ✓；`check-patch-tree` 私有源根 0 problem ✓；`check-component-changelog`/`check-index-blobs` rc=0 ✓；`check-knowledge-refs` rc=0 ✓；证据脚本默认+注入 rc=0、主工作树拒绝 rc=2、变更集口径正确 ✓。
- **判决**：**Accepted**。实现正确、证据完整、独立注入红→还原→回绿闭环、快照对账干净、约束无违反。

### 第 1 轮 architect 交叉复核

- **抽核范围**：`git diff fefafdf8c..HEAD --stat` 4 文件（新 `src/linux/prctl.c.patch` 105 行、`series` +1、`changelog.md` +6、本任务书）；工作树仅任务书未提交（reviewer 验收记录），无越界/未披露改动。
- **补丁逻辑独立核对**（对照内核 `SYSCALL_DEFINE5(prctl)` 与各 `prctl_*` 辅助函数签名，只读共享源树）：
  - arg2 指针集：`PR_GET_PDEATHSIG`/`PR_SET_NAME`/`PR_GET_NAME`/`PR_GET_TID_ADDRESS`/`PR_GET_CHILD_SUBREAPER`/`PR_GET_AUXV`/`PR_GET_SHADOW_STACK_STATUS` 内核确以 `(… __user *)arg2` 解引用，均在 `prctl_arg2_is_ptr`；`PR_GET_UNALIGN`/`PR_GET_FPEMU`/`PR_GET_FPEXC`/`PR_GET_ENDIAN`/`PR_GET_TSC` 内核为 `-EINVAL` 桩（不读 arg2），列入指针槽无害且与 glibc 原型一致；`PR_GET_THP_DISABLE`/`PR_GET_SPECULATION_CTRL`/`PR_GET_IO_FLUSHER`/`PR_GET_TAGGED_ADDR_CTRL` 内核以整数处理，未误入。
  - `prctl_rest_ptr_mask` 槽位映射（bit 0=arg3、bit 1=arg4、bit 2=arg5，与循环 `1u<<(i-1)` 一致）：`PR_SET_SECCOMP`(FILTER, arg3=filter 指针) 0x1u ✓、`PR_SET_MM_AUXV/MAP/MAP_SIZE`(arg3=addr 指针) 0x1u ✓、`PR_GET_CFI`(arg3 指针) 0x1u ✓、`PR_SET_SYSCALL_USER_DISPATCH`(ON, arg5=`(char __user*)arg5`) 0x4u ✓、`PR_SCHED_CORE_GET`(arg5=uaddr，`sched_core_share_pid` 第 4 参 `unsigned long uaddr` 与内核文档/自测 `cs_prctl_test.c` 一致) 0x4u ✓、`PR_SET_VMA_ANON_NAME`(arg5 指针) 0x4u ✓。六处指针槽位与内核签名逐一相符，无误标。
  - `#ifndef` 回退常量与 UAPI 逐值一致（`PR_SCHED_CORE=62`/`PR_GET_SHADOW_STACK_STATUS=74`/`PR_GET_CFI=80`/`PR_GET_AUXV=0x41555856`/`PR_SET_VMA=0x53564d41`/`SECCOMP_MODE_FILTER=2`）。
  - `SYS_prctl` 在 `syscall_arch.h` 掩码为全整数（arg2–arg5 均 RD），变参包装按 `op` 选 `void *` 再转 `unsigned long` 传入 RD，与 ABI（ADR-0031 D1/D3）一致。
- **门控抽核**（worktree 内执行，均 rc=0）：`make check-knowledge-refs` → `PASS (0 具体 .work/** 引用; 0 悬空小节级互指)`；`python3 sdd/flow/check_task_number_refs.py --check` → `PASS (0 hits)`；`make check-manifests-guard` → `PASS（双向文件/子目录集合一致、sha256 全符）`。
- **文件集对账**：变更集与完成区「修改文件」逐项一致（新补丁/series/changelog/任务书）；`series` 字典序（`src/ipc/…` 与 `src/locale/…` 之间）；补丁/任务书无运行期与宿主路径、无任务号装饰。
- **复核结论**：reviewer 判决未过松/过紧、无遗漏关键项、无越界；维持 **Accepted**。
