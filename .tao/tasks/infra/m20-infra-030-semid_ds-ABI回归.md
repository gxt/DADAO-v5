# m20-infra-030: semid_ds ABI 回归（sem_nsems 回 u16 + semctl 内部转换）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-024`（其 D03 新增 DADAO `arch/dadao/bits/sem.h`，把 `semid_ds.sem_nsems` 从 POSIX/musl 公共 `unsigned short` 改成内核 `semid64_ds` 布局的 `unsigned long`，引入本回归）
**可并行分片**：否（单组件 musl 补丁 + `semctl.c` 转换，同一源树；qemu/gem5/内核无需改动）
**预估**：2–3 h（参照 `m20-infra-024` musl 侧 D03 单项的派单→合入实测）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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
