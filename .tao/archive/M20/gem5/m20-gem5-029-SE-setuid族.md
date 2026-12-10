# m20-gem5-029: gem5 SE 补 `setuid/setgid` 族（ISS-m20-803）

**模块**：gem5
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否
**预估**：1–2 h
**档位**：中改
**状态**：已验证
**执行环境**：本地

## 背景

`ISS-m20-803`：gem5 SE 未实现 DADAO 的 `setgid`(144)/`setuid`(146) 一族，静态 musl busybox（`CONFIG_FEATURE_SUID=y`）启动即 `gem5 fatal`，`sh`/`echo` 都不可用；`m20-testcases-069` 因此退化为自编最小静态 `sh`/`echo`。

DADAO 号（asm-generic，`qemu linux-user/dadao/syscall.tbl`）：`setgid` 144、`setuid` 146、`setresuid` 147、`setresgid` 149、`setgroups` 159、`getuid` 174、`getgid` 176（`geteuid`/`getegid` 同批核）。

## 范围

1. 在 `se_workload.cc` 实现 `setuid/setgid/setresuid/setresgid/setgroups`（以及必需的 `getuid/getgid/geteuid/getegid/getgroups`，若缺）；
2. 语义与 qemu-user 对齐：**用探针实测 qemu 的行为**再实现——至少覆盖
   - `setuid(getuid())` / `setgid(getgid())` ⇒ 0（busybox 降权路径）；
   - 设置为非当前值：qemu 的实际返回（EPERM？0？）——按实测对齐，不得臆造；
   - `setgroups(0, NULL)` 与越权参数；
3. 探针：qemu-user / gem5 SE / 宿主 oracle 三侧逐行一致（含 errno）；
4. 验收含 **busybox 真实运行**：`make build-busybox` 产物在 gem5 SE 下 `busybox sh -c 'echo hi'`、`busybox echo hi` 与 qemu 输出一致；若 busybox 仍因别的 syscall 失败，逐条列出（不在此任务强行补全）。

## 验收

- 探针三侧一致；`busybox sh/echo` gem5 与 qemu 输出一致且 rc=0；
- 3 个 libc 用例（`functional/popen|spawn|fcntl`）不回归；
- 证据 `run.sh` 正例 PASS + 注入（把新 syscall 改回 fatal ⇒ 探针红）FAIL + `cp`+md5 还原回绿；
- `check-patch-tree --source-state gem5`、`check-component-changelog`、`check-syscall-abi` PASS。

## 约束

组件补丁按 Process-01（私有树）；不改 `spec/`、契约、版本号；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 全量 `PASS=78 FAIL=0`、rc=0（默认段 + 注入段 + 还原段）。
**修改文件**：`components/gem5/patches/src/arch/dadao/se_workload.cc.patch`、`components/gem5/changelog.md`、本任务书（`series` 120 行不变）。
**验收结果**：① 三方差分探针（24 行含 2 行身份自检，qemu-user / gem5-SE / 宿主 x86-64 oracle）逐行一致含 errno：`setuid(getuid())`/`setgid(getgid())`/`setres*` 当前值与 `-1` 槽 =0，`setuid(0)`/`setgid(0)`/`setres*(0,0,0)` = EPERM，`setuid/gid(-1)` = EINVAL，`getgroups(0,NULL)`=组数、`getgroups(n-1)`/负尺寸 = EINVAL、`getgroups(n,(gid_t*)1)` = EFAULT，`setgroups(0,NULL)`/`setgroups(1,&gid)` = EPERM，身份前后不变；② qemu-only 边界探针（`getgroups/setgroups` 的 `>NGROUPS_MAX`、负尺寸、`NULL` 与坏指针）gem5 与 qemu 6/6 一致；③ `busybox sh -c 'echo hi'` 与 `busybox echo hi` 在 gem5-SE 下 rc=0、stdout 与 qemu 逐字节相同（`hi`），两 sim 日志 `not implemented` 0 条；④ libc-test `functional/{popen,spawn,fcntl}` qemu 3/3、gem5-SE atomic 3/3；⑤ 注入（setuid/setgid 臂改回 fatal）⇒ gem5 rc=1、探针与 busybox 全红、qemu 仍绿，`cp`+md5 还原重建 ⇒ 回绿（源码 md5 与备份相同、私有树 clean）；⑥ 门控：`check-patch-tree`（私有源根）、`--source-state gem5`（HEAD=base+1、clean=True、content=OK）、`check-component-changelog`、`check-syscall-abi`（私有源根 86/86）、`check-knowledge-refs` 全 rc=0。
**新发现/坑**：a) qemu-user 的 getgroups/setgroups 尺寸校验先于内存/权限（`>NGROUPS_MAX`⇒EINVAL、setgroups 坏指针⇒EFAULT），宿主内核则先 `may_setgroups()`⇒EPERM、getgroups 不再查 NGROUPS_MAX；本任务口径以 qemu 为 oracle，宿主 oracle 只覆盖两者一致的用例，分歧用例单列 qemu-vs-gem5。b) `setres*(−1)` 是「该槽不改」的成功路径（0），不是失败。c) 宿主非 root：setuid/setgid 到非当前 id 为 EPERM，`(uid_t)-1` 为 EINVAL。d) 宿主 glibc 的 fortify wrapper 会让 `getgroups` 坏指针用例与内核原语不同，宿主 oracle 须 `-D_FORTIFY_SOURCE=0` 构建。e) gem5 `se.py` 的 `--args` 是**一个**按 shell 拆分的字符串（`--args "sh -c 'echo hi'"`），不能按多个 argv 传。f) 私有树首次构建若从零编译耗时长，可用共享 build 目录温启动（ccache 命中后 ~7 min）；本次共享 gem5 树/二进制未写。
**遗留问题**：无。边界说明：`setreuid`(145)/`setregid`(143)/`setfsuid`(151)/`setfsgid`(152) 在 argmask 表内有行但本任务未加 dispatch（busybox 路径不调用，无用例到达）；若后续 userland 需要，另立任务按同口径补。`setresuid/setresgid` 的 `-1` 槽、`getgroups` 的 `>NGROUPS_MAX` 等细节已按 qemu 实测定档。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-10）

**审查方式**：逐行审查 `se_workload.cc` 新增 6 个 do* 与 6 个 dispatch 臂、32 位大端 gid 列表的读写次序、与 qemu `syscall.c` 的 masks/尺寸窗口对照；对默认/注入/还原三态重跑探针、busybox 与 libc 用例。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 转发宿主 setuid/setgid 会在 gem5 以 root 运行时真实改变模拟器凭据 | ❌不修（与 qemu oracle 同性质） | 源码注释写明该取舍；本机非 root，所有 set 路径要么 no-op 要么 EPERM | 探针三侧一致、身份前后不变 |
| F2 setgroups 若先调宿主再读 guest 列表，坏指针会得 EPERM 而非 qemu 的 EFAULT | ✅已修 | `doSetgroups` 先 `readGuestBlob`（`>NGROUPS_MAX` 先 EINVAL） | qemu-only 探针 `setgroups(1,NULL)`=EFAULT 两侧一致 |
| F3 getgroups 的 `>NGROUPS_MAX` 若照宿主内核会得 EFAULT/成功，与 qemu 的 EINVAL 不符 | ✅已修 | `validGroupsCount()` 统一 `[0,NGROUPS_MAX]` | `getgroups(70000/65537)`=EINVAL 与 qemu 同 |
| F4 探针把 uid 硬编码进断言，换环境即假红 | ✅已修 | 断言改为 identity 与 identity-after 自比 | `probe/identity-unchanged` PASS，宿主 oracle 单独编译 |
| F5 注入段按 `syscall 144 not implemented` grep，与注入的 fatal 文案不符 | ✅已修 | 断言改查注入标记 | 注入段 10/10 PASS |
| F6 私有树新改动未 commit ⇒ `check-patch-tree`/`--source-state` 判 dirty | ✅已修 | `git commit --amend` 收敛为 base+1 单 commit，`make_patch.py` 重导出 | 两门控 rc=0、私有树 clean、patch 与 worktree 一致 |
| F7 证据脚本若在主工作树路径执行会写共享产物 | ✅已修（守卫） | 脚本头 `ROOT != MAIN` 判据 | 从主树路径执行 ⇒ rc=2 + refusing 提示 |

### 第 2 轮 reviewer 验收（2026-12-10）

**重跑记录**：全部由 reviewer 亲自执行，证据为运行期证据目录内的 `run.sh`（日志 `m20-gem5-029-review-runA.log` / `-runB-inject.log` / `-runC-restore.log`）。
- 轮 A 基线：`SUMMARY: PASS=78 FAIL=0`，`RUN_A_EXIT=0`。
- 轮 B **reviewer 独立注入**（把 `doSetgroups` 的宿主 `::setgroups` 调用挪到读 guest 列表之前，回退 F2 次序；与 engineer 的 inject.py 不同位点）：`SUMMARY: PASS=71 FAIL=7`，`RUN_B_EXIT=1`；7 条 FAIL = `source/forwards-setgroups`、`qemu-oracle/gem5-matches-qemu`、`qemu-oracle/setgroups-null-EFAULT`、`qemu-oracle/setgroups-badptr-EFAULT`、`gate/check-patch-tree`、`gate/source-state-gem5`、`restore/tree-clean`（后三条系注入致私有树 dirty，预期内）。
- 还原：`cp` + md5，与注入前备份、补丁体三者相同；私有树 `git status` 空、注入标记 0 处。
- 轮 C 回绿：`SUMMARY: PASS=78 FAIL=0`，`RUN_C_EXIT=0`。

**语义以 qemu 为 oracle（本人实跑，非采信）**：qemu-user / 宿主 x86-64 / gem5-SE 三侧探针各 24 行，reviewer 亲跑 `diff -q` 两两为空（含 errno）：`setuid(getuid())`/`setgid(getgid())`/`setres*` 当前值与 `-1` 槽=0、`set*(0)`/`setres*(0,0,0)`=EPERM、`set*id(-1)`=EINVAL、`getgroups(n-1)`/负尺寸=EINVAL、`getgroups(n,(gid_t*)1)`=EFAULT、`setgroups(0,NULL)`/`setgroups(1,&gid)`=EPERM、身份前后不变。qemu `linux-user/syscall.c` 逐行核对：`setuid/setgid/setres*` = `get_errno(::set…)`；`getgroups/setgroups` 尺寸窗口 `[0,NGROUPS_MAX]` 先于内存与权限、`setgroups` 的 `lock_user(VERIFY_READ)` 先于宿主调用 ⇒ 实现次序与 oracle 一致，无臆造 EPERM/0。宿主 ctypes 实测分歧项（`getgroups(70000,NULL)`=EFAULT、`setgroups(-1/70000)`=EPERM）单列 qemu-only，gem5 与 qemu 6/6 一致。

**其余验收**：busybox `sh -c 'echo hi'` 与 `echo hi` 两引擎 rc=0、`cmp` 逐字节同（`hi\n`），两 sim 日志 `not implemented` 0 条；`functional/{popen,spawn,fcntl}` qemu 3/3 + gem5-SE 3/3；`check-patch-tree` 517 patches OK、`--source-state gem5` `count=1 clean=True content=OK`、`check-component-changelog` PASS、`check-syscall-abi` 私有源根 86/86、`check-knowledge-refs` PASS；`series` 120；补丁体与私有源 md5 一致。

**约束核验**：变更集 = 3 文件（补丁 / changelog / 任务书），无 `spec/`、契约、版本号；主树 `git status -uall` 0 行；共享 gem5 树 clean 未写、共享二进制未动；未提交 git。

**特别判断（setgroups 先 EFAULT）**：实现确为 `validGroupsCount` → `readGuestBlob`(EFAULT) → `::setgroups`(EPERM)；轮 B 把宿主调用前置后 `setgroups-null/badptr` 两条立即打红 ⇒ 该断言有可达 FAIL，非恒真。

**遗留（非阻断，建议另立任务）**：`setregid`(143)/`setreuid`(145)/`getresuid`(148)/`getresgid`(150)/`setfsuid`(151)/`setfsgid`(152) 仍只有 argmask 行、无 dispatch，触发即 `fatal`。musl 提供这 6 个 wrapper，且 `faccessat(AT_EACCESS)` 在 ruid≠euid 时会发 `setregid/setreuid` ⇒ 真实 userland（busybox 之外）可达；busybox 源无这些调用故本次绿。`check-syscall-abi` 检查 3 是单向（dispatch ⊆ 行），抓不到该缺口（argmask 248 行 vs dispatch 102 臂，属 SE 部分仿真的既有形态）。**结论：另立任务**按同口径补齐，并把该族 dispatch 完整性纳入验收。

**判决：Accepted**（基线 78/0 → 独立注入 71/7 rc=1 → `cp`+md5 还原回绿 78/0，三轮均 reviewer 亲自重跑；上列数字与 engineer 完成区逐项一致）。
