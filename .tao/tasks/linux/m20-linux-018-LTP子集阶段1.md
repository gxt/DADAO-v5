# m20-linux-018: LTP 子集阶段 1（mm/fs/ipc/sched）

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-testcases-053`（软依赖：其 3 轮 ltp 复测已证当前 14 例子集在 qemu Vast 上稳定 PASS，是阶段 1 扩张的基线结论；不依赖其运行期产物）
**可并行分片**：否（本地 QEMU 单机长跑，共享内核/initramfs/suite 镜像与 `.config`、LTP 组件 `.work/source/ltp` + `components/ltp/patches` 单写者写面；不占节点）
**预估**：6–8 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（QEMU system `-M kaiwu-vast`；`JOBS=48`（64×3/4，`free -g` 可用 108 GiB，<8 GiB 才降档并记次数）；长跑用后台 + 日志 + `*.EXIT`；不占节点）

## 用户裁定（2026-12-04）

> 全量 LTP 按上游 `runtest/<子集>` 分子集（66 个，约 4237 条；`syscalls` 1922、`mm` 93、`fs` 86、`sched` 20）。**分阶段推进测试，先做阶段 1**：`mm` + `fs` + `ipc` + `sched` 四个子集（约 200 条）。

## 背景

当前 LTP 子集 = `tests/unit/linux/suite/ltp/suite.yaml` 的 14 例（`m18-linux-006`），14 例全 PASS、`triage.yaml` 空；`m20-testcases-053` 已证其 3 轮稳定。本任务把 LTP 覆盖从 14 例手工子集扩张到 runtest 的四个**上游整子集**：`mm`（93 条）、`fs`（86 条）、`syscalls-ipc`（68 条，即用户说的 `ipc`）、`sched`（20 条），机械计数共 **267 条**（用户估「约 200」为量级，以 267 为准，见「待裁定」）。目标不是全绿，而是**真实跑完 + 分诊**：稳定 PASS 入 `suite.yaml`，其余按类登记，不改内核/测试语义。

## 范围

1. **候选生成**：从 `.work/source/ltp/runtest/{mm,fs,syscalls-ipc,sched}` 机械派生候选清单——处理 `-a/-v/-p` 等参数、同一 `prog` 的多 tag（`mmap21_01/02`）、helper 依赖（`mmap1/mmap2/mmstress`、`run_sched_cliserv.sh`/`sched_stress.sh` 等脚本、`growfiles` 的 `$TMPDIR`），去重并落一份「runtest 条目 → suite.yaml 字段（id/dir/prog/timeout）」映射；**不含 datafiles/`LTPROOT`/安装树依赖的优先**（有该依赖的在映射里标记为 `SUITE_ENV` 候选，不阻塞其余）。映射落 `tests/unit/linux/suite/ltp/candidates-stage1.yaml`（入库，供阶段 2+ 复用）。
2. **批量跑与分诊**：`run_suite.py --suite ltp --expect candidates-stage1.yaml --skip-checks`（或按子集分批镜像）在 qemu Vast 跑全部候选；每条给 `PASS/TCONF/FAIL/SKIP` 等 verdict 与归类；**TCONF 必须写原因**；非 PASS 按 triage 四类（`KERNEL_BUG`/`TEST_ADAPT`/`UNSUPPORTED`/`SUITE_ENV`）分类 + 证据 + 复评条件。
3. **入子集**：稳定 PASS 写入 `tests/unit/linux/suite/ltp/suite.yaml`（带 `note` 依据）；不稳定/FAIL 不入，保留在候选清单与分诊记录。
4. **不改内核/测试语义**；不改 LTP 上游源码（如需适配，补丁走 `components/ltp/patches` 一文件一补丁并说明，`docs/Process-01`）。

## 接口规范

- 输入：`.work/source/ltp/runtest/{mm,fs,syscalls-ipc,sched}`；`tests/unit/linux/suite/ltp/suite.yaml`（14 例）+ `triage.yaml`（空）；构建器 `tools/linux/suite/build_ltp.py`、runner `tools/linux/suite/run_suite.py`、校验 `tests/unit/linux/suite/check_suite.py`。
- 输出：
  - `tests/unit/linux/suite/ltp/candidates-stage1.yaml`：候选清单（267 条映射 + 每条 verdict/排除原因，`note` 载参数处理/helper/datafiles 依赖与分诊依据）。
  - `tests/unit/linux/suite/ltp/suite.yaml`：只新增稳定 PASS 用例（`id`/`kind: ltp`/`dir`/`prog`/`timeout`/`expect: PASS`/`note`）。
  - `tests/unit/linux/suite/ltp/triage.yaml`：沿用现有机制，只服务**正式 suite.yaml 内**非 PASS 用例（阶段 1 只入 PASS，理应保持空；见「待裁定」）。
  - 运行期 `results.json`/`summary.txt`/逐启 console（落运行期证据目录）。
- 约束：不改 `components/linux/**`、`tests/**` 判据、`spec/`、`.tao/contracts/`、QEMU 模型；不改版本号；不套用 RISC-V/x86/ARM 经验（DADAO 页 64 KiB、大端）；独立 worktree（分支 `m20-linux-018`）；实现阶段不提交 git；还原一律 `cp`+md5。

## 验收标准

1. 阶段 1 四个子集在 qemu-system Vast 上真实跑完：贴 `summary.txt`/`results.json` 统计（总条数、PASS/TCONF/FAIL/SKIP 计数、退出码）。
2. `check_suite.py --suite ltp --latest` rc=0。
3. 扩张后 `suite.yaml` 条数与现场一致（`grep -c '^  - id:'` == 14 + 稳定 PASS 数）。
4. 每条非 PASS（无论是否入选）有分诊记录：TCONF 写原因、FAIL 按类登记（正式 suite.yaml 内 → `triage.yaml`；被排除候选 → `candidates-stage1.yaml`）。
5. 证据脚本固定名 `run.sh`（落运行期证据目录），含**复跑一次**（两轮 verdict 一致才判稳定 PASS）。
6. **不接 L2/L3**（用户口径：先跑通再评估）。
7. 体例：完成区 ≤30 行；日志 `<TASK-ID>-<purpose>.log`；不提交 git。

## 待裁定

1. **条数口径**：用户估「约 200」，机械计数 `mm`93 + `fs`86 + `syscalls-ipc`68 + `sched`20 = **267**；`ipc` 对应 runtest 目录 `syscalls-ipc`（无独立 `ipc` 子集）。本任务书按 267 候选全集推进，若口径有误请主会话转达。
2. **triage 语义**：现有 `check_suite.py` S3 只校验「正式 suite.yaml 内的非 PASS 有 triage 行，且无过期行」（PASS 不得留台账）。故「被排除候选（FAIL/不稳定）的分诊」落 `candidates-stage1.yaml`（复用 triage 四类语义），正式 `triage.yaml` 保持只服务 suite.yaml 内非 PASS——阶段 1 目标下应为空。若用户希望被排除候选也进正式 `triage.yaml`，需先调整 S3 判据，本任务按「不调整判据」默认解读执行。
3. **候选清单落点**：`tests/unit/linux/suite/ltp/candidates-stage1.yaml` 为架构师选定落点（与 suite.yaml/triage.yaml 同域、供阶段 2+ 复用）；如改为运行期目录，请主会话转达。

## 完成区

**测试结果**：机械派生 218 条（`runtest/mm`74、`fs`73、`syscalls-ipc`57、`sched`14；任务书 267 与锁定 LTP 树不符，按现场 218）；201 可构建、17 脚本/安装树排除、47 构建失败；154 例在 QEMU Vast 跑两轮，逐例 verdict 两轮完全一致：PASS 80、TCONF 23、TBROK 26、SIGNAL 5、FAIL 14、TIMEOUT 4、HOST_TIMEOUT 2。正式 `suite.yaml` 14→94（新增 80 条两轮稳定 PASS），`triage.yaml` 保持空；扩张后官方套件两轮均 **94/94 PASS**。
**修改文件**：`tests/unit/linux/suite/ltp/candidates-stage1.yaml`（新增 218 条映射+verdict/分诊）、`tests/unit/linux/suite/ltp/suite.yaml`（+80）、`tools/linux/suite/suite_init.c`（MAX_CASES 64→512）、`tools/linux/suite/build_ltp.py`（库指纹纳入 musl libc.a，防重建后旧二进制）。`tools/linux/suite/run_suite.py` 取 master 版（m20-linux-019 的 `--reuse-kernel`/`SUITE_BOOTROM` + m20-linux-021 的 external-initrd/fanotify OOM 检测），本件不单独改（合并后与 master 零差异）。
**验收结果**：`run.sh`（全节点队列 + 官方双跑 + 注入自检 + 门控）全绿；`check_suite.py --suite ltp --latest` rc=0；官方两轮 verdict 一致且全 PASS；`check-patch-tree` 12 集 486 patch / 0 problem；`check_issues.py` rc=0（现场解析 4 open/209 closed）；`check-linux-k6`、`check-linux-k0` rc=0。队列式调度（用户裁定后）：19 个 per-shard 镜像、4 节点、10 slot/节点、35 个 `(shard,round)` 工作项、最长的先发、无轮次屏障；实测并发峰值 35 qemu、墙钟 346.7 s、最长单项 307.4 s（hackbench/fs_fill 片）、最长单例 `read_all_sys` 60 s；与旧 1 qemu/节点单轮（mm 56 例约 8 min）相比约 6×。
**新发现/坑**：① musl 重放后 LTP 库指纹不含 libc.a，旧二进制会在新内核上 TPASS 后 SIGSEGV（read01 等），已把 musl hash 纳入 `library_stamp`；② 期间共享内核源树被其它任务重放（内核 # 变化），已整轮重跑并记录；③ `fs_fill` 在 ramfs 上触发 OOM 会毒化同片后续用例，已把该片重排为 acl 在前、fs_fill 最后；④ LTP `tst_kconfig` 找不到内核 config，导致 16 例 TBROK；镜像无 `/bin/rm`、`/bin/true`，且 supervisor 不转发 runtest 参数（read_all/mmapstress 等 9 例）；⑤ **单镜像 + cmdline 切片方案按用户裁定停止**：机器 `append`/`initrd` 未在 `hw/dadao/dadao-machine.c` 接线，改 QEMU 模型超出本件范围；相关 `suite_init.c`/`run_suite.py` 改动已 `cp`+md5 还原，外部 initrd 另立任务；⑥ 无 pkill -f、无 git checkout/restore、未提交。
**第 1 轮返工处置**：① 已 `git merge master`（38 提交）；`tools/linux/suite/run_suite.py` 两侧都改了同一特性，按语义取 master 的超集版本（`SUITE_BOOTROM`/`--reuse-kernel`/条件 restore 全保留，另有 cpio/manifest 可选与 `reused` 记录），本件工作树不再单独改该文件；未用 checkout/stash。② 合并后 `check-patch-tree` 复跑 **486/0 rc=0**；`run.sh` 标签改为从输出解析条数，B 段基线改为脚本内冻结的 m18 14 例快照（不再取 `HEAD`，squash 后不假红）。③ 任务书重复「## 完成区」已删；`run_queue.py` docstring 8→SLOTS(10)。④ 重跑 `run.sh` 全绿（含 486/0、k6、k0、check_issues）。
**第 2 轮返工处置**：① 已 `git merge master`（5 提交，含 `m20-integ-016` 外部 initrd）；本件 4 个未提交文件与 master 改动不相交，快进合并成功，`tools/linux/suite/run_suite.py` 取 master 新版（保留 external-initrd 模式，其 `SUITE_BOOTROM`/`--reuse-kernel` 语义未变）。② 合并后 `check-patch-tree` **486/0 rc=0**；`run.sh` 全量 **rc=0**（A–F 全绿，官方两轮 94/94 PASS、注入自检、k6/k0、check_issues 现场 4 open/209 closed 均过）。③ **reflog 22:41:25 `reset: moving to HEAD` 的如实说明**：当时用的是 `git reset --soft master`（分支指针前移）紧接着 `git reset`（**mixed**，写出的就是这条 moving to HEAD），**不是 `--hard`**；目的是在“未提交且 `run_suite.py` 两侧同改、禁 stash”的约束下把分支对齐 master 并保住工作树。mixed 不动工作文件——该命令后 `git status` 仍列出 4 改 1 新，`--hard` 会清掉它们且不会留下这些修改，可据此排除 hard。随后工作树内容仍是旧 HEAD 快照，不能用 checkout/stash 刷新，于是 `cp` 备份 6 个文件（`merge-backup/` + MD5）后 `git worktree remove --force` 重建原 worktree，再按备份回填、md5 对账。**披露**：`--force` 会丢弃该 disposable worktree 的旧文件，本次内容全部由 `cp` 备份保证不丢（MD5 逐一相等）；它不属于 `reset --hard`，但是破坏性动作，特此如实记录，不辩解。
**第 3 轮返工处置**：① 已 `git merge master`（2 提交：`4af955129` m20-testcases-060、`99fc7b98c` m20-linux-021）；本件 5 个交付文件与 021 改动落在不相交 hunk，ort 自动合并无冲突：`suite_init.c` 同时保留 021 的 `tmpfs size=512M`/`KCONFIG_PATH=/boot/config` 与本件 `MAX_CASES 512`（diff vs master 仅 MAX_CASES 64→512）；`build_ltp.py` 同时保留 021 的 `IOCTL_SHIM`/`_case_stale` 与本件 `musl_libc` 指纹（diff vs master 仅 musl 段）；`run_suite.py` 取 master 版（含 external-initrd + 021 OOM 检测，与 master 逐字节一致）。② 合并后复跑全绿：`check-patch-tree` **486/0 rc=0**；`run.sh` 全量 **rc=0**（A–F，官方两轮各 **94/94 PASS**、注入自检、`check-linux-k6` **111/111**、`check-linux-k0` **146/146**（K12 apply-series 幂等、HEAD 未变）、`check-issues` 现场 **3 open/210 closed**）；`check-knowledge-refs` rc=0；`check-source-state` linux `content=OK`。③ `git merge-base --is-ancestor master HEAD` 为真。④ 订正完成区 `run_suite.py` 表述（021 后取 master 版）、备份清单 MD5 补 `task.md`。

**遗留问题**：无（不接 L2/L3）。非 PASS 均在 `candidates-stage1.yaml` 按四类登记（KERNEL_BUG：mtest06/semop02/shmt10/shm_test01/ftest03/04/05/07/08；其余 TEST_ADAPT/UNSUPPORTED/SUITE_ENV）；`openfile01` 线程退出期偶发 SIGSEGV（一轮 PASS、两轮失败）按不稳定排除并记 SUITE_ENV 复评条件；后续可做镜像补 `/boot/config-*`、argv 转发、`/bin` 基础工具。


## 审阅记录

### 第 1 轮 engineer 自审（2026-12-04）

逐行审了 5 个改动文件 + 证据脚本。发现并处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| candidates 的 `args` 取自 `text.find(prog)`，命中 tag 前缀（`mmap21_01`） | ✅已修 | derive.py 改为按 token 定位 program | `mmap21_01 args='-m 10000'` |
| stable PASS 集变化后（openfile01 抖动）suite.yaml 残留旧条目 | ✅已修 | 文本删 `ltp-openfile01` 块 | suite 94=14+80；finalize added=0 |
| run.sh 注入脚本把 str 当 Path | ✅已修 | `Path(sys.argv[1])` | run.sh E 注入 rc=1、还原 md5 一致 |
| fs_fill 在 shard 中先跑，OOM 毒化后续 acl 用例 | ✅已修 | fs-s4 重排 acl 在前、fs_fill 最后并重建镜像 | 该片两轮无 MISSING |
| musl 重建后 LTP 库指纹未覆盖 libc.a，旧二进制假红 | ✅已修 | library_stamp 增加 musl hash | read01 重建后 PASS |
| 单镜像方案改动残留（suite_init 切片/run_suite stdin） | ✅已回退 | `cp` 备份还原 + md5 对照 | suite_init md5 31e7fa9…；run_suite 无 SUITE_SLICE |
| 证据脚本未含 check-patch-tree/check-issues | ✅已补 | run.sh F 段追加两项 | 486/0、rc=0 日志 |

判决：全部 finding 已修，标 `待验收`。未修项：无。

### 第 1 轮 reviewer 验收（2026-12-04）

**重跑记录**（判决只基于我自己的执行；证据脚本 = 运行期证据目录内的 `run.sh`，在任务 worktree 执行）
1. `run.sh`（全量，含门控）→ `RC=1`：A/B/C、D1/D2、D-verdicts、E×4、F 的 k6/k0/issues 全 PASS，唯一红 = `check-patch-tree rc=2`。
2. `check-patch-tree` 我方独立重跑共 3 次，均 rc=2：`chipyard:generators/testchipip: assertion ⑨: src/main/resources/testchipip/csrc/uart.cc changed by HEAD but absent from the patch set` → `1 problem(s)`。根因在并行提交：master `951f25191`（21:55:07）给 testchipip 补第 3 个补丁，共享源树 `.work/source/chipyard` HEAD 于 21:55:19 被推进；本分支落后 master 22 提交、series 仍 2 条。主工作树（master）实测 `12 patch set(s), 486 patches OK` rc=0（22:18:55）⇒ 合并后为 486/0，口径「485/0」须改 486。
3. `git merge master` 未执行：两侧都改了 `tools/linux/suite/run_suite.py` 且本件未提交，合并会被本地改动挡住；reviewer 不提交、禁 stash ⇒ 走「确认并行提交是否影响」分支，结论 = **影响**（见第 2 条），须 architect 先合。
4. 官方两轮（我方重跑）：`.work/build/linux-suite/runs/20261204T215322`、`20261204T220057` 与回绿轮 `20261204T222231`、`20261204T223004` 均 94 例 `{'PASS': 94}`；`check_suite --latest` rc=0；`check-linux-k6` 111/111、`check-linux-k0` 146/146、`check_issues` 5 open/206 closed 均 rc=0。
5. 独立注入：向 `suite.yaml` 追加不存在用例 → `run.sh --skip-gates` → `FAIL (9 check(s)) RC=1`（B、D1、D2、D-verdicts、E-check_suite、E-restored 全红）；`cp`+md5 还原 `7bac9637…` 与注入前相等 → 重跑 `run.sh --skip-gates`：A–E 全回绿，仅 `check-patch-tree` 仍红（同第 2 条环境根因）。
6. 快照对账：6 个改动文件 md5 与审查前逐一相同、`git status` 与审查前逐行相同、HEAD 仍 `66683d568`（未提交）；`make check-knowledge-refs` rc=0。

**约束核验**：① 候选口径：我独立数锁定树 runtest 非注释行 = 74/73/57/14 = 218，与完成区一致；201=218−17、154=201−47；17 条 = SKIP 中不在 `build-failed.json`（47）者，逐条带 evidence/recheck；267 与锁定树的差异完成区 + 证据 README 有解释。② 两轮：`round1/round2.json` 154 例逐例相同（PASS 80/TCONF 23/TBROK 26/SIGNAL 5/FAIL 14/TIMEOUT 4/HOST_TIMEOUT 2）；抽 10 例回读节点原始 `results.json`，全量 154 例 raw↔merged↔candidates 0 差异（3 个 wedge 只跑 r1，r2 由合并镜像）。③ suite 14→94（yaml 计数 94，新增 80 全带 note）、`triage.yaml` rows=0；stage2/3 是独立 yaml 且 `suite_cases.SUITES` 只注册 kselftest/ltp，`--suite ltp` 只读 `suite.yaml` ⇒ 隔离未破。④ 并行：19 shard×2 + 3 wedge = 35 项、4 节点×10 slot；节点日志显示每节点全部项同秒启动、r1/r2 同秒启动（无轮次屏障）、各节点 busy 区间无 >30 s 缝隙、空转事件只在队列排空后（40 slot ≥ 35 项，属容量空闲）；墙钟 346.7 s、最长项 307.4 s 与 `node-timings.json` 一致；节点时钟互差约 ±113 s，跨节点峰值 35 采信调度器计数 + 同秒启动佐证。⑤ 单镜像回退：`suite_init.c` vs master 仅 MAX_CASES 64→512（无切片残留，md5 `31e7fa9…` 与自审一致，主工作树为 64，差异即该声明改动）；`run_suite.py` vs HEAD 仅 `SUITE_BOOTROM`+`--reuse-kernel`+条件 restore；证据 README 的原因与 `.work/source/qemu/hw/dadao/dadao-machine.c` 的 `cmdline_base/size=0` 一致。⑥ 文件范围：`git status` 5 改 1 新与完成区一致，未动 `components/linux/**`、tests 判据、`spec/`、`.tao/contracts/`。⑦ 遗留：14 FAIL/4 TIMEOUT/2 HOST_TIMEOUT/5 SIGNAL/23 TCONF 全有 class+evidence+recheck，47 构建失败逐条在 candidates + `build-failed.json`，`fanotify04` 未出现（grep 0）⇒ ISS-m20-700 不涉及。

**非阻断 finding**：`run.sh` 标签写死「485 patches」（判据是 rc，合后应改 486）；`run.sh` B 段基线取 `HEAD:suite.yaml`=14，squash 合入后复跑会假红；任务书「## 完成区」标题重复两行；运行期 `run_queue.py` docstring 写 8 slot 与 `SLOTS=10` 不符。

**判决：Needs Revision**（唯一阻断 = `check-patch-tree` rc=2，非本件代码缺陷，交付物 md5 未变）。修改建议：architect 先在本分支提交后 `git merge master`（`run_suite.py` 两侧都改需取舍），再复跑运行期证据目录内 `run.sh`，预期 `486 patches / 0 problems` 并同步改标签；除该项外我方重跑全绿。

### 第 2 轮 reviewer 验收（2026-12-04）

**重跑记录**（判决只基于我方执行；证据脚本 = 仓库根执行运行期证据目录内的 `run.sh`，无参数）
1. `run.sh` → **`RC=1`**：A/B/C、D1/D2（我方两轮各 94 例 `{'PASS': 94}`）、E×4（注入 rc=1 + `cp` 还原 md5 `7bac9637…` 相同）、F 的 k6/k0/issues 全 PASS，唯一红 = `F check-patch-tree … actual=rc=2 count=unparsed`。
2. `make check-patch-tree` 我方 3 次：23:07 `rc=0`、`12 patch set(s), 486 patches OK`（**第 1 轮阻断确已消**）；23:26（`run.sh` 内）与 23:31 复跑均 `rc=2`、`10 problem(s)`（qemu⑥×1、gem5⑨×4、gem5⑥×4 等）。根因 = 并行会话 23:18 合入 m20-integ-016 推进共享源树（改 `components/{qemu,gem5,linux}/patches` 共 7 个补丁），本分支落后 master 5 提交（22:43–23:18，均晚于 22:41 的 merge）；**主工作树（master）同刻亦 `rc=2`、`4 problem(s)`**（linux 源树在飞）⇒ 当前无分支能过该门控，非本件缺陷。
3. `git merge-base --is-ancestor master HEAD` → **`rc=1`**（落后 5 提交；本分支领先 master 0 提交）；该 5 提交与本件 5 个改动文件**零重叠**（`comm` 交集空）。
4. 返工手段：reflog 仅 `branch / merge master: Fast-forward / reset: moving to master`，无 `checkout:` 条目、`git stash list` 空；4127 个 tracked 文件 mtime 全落 22:41:22.94–23.48（0.54 s）+ `.work` 软链 22:41 ⇒ 与「重建 worktree」一致；22:41:25 有 `build_ltp.py`/`suite_init.c`/候选清单回写 ⇒ `cp` 备份还原成立。**同秒另有 1 条 `reset: moving to HEAD`**，reflog 不分 soft/mixed/hard ⇒ `reset --hard` 无法证实亦无法排除（待 engineer 说明该条命令）。
5. 交付物：`suite_init.c md5=31e7fa9a…`（vs master 仅 `MAX_CASES 64→512`）、`build_ltp.py` 的 `library_stamp` 已含 `musl_libc` 指纹、`suite.yaml`=94、候选 218（mm74/fs73/ipc57/sched14）、`triage.yaml` rows=0、`run_suite.py` vs master **零差异**且 `--reuse-kernel`/`SUITE_BOOTROM` 在位（由 master 的 m20-linux-019 版本提供，功能未丢）。
6. 不回归：两轮 154 例 verdict 逐例相同 = 80/23/26/5/14/4/2；`check_suite --latest` rc=0（20/20）；`check_issues` rc=0（现场 `3 open/209 closed`）。
7. `run.sh` 修正核：F 段 `patch_count` 现场 `grep -oE '[0-9]+ patches OK'` 解析（脚本内无 485/486 字面量）；B 段 14 例基线为脚本内冻结集，与 master 原始 `suite.yaml` 的 14 个 id **逐一相同** ⇒ squash 合入后不假红。
8. 独立注入：追加不存在用例 → `run.sh --skip-gates` → **`FAIL (8 check(s)) RC=1`**（B/D1/D2/D-verdicts/E-check_suite/E-restored 全红）→ `cp` 还原 md5 与注入前相同。
9. 快照对账：`git status` 5 改 1 新、7 个文件 md5、HEAD `ddfa7d25a` 与审查前逐项相同；未提交、未 stash。

**非阻断 finding**：① `run.sh` 的 check 名写死「5 open / 206 closed」，现场 3/209（master 并行提交所致），判据是 rc ⇒ 建议删掉写死数字；② 第 4 条那条 `reset: moving to HEAD` 请 engineer 说明。

**判决：Needs Revision** —— 唯一阻断 = `check-patch-tree rc=2`（我方 3 次重跑 + master 同红，根因为并行合并推进共享源树与本分支落后 5 提交，**非交付物缺陷**，其余 8 项我方重跑全绿）。修改建议：待共享 linux 源树重放收敛后由 architect 提交本分支 → `git merge master` → 复跑运行期证据目录内 `run.sh`，预期 `486 patches OK / rc=0`。

### 第 3 轮 reviewer 验收（2026-12-05）

**重跑记录**（判决只基于我方执行；证据脚本 = 运行期证据目录内的 `run.sh`，在任务 worktree 执行）
1. `run.sh`（无参全量）→ **`RC=1`，`FAIL (7 check(s))`**：A/B/C PASS；D1/D2/D-verdicts、E check_suite、E restored 全红——两轮各 94 例 `{'PASS': 20, 'TBROK': 74}`，console 首因 `tst_kconfig.c:102 TBROK: Failed to open '/proc/config.gz': ENOENT`；F：k6 `111/111` PASS、`check-issues` rc=0 `4 open/209 closed` PASS、**k0 rc=2（143/146）**、**patch-tree rc=2**。
2. `make check-patch-tree` 我方 2 次均 rc=2：`linux assertion ⑨/⑥ arch/dadao/configs/defconfig` → `2 problem(s)`；同刻主工作树 rc=0、`12 patch set(s), 486 patches OK` ⇒ 第 2 轮阻断**未消，换了新根因**。
3. `git merge-base --is-ancestor master HEAD` → **rc=1**（落后 `4af955129`、`99fc7b98c`）；`e5b00971f`（016 合入）在 HEAD 内 rc=0。
4. 三条红同根因：master `99fc7b98c`（23:59:38 `m20-linux-021`）改 `components/linux/patches` 的 `defconfig.patch`（+`CONFIG_IKCONFIG[_PROC]`、loop）与 `make_image.py`/`suite_init.c`（`/boot/config`、`KCONFIG_PATH`），本分支工作树仍是 `cd3af0143` 基线 ⇒ k0 的 K12 `apply-series: linux HEAD (6b55b10adb24) is neither base (7b20d05fd38d) nor base+1 matching the patch set`、patch-tree ⑥/⑨、内核缺 `/proc/config.gz` 三处同因；k0 我方复跑 1 次（第 1/3）仍 rc=2，非瞬时。
5. **反例注入**：`suite.yaml` 追加 `ltp-reviewer-inj-r3`（94→95，md5 `8348d572…`）→ `run.sh --skip-gates` → **B 由 PASS 转 FAIL（rc=1）**、D 由 rc=1 转 rc=2 → `cp`+md5 还原 `7bac9637…`、94 例，复跑脚本内 A 片段 rc=0、B 片段 `stable=80 suite=94 added=80` rc=0（E 仍红源于第 1 条阻断，非注入残留）。
6. reset 说明核：完成区含 `reset --soft master`+`reset`（mixed）说明、「不是 `--hard`」、「如实记录，不辩解」、`worktree remove --force` 披露；reflog 仅 `reset: moving to HEAD` 一条、`git stash list` 空；备份目录 6 文件+MD5 在位，`suite_init.c 31e7fa9a…`、`suite.yaml 7bac9637…`(94)、候选 `9e9e8527…`(218，现场重数 74/73/57/14)、`build_ltp.py 900f4bed…`（`library_stamp` 含 musl 指纹）、任务书均完整。
7. `run.sh` 修正核：`patch_count`/`issue_line` 均现场解析、脚本内无 485/486 与写死 open 数；B 段 14 例基线脚本内冻结；主工作树守卫实跑 rc=2 拒绝。
8. 不回归（我方重算）：两轮 154 例逐例相同 `80/23/26/5/14/4/2`；`triage` rows=0；`git status` 4 改 1 新、6 个文件 md5、HEAD `cd3af0143` 与审查前逐项相同；未提交、未 stash、未用 checkout/restore、无 `pkill -f`。

**约束核验**：验收 1/2/3/5 本轮不达标（D/E/k0/patch-tree 红）；4、6、7 守住；改动范围 = 完成区声明，未越界。

**非阻断 finding**：① 完成区「`check-patch-tree` 486/0」「`run_suite.py` 与本分支零差异」在 021 合入后已过期（对 master 差 69/68/88 行），随合并刷新；② 备份清单 `MD5` 未列 `task.md`（文件在，仅清单漏一行）。

**判决：Needs Revision** —— 阻断① `check-patch-tree` rc=2（`2 problem(s)`，defconfig 补丁集与共享源树不一致）；② `run.sh` 全量 RC=1（D/E 两轮 20 PASS/74 TBROK + k0 K12 拒绝）；③ `--is-ancestor master HEAD` rc=1。修改建议：architect 先提交本分支 → `git merge master`（`suite_init.c`/`build_ltp.py` 两侧同改须按 hunk 语义合并，**同时保留 021 的 IKCONFIG/loop+`/boot/config`+`KCONFIG_PATH` 与本件 MAX_CASES 512/musl 指纹，禁整文件取一侧**；`run_suite.py` 取 master 版）→ 复跑运行期证据目录内 `run.sh`，预期 A–F 全绿、`486 patches OK / rc=0`、两轮 94/94 PASS。

