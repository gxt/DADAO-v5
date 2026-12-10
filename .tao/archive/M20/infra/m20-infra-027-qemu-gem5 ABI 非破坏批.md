# m20-infra-027: qemu/gem5 ABI 非破坏批（D16–D20）

**模块**：infra
**项目里程碑**：M20
**依赖**：无（实现无前置；但 qemu/gem5 与 `m20-infra-024` 同组件，串行——024 合入后再派）
**可并行分片**：否（跨 qemu/gem5 两组件，共享 sysroot 与信号/套接字测试面；如需按组件拆 shard 由主会话另定）
**预估**：1–1.5 天（参照 `m20-infra-024` 同类跨组件 ABI 对齐的派单→合入实测）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

ABI 类型宽度审计（`m20-infra-025`）与 0.9.5 口径收尾后，qemu-user / gem5 SE 仍有五处与内核 / musl **不一致**但**非破坏性**（不动 spec/契约，只对齐结构布局与端序）的偏差：

- **D16 `sigaction.sa_mask` 偏移**：内核 `k_sigaction`（musl `src/internal/ksigaction.h`，`SA_RESTORER` 下）= `{handler@0, flags@8, restorer@16, mask[2]@24}`（40 B，`mask` 为 16 B sigset）。qemu-user 与 gem5 SE 均按 `{handler@0, flags@8, mask@16}` 建结构（缺 `restorer` 槽、`mask` 提前 8 B）。后果：handler 期间的屏蔽集（`sa_mask`）读错偏移、`sigaction(..., &old)` 写回 `old.sa_mask` 位置错、`restorer` 槽被 `mask` 写坏。
- **D17 `sin6_scope_id` 端序**：`sin6_scope_id` 是 32 位字段（`abi_uint`）。qemu `host_to_target_sockaddr()` 用 `tswap16`（错误，应为 `tswap32`，与 `target_to_host_sockaddr()` 一致）；gem5 `sockaddrToGuest()/sockaddrToHost()` 未对 32 位字段做端序转换。
- **D18 `getsockopt/setsockopt` 非 timeval 选项**：`SO_ERROR/SO_TYPE/SO_SNDBUF/SO_PEERCRED/linger` 等非 `timeval` 选项缺 host↔guest 转换（字节序/位宽），qemu 与 gem5 同改。
- **D19 `MINSIGSTKSZ` 2048 → 2376**：qemu generic `TARGET_MINSIGSTKSZ=2048`（`linux-user/generic/signal.h`）与 gem5 SE 侧最小栈常量需改 2376（musl 已是 2376；kernel UAPI 由 `m20-infra-028` D01 处理）。
- **D20 qemu `target_shminfo` 补 `__unused[4]`**：内核 `struct shminfo64`（`include/uapi/asm-generic/shmbuf.h`）尾含 `__unused1..4` 四个 `unsigned long`；qemu `linux-user/syscall.c` 的 `struct target_shminfo` 只 5 字段（40 B），`host_to_target_shminfo` 写不满内核真实结构（72 B）。

## 范围（逐条）

### D16 sigaction.sa_mask（qemu-user + gem5 SE）

- **qemu-user**：`linux-user/dadao/` 的 `target_sigaction` 结构（或其 generic 路径）改为 `{handler@0, flags@8, restorer@16, mask[2]@24}`，总 40 B；`do_sigaction`/`setup_rt_frame` 读 `ka->mask`、写回 `old.sa_mask` 均按新偏移。
- **gem5 SE**：`src/arch/dadao/se_workload.cc` 的 `GuestSigactionMask` 16→24、`GuestSigactionSize` 32→40，rt_sigaction 读写 `mask` 按新偏移；`src/arch/dadao/process.hh` 的 `SignalDisposition` 与注释同步。
- **测试**：① handler 期间屏蔽集正确（投递后屏蔽 `sa_mask` 内信号）；② `sigaction(sig, NULL, &old)` 的 `old.sa_mask` 读回正确；③ `restorer` 槽不被 `mask` 写坏（`SA_RESTORER` 标志 + `restorer` 指针保持）。

### D17 sin6_scope_id（qemu + gem5）

- **qemu**：`linux-user/syscall.c` `host_to_target_sockaddr()` 的 `sin6_scope_id` `tswap16`→`tswap32`。
- **gem5**：`src/arch/dadao/se_workload.cc` `sockaddrToGuest()/sockaddrToHost()` 对 `sin6_scope_id`（32 位）补端序转换。

### D18 getsockopt/setsockopt 非 timeval 选项（qemu + gem5）

- 非 `timeval` 选项（`SO_ERROR/SO_TYPE/SO_SNDBUF/SO_PEERCRED/linger` 等）host↔guest 转换：字节序 + 位宽（`int` 32 位、`struct linger` 等）与内核一致；qemu `do_getsockopt/do_setsockopt`、gem5 `getsockopt/setsockopt` dispatch 同改。

### D19 MINSIGSTKSZ（qemu/gem5 侧）

- qemu `linux-user/dadao/target_signal.h` 覆写 `TARGET_MINSIGSTKSZ=2376`（不沿用 generic 2048）。
- gem5 SE 侧最小栈常量（若存在 `MINSIGSTKSZ`/altstack 最小栈检查）改 2376。

### D20 qemu target_shminfo

- `linux-user/syscall.c` `struct target_shminfo` 补 4 个 `abi_ulong` 尾字段（对齐内核 `shminfo64` 的 `__unused1..4`），`host_to_target_shminfo` 相应处理尾字段（清零/保留），使结构大小与内核一致。

## 验收

1. 每项（D16–D20）有**可达 FAIL 注入**：注入「旧结构/旧偏移/tswap16/缺 __unused」⇒ 对应 qemu-user / qemu-system / gem5 SE 代表用例红；`cp`+md5 还原 ⇒ 回绿（贴真实 rc）。
2. 代表用例：qemu-user 与 qemu-system（D16/D18/D19 信号与套接字用例）、gem5 SE（D16/D17/D18 对应用例 + verdict 日志）。
3. 结构大小/偏移给出现场数字（`sizeof`/`offsetof` 输出），与内核/musl 真源对照。
4. 不改 `spec/` / 契约。

## 约束

- 独立 worktree（分支 `m20-infra-027`）；私有源树 `tools/infra/private_source.sh <c> <task-id>` + 私有 build；不写共享源树/安装根、不提交 git。
- 证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、无运行期具体路径。
- 号段 `ISS-m20-690`–`694`（D16–D20 各登记 1 条；与 `m20-infra-028` 共用 `ISS-m20-690`–`699` 段）。

## 完成区

**测试结果**：`run.sh` **rc=0（`run.EXIT`=0）、103/103**；qemu-user 5 例（D16–D20）PASS；gem5 SE D16–D19 PASS、D20 非 pass（gem5 `shmctl IPC_INFO` 未建模 ⇒ rc=2，GAP）；qemu-system（真 DADAO 内核 + musl）五例 PASS；9 组注入均红、`cp`+md5 还原后均绿。默认段与 9 个注入段分目录（`runtime/default`、`runtime/inject-<n>/{inject,restore}`），默认绿证据全保留。
**修改文件**：`components/qemu/{changelog.md,patches/linux-user/dadao/target_signal.h.patch,patches/linux-user/syscall.c.patch}`；`components/gem5/{changelog.md,patches/src/arch/dadao/process.hh.patch,patches/src/arch/dadao/se_workload.cc.patch}`；`.tao/knowledge/issues-m20.yaml`（ISS-m20-690–694 closed）；`manifests/issues-counts.lock.toml`（`--update`：m20 closed 152→157）；本任务书。
**验收结果**：现场数字（内核 uapi vs musl `ksigaction.h`）`struct sigaction` **32 B** `{handler@0,flags@8,restorer@16,mask@24}`、mask 字 **8 B**；`shminfo64` **72 B**（`__unused1@40`…`__unused4@64`）；`sockaddr_in6` **28 B**（`sin6_scope_id@24`）；`MINSIGSTKSZ` musl **2376**。qemu-user 5 例 rc=0；gem5 SE D16–D19 rc=0；qemu-system 5/5 pass（boot 3.5 s）。注入（各段独立阶段目录）：qemu D16（删 `TARGET_SA_RESTORER`）/D17（`tswap16`）/D18（宽度分支）/D19（2048）/D20（`__unused[1]`）与 gem5 D16（`Mask=16`）/D17（不换序）/D18（不转换）/D19（2048）均红、`cp`+md5 还原均绿；每段 RED 前先验证「注入已改文件且树有 diff」，注入编辑失败即 `fatal` 非零退出，RED 不依赖既存注入态。还原后 `git status` 为空 + `--source-state clean=True content=OK`。门控 rc=0：`check-qemu-forms`、`check_qemu_trans --strict` 263/263、`check-arch-smoke` 36/36、`check-patch-tree`（私有树 0 problem）、`--source-state qemu/gem5` content=OK、`check-index-blobs` 363 new-file OK、`check-component-changelog`、`check_issues`。
**复核**：第 1 轮 Needs Revision（注入目录/假红）→ 第 2 轮 Accepted（2026-12-04；103/0、阶段隔离、注入失败即退出）
**新发现/坑**：
- D16 真源是 **32 B**（`sigset_t` 为 1 个 64 位字，mask 8 B），任务书「40 B / mask 16 B」把 mask 算成 16 B；已按内核 uapi + musl 实测实现并留 sizeof/offsetof 证据。
- D18 **qemu 侧实测已正确**（`get_user_u32/put_user_u32` 大端感知、`target_ucred/target_linger` 正确），不改公共代码；只有 gem5 缺非 timeval 转换。
- D19：内核 uapi `MINSIGSTKSZ` 仍 2048（内核 `min_ss_size` 随 uapi），qemu/gem5 的 2376 是 musl/libc 口径；system oracle 用 musl `sigaltstack()` 验证，kernel UAPI 由 `m20-infra-028` D01 收口。
- D20 尾字段写 0：内核 `memset shminfo64` 后 `copy_to_user`，尾恒 0；不复用 host `shminfo.__unused`（glibc 命名不同）。
- gem5 `shmctl(IPC_INFO)` 不可达：`doIpcShmctl` 先按 id 查段（⇒EINVAL），cmd 分支 default 才 fatal；D20 仅 qemu 侧实现。
- 「编辑正在运行的 bash 脚本」会让 bash 按旧偏移续读：实测把 qemu `syscall.c` 写进私有 gem5 `se_workload.cc`；已从交付补丁重建并用 blob `01ddf42…` 对账。证据脚本运行期间不得改脚本。
- 注入成功判定不能只看 rc：必须同时验证「文件 md5 已变 + 工作树有 diff」，并在每段 RED 前确认注入段与默认段目录隔离，否则「既存注入态」会给出假红。
**遗留问题**：① D19 kernel uapi 2376 待 `m20-infra-028` D01（此前 qemu/gem5 比裸内核 2048 严、与 musl 用户态一致）；② D18 qemu 无代码改动（已正确），如需与 gem5 对称整理另立任务；③ gem5 `shmctl IPC_INFO` 仍 GAP（m20-infra-024 已登记）。

## 审阅记录

#### 第 1 轮 engineer 自审

**审查范围**：qemu `target_signal.h`/`syscall.c`、gem5 `se_workload.cc`/`process.hh`、5 个探针、`run.sh`/`run_case.py`/`probe_system_027.py`。
**逐行结论**：qemu 加 `TARGET_SA_RESTORER` 后 `syscall_defs.h` 置 `TARGET_ARCH_HAS_SA_RESTORER`，`target_sigaction` 32 B，`do_sigaction`/`handle_pending_signal` 自动读写 offset 16/24；DADAO 无 `__NR_sigaction`（表仅 134），`target_old_sigaction` 无路径使用。D17 两侧对称 `tswap32`。D20 `lock_user_struct` 按 72 B 锁写、尾 4 字写 0。gem5：`GuestSigactionMask=24`/`Restorer=16`、`SignalDisposition.restorer` 只被 `doSigaction` 与 fork 整体复制触及（无聚合初始化）；`sockoptToHost/Guest` 只碰 SOL_SOCKET 的 int/linger/ucred，opaque 选项不动；`sockaddrToGuest/Host` 仅 `AF_INET6 && len>=28` 换 offset 24。
**findings / 处置**：
| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 任务书 D16 写 40 B/mask 16 B，真源 32 B/mask 8 B | ✅已修（按真源） | 结构按 32 B/mask@24 实现，任务书/注释记录 | layout-kernel/musl 探针 `size=32 … mask=24` |
| 任务书要求 D18 qemu 同改，实测 qemu 已正确 | ✅取证不改 | 仅 gem5 增转换；qemu 侧注入证明用例可达 FAIL | qemu D18 绿、注入红/还原绿 |
| 编辑运行中的 run.sh 导致私有 gem5 文件被写坏、注入断言失败 | ✅已修 | 停止旧 run、从交付补丁重建 `se_workload.cc`（blob `01ddf42`）、重跑全绿 | 新 run 102/102、`--source-state gem5 content=OK` |
| D20 复用 host `shminfo.__unused` 不可移植（glibc 命名） | ✅已修 | 尾字段写 0 | 内核探针 `unused1=40 unused4=64` + D20 绿 |
| gem5 `SignalDisposition` 增字段可能破坏 fork 复制/初始化 | ✅已核 | 仅有整体赋值与 `= SignalDisposition()` | gem5 构建 + D16 绿 |
| D19 内核 uapi 2048 vs 2376 | ⏸延后 | kernel 侧归 `m20-infra-028` D01（任务书已写） | system oracle 用 musl 包装 5/5 pass |
**判决**：可修 finding 已全部修复；未修项为跨任务依赖（028）且已登记，状态标「待验收」。

#### 第 1 轮 reviewer 验收

**判决：Needs Revision**（2 项阻断：ISS-m20-161 注入段目录复用；注入断言失败不门控）

**重跑记录（本人执行，仓库根）**
- 主工作树拒绝：执行运行期证据目录内 `run.sh`（主工作树）⇒ 自证消息 `refusing to run in the main worktree`，**rc=2** ✓
- `make check-index-blobs` ⇒ `365 new-file patch(es) OK; 120 modification patch(es) skipped`，**rc=0** ✓（ISS-m20-698 已关）
- gem5 补丁串检 `grep -rn 'syscall\.c|target_shminfo|tswap' components/gem5/patches/` ⇒ **0 行** ✓
- **D16 gem5 restore rc=1 判定＝环境污染，非交付物回归**：复核发现私有源树在 runA 起跑前已处**注入态**（`check-patch-tree --source-state qemu/gem5` 均 `clean=False`，`M linux-user/syscall.c`、`M src/arch/dadao/se_workload.cc`；审查侧 `.clean.bak` 备份时间早于 runA 起跑）⇒ 6a 的 `bak` 捕获的是注入态，`cp` 还原＝回到注入态 ⇒ GREEN 必红；5b 同理。我方 `cp` 还原两文件（md5 `a867d199…`／`af4b62f3…`，与前次全绿 run 的还原值一致）⇒ `--source-state` 两组件 `clean=True content=OK rc=0` ⇒ 重建 qemu/gem5 均 rc=0 ⇒ 代表用例 **qemu D16/D17 rc=0、gem5 D16（原红项）/D17/D18 rc=0** ⇒ 该红项可复原回绿，属现场残留。
- runA 另 2 处 baseline 红（qemu D17、gem5 D16）同源于该污染；runA 在 6c 段中断，**未取得完整独立全量证据**（工程师侧 10:59 `run.log` 102/102、0 FAIL 属实，但非本人重跑）。

**约束核验**
- **ISS-m20-161 违反（阻断）**：`run.sh` 的 `run_qemu`/`run_gem5` 无 phase 参数，默认段与注入段共写 `runtime/<case>.{qemu,gem5}.log`、`runtime/gem5/<case>` ⇒ 默认段现场被注入段覆盖（现存 `d16_sigaction.gem5.log`／`d17_scope.qemu.log` 均为注入段输出，默认段 PASS 现场已失）。与 `m20-integ-011` 第 1 轮同型，按其口径判阻断。
- **注入断言失败不门控（阻断）**：runA 中 5b/6a 的注入 `python assert` 抛 traceback 后脚本继续，后续 RED 断言被既存注入态满足 ⇒ 假红可达；须注入失败即非零退出。
- 其余：独立 worktree/分支 ✓；证据脚本为运行期证据目录内固定名 `run.sh` ✓；变更集 9 文件与完成区「修改文件」逐条对账一致（验收前后 `git status` 快照逐行相同）✓；未提交 git ✓；无 `pkill -f`、无 `git checkout/restore/stash` ✓。

**返工要求**：① 注入段改独立 phase 目录（如 `runtime/inj/<case>`），默认段日志保留，改后两段各跑一次贴真实 rc；② 注入 python 加 rc 门控；③ 干净态（`--source-state` 两组件 `clean=True`）下完整重跑 `run.sh` 贴 rc=0 与总检查数。已验项（主树拒绝 rc=2、365 OK、gem5 串检 0、D16 可回绿）无需重复。

#### 第 2 轮 reviewer 验收

**判决：Accepted**
- 自跑（全量非抽核）：仓库根 `bash <运行期证据目录>/run.sh` ⇒ 末行 `evidence: PASS (103 checks)`，**EXIT=0、103 PASS / 0 FAIL**（15:10:16→15:29:45，约 19.5 min，超 15 min 但已跑完故未降级抽核）。
- 阻断①阶段隔离已修：默认段 `runtime/default/`、9 个注入段各 `runtime/inject-<d>-<c>/{inject,restore}/`，build/driver/gem5 工作目录按 tag 分目录、顶层无残留日志；新增 `6e` 断言（注入后默认段 `d16_sigaction.qemu.log`／`d18_sockopt.gem5.log` 仍 PASS）本轮实跑 PASS。
- 阻断②假红封堵已修：注入 `python … || fatal`（exit 1）、`pre_inject` 要 clean 无 diff、`verify_injected` 要 md5 变且有 diff、`restore_clean` 要 md5+clean+`content=OK`、0b 预检两组件 `clean=True content=OK` 本轮 PASS。
- 门控（均在我方重跑内）：`check-qemu-forms` rc=0、`check_qemu_trans --strict` 263/263、`check-arch-smoke` rc=0、`check-patch-tree` problems=0、`--source-state qemu/gem5` 均 `clean=True content=OK`。
- 组件补丁未变：4 补丁＋2 changelog＋`issues-m20.yaml`＋`issues-counts.lock.toml` mtime ≤10:33（早于第 1 轮 14:25；返工只动 `run.sh` 与本任务书）；变更集仍 9 文件，验收前后 `git status` 快照逐行相同；未提交 git。
- 未重复（沿用第 1 轮已验）：主工作树拒绝 rc=2、`check-index-blobs` 365 OK、gem5 补丁 qemu 串 0。

#### 第 2 轮 engineer 自审（返工：reviewer Needs Revision）

**审查范围**：`run.sh` 的阶段目录、注入判定、还原校验；组件补丁未改。
**返工处置**：
| finding（reviewer） | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 注入与默认段共用目录，默认 PASS 现场被注入覆盖（ISS-m20-161） | ✅已修 | `runtime/default/` 与 `runtime/inject-<n>/{inject,restore}/`；build/run/m5out 全按阶段隔离 | `default/d16_sigaction.qemu.log` 仍 PASS；`inject-d16-qemu/inject/...` 保留 FAIL、`.../restore/...` 为 PASS；6e 两条「默认段仍绿」断言 |
| 注入 `assert` 失败后脚本不退出，RED 被既存注入态满足（假红） | ✅已修 | `fatal` 非零退出；`pre_inject` 要求树 clean；`verify_injected` 要求 md5 变 + 工作树有 diff；RED 只在该段注入验证后判定 | 新 run 无 traceback；每段 `injection builds` 先绿、再 RED；`restore_clean` 校验 md5+git clean+`--source-state content=OK` |
| 私有树可能在开跑前已是注入态 | ✅已修 | 0b 预检：两树 clean + `--source-state clean=True content=OK`，否则 `refuse` rc=2 不开跑 | `source-state-start-{qemu,gem5}.log` 均 `clean=True content=OK` |
| D16 gem5 restore 假红（环境污染） | ✅已修 | 同上预检 + 每段还原后 clean/content 校验；D16 gem5 重跑 RED/GREEN 均真实 | `inject-d16-gem5/inject` 红、`/restore` 绿；`--source-state gem5 content=OK` |
| 返工需完整跑一次 `run.sh` | ✅已做 | 默认 + 9 组注入 + 还原 + 门控 | `run.EXIT=0`，`run.log` 103 PASS / 0 FAIL |
**判决**：两项阻断均已修复并完整重跑全绿；状态保持「待验收」。
