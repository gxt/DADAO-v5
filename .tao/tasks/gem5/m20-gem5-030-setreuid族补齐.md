# m20-gem5-030: gem5 SE 补 `setreuid/setregid/setfsuid/setfsgid`（023 复核遗留）

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-gem5-029`
**可并行分片**：否
**预估**：1–2 h
**档位**：中改
**状态**：已验证
**执行环境**：本地

## 背景

`m20-gem5-029` 补了 `setuid/setgid/setresuid/setresgid/setgroups`，busybox 已可运行。但 reviewer 指出 `setreuid/setregid/setfsuid/setfsgid`（143/145/148/150）以及 `getresuid/getresgid`（148/150? 见 asm-generic 表）仍在 argmask 无 dispatch，触发即 `fatal`。风险为真：musl 提供这些 wrapper，且 `faccessat(AT_EACCESS)` 在 ruid≠euid 时会发 `setregid/setreuid`；`check-syscall-abi` 检查 3 是单向（dispatch ⊆ 行），抓不到此缺口。

另：`getgroups(size, ptr)` 时 qemu 按 `gidsetsize*4` 锁整个缓冲、gem5 只写 `n*4`，极端边界（大 size + 指针靠近映射边界）qemu 会 EFAULT 而 gem5 成功——本任务一并处理。

## 范围

1. 按 asm-generic 表核对 143/145/148/150/151/152 等实际号，补齐 dispatch 与语义（继续以 qemu 实测为 oracle）；
2. `getgroups` 改为按 qemu 的 `gidsetsize*4` 锁/校验整个缓冲（与 029 的 24 行探针口径一致）；
3. 探针覆盖：`setreuid(-1,-1)`、`setreuid(ruid,ruid)`、越权、`setfsuid` 返回值语义（返回**旧** fsuid 而非 errno）、坏指针 EFAULT；
4. 回归 busybox + `functional/{popen,spawn,fcntl}`。

## 验收

- 三方差分一致；busybox 仍绿；`check-syscall-abi` 通过；
- 注入（改回 fatal）复现；证据 `run.sh` 正例 PASS + 注入 FAIL + `cp`+md5 还原回绿。

## 约束

Process-01 私有树；不改 spec/契约/版本号；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 全量 `PASS=114 FAIL=0`、rc=0（默认 + 注入×2 + 还原）。
**修改文件**：`components/gem5/patches/src/arch/dadao/se_workload.cc.patch`、`components/gem5/changelog.md`、本任务书（`series` 120 不变）。
**验收结果**：① 按 asm-generic 锁定表核对 143/145/148/150/151/152（`qemu linux-user/dadao/syscall.tbl` 同号）；② 三方差分探针（qemu-user / gem5-SE / 宿主 x86-64，含 errno 与返回值）逐行一致 22 行：`setreuid/setregid(-1,-1)` 与 `(ruid,-1)`/`(ruid,ruid)`=0、`set*(0,0)`/`(ruid,0)`=`EPERM`、`setfsuid/setfsgid` 返回旧 id（adopt 0 亦不变、非 errno）、`getresuid/getresgid` 值正确、坏槽 `EFAULT` 且槽 0 已写入、身份前后不变；③ qemu-only 整缓冲探针（64 KiB 页尾 + 下一页已 unmap）：`getgroups(n)` 成功且 gid 与栈缓冲同、`getgroups(n+1)` 与 `getgroups(65536)` 均 `EFAULT` 且缓冲未写，gem5 与 qemu 逐行同；④ busybox `sh -c 'echo hi'`/`echo hi` gem5 rc=0 且与 qemu 逐字节相同、sim 日志 `not implemented` 0 条；⑤ libc-test `functional/{popen,spawn,fcntl}` qemu 3/3、gem5-SE 3/3，两侧 writer-guard 输入哈希稳定；⑥ 注入 A（`SysSetreuid` 回 fatal + 去掉整缓冲校验）⇒ 探针 abort（fatal 标记命中）、缓冲探针 `n+1` 假成功 ⇒ 两处红，qemu 仍绿；注入 B（`setfsuid` 返回 0）⇒ 值行红、gem5 仍可跑；`cp`+md5 还原（源码 md5 与备份同）重建 ⇒ 回绿；⑦ 门控 `check-patch-tree`（私有源根）、`--source-state gem5`（HEAD=base+1、clean=True、content=OK）、`check-component-changelog`、`check-syscall-abi`（私有 86/86 与共享根）`check-knowledge-refs` 全 rc=0。
**新发现/坑**：a) qemu `getgroups` 先调宿主取组、后 `lock_user(VERIFY_WRITE, ptr, gidsetsize*4)` 校验**整个**请求缓冲，只写返回 n 项；旧实现写 n*4 时「n 项刚好在页内、n+1 跨页」会假成功（宿主内核不按此窗口检查）。b) `setfsuid/setfsgid` 成功返回**旧** fsuid/fsgid（内核不为无权 adopt 报 EPERM，glibc 返回 int，qemu 的 `get_errno` 仅在负值时取 errno）。c) `getresuid/getresgid` 三槽按参数序短路口径（槽 0 可在槽 1 EFAULT 前写入），三引擎一致。d) L3 跑批期间 `install-host` 占 writer guard，libc 驱动默认 rc=75；`--allow-concurrent` 只忽略外部写者，仍两端哈希输入，故证据须同时断言无 `writer-guard: FAIL`。
**遗留问题**：无。`faccessat(AT_EACCESS)` 在 ruid≠euid 时发 `setregid/setreuid` 的路径已具 dispatch；本机非特权无法制造 ruid≠euid，故以 `(ruid,ruid)`/`(-1,*)` 覆盖同族语义。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-11）

**审查方式**：逐行对照 qemu `linux-user/syscall.c`（143/145/148/150/151/152 与 getgroups/setgroups 的 lock_user 次序）、私有树 diff、`guestRangeWritable`/`writeGuestBlob` 语义与探针断言；对默认/注入 A/注入 B/还原四态各重跑三方差分、缓冲探针、busybox 与 libc 用例。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 `identity-after` 只打印 uid/euid/gid/egid，与 `identity` 全串比对恒假红 | ✅已修 | 探针结尾补 `getresuid/getresgid` 并打印 res 三元组 | 默认段与还原段 `probe/identity-unchanged` PASS |
| F2 `inject-fsuid` 阶段目录未创建，apply/log 失败且 `probe-red` 可能因旧 fatal 二进制假绿 | ✅已修 | 阶段开头 `mkdir -p "$IS"`；保留 `gem5-still-runs` 前置断言 | 注入 B 段 7/7 PASS（apply/marker/rebuild/runs/returns-zero/red） |
| F3 L3 `install-host` 占 writer guard，libc 驱动 rc=75（非实现缺陷） | ✅处置 | 驱动加 `--allow-concurrent`，另加 `inputs-stable`（无 `writer-guard: FAIL`）断言 | 两引擎 libc 3/3，`inputs-stable` 0 |
| F4 getgroups 整缓冲校验若放在宿主调用前会改变 EFAULT/EPERM 次序 | ❌不修（已按 qemu 次序实现） | 校验位于宿主 `getgroups` 之后、写回之前 | 注入 A 去掉校验 ⇒ 缓冲探针红，还原回绿 |
| F5 setfsuid 返回 0 是常见错误归一 | ✅注入验证 | `doSetfsuid` 返回 `old`（负值才取 errno） | 注入 B 值行红；默认/还原 `returns-old` PASS |
| F6 私有树改动未提交会使 patch/source-state 门控判 dirty | ✅已修 | 私有树 `commit --amend`（base+1）→ `make_patch.py` 重导出 | `check-patch-tree` 523 patches OK、`--source-state gem5` clean=True |

### 第 1 轮 reviewer 验收（2026-12-11）

**重跑记录（均本人执行）**：① 在主工作树执行运行期证据目录内的 `run.sh` ⇒ `rc=2` 拒绝（主树判据生效）；② 任务 worktree 全量重跑同一 `run.sh` ⇒ `SUMMARY: PASS=114 FAIL=0`、`EXIT=0`，与完成区 114/0 声明逐字一致（含 inject-fatal 段 fatal 标记命中 + `n+1` 假成功 + diff 红、inject-fsuid 段值行红、restore 段 md5 相等回绿，qemu 各段均仍 rc=0）；③ 自建探针（clang+lld + musl 静态）：qemu 与宿主 x86-64 输出 22 行逐字节相同，含 errno 的行至少 8 行核过（`set*(0,0)`/`(ruid,0)` ⇒ `rc=-1 errno=1`、`setfsuid/setfsgid` ⇒ `rc=1000 errno=0 prev=1000`、`getres*(bad2)` ⇒ `rc=-1 errno=14`、`getres*` 值行 ⇒ `rc=0 errno=0`）；gem5 列由本人重跑 `run.sh` 的 `probe/gem5-matches-qemu=0` 与恢复后直跑 `diff` rc=0 两处独立取得；④ 整缓冲探针 qemu 实测 `n=7`、`getgroups(n,pageend)=0`、`n+1` 与 `65536` 均 `rc=-1 errno=14 untouched=yes`，gem5 逐行同；⑤ busybox `sh -c 'echo hi'`/`echo hi` 两侧 diff rc=0 且 `not implemented` 0 条；`functional/{popen,spawn,fcntl}` gem5-SE 3/3、qemu 3/3、`writer-guard: FAIL` 0；⑥ 门控本人重跑：`check-patch-tree` 523 patches OK rc=0、`--source-state gem5` `HEAD=base+1 clean=True content=OK` rc=0、`check-component-changelog` rc=0、`check-syscall-abi` 86/86 rc=0、`components/gem5/series` 120 行。
**独立注入（非脚本自带，改被测产物）**：`cp` 备份 + 记 md5 ⇒ 把 `doGetresuid` 三槽写序倒置（suid→euid→ruid，制造「全有全无」）⇒ 重建 rc=0 ⇒ 探针 `getresuid(bad2)` 由 `slot0=1000` 变 `slot0=3735928559`、与 qemu oracle `diff` **rc=1（红）** ⇒ `cp` 还原 md5 相等、私有树 `git status` 空 ⇒ 重建 rc=0 ⇒ 与 qemu `diff` **rc=0（回绿）**。脚本自带三注入在其重跑中分别命中 fatal 标记、`n+1` 假成功、`setfsuid` 值行红，均达可达 FAIL 路径，非恒真、非两支同结果。
**约束核验**：分支无提交（`git log master..HEAD` 空）；worktree 改动恰为完成区声明的 3 个文件；主工作树 `git status` 验收前后均 0 行且 3 文件 md5 与快照相同；未动共享 gem5 树/二进制/节点；无 `pkill -f`；任务书与 changelog 无 `.work`/绝对/临时路径。
**号与语义核对**：qemu `linux-user/dadao/syscall.tbl` 与 musl `bits/syscall.h.in` 同号 143/145/148/150/151/152；`dadaoArgmask` 行已预存且与 musl/qemu 三份一致（0x00 / getgroups 0x02 / getres* 0x07）；`setreuid/setregid` 转发宿主（`-1`=该槽不改、双 `-1`=成功空操作、非特权改 0 ⇒ `EPERM`）；`setfsuid/setfsgid` 返回旧 id（qemu `get_errno(::setfsuid(...))`，正返回原样透出）；`getgroups` 校验位在宿主调用之后、按 `gidsetsize*4`（`target_id`=4B）整缓冲，与 qemu `lock_user(VERIFY_WRITE,…)` 次序一致，`count==0` 跳过对应 qemu `gidsetsize>0`。
**特别判断（getres\* 部分写）**：Linux 是**部分写入**——`kernel/sys.c` `__sys_getresuid` 依 `put_user(ruid)`→`put_user(euid)`→`put_user(suid)` 顺序短路，槽 1 故障时槽 0 已写、后续槽保持调用前值，**不回滚**；qemu `put_user_id(...)||...` 与 gem5 `writeGuestId(...)||...` 同序，三方实测 `getresuid(bad2) rc=-1 errno=14 slot0=1000` 一致（宿主原生与 qemu 各由我本人单独跑一次）。该语义由 `probe/gem5-matches-qemu` 全量 diff 门控——单行 `bad2-EFAULT` 断言本身抓不到「全有全无」，已由本轮独立注入证明 diff 断言可达 FAIL。
**判决：Accepted**。非阻断观察：`run.sh` 的 restore 段只靠 md5 等值自证、无第三方源码比对，本轮已用独立注入补验；其余无 finding。
