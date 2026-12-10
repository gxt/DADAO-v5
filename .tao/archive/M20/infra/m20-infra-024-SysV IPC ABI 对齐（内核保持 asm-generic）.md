# m20-infra-024: SysV IPC ABI 对齐（内核保持 asm-generic）

**模块**：infra
**项目里程碑**：M20
**依赖**：m20-linux-010（defconfig 补 SYSVIPC/NET，ISS-m20-100；其 DADAO 专用 `ipcbuf.h` 回退后，内核 asm-generic `ipc64_perm` 为真源）
**可并行分片**：否（跨 musl/qemu/gem5 三组件，共享 sysroot 与源树；如主会话需按组件拆三个子任务，可另行切片）
**预估**：1–1.5 天
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-03 裁定**方案 B**：内核保持 asm-generic `ipc64_perm`（`__kernel_mode_t` = `unsigned int`，**mode 32 位**，`__pad1[4 - sizeof(mode)]` = 0 字节无 pad；实测 `sizeof` = **48 字节**（`seq`@24 后 `abi_ulong` 自然对齐在 32，28..31 是内核同款 4 字节对齐洞，旧文「44」漏算此洞）；真源 `include/uapi/asm-generic/ipcbuf.h`）。三处用户态/模拟器此前按 16 位 mode 解释，大端下把 mode 读成 0：

1. **musl**：`arch/dadao/syscall_arch.h` 定义 `SYSCALL_IPC_BROKEN_MODE`（从 sh/microblaze 抄来）。DADAO 是大端，`msgctl/semctl/shmctl` 返回后 `src/ipc/*ctl.c` 会 `mode >>= 16`，把正确的 32 位 `0x1b6` 变成 0。musl 的 `mode_t` 本是 32 位（`arch/generic/bits/ipc.h`：`mode_t mode` @ offset 20），布局与 asm-generic 一致 ⇒ 应删宏。
2. **QEMU**：`linux-user/dadao/target_structs.h` include generic，`target_ipc_perm` 是 `abi_ushort mode + abi_ushort __pad1`（16 位 + pad）。
3. **gem5 SE**：`src/arch/dadao/se_workload.cc` 的 argmask 表有 `msgget/semget/shmget/msgctl/semctl/shmctl` 号，但 syscall dispatch `switch(nr)` 无这些 case，落 `default: fatal(...)`；struct 返回/入参的 IPC 调用未建模（host 是 x86 LE，guest 是 BE）。

上游链路：`ISS-m20-100`（SYSVIPC defconfig，m20-linux-010 承接）开启 SYSVIPC 后，libc-test `ipc_msg/ipc_sem/ipc_shm` 才会真正跑到 mode 字段并读成 0。m20-linux-009 私有树里的 DADAO 专用 `ipcbuf.h`（16 位 mode）是**反向方案**（改内核迁就错误的用户态），本次回退，内核不动。

## 范围（逐个组件）

### 1. musl（删宏 + changelog + 重建）

- `components/musl/patches/arch/dadao/syscall_arch.h.patch`：删 `SYSCALL_IPC_BROKEN_MODE` 宏及其注释块（现第 66–83 行），替换为一句注释——DADAO 用 asm-generic 32 位 mode、musl `mode_t` 32 位、布局一致，无需补偿（`src/ipc/*ctl.c` 的 `#ifdef SYSCALL_IPC_BROKEN_MODE` 位移随之关闭）。
- `components/musl/changelog.md`：加一条删除记录（撤销旧条目「大端 `ipc_perm.mode` 补偿」）。
- `replay_source.sh musl` → `make build-musl`（含 shared）→ 门控 `check-musl-freshness` / `check-syscall-abi` 不回归。

### 2. QEMU（`target_ipc_perm` 32 位 + ds 结构核对）

- `linux-user/dadao/target_structs.h`：新增 DADAO 专用 `struct target_ipc_perm`，`mode` 为 `abi_uint`（32 位），对齐 asm-generic `ipc64_perm`（key/uid/gid/cuid/cgid 各 `abi_uint`，`seq` `abi_ushort` + `__pad2` `abi_ushort`，`__unused1/2` 因 8 字节对齐在 32/40，总 48 字节）；不再沿用 generic 的 16 位版。
- 核 `msgctl/semctl/shmctl` 的 `target_msqid_ds`/`target_semid_ds`/`target_shmid_ds` 中 perm 偏移与总大小：generic 路径只定义 `target_ipc_perm`/`target_shmid_ds`，`msqid_ds`/`semid_ds` 缺失，按 asm-generic 64 位布局补/核（perm 偏移、各字段位宽、总大小以内核 uapi 为真源，不照抄其它 arch）。

### 3. gem5 SE（IPC syscall / 结构 / 端序）

- **先盘点** gem5 SE 支持到哪一步（仅 argmask 表有号、无 dispatch arm、`msgget/semget/shmget` 落 `default: fatal`），结论落任务书。
- 补齐 `msgctl(IPC_STAT/IPC_SET)` 等必要调用（按 libc-test `ipc_msg/ipc_sem/ipc_shm` 实际到达面），struct 返回/入参按 asm-generic 32 位 mode 正确填充 + **大端转换**（复用已存在的 `readBigEndian*`/`writeBigEndian*`）。
- 不可达项明确登记 GAP（不静默 `-ENOSYS` 兜底，沿用 `default: fatal` 纪律）。

### 4. D03 结构对齐（2026-12-03 补充，并入本任务）

- **musl `semid_ds.sem_nsems`**：新增 DADAO 专用 `arch/dadao/bits/sem.h`，`sem_nsems` 用内核 asm-generic 的 64 位槽（`unsigned long`@64，总 88 B），替换 generic 的 u16@70；`IPC_SET` 写回时 64..69 位为零，不再依赖 BE 读低半的巧合。
- **musl `ipc_perm.seq`**：新增 DADAO 专用 `arch/dadao/bits/ipc.h`，`__ipc_perm_seq` 为 u16@24 + u16 pad（替换 generic 的 `int` seq；BE 下原布局读成 `seq<<16`）。
- **同步核**：`msqid_ds`/`shmid_ds` 经 `struct ipc_perm` 自动按同一 perm/seq 布局；实测 `sizeof`/`offsetof` = `msqid_ds` 120 B（`msg_perm`@0、`msg_stime`@48）、`shmid_ds` 112 B（`shm_segsz`@48）。真源 `ipc64_perm` 仍为 48 B（任务书旧文「44 B」忽略 8 字节对齐洞，按内核头实测为准）。
- **QEMU**：新增 `target_msqid_ds`/`target_semid64_ds`（`TARGET_MSQID_DS`/`TARGET_SEMID64_DS`）与 `target_ipc_perm` 同布局，`syscall.c` 的 msqid 定义加同名 guard，`host_to_target_ipc_perm` 补 `__pad2=0`；`target_structs.h` 用 `QEMU_BUILD_BUG_ON` 编译期钉住 48/120/88/112 与 perm/seq 偏移。

## 验收

1. qemu-user 与 qemu-system 的 `ipc_msg`/`ipc_sem`/`ipc_shm` 全 PASS（内核 asm-generic）。
2. gem5 SE 对应用例 verdict + 日志（如登记 GAP，则写明不可达依据）。
3. **注入**：任一侧改回 16 位 ⇒ 对应用例红；`cp`+md5 还原 ⇒ 绿（贴真实 rc）。
4. 不改 `spec/` / 契约 / 内核 UAPI。
5. **D03**：编译期 layout 断言通过（`ipc_perm` 48 B、`mode`@20、`seq` u16@24；`msqid_ds` 120 B、`msg_perm`@0；`semid_ds` 88 B、`sem_nsems` u64@64；`shmid_ds` 112 B、`shm_segsz`@48）。
6. **D03 注入**：`sem_nsems` 改回 16 位 ⇒ `ipc_sem` 红（`sem_nsems == 1` 得 0）；`seq` 改回 `int` ⇒ layout 断言红；`cp`+md5 还原 ⇒ 回绿。三项均记入 `run.sh` 的真实 rc。

## 约束

- 独立 worktree（分支 `m20-infra-024`）；私有源树 `tools/infra/private_source.sh` + 私有 build；不写共享、不提交 git。
- 证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、无运行期路径。
- 新 issue 号段 `ISS-m20-522`–`529`（沿用 infra 5xx 段；当前台账最大 521）。

## GAP（gem5 SE，m20-infra-024 盘点结论）

盘点：architect 实测「`msgctl/semctl/shmctl` 落 `default: fatal`」成立；`dadaoArgmask` 表已含 186–197 的号与指针位置，但 syscall dispatch 无任何 SysV IPC arm（`msgget/semget/shmget` 也落 default）。本次补齐 11 个号（186–197 中除 `semtimedop` 外的全部；`semtimedop` 仍归 default fatal）。

已建模：`msgget/msgctl(IPC_STAT/IPC_SET/IPC_RMID)/msgsnd/msgrcv(IPC_NOWAIT, E2BIG, MSG_NOERROR)`、`semget/semctl(IPC_STAT/IPC_SET/IPC_RMID/GETVAL/GETPID/GETNCNT/GETZCNT/SETVAL/GETALL/SETALL)/semop(非阻塞)`、`shmget/shmctl(IPC_STAT/IPC_SET/IPC_RMID)/shmat/shmdt`；`ipc64_perm` 32 位 `mode`、`msqid_ds`/`semid_ds`/`shmid_ds` = 120/88/112 B，逐字段大端。

GAP（不可达项一律显式 `fatal` 并带 `GAP, m20-infra-024`，不静默 `-ENOSYS`/`EAGAIN`）：
1. **阻塞消息/信号量等待**：队列满的 `msgsnd`、空队列的 `msgrcv`、会阻塞的 `semop`（含 wait-for-zero）不建模（SE 目前没有跨 guest 进程的 IPC 唤醒队列）；libc-test 三例均用 `IPC_NOWAIT`/非阻塞 op，未到达。
2. **`SEM_UNDO`**：`semop` 的 `sem_flg & SEM_UNDO` 显式 GAP；无进程退出回滚表。
3. **共享段实时共享**：`shmat` 把段拷入 guest 映射、`shmdt` 拷回；两个进程同时 attach 时写入不互见。fork 不继承 attachment（退出也不减 `nattch`）。libc-test 的 `ipc_shm` 在 fork 前已 `shmdt`，未到达。
4. **未实现命令**：`msgctl` 的 `IPC_INFO/MSG_INFO/MSG_STAT*`、`semctl` 的 `SEM_STAT/SEM_INFO`、`shmctl` 的 `SHM_STAT/SHM_INFO/SHM_LOCK/SHM_UNLOCK`、`semtimedop(192)` 仍 fatal（default）。
5. `semctl GETNCNT/GETZCNT`：因不建模等待者，恒返回 0（与当前可到达面一致）。
6. `shmat` 的 `addr != 0` 只作为 mmap hint（`SHM_RND` 先页对齐），不实现精确 `MAP_FIXED` 语义。
7. `shmctl IPC_RMID` 立即移除段（不实现「有 attach 时延迟销毁」）；libc-test 先 `shmdt` 再 `IPC_RMID`，未到达。进程退出也不自动摘除其 attachment。
8. IPC 权限只按 uid/gid 匹配 + mode 位组粗判（owner 直接放行）；未逐位实现 Linux 的 owner/group/other 三级 rwx（libc-test 用 0666 且同 uid，未到达）。

## 完成区

**复核**：第 1 轮 Accepted（2026-12-03；run.sh 69/69、五组注入红/还原绿、独立 QEMU 注入 BUILD_BUG_ON 红、真源 ipc64_perm=48）
**测试结果**：69/69；qemu-user `ipc_msg/ipc_sem/ipc_shm` + `socket` PASS；qemu-system 同四例 PASS（m20-linux-010 SYSVIPC 内核）；gem5 SE 三例 PASS；D03 layout 断言 PASS；五组注入（musl mode / `sem_nsems` 16 位 / `seq` int / QEMU mode / gem5 packing）均红、`cp`+md5 还原后均绿；`check-syscall-abi` 86/86、`check-musl-freshness` PASS。
**修改文件**：`components/musl/{changelog.md,series,patches/arch/dadao/syscall_arch.h.patch,patches/arch/dadao/bits/ipc.h.patch,patches/arch/dadao/bits/sem.h.patch}`；`components/qemu/{changelog.md,patches/linux-user/dadao/target_structs.h.patch,patches/linux-user/syscall.c.patch}`；`components/gem5/{changelog.md,patches/src/arch/dadao/se_workload.cc.patch}`；任务书（GAP 清单）。
**验收结果**：`run.sh` rc=0，69/69；逐项日志在运行期证据目录 `runtime/`（musl/QEMU/gem5/D03 注入红/绿、layout probe、qemu-system probe、check-musl-freshness、check-syscall-abi）。`check-index-blobs --fix` 修正 3 处伪造/过期 index（`bits/ipc.h` 1f43d09、`bits/sem.h` 1792662、`syscall_arch.h` 7014cd3）；复跑 21/21 new-file OK、二次 0 FIXED；`make check-index-blobs` rc=0（364 new-file OK）。
**新发现/坑**：
- 真源 `struct ipc64_perm` 是 **48 B**（mode 32 @20、seq @24、`__unused1` 因 8 字节对齐 @32），不是任务书写的 44 B；`msqid_ds`/`semid_ds`/`shmid_ds`=120/88/112 B。已按内核头 `sizeof/offsetof` 实测校准，QEMU/gem5 注释与打包同此。
- QEMU 的 `target_msqid_ds`/`target_semid64_ds` 不在 `target_structs.h`，而在 `linux-user/syscall.c` 自身按 asm-generic 64 位布局声明；generic 只缺 DADAO 的 32 位 mode，改 `abi_uint` + `tswap32` 即可。
- gem5 SE 首次 `cuid` 得 100、guest `geteuid()` 得 1000：权限必须跟 getuid 家族一样用宿主 `::geteuid()/::getegid()`，不能用 `Process::euid()`（配置默认值）。
- musl 的 Makefile 不跟踪头文件依赖：改 `syscall_arch.h` 后必须 `make clean`；官方 `build_musl.py` 的 source stamp 会自动做，手工 make 不会（注入首轮因此假绿）。
- `build_musl.py` 把共享源树路径写死；本 worktree 用「真实目录 + 逐项软链」的构建根镜像，只把 musl 源视图指向私有树，避免写共享源树。
- **D03**：musl 新增 `arch/dadao/bits/ipc.h`（seq u16@24）与 `bits/sem.h`（sem_nsems u64@64），`msqid_ds`/`shmid_ds` 经 perm 自动同步（120/112 B）；QEMU 新增 `target_msqid_ds`/`target_semid64_ds` 与 `QEMU_BUILD_BUG_ON` 钉偏移。`ipc_sem` 能把 `sem_nsems` 16 位注入打红（got 0），但 **`seq` 不被 libc-test 检查**，其红/绿用编译期 layout 断言（`sizeof(seq)==2`）证明，已写入 `run.sh`。
- gem5 SE GAP 8 条见本任务书 §GAP：阻塞消息/信号量、`SEM_UNDO`、跨进程实时共享段、权限三级 rwx、延迟 RMID 等未建模，均显式 `fatal`。
**遗留问题**：依赖 m20-linux-010（SYSVIPC defconfig + ipcbuf 回退）合入；本任务只读其私有内核构建，qemu-system 证据绑定该内核。gem5 GAP 8 条记录于本任务书。
**观察（单写者污染）**：engineer 与 reviewer 在 18:43–19:50 并行跑同一 `run.sh`，导致若干假红；已在单写者窗口复验归绿；私有 gem5 从交付补丁重建（md5 `e8b73fa4…`）。

## 审阅记录

#### 第 1 轮 engineer 自审

**审查范围**：三个补丁（musl `syscall_arch.h`、QEMU `target_structs.h`+`syscall.c`、gem5 `se_workload.cc`）。
**逐行结论**：
- musl：宏删除后 `src/ipc/*ctl.c` 的 `#ifdef SYSCALL_IPC_BROKEN_MODE` 全部关闭；补丁头 `+1,520` 与真实增行一致；qemu-user 实跑证明 32 位 mode 到达 libc。
- QEMU：`target_ipc_perm` 偏移 0/4/8/12/16/20/24/26/32/40，总 48 B；两处 mode 转换 `tswap32`；`target_shmid_ds` 字段偏移（segsz@48…nattch@88）与 asm-generic 一致。
- gem5：11 个号 dispatch 与既有 argmask 对齐（msgctl/shmat 地址在 arg2、semctl 在 arg3、msg 在 arg1）；`ipc64_perm`/`msqid_ds`/`semid_ds`/`shmid_ds` 打包偏移同真源；非阻塞路径由三例实跑覆盖。
**findings / 处置**：
| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| D03：musl `sem_nsems` u16@70 / `seq` int@24 | ✅已修 | 新增 DADAO `bits/ipc.h`、`bits/sem.h`（u16@24 / u64@64），同步 msg/shm | layout 断言 + `ipc_sem` 注入红/还原绿 |
| D03：QEMU 未显式声明 msqid/semid | ✅已修 | `target_structs.h` 加两结构与 `QEMU_BUILD_BUG_ON`，`syscall.c` 加 guard/`__pad2=0` | qemu-user 三例 PASS；编译期断言通过 |
| 新补丁 `index` 写成 `1111111`、`syscall_arch.h` 改内容未更新 index | ✅已修 | `check_index_blobs.py --fix` 校正 3 处 | 复跑 21/21 OK、二次 0 FIXED；`make check-index-blobs` rc=0 |
| gem5 首轮 `cuid=100` vs `geteuid()=1000` | ✅已修 | 权限/属主改用 `::geteuid()/::getegid()` | run.sh §3 gem5 三例 PASS |
| 任务书「44 B」与真源 48 B 不符 | ✅已按真源实现并记录 | 结构按 48/120/88/112 B；注释/新发现记录 | qemu-user、gem5、qemu-system 三例 PASS |
| 手工 make 漏头文件依赖导致 musl 注入假绿 | ✅已修（流程） | 注入改用 `build_musl.py`（source stamp 触发 clean） | run.sh §4 注入红、还原绿 |
| gem5 权限只粗判 owner/group/other | ⏸延后（GAP 8） | 任务书 GAP 记录；libc-test 0666 同 uid 未到达 | 三例 PASS |
| gem5 阻塞 IPC/`SEM_UNDO`/实时共享段 | ⏸延后（GAP 1–3/7） | 显式 `fatal("... GAP, m20-infra-024")` | 三例 PASS，未到达 |
**判决**：可修 finding 已全部修复；未修项均为不可达面且在任务书 §GAP 显式登记，状态标「待验收」。

#### 第 1 轮 reviewer 验收

**重跑（均我在仓库根自跑；证据 = 运行期证据目录内的 `run.sh` + `runtime/`）**
- 第 1 次 18:19–18:38（无并发写者）：`run.sh` **rc=0**，日志 **69 PASS / 0 FAIL**；五组注入（musl 宏 / `sem_nsems` 16 位 / `seq` int / QEMU `tswap16` / gem5 打包 16 位）全部 `driver rc=1` 或 probe rc=1 → `cp`+md5 相等 → 回绿（`libc.a` md5 == `1e8220f3…`）。
- 第 2 次（我的独立注入）：`run.sh` **rc=1**，62 PASS / 7 FAIL；第 3、4 次与 engineer 并发的 `run.sh` 相撞，故末次按验收第 5 项逐项实测（真实 rc）：qemu-user 4 例 rc=0（`ipc_msg/ipc_sem/ipc_shm/socket` 全 `pass exit=0`）、qemu-system 4 例 rc=0 + `four-case verdict: PASS`、gem5 SE 3 例 rc=0 全 pass、`check-syscall-abi` rc=0 尾行 `86/86 checks passed`、`check-musl-freshness` rc=0、D03 layout 12 条 `_Static_assert` rc=0。

**独立注入（我自选、engineer 未覆盖的一路）**
- `cp` 备份私有 QEMU `linux-user/dadao/target_structs.h`（md5 `7b4b447d…`）→ `abi_uint mode` 改 `abi_ushort mode` → 重跑同一 `run.sh` ⇒ **rc=1**，`QEMU_BUILD_BUG_ON(offsetof(struct target_ipc_perm, __seq) != 24)` 真实打红（`build-qemu rc=2`）⇒ 断言可达、脚本可失败；`cp` 还原 ⇒ md5 `7b4b447d…` 相等。
- 残留还原：交叉备份把私有 gem5 `se_workload.cc` 留在 16 位注入态（`git status` M），我从交付物补丁重建 → md5 `e8b73fa4…` 与历史绿态逐字节相等 → `cp` 还原 ⇒ 三私有树 `git status` 全 CLEAN（19:29、19:44 两次核验）、注入标记全对（musl 无 `#define SYSCALL_IPC_BROKEN_MODE`、QEMU 2 处 `TARGET_DADAO`、gem5 `writeBigEndian32(out+20,…)` = 1）。

**真源复核（我自建 C probe 编译内核 UAPI 头，未采信任务书）**
- `ipc64_perm = 48`（mode 4B@20、seq u16@24、pad2@26、unused1@32、unused2@40）、`msqid64_ds = 120`（perm@0/stime@48）、`semid64_ds = 88`（nsems 8B@64）、`shmid64_ds = 112`（segsz@48/nattch@88）；`arch/dadao` 无 `ipcbuf.h`、生成树 `asm/ipcbuf.h → asm-generic`；任务书 44→48 已改（背景 / 同步核 / 新发现三处）。

**门控（我自己的 rc）**
- `make check-index-blobs`：18:41 首跑 **rc=2**（3 处 index 失配全在本任务 musl 补丁：`1111111`×2、`9e43741`）；基线证绿 = master `components/` 全量 `359 new-file OK` rc=0 + HEAD `syscall_arch.h.patch` 单跑 rc=0。engineer 18:47 `--fix` 后我复跑 **rc=0（364 new-file OK）**；18:41 实测 content blob `1f43d09 / 1792662 / 7014cd3` == 现 index 值 ⇒ 仅 index 行改、hunk 字节未变。
- rc=0：`check-component-changelog`、`check-no-residue`、`check-private-dirs`、`check-writer-guards`（27/27）。
- `check-patch-tree` rc=2：master 基线已 2 problem（gem5 `semihosting.hh`，他会话）；本分支另加 qemu/gem5（未合入补丁 vs 共享树，in-flight 结构性）与 linux/chipyard（分支落后 master 22 commit）⇒ 非本任务缺陷，收尾 rebase 后复跑。`check-temp-dirs` rc=2：5 项全属他会话陈旧目录、本任务 0 项 ⇒ 基线红。

**约束逐条**
- 范围：`git status --porcelain -uall` 与验收前快照**逐行相同**（9 改 + 2 新 = 三组件补丁/changelog/series + 任务书）；无 `spec/`、`.tao/contracts/`、内核 UAPI 改动；共享源树 musl 未动（仍含旧宏）；任务书无运行期路径、完成区 14 行；我未提交 git、未用 `git checkout/restore/stash`、未 `pkill -f`。
- D03/GAP：gem5 11 个 dispatch arm、9 处 `fatal("… GAP, m20-infra-024")` 覆盖阻塞等待×3 / `SEM_UNDO` / 未实现命令，`semtimedop(192)` 落 dispatch default fatal，IPC 区无静默 `ENOSYS`；GAP 8 条任务书 §GAP 已登记（3/5/6/7/8 为已实现路径的建模边界并注明不可达依据）。

**并发记录（环境干扰，非交付物缺陷）**：engineer 18:43 起至验收结束与我并行跑 run-sh-6/7/8/10/11/12（同一 worktree 同一 `run.sh`，违反单写者；run-sh-12 与我第 5 项实测时段重叠）且共用同一临时目录的 `*.bak`——我第 2 次的 2 条 gem5 FAIL = 其 `gem5.opt` 重链 ETXTBSY + `libc.a` 被换（writer-guard `1e8220→81c54c`）；其 run-sh-7 `build-qemu rc=2` = 我注入窗口；我第 3 次全红 = 交叉备份还原 + 并发 `make clean`（`bits/alltypes.h` not found）+ 脚本运行中被改；我第 4 次 5 FAIL = 其 run-sh-11 并发 `clean_musl`（`crt1.o not found`）。

**判决：Accepted** —— 8 项核验在我自跑下全过；`check-index-blobs` 已在我复跑转绿，`check-patch-tree` / `check-temp-dirs` 证为基线红或他会话所致。
