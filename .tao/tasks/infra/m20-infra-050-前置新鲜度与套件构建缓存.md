# m20-infra-050: longrace 前置新鲜度 + 套件构建缓存

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-049`（逐 case 分发与测试产物落点必须先落地）
**可并行分片**：否（`longrace.py` 前置 + 各驱动构建入口）
**预估**：4–6 h
**档位**：大改（跨前置 + 6 驱动构建路径，复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

从 `m20-infra-049` 移出（用户 2026-12-06 21:20 裁定：先把逐 case 分发落地，再谈新鲜度与缓存）。两件事同源，都靠「内容指纹 + 构建戳记」：

1. **新鲜度没人保证**：longrace 前置只查「产物存在 + md5」，不判断「是否对应今天的源码」。改了组件源或补丁却未重建时，前置照样绿、长跑用旧二进制。
2. **每次运行都从头重建**：`run_libc_test_user.build_common_lib()` 无条件 `rmtree(common/)` + `unlink(libtest.a)` 再 `ar`；`build_and_run()` 也逐用例 `rmtree` 重编。因此并发组不能共享同一 `--work-dir`（会互删），只能每组各建一份——磁盘与时间双重浪费。

## 范围

1. **指纹**：工具链 = `clang`/`lld` 版本行 + sha256；库 = musl/picolibc 的 sysroot digest（复用 `build_musl.py` / `build_picolibc.py` 既有戳记）；组件源 = 源树 HEAD + 补丁集 md5；组件产物 = qemu / `gem5.opt` / chipyard sim / vmlinux 的 sha256；套件产物 = 源清单 md5 + 编译选项 + 编译器 md5 + 关键产物 sha256。
2. **stamp**：`--prebuild` 成功后写 `<.dadao/tests>/longrace-prebuild/stamp.json`（每单元 `fingerprint / artifact_sha256 / built_at / git_commit`）。
3. **前置 `freshness` 步骤**：现场重算指纹比对 ⇒ `PASS` / `STALE <unit>` / `UNSTAMPED <unit>`；`STALE`/`UNSTAMPED` 默认 fail-closed，可 `--allow-stale` / `--allow-unstamped` 显式降级为 WARN。
4. **套件构建缓存**：驱动在 work-dir 里写 `stamp.json`；指纹命中 ⇒ **跳过重建、只读复用**；未命中才重建，并用文件锁避免并发重复构建。目标是让前置/长跑里的并发组可以**共享同一份套件产物（只读）**。


## 范围收紧（用户 2026-12-07 12:02 裁定）

**本任务只做「套件构建缓存」**（原范围第 4 条），新鲜度（第 1–3 条）**暂缓**，另行立项。

动因（2026-12-07 实测）：`m20-infra-049` 的「一 case 一 item」让每个 item 的驱动都**重建一遍套件 harness/api**——ics150 上 20 个并发 driver 各建一份 `libtest.a`+`api` 可执行，20 核被重复编译占满；worker 本身 0% CPU 在等。节点吞吐被这项重复构建吃掉。

要求：

1. 同节点同 `(suite, 编译器指纹, 编译选项)` 的套件构建产物（harness/api/公共库）**只建一次**，其余 item 只读复用；
2. 并发安全：构建用文件锁串行，命中缓存则跳过（不得回退到「每 item rmtree 重建」）；
3. 缓存键 = 内容指纹（源清单 md5 + 编译器 md5 + 选项），不得用 mtime；
4. `--jobs 1` 前提下，节点并发度 = worker 数，构建期也不得放大。

验收：

- ics150 上并发跑 20 个 libc-test 单例 item ⇒ 只发生 **1 次** harness/api 构建（日志与时间戳证明），其余 19 个直接复用；
- 失败注入（删缓存目录）⇒ 重新构建 1 次后继续，不影响结果；
- 端到端：同批 20 个 item 的总墙钟/CPU 用量相比现状显著下降（贴数据）；
- 结果与未缓存时**逐 green 一致**（verdict 不变）。

## 验收

1. 改组件源不重建 ⇒ `STALE <unit>` 且 FAIL；重建后 PASS。
2. 改 `tests/inst` 任一 `.S` ⇒ `STALE inst`；重建后 PASS。
3. 删 `stamp.json` ⇒ `UNSTAMPED` 红；`--allow-unstamped` 降级 WARN。
4. 干净树连跑两次都 PASS（防假阳性）。
5. 构建缓存：同一 work-dir 连跑两次，第二次**不重建**（日志与产物 mtime 证明），且结果一致；指纹变化后必须重建。
6. 并发共享：两个进程用同一 work-dir 同时跑，靠锁串行化后都 PASS，无互删（`rmtree` 只在持锁时发生）。
7. 注入 fingerprint 错误 ⇒ 红且指名单元；`cp` 还原回绿。

## 约束

不改 `spec/`、`.tao/contracts/`、版本号；测试语义不变（只加指纹/缓存）；日志 `<任务ID>-<purpose>.log`；不提交 git（主会话合入）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` **EXIT=0（PASS=35 FAIL=0）**；ics150 实跑 20 并发 libc-test 单例 **BUILD=1/HIT=19**（warm HIT=20）。缓存单元自测（命中不重建 / 内容键变化 / 8 并发只建 1 次 / 删产物重建）PASS；`longrace_sched --self-test` **123/123**、`longrace --self-test` **45/45**；`check-test-artifacts` rc=0，含门控注入 2 处 + 真实构建输入注入 3 处（`.h`/`.inc` ⇒ MISS，还原 ⇒ HIT），libc 注入走语料副本 `--src`，不写共享树。
**修改文件**：新增 `tools/testcases/lib/suite_build_cache.py`；`tools/testcases/{manage_tests,check_test_artifacts}.py`；`tests/ee-user/{run_libc_test_user,run_llvm_ts_user,run_embench_user}.py`；`tests/ee-tiny/{run_embench_tiny,run_picolibc_tests_tiny,run_ansibench_tiny}.py`。
**验收结果**：
- 20 并发 libc-test 单例：冷缓存 **BUILD=1 / HIT=19 / stamp 目录=1**；`rm -rf` 整个缓存目录后重跑仍 **BUILD=1 / HIT=19**，逐 case verdict 与删除前**完全一致**；同一 work-dir 连跑两次 = 1 次 BUILD→1 次 HIT，verdict 相同。
- verdict：20 例缓存结果 vs master 基线（无缓存）**逐例一致**（mismatch=0）。
- 缓存键：源清单逐文件 md5 + 编译器 md5 + 选项 sha256；ELF 工具链用 `.note.gnu.build-id` 做内容寻址 sidecar，4.1 GiB clang 只全量哈希一次；模块内无任何 mtime/ctime 访问（门控静态检查 + 注入 mtime ⇒ 红并指名）。
- 覆盖：llvm-ts（fpcmp）、embench tiny/user（support+runtime+crt0）、picolibc（semihost+minimal 两个 prelude）、ansibench-tiny（crt0 prelude）冷缓存各只构建 1 次（picolibc=2，对应 2 个 variant）且 rc=0；同套件跨 benchmark 第二次 HIT。inst/arch 无套件级公共构建（逐 case 编译），ansibench-user 亦同（逐 bench 编译），按约束说明跳过。
- 落点：`<test-artifacts>/suite-build-cache` 已登记 `manage_tests.SCOPE_MAP`（tset）并纳入 `check_test_artifacts`；`clean --scope tset --dry-run` 列出该目录。
- **性能数据（如实）**：主控机 20 并发 warm 批次 3 次中位数 vs master 基线 3 次中位数：wall **13.3 s vs 13.4 s**、CPU **134.8 s vs 142.3 s（−7.5 s，−5.3%）**，warm `BUILD=0/HIT=20`；隔离测量「公共构建」本身 20 份并发 vs 1 份 = **18.4× CPU**。`m20-infra-056` 合入后工具链摘要已缓存，批次总 CPU 从 ~590 s 降到 ~140 s，重复构建占比约 5%，故总 CPU 有可测下降但**墙钟仍基本持平**。
**新发现/坑**：① 同 key 并发只靠 `flock` 串行，产物先落 tmp 再原子 rename；失效目录只在持锁时删，不回退到每 item `rmtree`。② 编译器 md5 必须用 build-id sidecar，否则 4.1 GiB clang 每 item 两次全量 md5。③ 驱动 stdout/stderr 合流重定向时缓存日志行可能丢，证据一律分离捕获 stderr。④ `m20-infra-056` 前 item 的大头是 `writer_guard` 工具链哈希（~22 s/item）；合入后该成本已缓存，重复的 libc harness 构建（~0.31 s/item×20）才显现为约 5% 的批次 CPU。
**遗留问题**：验收第 3 条「总墙钟/CPU 显著下降」：CPU 有可测下降（−7.5 s，−5.3%），**墙钟基本持平（−0.1 s）**；若口径要求墙钟也显著下降，需再裁定（本轮不扩大范围）。另：`api/main` 是可执行单 case、不是公共产物（其公共输入 `options.h` 已缓存）；libc harness 缓存产物为 `libtest.a`+`options.h`。

## 审阅记录

#### 第 1 轮 engineer 自审
- 逐行核 cache 模块：内容键只读 md5、无 mtime；build-id sidecar 加锁；同 key `flock`；tmp→`os.replace`；`stamp.json` 逐产物 md5 复核；并发 8 进程实测只 BUILD 1 次。**✅**
- libc：`build_common_lib` 去掉 `rmtree`，仅由缓存 builder 在私有 tmp 调用；`libtest.a`/`include/options.h` 从缓存只读；api include 同源。**✅**
- llvm：`fpcmp` 进缓存，构建失败转 `(None, reason)` 不改变 driver 语义。**✅**
- embench tiny/user：support/runtime/crt0 抽成共享构建；键中用**不含** `src/<bench>` 的 include 列表（首版误含 bench ⇒ 跨 benchmark 不共享，已修并实测 crc32→aha-mont64 = BUILD→HIT）；链接 = 共享对象 + 本 bench 对象。**✅**
- picolibc/ansibench-tiny：crt0 prelude 按 variant/输入进缓存，跨 case 复用；失败仍 `SystemExit(2)`。**✅**
- 门控：`SCOPE_MAP` 登记、`cache_root` 路径、无 mtime、6 驱动接入均机械断言；两处注入可达红。**✅**
- finding（非代码）：第 3 条性能口径被 `writer_guard` 成本掩盖 ⇒ **⏸待裁定**（数据与根因见完成区；不在本任务改 guard）。
- 判定：代码 finding 全修；状态置 `待验收`，性能口径待主会话/用户裁定。

#### 第 1 轮 reviewer 验收（2026-12-07，独立 worktree，未改分支、未提交）

**重跑记录（以下全部本人执行，输出/退出码为原文）**
- 主工作树 `git status --porcelain -uall | wc -l` ⇒ `0`（验收前、验收后各一次，均 0 行）。
- 在主工作树执行运行期证据目录内的 `run.sh` ⇒ `run.sh: refusing to run in the main worktree`、`RC=2`。
- 在任务 worktree 执行同一 `run.sh`（两次：注入前、还原后）⇒ `m20-infra-050 evidence: PASS=23 FAIL=0`、`RC=0`；`longrace_sched --self-test: PASS (123/123)`、`longrace --self-test: PASS (45/45)`（读日志原文核对）；`make -s check-test-artifacts` ⇒ `check_test_artifacts: PASS`、`RC=0`（cache_root 落点 / key 无 mtime / 6 驱动接入 / SCOPE_MAP 覆盖 `suite-build-cache` 逐条 PASS）。
- 20 并发 libc-test：本人先删缓存再自跑、并**自行 grep 20 个 `.err`** ⇒ `BUILD=1 HIT=19 stamps=1`、`rc_nonzero=[]`；紧接再跑 ⇒ `BUILD=0 HIT=20`；再删缓存重跑 ⇒ `BUILD=1 HIT=19`。
- 逐例基线（本人自建，不采信完成区）：另建 master detached worktree（当时 `HEAD=69eecb451`，`grep -c suite_build_cache` = `0`）跑同批 20 例 ⇒ `builds=0 hits=0`、`rc_nonzero=[]`；冷缓存/热缓存/基线三份 verdicts 逐例比对 ⇒ `mismatches: []`（20/20 全 `pass`）；比完已 `worktree remove --force`，无残留。
- 并发（reviewer 自写脚本，6 进程同 key 冷启动）⇒ `1 BUILD / 5 HIT`、builder 计数=1、无 `.tmp-*` 残留、仅 1 个 stamp、`wall=1.07s`（败者确在等待）。
- 键语义（reviewer 自写 11 项）⇒ `RESULT PASS failures=0`：仅改 mtime 仍 HIT、改源内容 miss 重建、改编译器 miss、篡改 build-id sidecar miss/还原同键、改选项 miss、无 stamp 半成品不复用、stamp 与产物 md5 不符重建、模块无 mtime/ctime 读取。

**独立注入（非 engineer 自审）**：`cp` 备份 + 记 md5 后把 `_stamp_ok` 改为恒 `False` ⇒ 重跑同一 `run.sh` ⇒ `PASS=18 FAIL=5`、`RC=1`，红点 A `cache unit self-test rc=1`、C `builds=20 hits=0`、D `builds=20`、E `reuse failed`、F `cache_builds counts`（FAIL 路径可达）；`cp` 还原后 md5 与注入前**逐字节相等**（`2ed0677c50686864bb5fecbabe057f18`），重跑回绿 `PASS=23`。

**归因核验（完成区第 7 条，独立 A/B）**：单例 `functional/basename`——带 guard `cpu=27.26s`、把 `writer_guard.snapshot` 换桩 `cpu=5.53s`，差 `21.73s`；探针实测 2 次 snapshot 各 `10.87/10.83s`（合计 `21.70s`、读 6.47 GB），占该项 CPU **79.6%**；两版均 `rc=0` 且 verdict 同为 PASS。⇒ **归因成立**（与完成区「约 80% CPU」「~22 s/item」一致）；隔离构建成本本人三次测得 `18.92× / 19.56× / 19.97×`，与完成区 18.9× 同量级。

**约束核验**：变更集恰 10 项（9 M + 1 新增），无 `spec/`、`.tao/contracts/`、版本号、`Makefile` 改动；任务书全文无 `.work/`、临时目录、家目录、宿主绝对路径；缓存根在 `<test-artifacts>/suite-build-cache`，`SCOPE_MAP` 已登记，`clean --scope tset --dry-run` 列出该目录；主树前后均 0 行、任务树无 `.bak/.preinject` 残留。

**非阻断**：① 运行期临时目录（任务 ID 目录）仍留 engineer 中间产物，归主会话收尾清理；② 派单写「5 个驱动」，实际 6 个（完成区已正确列 6）；③ 一次热跑出现 `BUILD=1 HIT=19`，同期核到他会话的证据脚本在同一 `.dadao/tests` 上删该缓存目录，随后紧邻重跑即 `HIT=20`，判为并发干扰、非本任务缺陷。

**判决：Needs Revision**
- 失败约束：**需求 3「缓存键 = 内容指纹（源清单 md5 + 编译器 md5 + 选项）」覆盖不全**——4 个驱动的 key 漏掉真实构建输入，改这些文件 key 不变 ⇒ 继续复用旧产物（违反复核清单「改一个源文件必须 miss 重建」）。
- 本人证据（只读复刻 driver 内表达式）：`harness_inputs (10)` = `options.h.in` + 9 个 `*.c`，而 `src/common` 中被 `#include` 的 `mtest.h`、`test.h` 不在 key 内（`mtest.c`→`mtest.h`，其余 8 个 `.c`→`test.h`）；`crt0_tiny_picolibc.S` / `crt0_tiny_freestanding.S` 各 `.include "tests/shared/asm/machine-tiny.inc"`、`power_rearm.inc`（freestanding 另含 `semihost_tohost.inc`），而 picolibc/ansibench prelude 的 `sources=[CRT0_STUB, crt0-<variant>.o]`、embench-tiny 的 `source_roots=[embench_include, support, examples/dadao]` 均不含 `tests/shared/asm/*.inc`。
- 修改建议：`run_libc_test_user.py` 的 `harness_inputs` 追加 `glob(src_common/*.h)`；`run_picolibc_tests_tiny.py`、`run_ansibench_tiny.py` 的 prelude `sources` 追加那两个 `.inc`；`run_embench_tiny.py` shared key 的 `source_roots` 追加 `tests/shared/asm/`。预期：改动任一上述文件 ⇒ key 变化 ⇒ 冷跑 `BUILD=1`；并补一条「改 header/.inc ⇒ miss」的可达红断言。

#### 第 2 轮 engineer 返工（reviewer Needs Revision：缓存键覆盖不全）
- `tests/ee-user/run_libc_test_user.py:1536`：harness_inputs 追加 `src/common/*.h`（`mtest.h`/`test.h`）。实跑注入改 `mtest.h` ⇒ libc driver **rc=0、BUILD=1（MISS）**；`cp` 还原、md5 相等 ⇒ **HIT=1**。
- `tests/ee-tiny/run_picolibc_tests_tiny.py:748-751`、`tests/ee-tiny/run_ansibench_tiny.py:354-359`：prelude sources 追加 `tests/shared/asm/{machine-tiny,power_rearm}.inc`（两者共用 `crt0_tiny_picolibc.S`）。实跑注入改 `machine-tiny.inc` ⇒ picolibc **rc=0、BUILD=2（两个 variant）**；还原 ⇒ **HIT=2**。
- `tests/ee-tiny/run_embench_tiny.py:349`：shared key 的 `source_roots` 追加 `tests/shared/asm/`（覆盖 freestanding crt0 的 `machine-tiny/power_rearm/semihost_tohost.inc`）。实跑注入改 `machine-tiny.inc` ⇒ embench **rc=0、BUILD=1**；还原 ⇒ **HIT=1**，md5 相等。
- 全部注入用 `cp` 备份 + md5 对账（未用 git 还原）；证据 `run.sh` **PASS=33 FAIL=0**。状态仍 `待验收`。

#### 第 2 轮 reviewer 复验（2026-12-07，只验阻断项 + 4 处返工）
- **4 处 diff 无夹带**：`git diff --stat` 由第 1 轮 `342(+)/69(-)` → `380(+)/69(-)`，`-` 行数不变 ⇒ 无删除/改写；+38 = 任务书 +30（我第 1 轮记录 24 + engineer 第 2 轮返工记录 6）+ 代码 +8，8 行恰为 libc `harness_inputs += glob(*.h)`(+2 注释+1)、picolibc `crt0_includes`(+2)、ansibench(+2)、embench-tiny `source_roots`(+1)；`run_embench_user`/`run_llvm_ts`/`check_test_artifacts`/`manage_tests` 行数与第 1 轮逐一致（70/27/54/2）；任务书 `范围/验收/约束` 段零改动。
- **可达红（本人做，全程未用 git 还原）**：libc 用语料副本 + `--src`（不碰共享树）⇒ 冷 `rc=0 BUILD=1` → 改 `mtest.h` `rc=0 BUILD=1`（缓存 key 目录 1→2）→ `cp` 还原 md5 相等 `rc=0 HIT=1`；改 `tests/shared/asm/machine-tiny.inc` ⇒ picolibc/embench-tiny/ansibench 分别 `BUILD=2/1/1` → 还原（md5 `b7e37171…` 相等）⇒ `HIT=2/1/1`，全部 `rc=0`。
- **run.sh 全量**：`PASS=33 FAIL=0`、`RC=0`（新增 section I 十条全 PASS）；主工作树执行 ⇒ `refusing to run in the main worktree`、`RC=2`；自测日志原文 `longrace_sched PASS (123/123)`、`longrace PASS (45/45)`。
- **主树**：`git status --porcelain -uall | wc -l` ⇒ `0`（前后各一次）；任务树仍 10 项；共享语料 `status --porcelain` = 0 行；我的复验 worktree 已 `worktree remove --force`。
- **非阻断（按裁定）**：050 性能数字**未含** m20-infra-056（13:50 合入 master）效果——本轮 F 段 baseline 已是 `wall 13.6s / CPU 143.1s`（含 056），分支侧仍 `35.4s / 588.8s`，该 `delta` 属跨口径对比，不据此判红；完成区性能段亦为 056 合入前数据。
- **判决：Needs Revision**（唯一阻断项，与 4 处返工本身无关）
- `run.sh` section I 把注入写进**共享组件源树** libc-test 语料的 `src/common/mtest.h`（`printf >>`，违 AGENTS §3「共享树只读/单写者」、§4「优先在临时树注入」）。本人只读采样器实测 `14:21:20–14:21:46` 共 **27 次 ` M src/common/mtest.h`**，其前后均 clean；该窗口内 `make check → check-patch-tree → check_patch_set → check_source_invariant` 的**断言⑦（`git status --porcelain` 必须干净）**会对并发会话假红。且 section I 位于约 11 min 脚本尾部，超时被杀即**永久留脏**、全仓 L1 持续红（备份在证据注入目录但无自动还原）。
- 改法：libc 这条改用**语料副本 + `--src <副本>`** 注入（本人已实测 `rc=0 BUILD=1` → 还原 `HIT=1`），两条 `.inc` 注入本就在任务树内可保留；并给该注入加 `trap` 兜底还原。

#### 第 3 轮 engineer 返工（reviewer：证据注入违反共享树只读）
- libc 注入改为**语料副本**：`cp -a .work/source/libc-test` → 证据目录 `libc-corpus`，用 `--src <副本>` 跑驱动；**不再写 `.work/source/libc-test`**。证据内断言该目录 `git status --porcelain` 为 **0 行**；实跑：副本 warm rc=0 → 改副本 `mtest.h` ⇒ **BUILD=1（MISS）** → 还原 md5 相等 ⇒ **HIT=1**。
- `.inc` 注入仍改任务树 `tests/shared/asm/machine-tiny.inc`，但增加 `trap cleanup_inc EXIT/INT/TERM` 兜底还原，且注入前 `git diff --quiet` 检查基线干净；实跑 MISS/HIT 结果同前（picolibc BUILD=2→HIT=2，embench BUILD=1→HIT=1）。
- 已 `git merge master`（快进到 `f5516d5ee`，含 `m20-infra-056` 工具链摘要缓存）；性能口径重测为 3+3 次中位数（见完成区）。证据 `run.sh` 全量 **PASS=35 FAIL=0**；`.work/source/libc-test` 与主树均 0 行脏。

#### 第 3 轮 reviewer 复验（2026-12-07，只验上轮阻断项：证据脚本写共享源树）
- **共享树零写入（本人实测）**：1 s 粒度只读采样、跨**两次**完整 `run.sh` 共 **1484 次** `git status --porcelain` ⇒ **`samples=1484 dirty_samples=0`**；读代码：全文仅 4 处出现共享源树（1 注释 + `cp -a` 的**源** + `git status` 读 + 该断言），**无任何写**；新增断言「共享语料 stays clean (git status 0)」实跑 PASS。
- **trap 生效（本人伪造中断）**：后台起 `run.sh`，轮询到 `.inc` 注入后 `kill -TERM 3123664` ⇒ 4 s 后脚本退出、`tests/shared/asm/machine-tiny.inc` md5 `7811a086…` → **`b7e37171…`（与注入前逐字节相等）**，`git diff --quiet` 干净；被杀那次已跑完 section I 前 5 条 PASS。
- **全量证据**：`run.sh` ⇒ **`PASS=35 FAIL=0`、`RC=0`**（section I 十二条全 PASS）；主工作树执行 ⇒ `refusing to run in the main worktree`、**`RC=2`**。
- **范围/主树**：`git status --porcelain -uall | wc -l` ⇒ **`0`**；任务树仍 10 项；`git diff --numstat` 八个代码文件与第 2 轮**逐一致**（29/135/32/70/42/27/54/2）⇒ **代码零变化**，只多任务书 +15（我第 2 轮记录 10 + engineer 第 3 轮记录 5）；`范围/范围收紧/验收` 段与 HEAD 逐字一致，`约束` 仅多一个空行分隔。
- **数字复核（同一 master `f5516d5ee`，含 056）**：3+3 中位数 warm cached **`wall 13.3 s / CPU 137.7 s`**、三次均 **`BUILD=0 / HIT=20`**；baseline `wall 13.5 s / CPU 140.4 s`（三次均无 cache 行），逐例 verdict 一致、`rc_nonzero=[]`。工程师报 `13.3 s / 134.8 s`：**wall 精确复现**；CPU 我测 137.7（我三次 136.8–140.6），差 2.9 s 属运行间噪声、非硬编码断言。
- **口径说明（不跨口径下结论）**：评**缓存**只能同为「有 056」比 ⇒ 我测 `137.7 vs 140.4 s`（−2.7 s ≈ −1.9%）、完成区记 `134.8 vs 142.3 s`（−5.3%），两者同量级、均为噪声级；评 **056** 只能同为「未缓存」比 ⇒ 第 1 轮无 056 基线 `590.0 s` → 本轮 `140.4 s`（−76%）。本分支已快进并入 056，故本轮 warm 数字**已含** 056 效果；「未缓存+无 056」`35.5 s/590.0 s` 与「缓存+有 056」`13.3 s/137.7 s` **不可直接相减**。
- **判决：Accepted**
