# m20-testcases-052: libc-test dynamic malloc-brk-fail 真修（reclaim_gaps 捐赠 / prime 预算）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无硬执行依赖（知识依赖：`m20-testcases-034` strace 定位、`m20-testcases-045` KNOWN-RED 结论、归档 `TESTCASES-099t/100t/101t` 补丁沿革、`m20-testcases-048` smoke 代表集口径）
**可并行分片**：否（单例单点；若改 musl 则 `components/musl/**` + 私有源树、若改 libc-test 则 `tests/tset/libc-test/patches/**` + 私有源树，均为单写者写面；libc 冒烟/全量门控由 `flock` 串行）
**预估**：4 h
**档位**：中改（复核 ≤40 min；定位 + 根因修 + 注入反例 + 回归门控）
**状态**：待开始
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
