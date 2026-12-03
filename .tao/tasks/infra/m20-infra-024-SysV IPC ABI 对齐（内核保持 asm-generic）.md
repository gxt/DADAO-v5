# m20-infra-024: SysV IPC ABI 对齐（内核保持 asm-generic）

**模块**：infra
**项目里程碑**：M20
**依赖**：m20-linux-010（defconfig 补 SYSVIPC/NET，ISS-m20-100；其 DADAO 专用 `ipcbuf.h` 回退后，内核 asm-generic `ipc64_perm` 为真源）
**可并行分片**：否（跨 musl/qemu/gem5 三组件，共享 sysroot 与源树；如主会话需按组件拆三个子任务，可另行切片）
**预估**：1–1.5 天
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-03 裁定**方案 B**：内核保持 asm-generic `ipc64_perm`（`__kernel_mode_t` = `unsigned int`，**mode 32 位**，`__pad1[4 - sizeof(mode)]` = 0 字节无 pad，总 44 字节；真源 `include/uapi/asm-generic/ipcbuf.h`）。三处用户态/模拟器此前按 16 位 mode 解释，大端下把 mode 读成 0：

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

- `linux-user/dadao/target_structs.h`：新增 DADAO 专用 `struct target_ipc_perm`，`mode` 为 `abi_uint`（32 位），对齐 asm-generic `ipc64_perm`（key/uid/gid/cuid/cgid 各 `abi_uint`，`seq` `abi_ushort` + `__pad2` `abi_ushort`，`__unused1/2` `abi_ulong`，总 44 字节）；不再沿用 generic 的 16 位版。
- 核 `msgctl/semctl/shmctl` 的 `target_msqid_ds`/`target_semid_ds`/`target_shmid_ds` 中 perm 偏移与总大小：generic 路径只定义 `target_ipc_perm`/`target_shmid_ds`，`msqid_ds`/`semid_ds` 缺失，按 asm-generic 64 位布局补/核（perm 偏移、各字段位宽、总大小以内核 uapi 为真源，不照抄其它 arch）。

### 3. gem5 SE（IPC syscall / 结构 / 端序）

- **先盘点** gem5 SE 支持到哪一步（仅 argmask 表有号、无 dispatch arm、`msgget/semget/shmget` 落 `default: fatal`），结论落任务书。
- 补齐 `msgctl(IPC_STAT/IPC_SET)` 等必要调用（按 libc-test `ipc_msg/ipc_sem/ipc_shm` 实际到达面），struct 返回/入参按 asm-generic 32 位 mode 正确填充 + **大端转换**（复用已存在的 `readBigEndian*`/`writeBigEndian*`）。
- 不可达项明确登记 GAP（不静默 `-ENOSYS` 兜底，沿用 `default: fatal` 纪律）。

## 验收

1. qemu-user 与 qemu-system 的 `ipc_msg`/`ipc_sem`/`ipc_shm` 全 PASS（内核 asm-generic）。
2. gem5 SE 对应用例 verdict + 日志（如登记 GAP，则写明不可达依据）。
3. **注入**：任一侧改回 16 位 ⇒ 对应用例红；`cp`+md5 还原 ⇒ 绿（贴真实 rc）。
4. 不改 `spec/` / 契约 / 内核 UAPI。

## 约束

- 独立 worktree（分支 `m20-infra-024`）；私有源树 `tools/infra/private_source.sh` + 私有 build；不写共享、不提交 git。
- 证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、无运行期路径。
- 新 issue 号段 `ISS-m20-522`–`529`（沿用 infra 5xx 段；当前台账最大 521）。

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
