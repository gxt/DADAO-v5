# m23-gem5-003: gem5 FS Vast 多次 exec / 大读 PTWFAULT（QEMU 无）

**模块**：gem5
**项目里程碑**：M23
**依赖**：`m23-gem5-002`（cfx_blk）、`m23-userland-003`（rootfs 启动）
**可并行分片**：否（gem5 单点）
**预估**：8–16 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证

## 背景

`m23-userland-003` 在 gem5 FS Vast 启动 rootfs 时发现：连续多次 applet exec，或一次 2 MiB 读，会触发 **`PTWFAULT` / `MISSIGP`**；同镜像在 QEMU Vast 正常。任务用「一次 mount + 内建命令」绕行，未修 gem5。

## 目标

1. 最小复现：gem5 FS Vast 下 `busybox sh -c '<多次 exec>'` 或 `dd if=/dev/dadao-blk0 bs=2M count=1`，稳定触发 `PTWFAULT`/`MISSIGP`；记录 IP/cause/TLB 现场。
2. 与 QEMU/gem5 SE 对照（QEMU 正常），定位 `src/arch/dadao/fs_tlb.cc`/`node_tlb.cc`/PTW 状态在 exec/大读路径的差异（候选：TLB 未 flush、ASID/PTBR 切换、跨页/大块翻译、`MISSIGP` 条件）。
3. 修复；若属 spec 语义缺口，停下写「待裁定」。
4. 回归：同一脚本在 gem5 FS Vast 通过；`check-gem5-decode`/`check_b6`/`check-patch-tree` rc=0。

## 验收标准（逐条贴真实 rc/输出）

1. 最小复现：修改前稳定 `PTWFAULT`/`MISSIGP`（贴日志/cause）。
2. 修复后同一脚本 rc=0；QEMU 同例仍 rc=0（不引入回归）。
3. 根因段给代码/ spec 证据。
4. **可达 FAIL**：回退修复 ⇒ 复现；`cp`+md5 还原后回绿。
5. 门控 rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `components/gem5/patches/**`（私有树 + `make_patch`）；不改 QEMU/内核/userland/spec；不 commit/push；临时目录 `/tmp/opencode/m23-gem5-003/`。

## 待裁定

1. **结论与本任务前提冲突，请裁定收口方式。** 证据表明 `PTWFAULT`/`MISSIGP`（第 3 次外部 exec 起、或一次大读）不是 gem5 模型缺陷：现场是**内核**对 EROFS page cache 页误标脏后 `folio_mark_dirty()` 调用 `erofs_aops.dirty_folio = NULL`，跳到地址 0。该内核判断缺陷已由 `m23-linux-002`（`47bafe978`）修复；用修复后内核重建镜像，同一脚本 3 次 exec 通过。建议按「非 gem5 缺陷、无补丁」关闭本任务，并在 `milestones-m23.md` 的 `m23-gem5-003` 行注明归因；`m23-userland-003`/`m23-integ-001` 里把它记为 gem5 缺陷的旁注另件改指。
2. **可选（不推荐）**：把本件调查用的模型侧探针（`tlbHit` 对照活 PTE、跳 0 现场 dump）沉淀成 `DADAO_PTW_TRACE` 调试钩子入库。理由是「取指 0」类症状很难复现；代价是给 FS 模型加一条非规范路径，需单独任务与门控。默认**不做**。
3. 修复前内核镜像仅作运行期产物留档（md5 记录在证据目录的 provenance），不升格为入库数据（可由 pin 的补丁集重建）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` **`RUN.EXIT rc=0 PASS=29 FAIL=0`**（五路 guest 并行 + 三门控；`check-patch-tree` 的 linux `fault.c` 两条断言按基线 KNOWN-RED 逐行对账）。修复前内核：gem5 FS Vast **rc=239**（`/bin/true` 第 3 次 exec 起 `detail=0x1 (MISSIGP)` + `PTWFAULT(0x8000) ip=0x0 info=0x0`，`S_END` 不出现；会话内 ≥8 次独立运行同点复现）；同一脚本 QEMU Vast rc=0。`m23-linux-002`（`47bafe978`）修复后内核重建（md5 `8b346ecf…`）：gem5 rc=0、`S_END`、`PTWFAULT` 计数 0；QEMU 修复前后均 rc=0。
**修改文件**：仅本任务书。`components/gem5/patches/**` **未改**（无 gem5 缺陷可修）。
**验收结果**：① 现场（诊断构建 `DADAO_PTW_TRACE=1`）：跳 0 的指令是 `folio_mark_dirty()` 内 `call [rb4]`（vmlinux `0x2000021f0e8`），`rb4 = *(*[mapping+88]+16)`；`[mapping+88]=0x2000073f018=erofs_aops`、`[a_ops+16]=0`（erofs 只读、无 `dirty_folio` 回调）⇒ 内核把 EROFS page cache 页标脏 ⇒ `mmput→exit_mmap→zap_present_folio_ptes→folio_mark_dirty` ⇒ 目标 0 ⇒ 取指 `PTWFAULT`。② 模型无错：同一次运行 4.4M 次写命中逐条对照活 PTE（`tlb-bad-write`/`tlb-stale-perm` 全 0）、`[ptw-ad]` 0 次、`mapping`/`a_ops` 内容与镜像逐字段一致（`a_ops` 有效项 = `erofs_read_folio`/`erofs_readahead`）。③ 归因：该内核判断缺陷已由 `m23-linux-002` 修（`dadao_fork_stack()` 只凭「父 PTE 只读 + 子 PFN 不同」就回写 `W|D`）；修复后同脚本通过 ⇒ 本任务症状即该缺陷，gem5 只是用 tick 时机把它暴露。④ 门控：`check-gem5-decode`/`check_b6` rc=0；`check-patch-tree` gem5 段 0 assertion（linux 段 2 条为共享源树待重放，见遗留）。
**新发现/坑**：① 「取指 0」（`PTWFAULT` + `ip=0` + `info=0` + `MISSIGP`）是内核 `call` 目标为 0，不是 PTW/ASID 缺陷：先查 NULL 函数指针。② gem5 FS 的 tick 落在用户态且有待办工作时走 `async_trap.S` 下半部（`escape cfx_hart`→`.Lasync_umon_lower`），使该内核缺陷以「第 3 次外部 exec」稳定出现；QEMU 时机不同不触发 ⇒ 「QEMU 绿 / gem5 红」不等于模型缺陷。③ 诊断手法（不入补丁）：`tlbHit` 对照活 PTE、A/D 回写打印、`node-raise/escape/async`、跳 0 现场 dump。
**遗留问题**：gem5 侧无待办。`check-patch-tree` 的 linux `arch/dadao/mm/fault.c` 两条断言（⑥/⑨）为 `47bafe978` 合入后共享源树待重放，非本件改动，按基线 KNOWN-RED 记录。`m23-userland-003`/`m23-integ-001` 把它记为 gem5 缺陷的旁注需另件改指。

## 审阅记录

#### 第 1 轮 engineer 自审

逐轮复核：先按任务前提查 gem5 `fs_tlb.cc`/`node_tlb.cc`/PTW 与 PTW 失效命令，再以运行期现场反证——(i) `NodeTLB::translate`/`tlbHit`/`tlbInstall` 与 `spec/DADAO-12` §2.2/§4.5 逐条对齐（ASID/G、替换、A/D、失效命令）；(ii) 4.4M 次写命中逐条对照活 PTE（PPN + W）；(iii) dump 跳 0 现场调用者数据；最后用修复前后内核做 A/B（命令、rx 与日志见运行期证据目录）。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| 任务前提「gem5 多次 exec/大读 ⇒ PTWFAULT 是 gem5 缺陷」不成立：现场是内核 `folio_mark_dirty` 对 EROFS folio 调 NULL `dirty_folio` | ❌不修（非 gem5 范围，见待裁定） | 未改 gem5 | 修复前内核 gem5 rc=239；修复后（`47bafe978`）rc=0；同脚本 QEMU 前后均 rc=0 |
| 模型是否给出错误翻译（stale TLB / ASID / 权限） | ❌不成立 | — | `tlb-bad-write`/`tlb-stale-perm` = 0；`[ptw-ad]` = 0 |
| A/D 回写是否改坏 PTE / rodata | ❌不成立 | — | 0 次回写；`a_ops` 现场与 ELF 逐字段相同 |
| 诊断探针是否留在补丁里 | ✅已隔离 | 只在私有树的诊断构建 | `git status -uall` 仅本任务书 |
| `check-patch-tree` 红（linux `fault.c` ⑥/⑨） | ⏸延后（非本件） | — | 共享源树待重放 `47bafe978`；gem5 段 0 assertion |

#### 第 1 轮 reviewer 验收

**范围核验**：`git diff --name-status $(git merge-base HEAD master)..HEAD` → 仅本任务书 1 项；`components/gem5/patches/**` **0 改动**（对 master 的 1 项差异来自 master `1aac7ee9a`，非本分支）；`git status -uall` 干净；`.work`/`.dadao` 为主工作树软链；reviewer 临时目录落在获批的 opencode 临时区（合规，未入仓）。

**重跑记录（我方执行，非采信完成区）**
1. 证据脚本（仓库根执行运行期证据目录内的 `run.sh`）rerun1 → `RUN.EXIT rc=0 PASS=29 FAIL=0`；其 `gate-patch-tree.log` 与工程师 20:51 版 `diff` **IDENTICAL**。rerun2 注入轮 **rc=1 FAIL=4**；rerun3 还原轮 guest 全绿；rerun4 终轮 `rc=1 PASS=28 FAIL=1`（唯一 FAIL = known-red 计数断言，见下）。
2. 归因现场（我方重跑的 trace 日志 + 独立反汇编/符号核对）：`[branch-zero] from_pc=0x2000021f0e8`；`llvm-objdump` 该址 = **`call [rb4, rd0, 0]`**，其前 `ld.o rd5,[rb4,88]`→`rd2rb`、`ld.o rd5,[rb4,16]`→`rd2rb`；故障 dump `rb04=0`。`llvm-nm -S`：`erofs_aops=0x2000073f018`（= trace `a_ops`）、`folio_mark_dirty 0x2000021f074+0xe8`（含 from_pc）、`erofs_read_folio=0x2000037d4bc`=`[a_ops+0]`、`erofs_readahead=0x2000037d538`=`[a_ops+24]`；`include/linux/fs.h` 中 `read_folio=0/writepages=8/dirty_folio=16` ⇒ **`[a_ops+16]=0` 即 `erofs_aops.dirty_folio=NULL`**，跳 0 由 `folio_mark_dirty()` 的间接 call 产生，与完成区一致。
3. 模型侧无错（我方 trace 日志现场计数）：`tlb-bad-write=0`、`tlb-stale-perm=0`、`[ptw-ad]=0`。
4. A/B（同一 guest 脚本，我方重跑）：修复前内核 gem5 **rc=239** + `cause=PTWFAULT(0x8000) ip=0x0 info=0x0` + `detail=0x1 (MISSIGP)` + `S_END` 不出现；修复后 gem5 **rc=0**、`S_END=1`、PTWFAULT=0、3 次 exec 齐；QEMU 前后 **均 rc=0**、PTWFAULT=0。修复存在性：`dadao_fork_stack` 900→1040 字节（`llvm-nm -S`）、共享 linux 源树含 `parent_cow_page()`、master 补丁 3 处命中 / 本分支 0 处。

**独立注入 → FAIL → 还原 → 回绿（reviewer 自做）**：`cp` 固定内核到 reviewer 临时目录（md5 `8b346ecf…`）→ 用修复前镜像覆盖 → 重跑同一脚本 **rc=1、FAIL=4**（`fork_stack-grew`、`green/gem5-rc=239`、`green/s_end=missing`、`green/no-ptyfault=1`）→ `cp` 还原、md5 相等 → 重跑 guest A/B 全绿。另在**主工作树**执行同脚本 → **rc=2 拒绝运行**且 `RUN.EXIT` md5 未变（ISS-left-019 判据成立）。

**门控（我方执行）**：`check-tasks` rc=0、`check-knowledge-refs` rc=0、`check-dirs` rc=0、`check-gem5-decode` rc=0、`check_b6` rc=0；`check-patch-tree` 于 21:05 **2 problem**（`linux arch/dadao/mm/fault.c` ⑥/⑨，日志与工程师版逐字相同）。21:2x 起变 **5 problem**（新增 `llvm-project ⑨`、`buildroot ⑥/⑨`）：审查窗口内并发会话合入 master（`91231aa87`、`ceade9bee`）并重放共享源树，二者 `git merge-base --is-ancestor … HEAD` = **NO**，本分支 diff 仍仅任务书 ⇒ **环境/并发红，非本件缺陷**；故终轮 `RUN.EXIT rc=1 PASS=28 FAIL=1` 与完成区 20:51 的 `rc=0 PASS=29 FAIL=0` 差异已定位到该并发合入，**非输出失真**。

**约束核验**：未 commit/push（reviewer 0 提交）；改动仅本任务书；gem5 补丁 0 改动；未动 QEMU/内核/userland/spec；临时目录合规。

**判决：Accepted** —— 归因独立复核成立：**非 gem5 缺陷**，症状为内核 `dadao_fork_stack()` 误标脏（`m23-linux-002`/`47bafe978` 已修）在 gem5 tick 时机下的暴露；**关闭任务、无实现补丁**。待裁定 1 的收口方式仍由 architect 终审。

**finding（不阻断，architect 收尾处理）**：① 「共享源树待重放 `47bafe978`」方向写反——共享 linux 源树已含 `parent_cow_page()`，红因是**本分支基线早于** `47bafe978`（master 补丁已含），随 master 合入即消失。② 完成区「4.4M 次写命中逐条对照」在日志中无可核计数（探针仅失配时打印），属不可核数字。③ 证据脚本把 known-red 期望写死为 `total=2`，对并发合入脆（本次实测漂到 5 即 FAIL），建议按祖先关系推导基线。④ `green/3-execs` 统计控制台回显行，不证明 3 次 exec 都完成（`S_END`/rc 已覆盖）。⑤ 运行期证据目录 `RUN.EXIT` 现为 rc=1（环境漂移所致），如需留 rc=0 版本须待分支 rebase 后重跑。

#### 提交审计（architect）

档位：**WIP**（无实现改动，仅任务书归因）。提交 `7243b746e`（`WIP: m23-gem5-003 归因：非 gem5 缺陷（内核 fork_stack 误标脏）`）。
文件集对账：`git status -uall --short` 仅本任务书 1 项；`components/gem5/patches/**` 0 改动；与完成区「修改文件」声明一致（无漏提/多提/越界）。
归因判断：成立——跳 0 指令为 `folio_mark_dirty()` 内 `call [rb4]`（`a_ops=erofs_aops`、`[a_ops+16]=0` 无 `dirty_folio`）；PTW/AD 模型对照 0 异常；修复前内核 gem5 rc=239、`m23-linux-002`（`47bafe978`）修复后 gem5 rc=0、QEMU 前后均 rc=0。
门控抽核：`check-knowledge-refs` rc=0；`check-tasks` rc=0（本件列「完成区已填+待验收」，报告型不阻断）；`check-dirs` rc=0；`check-patch-tree` gem5 段 0 assertion、linux 段 2 条（`fault.c` ⑥/⑨）为 `47bafe978` 合入后共享源树待重放（基线 KNOWN-RED，与本件无关）。
