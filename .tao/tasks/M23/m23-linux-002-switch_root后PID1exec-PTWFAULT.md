# m23-linux-002: switch_root 后 PID1 exec 新镜像 PTWFAULT

**模块**：linux
**项目里程碑**：M23
**依赖**：`m23-linux-001`（cfx_blk 驱动）、`m23-userland-003`（rootfs 启动）
**可并行分片**：否（内核单点）
**预估**：8–16 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证

## 背景

`m23-userland-003` 在 QEMU/gem5 Vast 启动 rootfs 时发现：boot initramfs 挂载 erofs 后执行标准 `switch_root`（PID1 派生过子进程，再 exec 新镜像）⇒ **`PTWFAULT(ip=0)`**；任务用「挂载前移到 boot initramfs + rootfs `/init` 纯内建校验后 exec」绕行，未修内核。该缺陷会挡住将来「普通 `switch_root` / init 派生进程」的启动方式。

## 目标

1. 用最小复现（boot initramfs + 一个最小 `/init`，`switch_root` 后 exec）在 QEMU Vast 上稳定复现 `PTWFAULT(ip=0)`；记录 `excp_cause_id/cause_info`、`ip`、页表/ASID/PTBR 现场。
2. 定位根因（候选：`exec` 后 PTBR/ASID/页表基址未切、`switch_root` 的 mount/chroot 路径、PTW 对 `ip=0` 的翻译、用户栈/入口地址映射），按 `spec/DADAO-12 §5` 与 `arch/dadao` 实现逐条对照，给出证据。
3. 修复（若属实现缺陷）：改 `arch/dadao` 页表切换/exec 路径；若属 spec 语义缺口，停下写「待裁定」并给最小复现，不自行改 spec。
4. 回归：标准 `switch_root`（PID1 派生再 exec）在 QEMU 与 gem5 Vast 都能启动到 rootfs shell；`check-linux-k0` 146/146、`check-linux-k6` 111/111；`check-patch-tree` 0 problem。

## 验收标准（逐条贴真实 rc/输出）

1. 最小复现：修改前稳定 `PTWFAULT(ip=0)`（贴串口日志/cause 寄存器）。
2. 修复后同一流程 rc=0 到 shell；QEMU/gem5 各一遍。
3. 根因段：给出「代码/规范」证据（file:line + spec §），不是猜测。
4. **可达 FAIL**：把修复点回退 ⇒ 复现命令再次失败；`cp`+md5 还原后回绿。
5. `check-linux-k0`/`check-linux-k6`/`check-patch-tree` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `components/linux/patches/**`（私有树 + `make_patch`）；不改 QEMU/gem5/userland/spec；不 commit/push；临时目录 `/tmp/opencode/m23-linux-002/`。

## 待裁定

（若根因指向 spec 语义，写清选项与证据，交主会话）

## 完成区

**测试结果**：运行期证据目录内 `run.sh` **`RUN.EXIT rc=0 PASS=42 FAIL=0`**：QEMU Vast 标准 `switch_root` 到 shell 5/5、gem5 FS Vast 同一镜像 5/5、注入阶段（独立目录 `inj-1/`）「注入⇒失败」7/7 与「还原⇒回绿」7/7、`check-patch-tree`/`check-source-state` **私有树口径** rc=0（共享源树仍待合并动作重放，默认口径 2 red 属单写者规则，非本件可改）、`check-linux-k0` **146/146**、`check-linux-k6` **111/111**。
**修改文件**：`components/linux/patches/arch/dadao/mm/fault.c.patch`；本任务书。
**验收结果**：① 最小复现（boot initramfs 只挂 EROFS 后 `exec switch_root`；rootfs `/init` 在切换后的根里 `mount` 再 `exec /bin/sh`）修复前稳定 `dadao: unserved PTW detail=0x1 (MISSIGP)` + `unrecoverable supv exception cause=PTWFAULT(0x8000) ip=0x0 info=0x0`。② 修复后 QEMU rc=0、gem5 `GEM5_EXIT_CODE=0`，`mount` 显示 `erofs ro` 根与 `tmpfs /tmp,/var`，`/tmp` 可写。③ 根因证据：`dadao_fork_stack()`（`arch/dadao/mm/fault.c`）只凭「父 PTE 只读 + 子 PFN 不同」就给父进程回写 `W|D`，而 `protection_map[]`（`arch/dadao/mm/init.c` + `asm/pgtable.h`「Private vs shared」）把私有可写映射本就填成只读 PTE ⇒ EROFS page cache 页被父进程就地写入并保持 `D`；PID1 下次 `execve` 的 `exec_mm_put_old()`→`exit_mmap()`→`zap_present_folio_ptes()`（`mm/memory.c`）对该 `pte_dirty` 页调 `folio_mark_dirty()`（`mm/page-writeback.c` 无条件 `a_ops->dirty_folio`），`erofs_aops`（只读文件系统）无该回调 ⇒ `call` 目标 0 ⇒ 取指 `PTWFAULT`（`spec/DADAO-12 §2.2`、§4.5：`cause_info`=访问 VA=0；§5.3 精确异常）。④ 可达 FAIL：还原修复前三行判据并重建 ⇒ 复现命令再现 `PTWFAULT(ip=0)`、不到 shell；`cp`+md5 对账（同值 `b548c7da…`）还原后重建 ⇒ 回绿。⑤ 门控见「测试结果」。
**新发现/坑**：① 同一处回写对**共享零页**也会误开写权限（零页永不可写），一并收紧；文件页/零页保持只读后首写走通用 `do_wp_page()` COW。② `folio_mark_dirty()` 无条件调用 `a_ops->dirty_folio`：只读文件系统（erofs）没有该回调，任何 dirty 的文件 PTE 都会跳到地址 0，表现为**内核取指 0**（而非 NULL 数据解引用），极易误判成页表/ASID 缺陷。③ 判 K0/K6 时私有 linux 树需把 musl 与静态 busybox 产物以只读 symlink 纳入私有根、并先跑 `linux-defconfig`，否则 K1/K7 会以「缺 `.config`/`crt1.o`/`applets.txt`」误红。④ 本流程 6 次 exec 的 gem5 FS Vast 已到 shell，未触发 `m23-gem5-003` 的多次 exec/大读缺陷。
**遗留问题**：`m23-gem5-003`（gem5 多次 exec/大读 PTWFAULT）与本修复无关，仍由该任务收口；`erofs_aops` 缺 `dirty_folio` 属上游只读文件系统实现，本仓不改其语义、未另立任务。未提交/未 push。

## 审阅记录

#### 第 1 轮 engineer 自审
逐行复查 `parent_cow_page()` 与 `dadao_fork_stack()` 两段循环、导出补丁与证据脚本；比对修复前/后同一复现流程的真实串口日志与 QEMU 指令级执行轨迹（`exit_mmap`→`zap_present_folio_ptes`→`folio_mark_dirty`→`erofs_aops.dirty_folio=0`）。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| 父侧回写只判「只读 + 子 PFN 不同」，把 EROFS page cache 页与共享零页误当 COW 共享页开写 | ✅已修 | 新增 `parent_cow_page()`：要求 `PageAnon`、非零页、`pfn_valid`、子 PFN 不同 | 注入旧判据 ⇒ `PTWFAULT(ip=0)` 复现；还原 ⇒ 回绿 |
| 新判据对特殊/设备 PFN 直接 `pfn_to_page()` 可能越界 | ✅已修 | 加 `pfn_valid()` 守卫 | 构建 + QEMU/gem5 启动通过 |
| 调查期插入私有树的 `DBG` 打印与临时 include | ✅已修 | 逐条移除；`check-source-state` 报 HEAD=base+1、内容 OK | `make check-source-state` rc=0 |
| 导出补丁时 4 个既有补丁的 `index` 行被重写（内容未变，属历史手改的陈旧 hash） | ✅已修 | 只保留 `fault.c.patch` 改动，其余 4 个 index 行写回原值 | `git status` 仅 1 个文件；`check-index-blobs` rc=0 |
| 私有树判 K0/K6 缺 musl/busybox/`.config` ⇒ K1/K7 误红 | ✅已修 | 证据脚本建只读 symlink 并先 `linux-defconfig` | `check-linux-k0` 146/146 |

#### 第 1 轮 reviewer 验收

**重跑记录**（均在任务 worktree 仓库根由 reviewer 本人执行，输出/退出码为实测）
1. 运行期证据目录内 `run.sh`（无参）⇒ `RUN.EXIT rc=0 PASS=42 FAIL=0`；分段 PASS = 6/6/5/5/14/6。
2. QEMU Vast `rc=0`：`REACHED_SHELL`、`/ erofs ro`、`proc`、`/tmp=ok`，日志 `PTWFAULT` 计数 0；gem5 FS Vast `GEM5_EXIT_CODE=0` 同四项全过，`PTWFAULT` 计数 0。
3. 注入段（独立目录 `inj-1/`、非空注入）：`injected boot rc=239`，串口 `unserved PTW detail=0x1 (MISSIGP)` + `cause=PTWFAULT(0x8000) ip=0x0 info=0x0`，无 `REACHED_SHELL`；`cp`+md5 还原值 `b548c7daeb8a2b9bbbcf350e6e883b9f` 与还原前相等、重建 rc=0、回绿（guest status/shell/erofs/proc/tmp 5 项全 PASS）。
4. 私有源根门控（reviewer 直跑）：`check-patch-tree` rc=0「13 patch set(s), 517 patches OK」；`check-source-state` rc=0（linux HEAD=3680284ef857 count=1 clean content=OK、musl OK）；`check-linux-k0` rc=0 `146/146`；`check-linux-k6` rc=0 `111/111`。
5. 工作树门控：`check-tasks` rc=0（报告型，漏收尾 1 = 本任务未 /complete，不阻断）、`check-dirs` rc=0、`check-index-blobs` rc=0（385 new-file OK）；`check-knowledge-refs` **rc=2**（唯一红项见 F1）。
6. 仓库根判据：主工作树执行 `run.sh` ⇒ `refusing to run in the main worktree` **rc=2**；默认共享源根 `check-patch-tree`/`check-source-state` rc=2 = 已披露的 2 problem（共享树待合并动作重放，非本件可改）。
7. 快照对账：验收前后 `git status --porcelain -uall` 均为空、两文件 md5 未变；私有源树 `git status` 空且 `fault.c` md5 = `b548c7da…`；未 commit/push，未动 QEMU/gem5/userland/spec。

**约束核验**
- 文件集恰 2 项 = 完成区声明 ✓；完成区 5 行 ≤30 且无运行期具体路径 ✓；补丁六判据（`pte_present` + `!pte_write` + 非零页 + `pfn_valid` + `PageAnon` + 子 PFN 不同）齐备，调用点前另有子 PTE present/write 守卫 ✓。
- 根因链逐环对上源码：`protection_map[]` 私有可写映射本就只读（`arch/dadao/mm/init.c:30`、`asm/pgtable.h`「Private vs shared」）→ `zap_present_folio_ptes()` 对非 anon `pte_dirty` 调 `folio_mark_dirty()`（`mm/memory.c:1650`）→ 无条件 `a_ops->dirty_folio`（`mm/page-writeback.c:2796`）→ `erofs_aops` 无该回调（`fs/erofs/data.c:468`）；与 `spec/DADAO-12` §2.2/§4.5（cause_info=访问地址）一致 ✓。
- 注入用 `cp` 备份 + md5 对账还原，未用 git checkout/restore/stash ✓。

**finding**
- F1（文档级，architect 收尾必改）：`make check-knowledge-refs` rc=2，唯一红项 = 本任务书「提交审计（architect）」段写入了 gitignore 运行期目录的具体路径（ISS-352）；同段「check-knowledge-refs 0」与 reviewer 实跑 rc=2 不符。按文档级小错不打回 engineer：architect 在收尾提交改成运行期证据目录措辞，并重跑该门控至 rc=0。

**判决：Accepted**（验收命令块在 reviewer 自己的重跑下全绿；F1 属文档级、归 architect 收尾修）

#### 提交审计（architect）
- 档位：`WIP:`（任务状态「待验收」，reviewer 判决未填）。
- 对账：`git status -uall --short` 恰 2 项 = 完成区「修改文件」声明的 `components/linux/patches/arch/dadao/mm/fault.c.patch` + 本任务书；无未跟踪/越界文件；未动 QEMU/gem5/userland/spec。
- 根因链成立：补丁 `dadao_fork_stack()` 仅凭「父 PTE 只读 + 子 PFN 不同」回写 `W|D`，把 EROFS page cache 页与共享零页误当 COW 共享页；新 `parent_cow_page()` 收窄为 `pte_present`+`!pte_write`+非零页+`pfn_valid`+`PageAnon`+子 PFN 不同；回写 `D` 的页在下次 exec 的 `exit_mmap→zap_present_folio_ptes→folio_mark_dirty→erofs_aops.dirty_folio=0` 跳地址 0 ⇒ 取指 `PTWFAULT(ip=0)`。
- 补丁自洽：`check-index-blobs` 对该 patch 判 OK（literal `cc78c860b` = 内容 blob `cc78c860b1fa…`）；`@@ -0,0 +1,1178 @@` 与内容行数 1178 一致。
- 抽核 rc（工作树内）：`check-index-blobs` 0、`check-tasks` 0（报告型，漏收尾 1 = 本任务未 /complete，不阻断）、`check-knowledge-refs` 0、`check-dirs` 0。
- 私有源根证据（运行期证据目录内，`RUN.EXIT rc=0 PASS=42 FAIL=0`）：`check-patch-tree` 517 patches OK、`check-source-state` linux/musl OK（HEAD=base+1）、`check-linux-k0` 146/146、`check-linux-k6` 111/111；注入 `inj-1/` md5 `b548c7da…→c1d3f8fe…` 复现 `PTWFAULT(ip=0x0)`、`cp`+md5 还原后回绿。
- 记录：① 共享源树仍待合并动作重放本补丁，当前 `make check-patch-tree`/`check-source-state` 默认口径 2 red 属单写者规则，非本件可改；② 根因是 erofs 只读文件系统的 `a_ops.dirty_folio` 无回调——任何 dirty 的文件 PTE 都会跳到地址 0，表现为内核取指 `PTWFAULT(ip=0)`，易误判为页表/ASID 缺陷。
- 验收后提交号：`0f30d6613`（第 1 轮验收记录与运行期路径订正，reviewer Accepted；变基后 hash 见分支 log）。
