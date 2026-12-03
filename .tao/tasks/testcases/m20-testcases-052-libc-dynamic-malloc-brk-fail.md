# m20-testcases-052: libc-test dynamic malloc-brk-fail 真修（reclaim_gaps 捐赠 / prime 预算）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无硬执行依赖（知识依赖：`m20-testcases-034` strace 定位、`m20-testcases-045` KNOWN-RED 结论、归档 `TESTCASES-099t/100t/101t` 补丁沿革、`m20-testcases-048` smoke 代表集口径）
**可并行分片**：否（单例单点；若改 musl 则 `components/musl/**` + 私有源树、若改 libc-test 则 `tests/tset/libc-test/patches/**` + 私有源树，均为单写者写面；libc 冒烟/全量门控由 `flock` 串行）
**预估**：4 h
**档位**：中改（复核 ≤40 min；定位 + 根因修 + 注入反例 + 回归门控）
**状态**：待验收
**执行环境**：本地（qemu-user linux-user 驱动 `tests/ee-user/run_libc_test_user.py` + libc-test 语料；改 musl 则在私有树重建并跑 `check-musl-freshness`）

## 背景（ISS-m20-038，用户 2026-12-03「能修都修」）

libc-test `regression/malloc-brk-fail` 在 **dynamic** 档 FAIL（`malloc-brk-fail.c:73 malloc(10000) succeeded after memory is filled`），**static PASS**；qemu-user（linux-user）同例同为 FAIL，非 qemu-system 引入。`ISS-m20-038` 现按 KNOWN-RED/基线子集口径读（`m20-testcases-045` 落档），本任务把该**临时口径转为真修**。

已定位（不反推实现，全部有据）：

- `m20-testcases-034` strace：`prlimit64(RLIMIT_DATA,{rlim_cur=0})` 之后进程**不再发 `brk`/`mmap`**，`write` 仍成功 ⇒ 不是内核 brk/rlimit 语义缺口；成功的那次 `malloc(10000)` 无任何系统调用，用的是启动时已映射的堆。
- `m20-testcases-045` 现场订正：static PASS / dynamic FAIL（原文「两档均 FAIL」已过时）。
- 根因指向 mallocng：64 KiB 页下 musl 动态加载器 `ldso/dynlink.c:1956-57 reclaim_gaps(&app)/reclaim_gaps(&ldso)` 把可写 `PT_LOAD` 段两端的页对齐空洞经 `__malloc_donate`（`dynlink.c:608`）捐给 mallocng（`src/malloc/mallocng/donate.c::donate()` 把空洞切成 size-class 组入 `ctx.active[sc]`）。填满地址空间后 `malloc(10000)` 仍由这些已映射的捐赠组服务，测试「VA 填满 + RLIMIT_DATA=0 ⇒ malloc 必失败」的假设不成立。
- 现行补丁 `tests/tset/libc-test/patches/src/regression/malloc-brk-fail.c.patch` 已含两道修正（归档 `TESTCASES-100t`/`101t`）：① `getrlimit`+只降 `rlim_cur=0`（保留 `rlim_max=inf`，`may_expand_vm()` Valgrind workaround）；② 6×32736（size-class 39、16 B 对齐）的 prime 循环消耗捐赠组。M11 时两档 PASS；M20 起 dynamic 复红 ⇒ **现行 6×32736 prime 预算对当前 libc.so 动态装载后的 gap 大小/class 分布估计失准**（libc.so LOAD 布局或 musl 版本在 M11→M20 之间变化）。

## 范围

1. **复现 + 定位**：`--filter regression/malloc-brk-fail` 跑 static/dynamic 两档，落真实 rc 与 stderr；用 strace/符号/`llvm-readelf` 现场重算当前 libc.so 可写 `PT_LOAD` 段两端 gap 的**实际大小与 class 分布**，对照 `donate()` 的切组逻辑与现行 6×32736 prime，给出「为何还从 gap 拿到内存」的逐类证据（而非推测）。
2. **修根因**（二选一，先定位再定，须在完成区说明选此不选彼的理由）：
   - **优先**：修 musl mallocng 的 prime/gap 策略（`components/musl/patches/**` 补丁集），使动态装载后的捐赠组不再漏给 `malloc(10000)`；
   - **或**：按语料本意修 libc-test 设置（`tests/tset/libc-test/patches/src/regression/malloc-brk-fail.c.patch`，如重标定 prime 大小/数量、或改为按现场 gap 动态派生消耗量）；
   - **红线**：不得放宽期望、不得跳过/排除用例、不得把该例改 known-fail/排除表、不得改判据/judge。必须说明该修法**为何不改变其它用例语义**（musl 侧：不破坏 malloc/free 正常路径；语料侧：仅 `malloc-brk-fail.c`，断言/`t_vmfill`/`t_setrlim` 语义与 `return t_status` 不变）。
3. **验证**：修后 dynamic 档该例 PASS（rc=0）；static 档不回归（rc=0）；qemu-user 同例两档 PASS。若改 musl，需私有树重建 + `make install-host` 后再跑，禁手工 `cp` 进制安装根。
4. **注入**：回退修复（如还原 prime 预算 / 还原 musl 策略）⇒ dynamic FAIL 复现；`cp`+md5 还原 ⇒ PASS。禁 `git checkout/restore/stash`。
5. **回归门控**：`make check-tset-libc-smoke` rc=0；kselftest 相关门控（`check-linux-k6` 及受 malloc 路径影响者，按现场选定并说明）；若改 musl 跑 `make check-musl-freshness` + `check-patch-tree` + `check-source-state` rc=0；证据脚本固定名 `run.sh` 落运行期证据目录；不提交 git；完成区 ≤30 行。
6. **关 issue**：修后关闭 `ISS-m20-038`（`status: closed`、`closed_in: M20`、`resolved_by: m20-testcases-052`），同步 `manifests/issues-counts.lock.toml`（`--update`）。

## 验收

1. dynamic `--filter regression/malloc-brk-fail` rc=0（无 `malloc(10000) succeeded after memory is filled`）；static 同 filter rc=0；qemu-user 两档 rc=0，贴真实 rc。
2. 定位证据完整：当前 libc.so 可写 `PT_LOAD` 两端 gap 的现场大小 + `donate()` 切组重算 + prime 消耗缺口，逐类对账，非推测。
3. 修根因落位正确：musl 补丁集或 libc-test 补丁**一文件一补丁**、`series` 有序、锁 commit 不变（若确需换锁 commit 须单独披露）；`check-patch-tree`/`check-source-state` 该组件段 0 problem。
4. 注入可达 FAIL：回退修复 ⇒ dynamic rc=1 且报原消息；`cp`+md5 还原 ⇒ md5 相等、回绿。
5. 门控：`make check-tset-libc-smoke` rc=0；选定 kselftest 门控 rc=0；（改 musl 时）`make check-musl-freshness` rc=0；`check_issues` rc=0（038 closed）。
6. 体例：不提交 git；证据 `run.sh`；完成区 ≤30 行、无运行期路径；`git diff` 仅任务书 + 改动文件（语料补丁或 musl 补丁 + issue 台账 + 计数锁），无越界。

## 约束

- 独立 worktree（分支 `m20-testcases-052`）；不提交 git；还原一律 `cp`+md5；证据脚本固定名 `run.sh` 在运行期证据目录内。
- 载荷在私有树生成：改 musl 或 libc-test 源码/补丁一律 `tools/infra/private_source.sh <组件> m20-testcases-052`，共享源树（`.work/source/<c>`）只读；合并后由主会话 replay/同步。
- 禁改 spec/契约；语义期望值以 `.tao/contracts/` 与语料本意为准，不从实现反推；不套用 RISC-V/x86/ARM 经验（DADAO 页 64 KiB）。
- `components/musl`/`tests/tset/libc-test` 是共享写面，与任何在跑的同组件写者串行；本件只改上述最小集合。
- 改 MC/工具链或 musl 后**必须 `make install-host` 或对应重建装根**，禁手工 `cp` 进制安装根；改 musl 后 `make install-host` + `check-musl-freshness`。

## 完成区

**测试结果**：`run.sh` 13/13 PASS。dynamic `--filter regression/malloc-brk-fail` pass=1（driver rc=0）、static pass=1（rc=0，均 qemu-user）；注入（还原旧 6×32736 固定 prime）⇒ dynamic fail=1 driver rc=1 报 `malloc(10000) succeeded after memory is filled`、static 仍 rc=0；`cp`+md5 还原（0fa4c771… 相等）⇒ 两档转绿。
**修改文件**：`tests/tset/libc-test/patches/src/regression/malloc-brk-fail.c.patch`（唯一实质改动，series 仍 1 patch，base blob d0ccd35 不变）；`.tao/knowledge/issues-m20.yaml`（ISS-m20-038 → closed/M20）；`manifests/issues-counts.lock.toml`（`check_issues --update`）；本任务书。
**验收结果**：根因 = dynamic 装载 `reclaim_gaps()` 把可写 PT_LOAD 两端 gap 切成 class-39 单槽组；`malloc(10000)`（class 33）在 class-39 槽仍空闲时嵌套一个 class-33 组（3×10912=32736 恰好塞进 32752 槽），全程无 `brk`/`mmap`。旧 6×32736 固定 prime 既假设捐赠槽数不变，其第 6 次又新开 2 槽组留下 1 个空槽 ⇒ 复红。修法 = 按现场动态 drain：持续 `malloc(32736)` 直到相邻两块同组（地址差 32752），释放这两块使整组空闲并被 mallocng 归还；捐赠单槽组保持占用。static/dynamic/qemu-user 两档 PASS。**musl 未改**（改捐赠/嵌套语义会波及所有动态程序的堆复用，且不是语料本意；故不需 build-musl/check-musl-freshness）。`check-patch-tree`（私有树）0 problem、`--source-state libc-test` `count=1 clean=True` rc=0；`check_issues` rc=0；`check-linux-k6` 107/107 rc=0。
**新发现/坑**：`make check-tset-libc-smoke` 在 master 基线即红：`api/main` 编译失败 `sys_sem.c:21`（libc-test 期望 `unsigned short sem_nsems`，DADAO musl 按 ABI 用 `unsigned long`）；共享树与私有树错误集逐行相同（仅路径不同），非本任务引入，建议 main 会话新建 ISS 登记（号由 main 分配，避免并行占号冲突）。另：`build_musl.py` 把共享源树路径写死，改 musl 需镜像树；本任务仅用私有树做诊断，未交付 musl 改动。
**遗留问题**：合并后需主会话 `replay_source.sh libc-test` + 重建安装根，使共享树与补丁一致（当前共享树 `check-patch-tree` 红属预期在途）；`api/sys_sem.c` 基线红待立 issue；诊断用的私有 musl/镜像树只在运行期目录，不入库。
**复核**：第 1 轮 Accepted（2026-12-03；13/13、prime 5/7 绿 6/8 红、独立注入 2 FAIL/还原绿）。

## 审阅记录

#### 第 1 轮 engineer 自审

**审查范围**：`tests/tset/libc-test/patches/src/regression/malloc-brk-fail.c.patch`（唯一代码改动）。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 旧 prime 固定 6×32736：既假设捐赠 class-39 槽数不变，第 6 次自身又新开 2 槽组留 1 空槽，class-33 组可嵌套复用 | ✅已修 | prime 改为按现场动态 drain（同组判据 32752+同 64K 页），释放最后 2 槽使整组归还 | 回退旧 prime ⇒ dynamic rc=1 原消息；固定后 dynamic/static rc=0 |
| 释放两块是否真被 mallocng 归还而非仅标 free | ✅已验 | 依赖 free_group→okay_to_free（maplen>0、非 bouncing）⇒ munmap | 仪器化私有 musl trace：`M10K FAIL sc=33`；`run.sh` 注入后 FINALQ=0/ENOMEM |
| 同组判据误命中 donated 单槽组（freeable=0，释放后仍空闲） | ✅已核对 | 附加同 64 KiB 页条件；donate 每 gap 只出单槽 class-39 组，同页不可能有两块相距 32752 | 5 个捐赠槽逐次占用、未误 freed；dynamic/static 均 PASS |
| static 线无动态装载、无捐赠，循环行为 | ✅已验 | 首个 32736 即新开 2 槽组，第 2 块触发检测并释放 | static rc=0（旧/新 prime 均不回归） |
| 是否放宽期望/改判据/跳过用例 | ❌不修（无此改动） | 仅 `malloc-brk-fail.c`；断言、`t_vmfill`、`t_setrlim` 语义与 `return t_status` 不变 | `git diff` 仅 1 patch；series/base 未变 |
| 共享树与补丁不一致（未 replay） | ⏸延后 | 共享源树写权归合并（AGENTS §3），任务不写 | 私有树 `check-patch-tree` rc=0；合并后主会话 replay |

#### 第 1 轮 reviewer 验收（2026-12-03）：**Accepted**

**重跑记录（本人在仓库根执行，退出码均为真实取值）**
1. 执行运行期证据目录内的 `run.sh` → `run.sh: PASS (13/13 checks)`、`EXIT=0`；其中旧 6×32736 注入段：dynamic `rc=1` 且报 `malloc(10000) succeeded after memory is filled`（命中 4 处）、static `rc=0`；`cp`+md5 还原 `0fa4c77129d5d52cb57540dd16f95fed` 相等。
2. **独立注入被测产物**：把语料补丁内同组判据 `== 32752` 改成 `== 65504`（判据恒假）后重跑**同一** `run.sh` → `run.sh: FAIL (2/13 checks failed)`、`EXIT=1`（`fixed: dynamic rc=1`、`fixed: static rc=1`）；`cp`+md5 还原（`b086a5d4d5ef2b1ef5d92ba7ef135ba9` 相等）后再跑 → `PASS (13/13)`、`EXIT=0`。
3. prime 现场扫描（私有语料副本，仅改 prime 次数，动态档）：`5 → rc=0 pass`、`6 → rc=1` 原消息、`7 → rc=0 pass`、`8 → rc=1` 原消息 ⇒ 与任务书「5/7 绿、6/8 红」逐条一致。
4. `python3 tools/infra/check_issues.py` → `64 open, 121 closed … 约束 OK`、`rc=0`；`make check-knowledge-refs` → `PASS`、`rc=0`（本记录写入后复跑）。
5. 私有源树 `check_patch_tree.py --source-state libc-test` → `OK HEAD=a9c309f70f9f count=1 clean=True expected=1`、`rc=0`；私有树 `check_patch_tree.py` → `12 patch set(s), 479 patches OK`、0 problem。
6. `run.sh` 内 `make check-linux-k6` → `check_k6: 107/107 passed`、`rc=0`；`make check-tset-libc-smoke` → `total=5 pass=4 fail=0 blocked=1`。

**根因独立核验（musl 源码 + 仪器化 trace，非采信转述）**
- `ldso/dynlink.c:1956-57` `reclaim_gaps(&app)/reclaim_gaps(&ldso)`；`donate.c` 每 gap 出 `last_idx=0`、`freeable=0` 的**单槽** class-39 组；`size_classes[39]=2047 ⇒ 32752 B`、`size_classes[33]=682 ⇒ 10912 B`，3×10912=32736 恰可嵌入 32752 槽；trace 见 `DONATE … sc=39`、`ALLOC_GROUP sc=39 … maplen=16` 后接 `ALLOC_GROUP sc=33 cnt=3 … PARENT0 sc=39`、`M10K p=0x55f10040`（旧 prime 成功）与 `M10K FAIL sc=33`（修后失败）。

**约束核验**
- `git status` 4 行：语料补丁、issue 台账、计数锁、本任务书，与完成区声明一致、无越界；series 仍 1 条、base blob `d0ccd35` 未变、musl 未改（故无需 `install-host`/`check-musl-freshness`）。
- 未放宽期望/未跳过：`t_vmfill`、仅降软 `rlim_cur=0`、`malloc(10000)` 必失败、munmap 后必成功、`return t_status` 全保留；还原全程 `cp`+md5，未用 `git checkout/restore/stash`，未提交 git，未用 `pkill -f`。

**finding（不作本件返工）**：① `make check-tset-libc-smoke` 基线红——共享树与私有树错误集同为 `total=5 pass=4 fail=0 blocked=1`、唯一 `BLOCKED api/main` `sys_sem.c:21 unsigned short* ← unsigned long*`（仅日志字段截断差异），根因是 `m20-infra-024`（commit 26bbf8ef1）把 `arch/dadao/bits/sem.h` 的 `sem_nsems` 改 64 位，属 024 的 ABI 回归，主会话另立任务。② 共享源树 `check-patch-tree` 该组件 2 problem（补丁已改、共享树未 replay），合并时由主会话 replay 消除，任务书已披露。
