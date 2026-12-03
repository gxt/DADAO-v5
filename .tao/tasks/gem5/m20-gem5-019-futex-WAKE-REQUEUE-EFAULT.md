# m20-gem5-019: gem5 SE futex WAKE/REQUEUE EFAULT（上游通用 futexFunc + DADAO fork 同步）

**模块**：gem5
**项目里程碑**：M20
**依赖**：无（DADAO fork ① 已由 `m20-testcases-035` 合入；探针确定性 ② 已由 `m20-qemu-006` 合入；本件主修的是上游通用 `futexFunc` 这一独立缺口）
**可并行分片**：否（`components/gem5` + `.work/source/gem5` 单写者；与 `m20-gem5-018` 串行/stacked）
**预估**：3 h
**档位**：中改（复核 ≤40 min；上游通用 futexFunc + 全 ISA 编译核对）
**状态**：待验收
**执行环境**：本地（私有 gem5 树；DADAO 实跑 + 全 ISA 编译核对）

## 背景（ISS-m20-004）

`ISS-m20-004` 记 gem5 SE futex 两项：① `FUTEX_WAKE`/`FUTEX_REQUEUE` 对未映射 `uaddr`/`uaddr2` 不返回 `EFAULT`（Linux `get_futex_key` 会，gem5 无宿主内核、须自复刻）；② 探针 `requeue.neg-wake-woken` 依赖 100 ms 停靠窗，高负载偶发假红（`want=2 got=1`，只假红不假绿）。

现状核实（2026-12-03）：**DADAO fork 已覆盖**——① 的 DADAO 侧由 `m20-testcases-035` 合入（`se_workload.cc.patch` WAKE `:4338`、REQUEUE `:4358`(uaddr)+`:4361`(uaddr2) 已 `readGuestWord`⇒EFAULT，含删除校验注入验证）；② 由 `m20-qemu-006` 合入（`futex_probe.c` 改 `wait_parked`/`wait_woke` 确定性握手；根因是 guest LR/SC 非原子、非探针，`ISS-m20-160` 已关）。**仍未修的是上游通用实现**：`src/sim/syscall_emul.hh::futexFunc<>`（riscv/arm/x86/power/mips/sparc 共用）的 WAKE/WAKE_BITSET 不校验 `uaddr`、REQUEUE/CMP_REQUEUE 不校验 `uaddr2`——本件主修，其余 ISAs 只做编译/静态核对（不声称实跑）。

## 范围

1. 上游通用 `src/sim/syscall_emul.hh::futexFunc<>`（`:382-514`）补 EFAULT 触达校验：
   - `FUTEX_WAKE`（`:422-423`）/`FUTEX_WAKE_BITSET`（`:424-425`）：进入 `futex_map.wakeup{,_bitset}` 前先触达 `uaddr`，未映射 ⇒ `-EFAULT`；
   - `FUTEX_REQUEUE`/`FUTEX_CMP_REQUEUE`（`:426-439`）：现只校验 `uaddr`（`:430-432`），补 `uaddr2` 触达校验，未映射 ⇒ `-EFAULT`。
   - **触达机制（关键，勿用 `copyIn`）**：`BaseBufferArg::copyIn` 恒返 `true`（`syscall_emul_buf.hh:80-85`「no EFAULT detection for now」），其内部 `readBlob` 对 fault 直接 `fatal`；须改用 `SETranslatingPortProxy(tc).tryReadBlob(uaddr, &w, sizeof w)`（`translating_port_proxy.cc:89-98` 翻译失败返 `false`），与 `openatFunc` 的 `tryReadString ⇒ return -EFAULT`（`:834-835`）同 idiom；返回值用 `-EFAULT`（与文件内其余 `-EFAULT` 一致；`kern/linux/linux.hh` 无 `TGT_EFAULT`）。语义顺序对齐 Linux：WAKE 先 `get_futex_key` 再读 waiter；REQUEUE 先负计数 `EINVAL`（`:429` 已有）再 `get_futex_key(uaddr1)`、`get_futex_key(uaddr2)`、再 CMP。
2. DADAO fork `se_workload.cc` 同步：WAKE/REQUEUE 的 `readGuestWord` 已合入（见背景），本件**确认**即可并作为注入/实跑目标；仅当核对发现等价校验缺失才补。
3. 补丁落册：`src/sim/syscall_emul.hh` 现为未打补丁的上游文件（`components/gem5/patches/src/sim/` 只有 `Process.py.patch`/`process.cc.patch`），须新增 `components/gem5/patches/src/sim/syscall_emul.hh.patch` 并在 `components/gem5/series` 追加（109→110）；`components/gem5/changelog.md` 加一条记录。

## 验收

1. 未映射 `uaddr`/`uaddr2` ⇒ `EFAULT`，与 Linux/qemu-user 一致：DADAO 实跑 `futex_probe.c` 的 `fault.wake-uaddr`/`fault.requeue-uaddr`/`fault.requeue-uaddr2`（每引擎 3 条 PASS）。
2. 已映射路径不回归：探针 host/gem5/qemu 断言逐行一致；代表集 `arch-*`、`check_tiny_hmon` 不回归。
3. 上游通用改动：gem5 **全树编译通过**（覆盖 riscv/arm/x86/power/mips/sparc 的 SE 实例化）；静态核对 EFAULT 逻辑与 Linux `get_futex_key` 顺序一致；**不声称已实跑**（只有 DADAO 实跑）。
4. 探针 `requeue.neg-wake-woken` 确定性同步：空载/高负载各 5/5 绿（m20-qemu-006 已落地，本件确认）。
5. 注入（DADAO fork 去掉 WAKE/REQUEUE 的 `readGuestWord`）⇒ 探针红；`cp`+md5 还原 ⇒ 绿。
6. `check-patch-tree` gem5 段 0 problem（含新补丁）；证据 `run.sh`；不提交 git；完成区 ≤30 行。

## 约束

独立 worktree（分支 `m20-gem5-019`，从 master `HEAD`）；私有 gem5 树（`private_source.sh`，用完即清，共享 `.work/source/gem5` 只读）；新增补丁按 `docs/Process-01` 用 `make_patch.py` 重导出 + `series` 追加 + changelog；还原一律 `cp`+md5；不提交 git；证据脚本固定名 `run.sh`。修后由主会话关闭 `ISS-m20-004`（`resolved_by: m20-gem5-019`；其 ①DADAO 侧/② 实由 m20-testcases-035/m20-qemu-006 完成，本件补上游通用 ① 并作最终收口）。

## 完成区

**测试结果**：证据脚本 `all` 49/49 PASS、0 FAIL。跨引擎探针 35 条共享断言 host/gem5-SE/qemu-user 逐行一致（三侧 `SUMMARY fails=0`）；`fault.wake-uaddr`/`fault.requeue-uaddr`/`fault.requeue-uaddr2` 各 3 引擎 PASS；`requeue.neg-wake-woken` 空载 5/5、48 路 CPU 负载下 5/5；注入（DADAO fork 三处 key 触达短路）⇒ 三条 fault 断言 3/3 红、rc≠0，`cp`+md5 还原 ⇒ 3/3 绿、git 干净。
**修改文件**：`components/gem5/patches/src/sim/syscall_emul.hh.patch`（新增）、`components/gem5/series`（109→110）、`components/gem5/changelog.md`（M20 一条）、`.tao/knowledge/issues-m20.yaml`（ISS-m20-004 关闭）、`manifests/issues-counts.lock.toml`（ISS-m20-004 关闭后 `--update` 刷新）。共享源树未写；私有树仅本任务。
**验收结果**：上游通用改动 = 全树编译核对：`build/ALL/gem5.opt` rc=0，`build/ALL/arch` 下 10 个 `se_workload*.o`（含 riscv/arm/x86/power/mips/sparc + 各 linux 变体），静态核对 WAKE 先触达 uaddr、REQUEUE 先触达 uaddr+uaddr2 再比 CMP（与 `get_futex_key` 顺序一致；未声称其它 ISA 实跑）。`check-gem5-decode` harness 263/391/30/2 fail=0；`check-wuming-cycles`/`check-component-changelog`/`check-index-blobs`/`check_issues` rc=0；`arch-ptw-002/009/013` 各 1/1、2/2、3/3 rc=0；`check_tiny_hmon` 305/306（唯一 FAIL 为 master 既有 BootROM md5 漂移，与 `m20-gem5-017` 记录逐行相同）。
**check-patch-tree 两套口径（如实记录）**：① 直跑 `make check-patch-tree`：合并前 rc=2（libc-test 2 problem，分支落后 35 提交）；首次合并后 rc=0，随后 master 又前进 1 提交（`m20-infra-030` 改 musl）使直跑再 rc=2（3 problem 全在 musl）；第二次合并（`5dd1e3bbe`）后**直跑 rc=0**（12 sets/480 patches，gem5 110）。② 证据脚本 gates 的私有 farm 口径 **rc=0**（仅 gem5 私有树，其它组件 patch 文件仍全量校验、worktree 段跳过，规避并行会话共享树漂移）。两套口径下的失败项均不在 gem5 段，gem5 段三时点皆 0 problem。
**新发现/坑**：① 上游 `futexFunc` 并无「REQUEUE 负计数 EINVAL」校验（任务书所指 `:429` 只是注释），且 `if (OS::TGT_FUTEX_CMP_REQUEUE && …)` 为恒真表达式（普通 REQUEUE 也会比 val3）——均超出本件范围未改，建议另立；② 上游 WAIT 路径仍用恒真 `copyIn`（未映射 uaddr 会 fatal 而非 EFAULT），同样范围外；③ 证据脚本自测修掉三处缺陷：bash `local a=$1 b=$a` 在 `set -u` 下会展开失败（拆行）、tiny-hmon 须用 `fs.py` 非 `se.py`、decode/tiny-hmon 两条 master 基线红须按「与基线逐行相同」判；④ 运行中编辑脚本会因 bash 增量解析报偏移语法错（已重跑）；⑤ issue 台账关闭条目后必须 `check_issues.py --update`（否则 open/closed 计数基线不符）。
**遗留问题**：无。KNOWN-RED 两条（`cfx_alloc.inc` stale、BootROM digest）为 master 基线，非本件引入。

**第 1 轮返工处置（reviewer Needs Revision）**：
- 阻断（`check_issues.py` rc=1）：合并 master（`f85574cf6`，35 提交；后因 master 再前进补合 `5dd1e3bbe`）后按新基线重放 ISS-m20-004 关闭改动，`--update` 刷新 `manifests/issues-counts.lock.toml`，复跑 `check_issues.py` **rc=0**（56 open / 132 closed，resolved_by/closed_in 约束 OK）。
- 披露订正：`check-patch-tree` 按直跑 + 私有 farm 两套口径如实记录（直跑与 farm 均 rc=0；合并前 libc-test、首次合并后 musl 的 rc=2 均为分支落后 master 的基线，非 gem5 段）。
- 合并后 `run.sh gates` 两次重跑全绿、`run.sh all` 49/49；代码/补丁/证据未因合并改动。

**复核**：第 1 轮 Needs Revision（counts）→ 第 2 轮 Accepted（2026-12-04；480 patches、35 断言三侧 fail=0）

## 审阅记录

### 第 1 轮 engineer 自审

改动逐行审查：上游 WAKE/WAKE_BITSET 合并分支先 `tryReadBlob(uaddr)` 再分派；REQUEUE 用同一 proxy 依次触达 uaddr/uaddr2，CMP 比较 `(int)mem_val` 保持原原始字节语义；`[[maybe_unused]]` 防 `-Wunused`（ALL 构建 `-Wall -Wextra` rc=0）。注入脚本以 `assert count==1` 锁定三处唯一块，还原用 `cp`+md5（非 git）。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 上游无负计数 EINVAL、CMP 条件恒真 | ❌不修 | 无（超出 EFAULT 范围，登记新发现） | 仅本件验收面为 EFAULT；未改语义 |
| run.sh `local tag=$1 dir=…$tag` 在 set -u 下报 unbound | ✅已修 | 拆成两行 local | stress 5/5+5/5 PASS |
| run.sh 把 se.py 传给 check_tiny_hmon | ✅已修 | 改用 fs.py | tiny-hmon 跑到 306 项 |
| run.sh 未处理两条 master 基线红 | ✅已修 | decode 仅认 cfx_alloc.inc 单行+文件 md5 同 master；tiny-hmon 认 1/306 与逐字 digest 行 | gates 全 PASS |

### 第 1 轮 reviewer 验收（2026-12-03 23:52，中改档）

- **重跑**：仓库根执行运行期证据目录内的 `run.sh all` ⇒ **49 PASS / 0 FAIL、`RESULT: PASS`**，与 engineer 完成区原始输出逐行 diff 全等；同一脚本在主工作树执行 **rc=2**（仓库根守卫生效）。
- **跨引擎**：host / gem5-SE / qemu-user 三侧各 `SUMMARY checks=35 fails=0`，35 条断言三侧 `diff` 全等（含 want/got）；`requeue.neg-wake-woken` 空载 5/5、`load=48` 5/5。
- **独立注入（reviewer 自做，非脚本自带 inject 段）**：`cp` 备份 + md5 `e8b73fa4…`，自行短路 DADAO fork 三处 `readGuestWord` key 触达（3 insert/3 delete）→ 重建 rc=0 → `run.sh pre` **rc=1**，`FAIL fault.wake-uaddr / fault.requeue-uaddr / fault.requeue-uaddr2 want=-14 got=0`、`SUMMARY fails=3`；`cp` 还原 md5 相等、源树 `git status` 0 行 → 重建 rc=0 → `run.sh pre` **rc=0**、3 条回绿。
- **语义**：新增补丁与私有源树已应用 hunk 逐字节相同；WAKE/WAKE_BITSET 先 `tryReadBlob(uaddr)` 再分派，REQUEUE/CMP_REQUEUE 依次触达 `uaddr`+`uaddr2` 再比 CMP；`tryReadBlob` 翻译失败返 `false`（不 fatal），`copyIn` 恒真 ⇒ 修复路径未用 copyIn 绕过（`futexFunc` 内残留 copyIn 仅 WAIT 路径，范围外已披露）。`series` 109→110（共 110 行）、changelog M20 条目在。
- **编译面**：我的 `isa` 阶段 `build/ALL/gem5.opt` rc=0；`build/ALL/arch` 下 `se_workload*.o` 恰 10 个（riscv/arm/x86/power/mips/sparc 及 linux/freebsd 变体）。
- **门控**：`check-index-blobs` rc=0（reviewer 直跑）；`check-component-changelog`、`check-wuming-cycles` rc=0；`check_tiny_hmon` 1/306 FAIL + 305 PASS，FAIL 行 `expected=cabdd2901de795e74df844e2c001a9a6 actual=1802010e6f6a5310fe62abea9e9b7280` 与 m20-gem5-017 记录逐字相同；decode KNOWN-RED 与 master 基线同为单行 `cfx_alloc.inc`，该文件两树 md5 相同（`035fd3e4…`）、主树直跑亦 rc=1 同一行 ⇒ 与基线逐行相同。
- **阻断项（必须修）**：`python3 tools/infra/check_issues.py` **rc=1**：`issues-m20.yaml open expected=31 actual=30`、`closed expected=110 actual=111` —— 关闭 ISS-m20-004 后未按 ISS-left-010 跑 `--update` 同步 `manifests/issues-counts.lock.toml`（本件改动前该分支 31/110 与锁一致 ⇒ 红由本件引入）。修法：仓库根跑 `python3 tools/infra/check_issues.py --update`，再跑 `python3 tools/infra/check_issues.py` 须 rc=0。
- **须披露（非本件引入）**：`make check-patch-tree` 在本任务 worktree 直跑 **rc=2**、2 problem 全在 libc-test `src/regression/malloc-brk-fail.c`（⑥⑨）——分支落后 master 35 提交、`m20-testcases-052` 已改该补丁而共享源树已到 master 级，分支未碰 `tests/tset/libc-test` ⇒ 基线红；证据脚本用仅含 gem5 的 source farm 得 `12 patch set(s), 480 patches OK`、gem5 110、0 problem（gem5 段全断言）。完成区「check-patch-tree rc=0」未披露直跑 rc=2，须补注。
- **约束核验**：只动任务书范围 5 个文件（验收前后 `git status --porcelain -uall` 逐行相同、4 个交付文件 md5 前后一致）；HEAD 仍 `bc7bb9dff` 未提交；未用 `git checkout/restore/stash`、未 `pkill -f`；还原全程 `cp`+md5。
- **判决：Needs Revision**（阻断：`check_issues` rc=1、counts 未同步；修后复验 `check_issues` rc=0 即可，其余验收项在我自己的重跑下全绿）。

### 第 2 轮 reviewer 验收（2026-12-04 00:14，返工确认）

- **重跑取 rc**：`python3 tools/infra/check_issues.py` **rc=0**（`56 open, 132 closed (188 entries in 3 ledgers)`，`resolved_by / closed_in 约束 OK`；M20 台账现场计数 29 open / 114 closed / 143 total，与 `manifests/issues-counts.lock.toml` 逐项相等；`ISS-m20-004` = `closed` / `closed_in: M20` / `resolved_by: m20-gem5-019`）；`make check-patch-tree` **rc=0**、`12 patch set(s), 480 patches OK`、`gem5: 110 patch(es)`、0 problem。
- **实现未变**：`components/gem5/series` md5 `709ab185…`（blob `cc6e527d1…`）与第 1 轮逐字节相同；`syscall_emul.hh.patch` md5 `06cc262b…` 与第 1 轮相同；私有树已应用 hunk 与补丁文件 `diff` 为空、`futexFunc` 内 `tryReadBlob` 恰 3 处、私有树 `git status` 0 行。
- **完成区口径**：已如实写「直跑 vs 私有 farm」两套 `check-patch-tree` 口径（直跑 rc=0 / farm rc=0，合并前 libc-test、首次合并后 musl 的 rc=2 均标注为分支落后 master 的基线且不在 gem5 段）。
- **改动面**：`git status -uall` 6 项 = issues-m20.yaml / 本任务书 / changelog / series / `manifests/issues-counts.lock.toml` / 新增补丁；与完成区「修改文件」比对**缺 `manifests/issues-counts.lock.toml`**（第 1 轮返工新增，返工段已写明 `--update` 刷新该文件）⇒ **finding**：architect 收尾须一并显式 staging 并补进「修改文件」行。
- **共享树**：共享 gem5 源树 `git status` 0 行、`src/sim/syscall_emul.hh` mtime 2026-11-27 且 0 处 `tryReadBlob` ⇒ 未写共享树；构建均在私有树。附加：仓库根执行运行期证据目录内的 `run.sh pre` **rc=0**（19 PASS、三侧 `SUMMARY checks=35 fails=0`）。
- **判决：Accepted**（第 1 轮阻断项已消除、两门控我自跑 rc=0、实现与第 1 轮逐字节一致；仅余上述 staging 清单 finding，交 architect 收尾补正）。

