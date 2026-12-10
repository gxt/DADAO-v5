# m20-gem5-022: gem5 SE `struct stat` 布局过期（128 B/32-bit nlink）+ doDup3 fd 泄漏

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-testcases-065`（triage）
**可并行分片**：否（`se_workload.cc` 同文件）
**预估**：3–5 h
**档位**：大改
**状态**：已验证
**执行环境**：本地

## 背景（`m20-testcases-065` 判定）

1. **stat 布局**：gem5 SE 用 128 B、`nlink` 32-bit 的旧 `struct stat`，内核已改 144 B/64-bit（abi 0.9.5）。探针实测：qemu `size=1181 uid=1000 nlink=1` vs gem5 `size=17592186044416 uid=0 nlink=4294967297000`；BE 错位推算三个观测值完全自洽。连带 6 例失败（stat / utime / llvm `buf_read` 用 `st_size` 被截成 0 等）。
2. **doDup3**：`se_workload.cc:1778-1801` 先 `::dup` 再多要一个宿主 fd，之后才 `closeFDEntry`；fd 表满时 `::dup` 先 EMFILE（实测 `dup(9) = -1 EMFILE`），Linux `dup2` 是原地替换、不占新 fd。

## 范围

1. 把 gem5 SE 的 `stat`/`stat64` 结构对齐到 144 B、`nlink` 64-bit（字段偏移与 `arch/dadao/include/uapi/asm/stat.h` 一致）；
2. `doDup3(oldfd, newfd, ...)`：先 `close`/替换 `newfd` 对应宿主 fd，再 `dup`（顺序对齐 Linux 语义）；
3. 覆盖其它复用同一结构体的 syscall（`fstat`/`lstat`/`statx` 若已实现，一并核）。

## 验收

- qemu vs gem5 同一探针：`size/uid/nlink` 完全一致（贴两平台输出）；
- `dup2` 到已占用 fd、fd 表满两种场景行为与 qemu 一致；
- 065 里归到 stat/dup3 的 7 例（6+1）在 gem5 上 PASS；
- 证据脚本「运行期证据目录内 `run.sh`」正例 PASS + 注入 FAIL（把结构改回 128 B ⇒ 红）。

## 约束

不改 `spec/`、契约（144 B 是既有 spec）；日志 `<任务ID>-<purpose>.log`；不提交 git。

## 完成区

**测试结果**：证据脚本（运行期证据目录内 `run.sh`）单次全量 `SUMMARY: PASS=69 FAIL=0`、rc=0：正例（探针 + 065 的 7 例 + pcompress2 + `check-patch-tree`）全绿，注入段（两处回退 ⇒ 探针红 ⇒ `cp`+md5 还原 ⇒ 回绿）全绿。
**修改文件**：`components/gem5/patches/src/arch/dadao/se_workload.cc.patch`（`make_patch.py` 重导出：1 written / 109 unchanged，`series` 110 不变）、`components/gem5/changelog.md`（M20 追加一条）、`components/gem5/README.md`（SE 文件 I/O 段：144 B stat + `dup3` 原地替换）、本任务书。运行期证据目录另有 `run.sh`/`inject.py`/`probe_stat.c`/`probe_dup.c`/`run/`/`inject/` 与全量日志。
**验收结果**：
1. stat：qemu 与 gem5 的 `stat`/`lstat`/`fstat`/`fstatat` 输出逐字节相同 —— `stat size=1181 mode=100664 uid=1000 gid=1000 nlink=1 blksize=4096`（4 个入口各 1 行，`diff` rc=0）。
2. dup：占用槽替换、共享偏移、被替换文件仍 1 B、CLOEXEC、`dup3` 同 fd EINVAL 全 1；宿主 `ulimit -n 1024` 下填满 fd 表后 `dup`=EMFILE 而 `dup2` 成功（`dup2_after_full_ok=1`），与 qemu 及宿主 x86 oracle 逐行一致。
3. 065 归到本根的 7 例 gem5 全 PASS：libc `functional/stat`、`functional/utime`（atomic+timing）、`regression/daemon-failure`（atomic）、llvm `MultiSource/Applications/d`（atomic+timing）。
4. pcompress2（`m20-gem5-024` 定位的 CFX11 根因）：gem5 `PASS`，`stdout: 82292 B sha256=97392e6236…`，与 qemu 参考同尺寸同 sha256（`run_seconds=1118`，`--gem5-timeout 3600`）。
5. 门控：`check-patch-tree`（以任务私有源树为根）12 个补丁集 486 patches OK、gem5 段 0 problem；`--source-state gem5` = `HEAD=f09a364 count=1 clean=True content=OK`。
6. 注入：结构回 128 B + `dup` 先行 ⇒ `stat size=17592186044416 … uid=0 nlink=4294967297000`、`dup2_after_full_ok=0`（EMFILE）；还原后 md5 相同、重建回绿。
**新发现/坑**：① gem5 的 guest `RLIMIT_NOFILE` 是模拟器内部限额，guest `setrlimit` 不调宿主 `setrlimit`；复现「fd 表满」必须从宿主侧 `ulimit -n 1024` 包裹 gem5，否则宿主 1048576 的表不空、旧 `::dup` 仍成功（首轮注入因此不翻转，实测 `dup2_after_full_ok=1`）。② 只比「qemu vs gem5 输出一致」会漏「两侧同错」：首版探针漏生成样本文件时 `diff` 仍绿，靠 size/uid/nlink 的独立计数断言（4/4）才抓到。③ 组件私有树首次构建若从共享 build 目录 `cp` 过来仍全量重编（路径/cwd 变），全量约 17 min；此后每次注入重建（1 文件+link）约 1.5–2 min。④ pcompress2 的「CFX11」是 guest `SIGSEGV` 的 128+11 显示，根因 `st_size` 截断成 0，与本件同源、非 CPU 模型。⑤ `statx` 在 SE 未实现（只在参数掩码表），`fstat`/`newfstatat`/pipe 合成 stat 共用同一 packer，故无第二处。
**遗留问题**：① `dup2` 替换目标槽时未丢弃其 POSIX 记录锁（Linux 会丢弃；旧实现同样未做、无回归，tset 未覆盖）；② `doDup3` 在「目标槽是 pipe、且宿主 fd 表也满」时仍会 `EMFILE`（Linux 会成功；该组合语料不可达，修复需破坏原子性重试）；③ `statx` 仍是 `fatal`（既有能力面，不在本任务）。

## 审阅记录 → 第 1 轮 engineer 自审

**审查方式**：自主逐行审查 `se_workload.cc` 的两处改动（偏移表/打包宽度/`doDup3` 各分支）＋逐条核对证据脚本断言的「可达 FAIL」，注入段真实回退两处并实跑。

| 检查点 | 结论 |
| --- | --- |
| 偏移与 spec | `contract-abi`「stat 家族类型均 8 字节、自然对齐」+ DADAO uapi `stat.h` 逐字段核对：`nlink@24`/`uid@32`/`gid@36`/`rdev@40`/`size@56`/`blksize@64`/`blocks@80`/`mtime@104`/`ctime@120`，sizeof 144；未改 spec/契约 |
| 覆盖的入口 | `doFstat`（宿主与 pipe 合成）、`doNewfstatat`（`AT_EMPTY_PATH`/`lstat`）共用 `packGuestStat`；`statx` 仍 `fatal`（未实现，非本次面） |
| `doDup3` 分支 | 目标槽有宿主 fd ⇒ 宿主 `dup2` 原地接管（不占新 fd）；目标为 pipe/空槽 ⇒ 先 `dup`；pipe→pipe 走 `clone()`；`host_reused` 时不再 `closeFDEntry`（避免关掉刚接管的 fd）；pipe 槽被覆盖时 `shared_ptr` 析构正确减引用 |
| 错误序 | flags→`EINVAL`、同 fd→`EINVAL`、范围/`RLIMIT_NOFILE`→`EBADF`、旧 fd 无效→`EBADF`，与 Linux 可观测结果一致 |
| 可失败性 | 注入段实测：128 B 布局 ⇒ size/uid/nlink 错值、`dup` 先行 ⇒ `dup2_after_full_ok=0`；复原后回绿 |
| 计数口径 | 探针断言按入口数现场 `grep -c`（4/4）；pcompress2 的 82292 B 是 oracle 值，同时与该次 qemu 实跑逐项比对 |
| 副作用 | 只在任务私有源树/私有 build 与运行期证据目录内写；`spec/`、契约、qemu、RTL 零改动；主树 0 行 |

finding 处置：

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 注入段 dup 不翻转（宿主表 1048576 不空，旧 `::dup` 成功） | ✅已修 | 证据脚本用宿主 `ulimit -n 1024` 包裹两台引擎（新 `lowfd`），与 065 节点环境一致 | 注入段 `dup2_after_full_ok=0`、`dup2_after_full_errno=24` |
| F2 首版探针未生成样本文件，两侧同错时 `diff` 仍绿 | ✅已修 | `run_probes` 现场生成长 1181 B 样本；新增 4 个独立计数断言 | 修复前 4 条 `stat-*-*` FAIL；修复后 4/4 PASS |
| F3 注入段 uid 期望误写 1（实为 4 个入口） | ✅已修 | 期望改 4 | `inj-stat-uid-wrong expect=4 actual=4` |
| F4 `doDup3` 目标为 pipe 且宿主表满时仍 `EMFILE` | ⏸延后 | 未改（语料不可达；修复需关闭目标后重试，破坏原子性） | 已记入遗留问题② |
| F5 替换目标槽未丢弃其 POSIX 记录锁 | ⏸延后 | 未改（旧实现同样未做，无回归） | 已记入遗留问题① |

**判决**：无未修 finding（F4/F5 为已披露的延后项），状态置 `待验收`。

## 审阅记录 → 第 1 轮 reviewer 验收

**方式**：独立重跑证据脚本（默认全量 + 主树/软链内拒绝）＋独立注入一处**非 `inject.py`** 的反例＋逐行核 `GuestStat*` 偏移与 `doDup3` 分支＋核补丁导出一致性；未改分支、未提交、主树 0 行。

**重跑记录（本人命令 + 真实输出/退出码）**

1. 仓库根执行运行期证据目录内的 `run.sh`：`SUMMARY: PASS=69 FAIL=0 (mode=default)`、`EXIT=0`；`stat-output-identical=0`、`dup-output-identical=0`、`qemu-matches-host-oracle=0`、065 的 7 例 `pass` 各 1（libc `stat`/`utime` atomic+timing、`daemon-failure` atomic、llvm `d` atomic+timing）、`pcompress2-size-82292=82292`、`pcompress2-sha-matches-qemu=97392e62360f06fa…42c4e0c`、`check-patch-tree=0`、`check-source-state-gem5=0`；注入段 `inj-stat-size-wrong=0`、`inj-stat-uid-wrong=4`、`inj-dup2-after-full-red=1`（`dup2_after_full_ok=0`、`dup2_after_full_errno=24`）、`restore-md5-equal=a5e8ae8fc49ace64fd70dbc849928ed2`、`restore-stat-green=0`、`restore-dup-green=0`。
2. 同脚本在主工作树执行：`run.sh: refusing to run in the main worktree`，rc=2；在证据目录内执行（cwd 经软链解析到主树）同样 rc=2 ⇒ 合 ISS-left-019（根由 cwd 推导并比对 `worktree list` 首项）。
3. `DADAO_SOURCE_ROOT=<任务私有源树> python3 tools/infra/check_patch_tree.py`：`12 patch set(s), 486 patches OK`、problem 计数 0，rc=0；`--source-state gem5`：`HEAD=f09a3642039e count=1 clean=True expected=1 content=OK`，rc=0。
4. `python3 tools/infra/check_component_changelog.py`：`check-component-changelog: PASS`，rc=0；`make check-knowledge-refs`：PASS，rc=0（本记录写入后重跑）。
5. **独立注入**（`GuestStatNlink 24→20`，与 `inject.py` 的 128 B / dup-first 两处不同）：`run.sh --inject` ⇒ `[FAIL] source-nlink-offset expect=24 actual=20` 等，`SUMMARY: PASS=21 FAIL=10`、rc=1；`cp`+md5 还原（`a5e8ae8f…`、私有树 `git status` 空）→ 重建 `BUILD_RC=0` → `run.sh --inject` ⇒ `SUMMARY: PASS=31 FAIL=0`、rc=0。
6. stat 四入口 qemu 与 gem5 逐字节同（`diff` rc=0，`size=1181 mode=100664 uid=1000 nlink=1 blksize=4096` 各 4 行）；dup 探针 gem5 == qemu == 宿主 x86 共 19 行全同（`dup3_same_fd_einval=1`、`shared_offset=3`、`replaced_file_size=1`、`fill_emfile=1`、`dup_after_full_emfile=1`、`dup2_after_full_ok=1`），两台引擎均被宿主 `ulimit -n 1024` 包裹。

**约束核验**：变更集 = 4 文件（补丁/changelog/README/本任务书），与完成区「修改文件」逐项对账一致；`spec/`、契约、qemu、RTL 零改动；`series` 110 行未动；补丁 5 个 hunk、7355→7384 行，抽出内容与私有源树 md5 相同；`master..HEAD` 空（未提交）；主树 `git status -uall` 0 行；前后两次快照（status + 4 文件 md5）分别 `STATUS_IDENTICAL` / `MD5_IDENTICAL`。

**特别判断**

- **144 B 的波及面**：`GuestStatSize` 只有 3 个消费者——`doFstat` 宿主分支、pipe 合成 stat、`doNewfstatat`（含 `AT_EMPTY_PATH`/`lstat`），全部走同一 `packGuestStat` 且 `memset` 整 144 B，缓冲区一律 `raw[GuestStatSize]`；`statx` 只在参数掩码表、派发落 `fatal`（未实现，changelog/本任务书已记），libc-test 无 statx 用例 ⇒ 无第二处打包点、无新增崩溃面。
- **记录锁遗留**：guest 锁表按 (dev,ino,owner) 记、仅 `doClose` 调 `dropProcessLocks`；旧 `doDup3` 走的 `FDArray::closeFDEntry` 本来就不碰锁表，新实现跳过该调用后与旧版同为「不丢锁」⇒ 无回归；全语料（`tests/`、libc-test 源）无 `F_SETLK`+`dup2` 组合（`functional/fcntl` 只锁不 dup2、`daemon-failure` 只 dup2 不加锁）⇒ 语料层面不会出错。
- **同源限制**：`dup2` 目标为**空槽**且宿主 fd 表满时仍 `EMFILE`（遗留②只写 pipe 槽），与旧实现相同、非回归；`--guest-stdout stdout` 形态会把宿主 fd 1 接管，本项目默认 `/dev/stdout`（每次 `openOutputFile` 新开宿主 fd）不可达。

**非阻塞 finding**：① README「已知限制」未列 `statx` 仍 `fatal`（changelog 与本任务书已记）；② `private-tree-clean` 断言未捕获 stderr，`git` 自身报错时会假绿（实测该树为正常 checkout，当前不可触发）。

**判决**：**Accepted** —— 验收命令块在本人重跑下全绿、任务书 7 条验收/约束无违反；上述 finding 均为文档级/既有能力面，交 architect 收尾处置。
