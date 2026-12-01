# m20-linux-010: 内核 defconfig 缺 SYSVIPC/NET（libc-test SysV IPC/socket ENOSYS）

**模块**：linux
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（linux 组件单写者）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 linux 源树 + defconfig）

## 背景

qemu-system 上 libc-test 的 SysV IPC（msgget/semget/shmget）与 socket() 报 ENOSYS，根因是私有内核 `.config` 缺 `CONFIG_SYSVIPC`/`CONFIG_NET`，且仓库 defconfig 显式 `+CONFIG_NET=n`。这是内核配置缺口，非 harness 未接线。

## 范围（逐个失败例）

1. `ISS-m20-100`：qemu-system 上 libc-test `ipc_msg/ipc_sem/ipc_shm/socket` 报 `Function not implemented`（ENOSYS）。现码证据：私有内核 `.config` 现场 `# CONFIG_SYSVIPC is not set`、`# CONFIG_NET is not set`；`components/linux/patches/arch/dadao/configs/defconfig.patch:59` 显式 `+CONFIG_NET=n`。console：`ipc_msg.c:42 msgget(...) failed: Function not implemented`、`socket.c:20 socket(2,2,17) failed: errno = Function not implemented`。

## 验收

1. 评估在 `arch/dadao` defconfig 开启 `CONFIG_SYSVIPC` 与 `CONFIG_NET`（至少 AF_UNIX socket）的影响面：内核尺寸、syscall 面、镜像/initramfs 依赖；结论落任务书（开启/不开启都要给现场依据）。
2. 若开启：libc-test `ipc_msg/ipc_sem/ipc_shm/socket` 在 qemu-system 上转 PASS（贴真实 rc）；`make linux-defconfig` + 重建后 `check-config-pins` 不回归。
3. 若判定**不实现**（经用户认可）：把相应 libc-test 例按「用例本身不适用」登记——**只在用户书面认可后**写进 `expected-divergences.yaml`，任务书里只写「候选」结论，不自行落豁免。
4. 注入：关掉 `CONFIG_SYSVIPC`（或还原 `+CONFIG_NET=n`）⇒ ENOSYS 复现；还原 ⇒ 回绿（贴真实 rc）。
5. 范围对账：改动仅限 `components/linux/patches/arch/dadao/configs/defconfig.patch`（及必要 Kconfig）与本任务书；合入时 `replay_source.sh linux` → `make linux-defconfig` → 重建。

## 约束

独立 worktree（分支 `m20-linux-010`）；不提交 git；不改 `spec/`/契约；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`；新 issue 用预留号段 `ISS-m20-113`–`119`。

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
