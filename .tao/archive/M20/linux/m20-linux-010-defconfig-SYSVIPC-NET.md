# m20-linux-010: 内核 defconfig 缺 SYSVIPC/NET（libc-test SysV IPC/socket ENOSYS）

**模块**：linux
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（linux 组件单写者）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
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

**测试结果**：私有 107 补丁树 `make linux-defconfig`/`linux-vmlinux` rc=0（JOBS=12）。qemu-system：`socket` **PASS**（rc=0）；`ipc_msg/ipc_sem/ipc_shm` 仍失败于 `mode & 0x1ff == 0`——内核保持 asm-generic 32 位 `ipc64_perm`，IPC 的 16 位解释由 `m20-infra-024` 在 musl/QEMU/gem5-SE 侧修，**暂不作为本件验收**（不伪造 PASS）。注入 `CONFIG_SYSVIPC=n` ⇒ 三 ipc 回 `Function not implemented`，`cp`+md5 还原（86fb82c76a114c57cdf7ba920ee0f15c）⇒ 回原状态；`CONFIG_NET=n` ⇒ `socket` 全 ENOSYS、还原 ⇒ PASS。曾用候选 `ipcbuf.h` 达成四例 PASS，已按用户 2026-12-03 方案 B 回退。
**修改文件**：`components/linux/patches/arch/dadao/configs/defconfig.patch`；`components/linux/series`（回 107）；`components/linux/changelog.md`；本任务书。已删除 `.../include/uapi/asm/ipcbuf.h.patch`。证据（运行期、不入库）：证据目录内固定名 `run.sh` 与其 `probe.py`/`runtime/`。
**验收结果**：`run.sh` → `m20-linux-010 evidence: PASS (31 checks; IPC ABI pending m20-infra-024)`。`check-config-pins` 84/84 rc=0；`check-linux-k0` 146/146、`k2` 88/88、`k5` 149/149、`k6` 107/107（私有树/私有 build，JOBS=12）；`check-patch-tree --source-state linux` rc=0（107 补丁，HEAD base+1 clean）；`DADAO_SOURCE_ROOT=<private> check_patch_tree` rc=0（0 problem）。
**影响面**：syscall 号表未改（asm-generic 号），generic 表里 `msgget…shmdt`/`socket…recvmmsg` 等从 `sys_ni_syscall` 变为真实处理函数，直接扩大可用 syscall 面。K0 镜像 `vmlinux` 9,626,632 B（PT_LOAD 载荷 8,020,569 B，含 2.13 MB initramfs，≤32 MiB 区）；initramfs 2,127,904 B ≤ 4 MiB 上限；无新增 initramfs/固件依赖。
**新发现/坑**：① ABI 根因：musl `SYSCALL_IPC_BROKEN_MODE` 与 QEMU `target_ipc_perm` 按「16 位 mode + 16 位 pad」解释，内核 asm-generic 是 32 位 `__kernel_mode_t`；raw syscall 实测内核写 `0x000001b6`，musl 右移 16 位读成 0（三例 `mode & 0x1ff == 0`）⇒ 已移交 `m20-infra-024`（方案 B 不在内核侧改 ABI）。② 039 system 镜像写于 NET=n 时，无 `ip link set lo up`；socket 需先起 lo（否则 `Network unreachable`），证据脚本在 guest plan 加该标准步骤，不改仓库 harness。③ 私有 kbuild 的 `CONFIG_INITRAMFS_SOURCE` 写相对路径会按源树解析 ⇒ 用绝对路径，否则 K5/K6 构建失败。④ 私有 build 的 `build/busybox` 若是残缺目录（缺 `applets.txt`）⇒ `make_initramfs` rc=2；应先 `make build-busybox` 或指向已建产物。
**遗留问题**：① IPC 三例 PASS 依赖 `m20-infra-024`，不在本件验收；本件只保证配置面与 `socket`。②（F2）`run.sh` §4「probe rc≠0 即 PASS」单条偏松（崩溃也会过），其后 json 判据仍会 FAIL，建议改判 `rc==1 且 json 可解析`。③（F4）完成区「修改文件」按两次提交写 series 回 107/删 ipcbuf，净变更实为 3 文件（文档级措辞）。F1（并发互踩，重跑即绿）与 F3（共享树 2 problem 待 `replay_source.sh linux` 后转 0）如实保留于审阅记录。
**复核**：第 1 轮 Accepted（配置面；IPC 三例转 m20-infra-024）

## 裁定记录（用户 2026-12-03）

**方案 B**：内核保持 asm-generic 32 位 `ipc64_perm`；IPC 的 16 位解释改在 musl/QEMU/gem5-SE 侧对齐（另立 `m20-infra-024`）。本件已回退 arch `ipcbuf.h`，仅保留 `SYSVIPC`/`NET` 配置。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| `socket.c` 用 AF_INET+127.0.0.1，仅开 NET/INET 后仍 `Network unreachable`（lo 未 up） | ✅已修（运行期） | 证据 plan 前置 `busybox ip link set lo up`，未改仓库 harness | `keb-verdicts`：socket PASS rc=0；NET 注入关后全 ENOSYS、还原 PASS |
| SYSVIPC 开后被 `msg_perm.mode & 0x1ff == 0` 拦住（三例 rc=1） | ✅按方案 B 回退 | 删除 arch `ipcbuf.h`，内核保持 asm-generic；ABI 移交 `m20-infra-024` | 当前 `keb-verdicts`：3×`mode0=True`、socket PASS；不伪造 PASS |
| 首轮 K5 124/149（S/P 组 exec `/init.musl` 失败） | ✅已修（环境） | 私有 build 的 `CONFIG_INITRAMFS_SOURCE` 用绝对 cpio 路径并先建 initramfs | 最终 `k5` 149/149 rc=0 |
| 首轮 run.sh 的 `check()` 把退出码当 ok（0 判 FAIL） | ✅已修 | 重写为 rc 语义（0=PASS）并逐条 capture | `run.sh` PASS 31/31 |
| 首轮注入改的是私 build `.config`，probe 实际用 `RUN/system/kbuild`（未生效） | ✅已修 | 注入改为 `RUN/system/kbuild/.config`，`cp` 备份 + md5 对账还原 | `inject-verdicts` 3×ENOSYS；restored 回 `mode0` 三例、md5 相同 |
| 新增 uapi 头超出任务书「defconfig/Kconfig」字面范围且改 ABI | ✅已回退 | 用户裁定方案 B：内核不改 ABI，删除 `ipcbuf.h` 与 series 行 | series 107；`check-patch-tree --source-state` rc=0 |
| 一轮 K0 K7/K2 构建失败：私有 `build/busybox` 是残缺目录（仅 `uapi-gen`），`make_initramfs` rc=2 | ✅已修（环境） | 删除残缺目录、指向已建 busybox 产物 | `make_initramfs` rc=0；K0 146/146、K2 88/88 |

#### 第 1 轮 reviewer 验收

**方向**：按用户 2026-12-03 方案 B，本轮只判**配置面**；IPC 三例 `mode & 0x1ff == 0` 记 **blocked / 待 `m20-infra-024`**，不作本件返工项。

**重跑记录（均本人执行，任务 worktree 内相对路径）**
1. 运行期证据目录内 `run.sh` → `m20-linux-010 evidence: PASS (31 checks; IPC ABI pending m20-infra-024)`、`RC=0`（首跑 2 FAIL，见 F1；重跑 1 次转绿）。
2. `python3 tests/unit/linux/check_config_pins.py` → `结果：PASS（检查 84 项，失败 0 项，退出码 0）` rc=0。
3. 门控自跑（复刻 run.sh §6，私有树/私有 build，JOBS=12）：`make_defconfig` rc=0；`check_k0` **146/146** rc=0；`check_k2` **88/88** rc=0；`check_k5` **149/149** rc=0；`check_k6` **107/107** rc=0；K0 计数行 `vmlinux 9626632 B；initramfs 2127904 B` 与完成区一致。
4. 独立反例注入（非自检替代）：清 `CONFIG_NET` ⇒ `.config` `# CONFIG_NET is not set` 1 行、`socket rc=1 enosys=True`、`netup rc=2`；`cp` 还原 md5 `2cd916e75c3a58fe4fcef079ef966f6b` 相同 ⇒ `socket rc=0`、`netup rc=0`（attempt1 被 writer-guard 拒 rc=75，系我方并发，重试 1 次）。
5. run.sh §5 自带 SYSVIPC 注入（在我这次重跑内）：三 ipc `enosys=True`、socket 不受影响；`cp` 还原 md5 `86fb82c76a114c57cdf7ba920ee0f15c` 相同 ⇒ 回 `mode0×3`、`socket rc=0`。
6. 静态核：`defconfig.patch` 相对父提交仅 +6 符号（SYSVIPC/SYSVIPC_SYSCTL/NET/NETDEVICES/INET/UNIX）并删 `CONFIG_NET=n`，无越界项；`series` 107 行与补丁文件一一对应（缺 0、余 0）；相对 `aa0beca10` 净变更 3 文件（本任务书/changelog/defconfig.patch），无 `spec/`、`.tao/contracts/`、引擎、RTL 改动；补丁集内无任何 ipc64_perm/ipcbuf 改动（方案 B 已回退）。
7. `check_patch_tree --source-state linux` rc=0（私有 base+1 clean、107 补丁）；共享树 rc=1 恰 2 problem（defconfig ⑨/⑥）⇒ 见 F3。

**约束核验**：独立 worktree/分支 ✓；本人未提交 git ✓；无 spec/契约改动 ✓；还原用 `cp`+md5（两处 SAME）✓；完成区 7 行 ≤30 ✓；任务书无运行期路径引用 ✓；证据为固定名 `run.sh` ✓；未用 `pkill -f`、`git checkout/restore/stash` ✓；未写共享源树 ✓。

**F（非阻断）**：F1 首跑第 4 节与主会话并发重跑同一证据目录互踩，probe 现场被截断出 2 FAIL，重跑即 31/31（环境干扰，记重跑 1 次）。F2 run.sh §4「probe rc≠0 即 PASS」单条偏松（崩溃也会过），其后 json 判据仍会 FAIL（首跑已证），建议改判 `rc==1 且 json 可解析`。F3 共享树 `check_patch_tree` 2 problem 属合入前预期，`replay_source.sh linux` 后应转 0，合入时复核。F4 完成区「修改文件」按两次提交写 series 回 107/删 ipcbuf，净变更实为 3 文件——文档级，收尾改措辞即可。

**判决：Accepted（配置面）；IPC 三例转 `m20-infra-024`（blocked / 待 024）**。上列均以本人命令输出为据，未采信完成区转述；musl/QEMU 16 位布局核验随方案 B 移出本件范围。
