# m20-infra-030: semid_ds ABI 回归（sem_nsems 回 u16 + semctl 内部转换）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-024`（其 D03 新增 DADAO `arch/dadao/bits/sem.h`，把 `semid_ds.sem_nsems` 从 POSIX/musl 公共 `unsigned short` 改成内核 `semid64_ds` 布局的 `unsigned long`，引入本回归）
**可并行分片**：否（单组件 musl 补丁 + `semctl.c` 转换，同一源树；qemu/gem5/内核无需改动）
**预估**：2–3 h（参照 `m20-infra-024` musl 侧 D03 单项的派单→合入实测）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

`m20-testcases-052` 完成区发现：`m20-infra-024` 把 musl `arch/dadao/bits/sem.h` 的 `struct semid_ds.sem_nsems` 从 `unsigned short`（POSIX/musl 公共 ABI，generic 布局为 u16 + 6 字节 pad）改成 `unsigned long`（内核 `semid64_ds` 布局，u64@64），导致 `make check-tset-libc-smoke` 的 `api/main` 在 master 基线红——`libc-test src/api/sys_sem.c` 用 `F(unsigned short, sem_nsems)` 断言该成员类型/宽度，改 u64 后 `sizeof` 断言失败。已登记 `ISS-m20-541`。

**正确方向（用户已裁定）**：**公共结构保持 `unsigned short sem_nsems`（POSIX/musl 公共 ABI）**；`semctl(IPC_SET)` 的内核写路径改为在 musl 内部用 `semid64_ds` 临时结构做转换（把 64 位槽的高位清零、低 16 位写值）；`IPC_STAT` 反向转换同理。**不要**改公共结构去适配内核，也不改内核 UAPI / 契约。

`m20-infra-024` 当年改 u64 的理由是「generic 布局在 BE 下 `IPC_SET` 写回时 64..69 字节（pad）非零，内核读整 8 字节会读错」——这个理由是成立的，但解法（改公共结构）破坏 POSIX ABI。本任务换成「公共结构保持 u16 + semctl 内部转换」，既保 ABI 又修写路径。

## 范围（逐条）

### 1. musl `bits/sem.h` 回 u16（公共 ABI）

- 删除 DADAO 专用 `components/musl/patches/arch/dadao/bits/sem.h.patch`（现内容为 `unsigned long sem_nsems` u64@64），从 `components/musl/series` 移除该行，回退到 generic `arch/generic/bits/sem.h`（`unsigned short sem_nsems` + `char __sem_nsems_pad[sizeof(long)-sizeof(short)]`；DADAO 大端，`#else` 分支生效，`sem_nsems` u16@70，总 88 B）。
- **保留** `arch/dadao/bits/ipc.h.patch`（`seq` u16@24）不动——它对齐内核 `ipc64_perm`，与本回归无关、也不被 libc-test 检查。
- `components/musl/changelog.md` 加一条：撤销 m20-infra-024 的 `sem_nsems` u64 改动，回 POSIX 公共 `unsigned short`，写路径由 semctl 内部转换。

### 2. musl `src/ipc/semctl.c` 转换（新增补丁）

新增 `components/musl/patches/src/ipc/semctl.c.patch`（当前 semctl.c 为 upstream 未打补丁）。在 `semctl()` 内，用**局部内核布局临时结构**做 `sem_nsems` 宽度转换（仿照既有 `#if IPC_TIME64` 的 `struct semid_ds out` 模式，但公共结构无法复用——其 `sem_nsems` 是 u16+pad，与内核 u64 槽不同，故声明局部内核布局结构）：

```c
struct ksemid64_ds {
	struct ipc_perm sem_perm;   /* 经 bits/ipc.h = 48 B，同内核 */
	time_t sem_otime;           /* 8 B */
	time_t sem_ctime;           /* 8 B */
	unsigned long sem_nsems;    /* 内核槽 u64@64 */
	long __unused3;
	long __unused4;
};                             /* 总 88 B，逐字节同内核 semid64_ds */
```

- **IPC_SET（写路径）**：`memcpy(&tmp, arg.buf, sizeof tmp)` 后 `tmp.sem_nsems = arg.buf->sem_nsems;`（u16 零扩展为 u64，高位 48 位清零），把 `&tmp` 传给内核。
- **IPC_STAT / SEM_STAT / SEM_STAT_ANY（读路径）**：内核写回 `tmp` 后 `arg.buf->sem_nsems = (unsigned short)tmp.sem_nsems;`（取低 16 位），其余字段逐字节一致（或整结构 `memcpy` 回）。
- 转换用**字段赋值**（编译器处理端序），不手写字节序；DADAO 是 BE，公共 u16 在 8 字节槽低 16 位，字段赋值天然对齐。
- 与既有 `SYSCALL_IPC_BROKEN_MODE`（已删）无关；不影响 `IPC_TIME64` 分支（time64 仍走 `out` 转换，`sem_nsems` 转换与 time 转换叠加时注意顺序，二者互不覆盖——`sem_nsems` 槽与 `sem_otime/sem_ctime` 槽不相交）。

### 3. 核 msqid_ds / shmid_ds 是否同类（`msg_qbytes` / `shm_segsz`）

- **结论先行（需在任务里用证据复核）**：**不是同类，无需改**。
  - `msg_qbytes`：公共 `msglen_t` = `unsigned long`（8 B，`include/sys/msg.h` typedef），内核 `msqid64_ds.msg_qbytes` = `unsigned long`（`include/uapi/asm-generic/msgbuf.h`）——两侧均 8 B，无宽度差。
  - `shm_segsz`：公共 `size_t`（8 B），内核 `shmid64_ds.shm_segsz` = `__kernel_size_t`（8 B，`shmbuf.h`）——两侧均 8 B，无宽度差。
  - 只有 `sem_nsems` 是 POSIX 明文 `unsigned short` vs 内核 `unsigned long` 的独有怪例（musl `semget.c` 注释亦证此点）。
- 复核动作：把两侧类型/宽度以「文件:行 + 类型 + sizeof」落到 `run.sh` 证据，确认无第二处同类偏差。

### 4. 不动项

- 不改内核 UAPI（`include/uapi/asm-generic/{sembuf,msgbuf,shmbuf}.h`）、不改 `spec/`、不改 `.tao/contracts/`、不改 QEMU/gem5（它们镜像的是内核布局，公共 ABI 回 u16 只影响 musl 用户态一侧）。

## 验收

1. `make check-tset-libc-smoke` 的 `api/main` 恢复 PASS（`libc-test src/api/sys_sem.c` `F(unsigned short, sem_nsems)` 不再红；至少不再因 `sem_nsems` 红）。
2. `ipc_sem` / `ipc_msg` / `ipc_shm` 在 qemu-user、qemu-system、gem5-SE **全 PASS**（内核 asm-generic 布局不变）。
3. **注入**：musl `bits/sem.h` 改回 u64（恢复 m20-infra-024 的 `unsigned long sem_nsems` 布局）⇒ `check-tset-libc-smoke` `api/main` 红；`cp`+md5 还原 ⇒ 回绿（贴真实 rc）。
4. `make check-musl-freshness` rc=0。
5. `git diff`（相对工作树基线）逐行核对：无 `spec/`、`.tao/contracts/`、内核 UAPI、QEMU/gem5 改动。
6. 关闭 `ISS-m20-541`（`resolved_by: m20-infra-030`，status → closed）。

## 约束

- 独立 worktree（分支 `m20-infra-030`）；私有源树 `tools/infra/private_source.sh musl <task-id>` + 私有 build；不写共享源树/安装根、不提交 git（由 architect 收尾显式 staging 提交）。
- 证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、审阅记录每轮 ≤40 行、无运行期具体路径。
- 号段沿用 541（仅关闭 `ISS-m20-541`，不新增 issue）。

## 完成区

**测试结果**：`run.sh` 29/29 PASS（rc=0）。`check-tset-libc-smoke` PASS（`api/main` PASS）；`check_issues.py` rc=0（60 open/127 closed）；`make check-patch-tree` rc=0（479 patches、0 problem）；`ipc_msg`/`ipc_sem`/`ipc_shm` 在 qemu-user、qemu-system、gem5-SE 全 3/3 PASS；`check-musl-freshness`/`check-syscall-abi`(86/86)/`check-patch-tree`(479 patches)/`check-index-blobs`/`check-component-changelog` rc=0。注入 `sem_nsems` u64 ⇒ `api/main` 编译红（`sys_sem.c:21 incompatible pointer types 'unsigned short *' … 'unsigned long *'`）；`cp`+md5 还原 ⇒ 回绿。
**修改文件**：`components/musl/{changelog.md,series,patches/src/ipc/semctl.c.patch}`，删除 `components/musl/patches/arch/dadao/bits/sem.h.patch`；`.tao/knowledge/issues-m20.yaml`（关闭 `ISS-m20-541`）；`manifests/issues-counts.lock.toml`（--update）；本任务书。
**验收结果**：`run.sh` 真实 rc=0（日志在运行期证据目录 `runtime/`，注入段独立 `runtime/inject/`）；`make check-tset-libc-smoke` rc=0；build-musl / build-musl-shared rc=0；公共 ABI 编译期断言 `sizeof(semid_ds)==88`、`offsetof(sem_nsems)==70`、`sizeof==2`；内核 uapi 断言 `msg_qbytes`/`shm_segsz` 各 8 B；变更集无 `spec/`、`.tao/contracts/`、`components/{linux,qemu,gem5}/` 改动。
**新发现/坑**：
- 公共 BE 布局是「6 B pad + u16@70」，内核是 u64@64；`semctl` 转换改用整结构 `memcpy`（88 B）+ 字段赋值，不引用 `__sem_nsems_pad`，因此「改回 u64」的注入仍能编译，红点稳定落在 `api/sys_sem.c` 的类型断言而非 musl 构建失败。
- `msg_qbytes`（`msglen_t`=unsigned long）/`shm_segsz`（`size_t`）两侧同 8 B，确认无第二处宽度差（文件:行证据在 `run.sh` §1）。
- 构建镜像的 `source/musl` 指向私有树时，`make_patch`/`apply_series` 的共享树守卫误判为共享根；导出/校验前临时把该链接指回 master 树、调用后恢复（已写入证据脚本）。
- `build_musl.py` 硬编码共享 `source/musl` 路径；沿用 m20-infra-024 的「真实 `.work` + 逐项软链」构建镜像，只有 musl 源视图指向私有树。
- gem5-SE `ipc_msg` 有既存 1 秒时间粒度抖动（`msg_ctime >= t` 偶发差 1，m20-infra-024 reviewer 亦见）；证据脚本保留 1 次有记录重试，重试后 3/3 PASS。
**遗留问题**：无本任务项。`check-knowledge-refs` 仍红（6 条均在 `m20-infra-029` 任务书的运行期证据引用，属他会话基线，不在本任务范围）。共享安装根 `check-musl-freshness` 实测 rc=1：`installed libc.so/libc_pic.a` 的 sha256 与私有构建不符（共享安装根对应共享 musl 旧补丁集），属构建镜像结构性差异，未写共享安装根。

**第 1 轮返工处置**
- **阻断① `check_issues` rc=1**：`git merge master`（merge commit `338be71cd`）后 `python3 tools/infra/check_issues.py --update` 改 `manifests/issues-counts.lock.toml`（m20 open 31→30、closed 112→113），复跑 `check_issues.py` **rc=0**（60 open/127 closed）。
- **失败② `check-patch-tree` 2 problem（libc-test `malloc-brk-fail.c.patch` 基线旧）**：合并 master 后共享树已随 master 更新，未改共享源树；`make check-patch-tree` **rc=0**（12 套 479 patches，libc-test 1 patch，0 problem）。
- **重跑**：`check-tset-libc-smoke` rc=0（api/main PASS）；`check-musl-freshness` 私有安装根 rc=0；`check-syscall-abi` rc=0（86/86）；`check-index-blobs` rc=0；`check-component-changelog` rc=0。

**复核**：第 1 轮 Needs Revision（counts/基线）→ 第 2 轮 Accepted（2026-12-03；479 patches 0 problem、api/main PASS、541 关闭）

## 审阅记录

#### 第 1 轮 engineer 自审

**审查范围**：`components/musl/patches/src/ipc/semctl.c.patch`、删除的 `arch/dadao/bits/sem.h.patch`、`series`/`changelog`、issue 关闭。
**逐行结论**：转换仅在 `IPC_SET`/`IPC_STAT`/`SEM_STAT`/`SEM_STAT_ANY` 四个命令触发（其它命令仍走原 `arg.buf`）；`sem_nsems` 的 8 字节槽在 `IPC_SET` 时由 u16 零扩展覆盖（pad 归零），stat 时取内核低 16 位后整结构回填并恢复 `arg.buf`；`IPC_TIME64`/`SYSCALL_IPC_BROKEN_MODE` 分支保留，转换与 time 转换的槽不相交。`arch/dadao/bits/ipc.h`（seq u16）未动，generic sem.h 回 u16。
**findings / 处置**：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 转换代码引用 `__sem_nsems_pad`，u64 注入时 musl 构建先失败，红点不在 api | ✅已修 | 改为 `memcpy` 整结构 + `sem_nsems` 字段赋值 | u64 注入 musl 构建 rc=0，`api/main` 因 `sys_sem.c` 类型断言红；还原后绿 |
| 构建镜像的 `source/musl` 私有视图触发 make_patch/apply_series 共享守卫 | ✅已修 | 调用前临时指向 master 树，调用后恢复；写进 run.sh | `apply_series` 输出 `already applied … skipped`；导出成功 |
| 公共/内核宽度核对未落为可执行证据 | ✅已修 | run.sh §1 增加公共编译期断言 + kernel uapi 编译期断言 + file:line grep | 两条断言 rc=0；`check-syscall-abi` 86/86 |
| gem5 `ipc_msg` 时间粒度抖动 | ⏸环境已知（非本改动） | run.sh 记录 1 次重试；日志 `gem5.log` + `gem5-retry.log` | 重试后 3/3 PASS；m20-infra-024 reviewer4 有同类记录 |
**判决**：可修 finding 全部修复；抖动为既存环境项且有记录重试；状态标「待验收」。

#### 第 1 轮 reviewer 验收

**重跑**：仓库根执行运行期证据目录内的 `run.sh` ⇒ **29/29 PASS，rc=0**（build-musl / build-musl-shared、check-tset-libc-smoke `api/main` PASS、qemu-user 3/3、qemu-system 三例 verdict PASS、gem5-SE 3/3、注入段、变更集 0 违禁）。主树根判据实跑：在主工作树执行同一脚本 ⇒ `refusing to run in the main worktree`，rc=2。
**注入（我方重跑段）**：`sem_nsems` 回 u64 ⇒ make rc=2，真实错误 `sys_sem.c:21:1: error: incompatible pointer types initializing 'unsigned short *' with an expression of type 'unsigned long *'`；`cp`+md5 还原（md5 `71d1c0d3…` 与注入前一致）+ 重建 ⇒ `api/main` 回 PASS、freshness 回 rc=0。
**改法核验**：`arch/dadao/bits/sem.h.patch` 已删、`series` 28 行（移 sem.h / 增 semctl.c），私有树无 `arch/dadao/bits/sem.h`、generic 回 `unsigned short`；`arch/dadao/bits/ipc.h.patch` 未动；`semctl.c.patch` 逐行核：局部 `ksemid64_ds`（88 B），IPC_SET 零扩展写、IPC_STAT / SEM_STAT / SEM_STAT_ANY 取低 16 位 + 整结构 memcpy 回填并清 pad，与 `IPC_TIME64` 的 `out` 槽不相交。
**宽度（现场源码）**：公共 `include/sys/msg.h:19`（`msglen_t` = unsigned long）、`arch/generic/bits/shm.h:5`（`size_t shm_segsz`）；内核 `include/uapi/asm-generic/msgbuf.h:42`（`unsigned long msg_qbytes`）、`shmbuf.h:29`（`__kernel_size_t shm_segsz`）⇒ 两侧均 8 B；仅 `sem_nsems` 是内核 `sembuf.h:40 unsigned long` vs 公共 u16。
**门控（我方执行）**：`check-syscall-abi` 86/86 rc=0；`check-index-blobs` rc=0；`check-component-changelog` rc=0；`check-tset-libc-smoke` rc=0；`check-musl-freshness`（私有安装根）rc=0。共享 musl 源树 status 干净、其 `semctl.c` 无 `ksemid64_ds` ⇒ 未写共享源树；master 侧 freshness PASS ⇒ 共享安装根未被写。
**失败①（阻断，本交付物缺口）**：`check_issues` rc=1 —— `issues-m20.yaml open expected=31 actual=30`、`closed expected=111 actual=112`：关闭 `ISS-m20-541` 后 `issues-counts.lock.toml` 未同步（该文件无改动）。修法：`python3 tools/infra/check_issues.py --update`（→ 30/112/142）复跑 rc=0；与 master（31/112/143，含 `ISS-m20-551`）合并后需再 `--update`。
**失败②（环境/基线漂移，非本交付物缺陷）**：`make check-patch-tree` rc=2，2 problem 全在 `libc-test` 的 `malloc-brk-fail.c.patch`（⑨ HEAD diff≠补丁、⑥ 补丁不复现 worktree）；`12 patch set(s), 479 patches` 计数正确；同一共享源树在 master rc=0；漂移源 = master 侧 `m20-testcases-052` 合入更新该补丁、本分支基线仍旧。同错重跑 3/3，本任务变更集不含该路径。要求：合并 master 后复跑须 rc=0。
**另记**：默认安装根 `make check-musl-freshness` rc=2（本分支私有构建产物 vs 共享安装根，任务约束禁写共享安装根），以私有安装根跑 rc=0，属私有根布局的结构性差异。
**约束核验**：独立分支 worktree、未提交 git、无 `pkill -f` / `git checkout|restore|stash`、未改 spec/契约/内核 UAPI/QEMU/gem5、号段仅关 `ISS-m20-541`、证据脚本含主树根拒跑判据。
**判决**：**Needs Revision** —— 失败① `check_issues` counts 锁未同步必须修；失败② 需合并 master 后复跑 `check-patch-tree` rc=0 确认。

#### 第 2 轮 reviewer 验收

**重跑（rc 实取）**：`python3 tools/infra/check_issues.py` **rc=0**（60 open/127 closed，本册 30 open/113 closed；`ISS-m20-541` status=closed、closed_in=M20、resolved_by=m20-infra-030，与锁 30/113/143 一致）；`make check-patch-tree` **rc=0**（`12 patch set(s), 479 patches OK`，0 problem）；`make check-tset-libc-smoke` **rc=0**（`PASS api/main`）。
**lock 实改非空改**：`git diff HEAD -- manifests/issues-counts.lock.toml` ⇒ `open 31→30`、`closed 112→113`（total 143 不变），确为 `--update` 产物。
**范围对账**：`git status` 7 项与完成区「修改文件」逐项一致（musl changelog / series / semctl 补丁、删除 sem.h 补丁、issues yaml、counts 锁、本任务书），无多余项。
**实现语义未动**：`series` blob `ed3bb4c8c..dd5d1574f` 与第 1 轮同一对（diff 仍仅「删 sem.h / 增 semctl.c」两处）；`semctl.c.patch` 78 行与第 1 轮逐行相同（md5 `5f9868b3c9c887790f18238335056406`）。
**共享面未写**：共享 musl 源树 `git status` 干净、其 `semctl.c` 无 `ksemid64_ds`、`arch/dadao/bits/` 仍为 master 状态；master 侧 `make check-musl-freshness` rc=0 ⇒ 共享安装根未被写。
**注**：`HEAD..master` 尚有 2 个新提交（m20-testcases-053 关闭若干 issue），合入 master 后需再跑一次 `check_issues --update` 并复核 rc=0。
**判决**：**Accepted**（第 1 轮两条失败均已闭环；未提交 git）。
