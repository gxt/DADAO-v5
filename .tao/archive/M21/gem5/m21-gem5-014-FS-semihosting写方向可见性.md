# m21-gem5-014: FS semihosting 写方向可见性（pending store 覆盖 guest 缓冲）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-010`（FS semihosting 读方向 overlay，已验证）+ `m21-gem5-012`（SE syscall 写覆盖实证，验收后派）
**可并行分片**：否（`inst.cc`/`semihosting` 路径单写者；可与 `m21-gem5-013` 串行）
**预估**：3–5 h（无同类、粗估）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树 + 275 镜像复跑）

## 背景（010/012 证据）

- `m21-gem5-010` 只对 FS semihosting **读**方向（`SYS_WRITE` 参数块/缓冲区）做 pending-store overlay，修好了 196 个 `fail_sig0`。
- **写方向同类风险未覆盖**：semihosting **写** guest 缓冲时，Minor 已执行未写回的 pending store 可能在 semihosting 写之后回写、覆盖 guest 缓冲。
- `m21-gem5-012` 已在 **SE 侧实证**：`statvfs` 的降序清零 store 覆盖 off8（`f_bsize`）/off16（`f_blocks`），同一「store 覆盖 functional 写」模式。

## 范围

1. 修 FS semihosting **写**路径与 pending store 的顺序/可见性（覆盖 `SYS_READ`/`SYS_WRITE` 参数块与缓冲区、`SYS_EXIT` code 的写方向）。
2. 构造「semihosting 写被 pending store 覆盖」探针，证明修复前后行为差。
3. 全量 275 镜像回归不退化；不破坏 atomic/timing。
4. 只改 `components/gem5/patches/**`；不改 `spec/`、`contracts/`、`.tao/contracts/`。

## 接口规范

- 输入：`src/arch/dadao/inst.cc`/`semihosting.hh`、`src/cpu/minor/*`（pending store overlay）、`m21-gem5-012` 的写覆盖实证。
- 输出：FS semihosting 写方向可见性修复 + 探针 + 275 回归证据。
- 约束：不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号；只改 `components/gem5/patches/**` + 本任务书。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 写覆盖探针：构造 semihosting 写被 pending store 覆盖的场景，修复后 guest 缓冲正确、不被覆盖；修复前（注入回退）FAIL。
2. 全量 275 镜像回归：`fail_sig0` 仍归零（读方向不退化）、无新增 fail；`ld.o_rrii_rd` 仍 176 B。
3. 不回归 atomic/timing（semihosting 写方向行为逐字节不变）。
4. **注入**：把写方向修复回退（semihosting 写仍可见 pending store 覆盖）⇒ 探针 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/gem5/patches/**`（+ 本任务书）；私有 gem5 树构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原，禁 git 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：写方向修复是否复用 010 的 `overlayPendingStores` 三队列遍历（DRY），还是独立走 commit/LSQ 可见写路径——按最小改动原则定；若与 `m21-gem5-012` 的 `hasPendingStores` 同构，一并评估合并（012 follow-up ②）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **rc=0**（25 条 CHECK 全 PASS，约 116 s）：写覆盖探针 minor/atomic 均 rc=0、`SYS_READ` 与 `SYS_ELAPSED` 两条服务均 intact；`ld.o_rrii_rd` minor/atomic 均 `True 176`；275 镜像 Minor **pass=275 fail_sig0=0 fail_guest=0 blocked=0 timeout=0 missing=0**；atomic、timing 各 **275/275**（classify rc=0）。`run.sh --inject` **rc=0**（14 条 CHECK 全 PASS，约 348 s）：F1 禁用写门控重建 ⇒ minor 探针 **rc=226（0xE2）、`read buffer CLOBBERED`**；F2 仅从写集合去掉 `SYS_ELAPSED` ⇒ **rc=228（0xE4）、`elapsed slot CLOBBERED`** 且读半 intact；`cp`+md5 还原重建 ⇒ rc=0、两条服务均 intact。
**修改文件**：`components/gem5/patches/src/arch/dadao/{semihosting.hh,semihosting.cc,inst.cc}.patch`（3 个既有补丁更新，`series` 无新增）；本任务书。运行期证据目录：`run.sh`/`probe_read.s`/`probe_read.lds`/`classify.py`/`README.md`。
**验收结果**：`check-patch-tree DADAO_SOURCE_ROOT=<私有 source 根>` rc=0（**0 problem**，patch 总数以该门控现场计数为准）；`check-gem5-decode` rc=0；`check_b1..b7` 全 rc=0；`check-index-blobs`/`check-component-changelog`/`check-knowledge-refs` rc=0；构建 `JOBS=32` PASS；证据脚本在**主工作树**实跑 **rc=2 拒绝**（未写产物）。
**新发现/坑**：① FS semihosting **写**方向不能复用 010 的 read overlay（functional 写进不了 LSQ）：`Semihosting::call` 对「写 guest 内存」的服务先查 `MinorCPU::hasPendingStores(tid)`，命中则置位、由 `inst.cc` 返回 `SyscallRetryFault` 重执行 trap（复用 012 的 SE syscall 门控与同一 fault，未新增 LSQ 遍历 ⇒ T1 取「复用 012」）。② 只门控 5 个真正写 guest 内存的服务（`SYS_READ`/`SYS_TMPNAM`/`SYS_GET_CMDLINE`/`SYS_HEAPINFO`/`SYS_ELAPSED`）；`SYS_WRITE` 参数/缓冲区与 `SYS_EXIT` code 属读方向，仍由 010 overlay 覆盖，`SYS_EXIT` 因不写 guest 内存不门控。③ 门控同时保证写服务的参数块已提交，写服务的参数块读取不再依赖 overlay。④ 探针用哨兵 `st.o` 紧接 `trap`：修复前 `ld.o` 经 store-to-load 转发读到哨兵；`SYS_ELAPSED` 分支覆盖 in-place 写路径。⑤ `--cpu-type minor` 的 `fs.py` 需显式绝对 `--cycle-table`（默认路径相对进程 cwd），证据脚本已带。⑥ `GEM5_MD5` 仅作记录，不作源码/制品同一性判据（独立构建非逐字节相同）。
**遗留问题**：SE 侧 semihosting 的写方向未门控（本件范围只 FS；SE syscall 已由 012 覆盖）；`overlayPendingStores` 与 `hasPendingStores` 的三队列遍历仍是两份（012 follow-up ②，本件按最小改动未合并）；Vast×Minor 若启用 semihosting 写服务，重试会使 Node 指令计数多计（该组合按 `ADR-0068` D4 后置，当前无影响）。

## 审阅记录

#### 第 1 轮 engineer 自审

自审方式：逐行审查 3 个补丁改动与探针/证据脚本；以两处真实注入、275×3 全量重跑、门控重跑取证。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 写方向能否复用 010 的 overlay（T1） | ❌不可复用（独立门控） | 读叠加对 functional 写无效；复用 012 的 `hasPendingStores`+`SyscallRetryFault` | 注入 F1 ⇒ 0xE2；还原回绿 |
| F2 门控范围：全部服务还是只写服务 | ✅只写 5 服务 | 新增 `writesGuestMemory()` 白名单 | 注入 F2（去 `SYS_ELAPSED`）⇒ 0xE4，读半仍 intact |
| F3 `SYS_WRITE`/`SYS_EXIT` 是否需门控 | ❌不需（读方向） | 保持 010 overlay，未改 | 275 镜像全绿（签名流走 `SYS_WRITE` 读、失败 code 走 overlay 读） |
| F4 返回 `SyscallRetryFault` 在 Minor 是否生效 | ✅已验证 | `inst.cc` 仅在 `retryPending()` 时返回 | 默认探针与 275×3 全绿；注入期能持续重试到 store 排空 |
| F5 门控检查放在未知服务 `fatal` 之后 | ✅ | 未知 op 仍立即 fatal，不重试 | 代码审阅 |
| F6 探针是否真能失败（可达 FAIL） | ✅已验证 | 哨兵 store 紧接 trap；两处独立注入 | F1/F2 各 FAIL 一次、还原各回绿一次 |
| F7 `--cpu-type minor` 的 fs.py 需绝对 cycle table | ✅已修 | `run_probe` 对 minor 传绝对 `--cycle-table` | 探针 rc=0（此前默认路径相对 cwd 报错 rc=2） |
| F8 注入期证据目录/还原纪律 | ✅ | 独立 `inj/` 阶段；`cp`+md5，未用 git 还原 | 还原 md5 相等、私有树 diff 空 |

补充：门控只改 `Semihosting`/`inst.cc` 两处调用面，`atomic/timing` 走 `dynamic_cast<MinorCPU*>` 空指针分支逐字节不变；SE 分支因 `FsWorkload` 判定不进入门控；`retryPending_` 每次 `call` 开头清零。探针 `probe_read.s`/`probe_read.lds` 与 `classify.py` 为证据资产，不改仓库。

#### 第 1 轮 reviewer 验收

审查方式：独立重跑证据脚本（默认段 + `--inject`）+ 独立重跑全部门控 + 逐行审补丁/探针/分类器；判决只基于本人命令输出与退出码（`echo $?`）。

**重跑记录（本人执行）**
- 仓库根执行运行期证据目录内 `run.sh`：**rc=0**，`CHECK PASS 25 / CHECK FAIL 0`、`failed_checks=0`、118 s；`probe-minor rc=0 intact=1`、`probe-atomic rc=0 intact=1`；`ld.o_rrii_rd` minor/atomic 均 `True 176`；`SUMMARY[gem5-minor] total=275 pass=275`、`pass=275 fail_sig0=0 fail_guest=0 blocked=0 timeout=0 missing=0`；atomic/timing 各 `pass=275 fail_sig0=0 blocked=0`、classify rc=0。
- 同一目录 `run.sh --inject`：**rc=0**，`CHECK PASS 14 / CHECK FAIL 0`；F1 禁写门控 ⇒ `injected minor probe: rc=226 intact=0 readbad=1`（`read buffer CLOBBERED`）；F2 去 `SYS_ELAPSED` ⇒ `rc=228 intact=0 elapsedbad=1` 且 `readbad=0`；`restore md5 equals backup` PASS、私有树 `git diff` 空、还原重建后 `rc=0 intact=1`。
- **主工作树**执行同一脚本：**rc=2**（`refusing to run in the main worktree`），拒绝发生在任何写动作之前，未写产物。
- 门控全部 rc=0：`check-patch-tree DADAO_SOURCE_ROOT=<私有 source 根>` → `gem5: 119 patch(es)`、`12 patch set(s), 498 patches OK`、problem 计数 0；`check-gem5-decode` rc=0（`[FAIL]` 0 行）；`check_b1..b7` 全 rc=0 `OK`；`check-index-blobs`（368 new-file OK）/`check-component-changelog`/`check-knowledge-refs` rc=0。
- 工程师完成区数字与本人重跑逐项一致（25/14 CHECK、275×3、sig0=0、176 B、226/228、498/0、119）；耗时 116→118 s、348→363 s 属正常波动。

**修法核验（读私有树源码，非采信转述）**
- 白名单完整：逐个对照 generic/dadao 各服务的 guest 内存写点，全部命中 `SYS_READ`/`SYS_TMPNAM`/`SYS_GET_CMDLINE`/`SYS_HEAPINFO`/`SYS_ELAPSED`；`SYS_READC` 只回寄存器、`SYS_EXIT*` 只 `semiExit`、`SYS_WRITE*` 只读 ⇒ 不门控成立。
- 门控三条件 `writesGuestMemory && FsWorkload && dynamic_cast<MinorCPU*>` ⇒ 仅 FS+Minor 生效；补丁 diff **只增不删**，010 读方向 overlay 原样，atomic/timing/SE 代码路径逐字节不变；门控在服务执行前 `return`，无半执行副作用；`retryPending_` 每次 `call()` 开头清零。
- 重试语义：`SyscallRetryFault::invoke` 原样回写 PC（trap 原地重执行），与 012 SE syscall 同一 fault、同一无计数上限口径；pending store 由 in-order 流水自然排空，实测无 hang（275×3 timeout=0、注入还原回绿）。

**约束核验**：改动 = 3 补丁 + 任务书（`git status -uall` 恰 4 项）；`components/gem5/series` 119 行未动、patch tree 119/498 OK；`spec/`/`contracts/`/`.tao/contracts/` 0 改动；HEAD=基线 `3e58e9c98` 无新提交、未 `git add`；完成区 7 行、自审 16 行；任务书与本记录无 `.work/`、运行期/临时路径。

**判决：Accepted** —— 验收标准 1–4 在本人重跑下全部达成（探针修复后绿、25/25 与 14/14 全 PASS、275×3 不退化、注入 226/228 可复现且 `cp`+md5 还原回绿），硬约束无违反。

**遗留（非阻断，交 architect 收尾裁定）**：① SE 侧 semihosting 写方向未门控——SE `getSemihosting()` 默认 NULL，当前不可达，建议登记低优先 issue 或并入 012 follow-up ②；② `overlayPendingStores`/`hasPendingStores` 两份三队列遍历未合并（012 follow-up ② 仍「待 architect 定夺」）；③ Vast×Minor Node 指令计数多计按 `ADR-0068` D4 后置（引用属实，不属本件）；④ 观察（非缺陷）：FS field trace 激活时写方向重试会走 `fieldTraceAbort` 丢记录，与 012 同机制、当前无用例覆盖。
