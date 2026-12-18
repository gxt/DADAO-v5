# m24-toolchain-002: 线程栈分配 MemRAS 保留区

**模块**：toolchain
**项目里程碑**：M24
**依赖**：`m24-spec-004`（线程栈 MemRAS 口径，spec-first）
**可并行分片**：否（musl 线程栈分配与 `__clone` 路径单组件）
**预估**：2–4 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #20（中高，待裁）发现：规范此前未规定新线程的 MemRAS 由谁分配；`toolchain/musl/patches/src/thread/dadao/clone.s.patch` 与上游 `src/thread/pthread_create.c` 仅分配线程栈，没有为新线程预留 MemRAS。用户 2026-12-18 裁定：**在线程栈分配时分配 MemRAS，位于栈顶下方 64 KiB，随 `sp_top` 随机化**；并要求同步修订 spec（见 `m24-spec-004`）。

本任务按上述裁定实现 musl 侧线程栈分配与 MemRAS 保留：
- 线程栈 `sp_top` 下方 64 KiB `[sp_top - 0x10000, sp_top)` 保留为 MemRAS，不能被栈数据、TCB/TLS、`start_args` 或 guard 覆盖；
- 该 64 KiB 随线程栈映射/`sp_top` 随机化移动，不得固定在 `TASK_SIZE` 或映射基址；
- 线程栈的其余可用区域（线程数据栈向下增长、TLS/TCB/start_args）放在 MemRAS 之下；映射可读写（匿名 mmap 零填充，`sp_top-8` 初始为 0 无效条目）；
- `ra0` 初值（`RACNT=0`、`MRPTR=sp_top-8`、高 16 位 0）由内核/模拟器 clone 路径按 `m24-spec-004` 设置；若现有 kernel/simulator `clone` 接口无法从传入的 `newsp` 无歧义恢复 `sp_top`，在不动其它组件前提下，musl 可在 `__clone` child 路径自行设置 `ra0`（需与 spec 职责边界一致并记录证据），或明确写入任务书「待裁定」交主会话协调。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh musl m24-toolchain-002` 建私有源树，修改 musl `src/thread/pthread_create.c`（及必要的 `src/thread/dadao/clone.s`/`arch/dadao/pthread_arch.h`）实现线程栈 MemRAS 保留区与布局；用 `sdd/flow/make_patch.py` 导出补丁（禁手改 `.patch`）、按字典序登记 `toolchain/musl/series`，更新 `toolchain/musl/changelog.md`（只写事实）。
2. 保持静态/共享 musl 都可构建；现有 `pthread_create`/`pthread_join`/取消/信号/`posix_spawn` 行为不回归；自定义栈地址 `pthread_attr_setstack`/`stackaddr` 路径须定义并遵守同样 MemRAS 布局或按 spec 明确失败/兼容策略（不得静默错位）。
3. 验证：私有源树构建 musl（静态+共享按需），在可用的用户态执行环境（QEMU user `qemu-dadao`，必要时与 `m24-qemu-003`/内核侧联调；先以本任务范围能验证的最小线程探针为准）运行自建回归，验证：新线程 `sp_top` 与 MemRAS 地址范围、`ra0.MRPTR == sp_top-8`、`RACNT=0`、顶槽为 0、线程栈内容/TCB/TLS/start_args 不与 MemRAS 重叠、随机化开启时 MemRAS 随 `sp_top` 移动；运行现有 `m18_pthread_probe`/`check-tset-libc-smoke` 等代表测试（若需依赖其他组件任务合并，记录依赖与已跑集合）。
4. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：撤掉 64 KiB 保留或使 MemRAS 与线程数据重叠/不随 `sp_top` 移动，回归探针必须红，还原重建后回绿。

## 验收标准

1. 线程栈分配符合 spec：顶 64 KiB MemRAS、`sp_top` 随机化跟随、`ra0` 初值/顶槽 0、无重叠；线程功能回归通过（真实命令/退出码留档）。
2. 补丁由私有树 `make_patch` 导出，`series`/补丁一致，私有源根 `check-patch-tree` 0 problem，E1 clean/base+1；`check-component-changelog`/`check-index-blobs` rc=0。
3. 至少 1 路（建议 2 路：无保留/不随机）注入红→还原→重建回绿，md5 对账；无共享源/构建树写入。
4. 门控 rc=0：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `toolchain/musl/patches/**`（私有树导出）、`toolchain/musl/series`、`toolchain/musl/changelog.md`、必要测试/本任务书；不改 spec/contracts/其它组件；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 注释遵循 `AGENTS.md` §9；不写运行期路径；`DADAO` 术语按 `AGENTS.md`。

## 待裁定

- `ra0` 初值联调缺口：按 `m24-spec-004`，新线程 `ra0` 初值（`RACNT=0`、`MRPTR=sp_top-8`、高 16 位 0）应由内核/模拟器 clone 路径设置。本任务未改 kernel/simulator（不在范围）；当前 qemu-user 未实现该初始化，探针仅记录 `ra0_match=0` 诊断。已立 `m24-qemu-003`（qemu-user）与 `m24-linux-004`（kernel）承接；请主会话确认 musl 是否需在 `__clone` child 路径自行设置 `ra0`（本任务按 spec 职责边界未做，不视为本任务已完成项）。

## 完成区

**测试结果**：通过 127/127（运行期证据目录内的 `run.sh`：默认 53/53、注入 74/74）。默认段 O0/O2：3 并发线程 `top` 各异且 16 字节对齐、每线程栈 `size=131072`、顶 64 KiB MemRAS 全零可读写且 `sp_top-8` 槽为 0、`sp < top`、TLS/TCB/局部栈变量不在 MemRAS；自定义 256 KiB 栈 `top=buf+size-0x10000`、`size=196608`、元数据独立映射，过小/未对齐 `pthread_attr_setstack` 返回 `EINVAL`；原始 `__clone` 探针 `child_sp=sp_top-0x10010` 精确命中（`clone.s` 未改）；clone 失败路径探针（`--wrap=__clone/__mmap/__munmap`）自定义+默认栈 `pthread_create` 返回 `EAGAIN`，`__munmap` 收到与 `__mmap` 相同的 `map` 指针与长度（0x10000/0x50000）且 `rc=0`；`ra0_mrptr` 诊断 `ra0_match=0`（见「待裁定」）。修复前共享 musl 基线 O0/O2 红（rc=139）。私有 musl 静态+共享构建 rc=0（`libc.so` ET_DYN/soname 正确）；私有 musl libc-test `functional/pthread*` 静态 7/7 pass、smoke 代表集 PASS。注入 3 路（MemRAS 保留改 0 / `__clone` 传 `sp_top` / 失败路径 `__munmap(map, 0)`）O0/O2 均红，`cp`+md5 还原重建后 O0/O2 回绿；默认段首跑 libc-test 两项因 writer-guard 并发拒绝 rc=75（其它任务 install-host 持锁），`DADAO_ALLOW_CONCURRENT=1` 重试 rc=0（重试 2/3）。
**修改文件**：`toolchain/musl/patches/src/thread/pthread_create.c.patch`（由私有源树 `make_patch.py` 重导出，失败路径改 `__munmap(map, map_size)`）、`toolchain/musl/patches/arch/dadao/pthread_arch.h.patch`（改）、`toolchain/musl/patches/src/thread/pthread_attr_setstack.c.patch`（新，同上）、`toolchain/musl/series`（30→32，字典序）、`toolchain/musl/changelog.md`、本任务书。
**验收结果**：私有源根 `check-patch-tree` 0 problem（musl 32 patches、553 patches OK）；`--source-state musl` `content=OK count=1 clean=True`（私有 HEAD `f6c264e21440106bf57a145dad4a3a030541f6a2`）；`check-index-blobs`/`check-component-changelog`/`check-musl-freshness`/`check-run-artifacts`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check-task-number-refs --check`/`check-milestone-residue --check` rc=0；`run.sh --default`（`DADAO_ALLOW_CONCURRENT=1` 重试）rc=0（53 pass/0 fail），`run.sh --inject` rc=0（74 pass/0 fail）；主工作树拒绝 rc=2；`make check` 因共享 `gate.lock` 被并发 install-host 持锁未跑（reviewer 第 1 轮同因，已逐项运行相关 L1 门控）；变更集=未提交∪分叉点..HEAD 仅声明文件；共享源树未写（`git status` 干净、无私有标记）；共享源根直接跑 `check-patch-tree` 红为补丁未落共享树的跨树预期。
**新发现/坑**：① `clone.s` 现有 `(stack & ~15) - 16` 已满足 `sp_top = newsp + 0x10010`，无需改动代码；② 默认线程栈映射布局为「元数据 + guard + 栈数据 + MemRAS」，元数据在 guard 之下（栈溢出先撞 guard），自定义栈元数据用独立映射（`pthread_join`/detached 仅 unmap 元数据映射，用户栈不 unmap）；③ 匿名 mmap 零填保证 MemRAS 初始全零/顶槽 0；自定义栈非零填内存由 musl 显式清零 64 KiB MemRAS；④ 子线程 `ra0` 初值属内核/模拟器 clone 路径职责（见「待裁定」），当前 qemu-user 未实现，探针仅打印 `ra0_match=0` 诊断；⑤ `make check` 须带 `DADAO_SOURCE_ROOT=<私有源根>`，直接跑共享源根会因补丁集领先共享树而红；⑥ 线程 clone 失败清理须用 `map_size`（自定义栈分支 `size` 未赋值），`--wrap=__clone/__mmap/__munmap` 探针可验证失败路径；原未初始化 `size` 在本工具链 O0/O2 偶然取到 `meta_alloc`，故注入采用错误长度变异证明断言可达 FAIL。
**遗留问题**：① `m18_pthread_probe` 全链与共享 `check-tset-libc-smoke` 待本补丁合入 master、`replay_source.sh musl` 并重建共享产物后复跑（已用私有 musl 跑 libc-test 代表集）；② `ra0` 联调缺口见「待裁定」段；无其它未完成项。

## 审阅记录

### 第 1 轮 engineer 自审

- 审查范围：`toolchain/musl/patches/{arch/dadao/pthread_arch.h,src/thread/pthread_create.c,src/thread/pthread_attr_setstack.c}.patch`、`series`、`changelog.md`、任务书；对照 `contract-abi`「进程与线程初始上下文（Kaiwu-Vast Linux）」与 `DADAO-21`「进程与线程初始上下文」。
- 逻辑正确性：默认分配布局 `meta_alloc(页对齐) + guard + ROUND(stacksize) + MemRAS`，`sp_top=map+size`，`stack_top=sp_top-0x10000` 传给 `__clone`，`newsp=sp_top-0x10010`；元数据（TCB/TLS/TSD/start_args）在 `meta` 低端且对齐由 `tls_align`/`__copy_tls` 保证，start_args 移出线程栈；自定义栈校验 `addr+size` 16 对齐与 `size >= 0x10000+PTHREAD_STACK_MIN`（`EINVAL`），元数据独立 mmap，用户栈顶 64 KiB 清零；`sp_top-8` 顶槽由零填/显式清零保证为 0；`pthread_getattr_np` 报告可用栈顶 `sp_top-0x10000` 与 `stack_limit` 一致。
- 边界/回归：`pthread_create` 失败路径仍 `__release_ptc`/unmap（自定义栈分支 unmap 长度缺陷已由第 2 轮返工修正）；detached/join 的 unmap 语义保持；3 并发线程+自定义栈+原始 `__clone` 探针 O0/O2 全绿；私有 musl libc-test `functional/pthread*` 静态 7/7 pass。
- 注释/出处：只留契约指针、不变量与事实约束，无任务号/人名/日期/辩解型注释，无运行期路径；`clone.s` 未改，原因在变更记录与探针中留证。
- 防造假：O0/O2 真编译/链接/QEMU 运行；基线（共享旧 musl）rc=139 红；注入两路均真改源、md5 对账、重建并回绿；证据脚本默认/注入独立 phase 目录，主工作树拒绝 rc=2，变更集现场派生，门控现场取 rc。
- 审判：未发现未修 finding；实现与证据可验收（状态 `待验收`）。

### 第 1 轮 architect 提交与文件集审核

- 档位：WIP（reviewer 未验收）。
- H1：`00fd8edd1728ec70ac1a35baa3593e78e310e9e3`（`git rev-parse HEAD` 原样粘贴；提交 `WIP: m24-toolchain-002 线程栈分配 MemRAS 保留区`）。
- 文件集对账：变更集 = 6 文件，与完成区「修改文件」及任务范围一致，无越界/漏提/多提——`pthread_arch.h.patch`(改)、`pthread_create.c.patch`(新/untracked)、`pthread_attr_setstack.c.patch`(新/untracked)、`series`、`changelog.md`、本任务书；两新补丁已显式 `git add` 逐项 staging（禁 `git add -A`/`.`），commit 后 status 空。
- 抽核：`series` 30→32 字典序正确（`pthread_attr_setstack` < `pthread_cancel` < `pthread_create`）；series 与补丁双向一致（无悬空/漏登）；补丁为标准 git diff（含 index 行，`make_patch` 导出形），无任务号/日期/辩解型注释。
- 门控 rc=0：`check_knowledge_refs`(0)、`check_task_number_refs --check`(0)、`check_milestone_residue --check`(0)、`check_component_changelog`(0)、`check_index_blobs`(0)、`check_manifests_guard`(0)。
- 观察：私有源树已不在盘上（构建/补丁导出物随收尾清理），运行期证据脚本与门控日志仍保留，reviewer 可用 `sdd/flow/private_source.sh musl m24-toolchain-002` 重建复验。

### 第 1 轮 reviewer 验收

- 变更集/快照对账：`git status --porcelain -uall` 前后均空；`git diff --name-status $(git merge-base HEAD master)..HEAD` = 6 文件（两新补丁/pthread_arch.h.patch/series/changelog/任务书），与完成区「修改文件」一致；6 目标文件 md5 前后快照一致（series be69677e、changelog 47294fda、pthread_arch.h.patch 0df5f27b、pthread_create.c.patch 2e401e3f、pthread_attr_setstack.c.patch 26c93d3b、任务书 2a3bafa8）；共享 musl `git status` 空、私有树 HEAD=47cddc5 未动。
- 语义核对（contract-abi §2.4 / DADAO-21 §3.5）：`stack_top=sp_top-0x10000` 传 `__clone`、`newsp=sp_top-0x10010`、`func/arg` 槽在 MemRAS 下、元数据+guard 在 MemRAS 下、`sp_top-8` 槽 0、自定义栈 `addr+size` 16 对齐+`size>=0x10000+PTHREAD_STACK_MIN` 校验，均与 spec 一致；`clone.s` 未改（`newsp=(stack&~15)-16` 由原始 `__clone` 探针实证）。
- 证据脚本审核：run.sh 以 `git rev-parse --show-toplevel` 推根并与 `git worktree list` 首项比对；仓库根实跑主工作树拒绝 rc=2；默认段与注入段独立 phase 目录（phase-default/phase-inj1/phase-inj2）；变更集现场派生=未提交∪BASE..HEAD；series 计数/双向/字典序现场统计；断言均有可达 FAIL。
- 重跑默认段（仓库根执行运行期证据目录内的 `run.sh --default`）：首跑 libc-test 2 项因 writer-guard 并发拒绝 rc=75（环境干扰：另一任务 install-host llvm+qemu 持 gate.lock）；`DADAO_ALLOW_CONCURRENT=1` 重试 rc=0（43 pass/0 fail）；基线（共享旧 musl）O0/O2 rc=139 红；私有源根 `check-patch-tree` rc=0（musl 32 patches、0 problem）、`--source-state musl` content=OK count=1 clean=True。
- 重跑注入段（`run.sh --inject`）：rc=0（56 pass/0 fail）；两路（MemRAS=0 / `__clone` 传 sp_top）红（rc=139、rc=1 BUG memras nonzero）→ `cp`+md5 还原（4a6764bf、b6105b7e）→ 重建回绿。
- 独立注入（reviewer 自选）：私有源副本撤 `pthread_attr_setstack` 两条 `EINVAL` 校验 → 重建 → 探针红（`err small rc=0`/`BUG small not EINVAL`/`DONE fails=2`，rc=1）→ `cp`+md5 还原（6cfd1e85）→ 重建 → 探针回绿（`err small rc=22`/`err misalign rc=22`/`DONE fails=0`，rc=0）。
- 门控：`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_index_blobs`/`check_component_changelog`/`check_musl_freshness`/`check_run_artifacts` 均 rc=0；`check_patch_tree` 共享源根 rc=1（46 problem，musl ⑥/⑨ 为补丁未落共享树的跨树预期）；`make check` 因 gate.lock 被并发 install-host 占用未跑（已逐项覆盖关键 L1 门控）。
- **Finding（阻断，代码行为）**：`pthread_create.c.patch` 自定义栈分支只设 `map_size=meta_alloc`（L292），不设 `size`（L244 `size_t size, guard = 0, map_size = 0;` 无初值）；尾部错误路径 `if (ret < 0) { if (map) __munmap(map, size); }`（L412）用未初始化 `size`——自定义栈 `__clone` 失败时 `map` 为有效元数据映射，`__munmap(map, <不定值>)` 属 UB。完成区「pthread_create 失败路径仍 __release_ptc/unmap」对自定义栈不成立。修法：L412 改 `__munmap(map, map_size)`（默认分支 `map_size==size`，两路均正确）；改后重导出补丁并复跑默认+注入段。
- **Finding（非阻断，文档）**：任务书要求 ra0 缺口写「待裁定」，完成区写成「遗留问题」；ra0 联调由后续 qemu/kernel 任务负责，按派单口径不判红，但措辞应改「待裁定」与任务书一致。
- **判决：Needs Revision**（仅 1 处代码行为阻断；其余约束/验收项已核过，ra0 联调缺口不判红）。

### 第 2 轮 engineer 自审

- 审查范围：第 1 轮 reviewer 两条 finding 的返工；私有源树 `src/thread/pthread_create.c`、重导出补丁、证据脚本新增失败路径探针与注入第 3 路、任务书。
- Finding 处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| reviewer 阻断（自定义栈 clone 失败路径 `__munmap(map, size)` 未初始化 `size` UB） | ✅已修 | 私有源树 `src/thread/pthread_create.c` 改 `__munmap(map, size)` → `__munmap(map, map_size)`；amend 私有 base+1 commit `f6c264e21440106bf57a145dad4a3a030541f6a2`，`make_patch.py musl --source` 重导出（1 written/31 unchanged，rc=0）；补丁 md5 2e401e3f→de56ebb9 | 新增 `--wrap=__clone/__mmap/__munmap` 探针：自定义栈与默认栈 clone 失败（`__clone` 返回 -1）均 `pthread_create` 返回 EAGAIN=11，`__munmap` 收到与 `__mmap` 相同的 map 地址与长度（自定义 0x10000、默认 0x50000）且 `rc=0`，O0/O2 均绿；注入第 3 路改 `__munmap(map, 0)` → 红（`BUG custom-fail unmap_len=0x0 want=0x10000`，`DONE fails=4`，rc=1），`cp`+md5 还原（源 md5 69881cef 前后一致）重建回绿；静态断言 `static/failure-path-map-size` 校验补丁新增行 |
| reviewer 文档（ra0 缺口应写「待裁定」） | ✅已修 | 任务书新增 `## 待裁定` 段记 ra0 联调缺口与后续任务归属；完成区「遗留问题」改为指针 | 任务书文本核对；`check-knowledge-refs` rc=0 |

- 失败路径验证说明：本工具链上未初始化 `size` 的预修代码在 O0/O2 偶然取到 `meta_alloc`（0x10000），探针不会因 UB 偶然值必然红；故本轮以静态点位修复 + 失败路径探针绿 + 错误长度变异注入红三方互证，不依赖未定义值的偶然表现。
- 实跑命令与退出码（运行期证据目录）：
  - 私有源树 `check-patch-tree` rc=0（musl 32 patches、553 patches OK）；`--source-state musl` rc=0（`content=OK count=1 clean=True`，HEAD `f6c264e21440`）。
  - `run.sh --default` 首跑 rc=1（仅 libc-test 两项 rc=75，writer-guard 报另一任务 llvm/qemu install-host 持锁）；以 `DADAO_ALLOW_CONCURRENT=1` 重试 rc=0（53 pass/0 fail，重试 2/3）。
  - `run.sh --inject` rc=0（74 pass/0 fail）；三路注入均红→`cp`+md5 还原→重建回绿（route1 源 md5 4a6764bf，route2/3 源 md5 69881cef）。
  - 主工作树实跑拒绝 rc=2。
  - `check-index-blobs`/`check-component-changelog`/`check-musl-freshness`/`check-run-artifacts`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check-task-number-refs --check`/`check-milestone-residue --check` 均 rc=0；`make check` 未跑因共享 `gate.lock` 被并发 install-host 占用（同 reviewer 第 1 轮），已逐项覆盖相关 L1 门控。
- 注释/出处：修复行无新增注释；未引入任务号/日期/辩解型注释；任务书无运行期/宿主路径（`check-knowledge-refs` rc=0）。
- 变更集：未提交 = 本任务书 + `pthread_create.c.patch`；含既有 `WIP` 提交合计 6 文件（与完成区「修改文件」一致）；共享源树未写。
- 审判：两条 finding 均已修；无未修 finding（状态 `待验收`）。

### 第 2 轮 architect 提交与文件集审核

- 档位：WIP（reviewer 第 1 轮 Needs Revision，尚未第 2 轮验收）。
- H2：`4d22bda28edaa481a8f74f1187307b64cadc0635`（`git rev-parse HEAD` 原样粘贴；提交 `WIP: m24-toolchain-002 返工修复 __munmap 长度与待裁定`）。
- 文件集对账：本次未提交改动 = 2 文件——任务书（新增「待裁定」段 + 完成区改写 + 第 1 轮 reviewer 验收/第 2 轮 engineer 自审记录）与 `pthread_create.c.patch`（失败路径 `__munmap(map, size)`→`__munmap(map, map_size)` + index 行），与 reviewer 两条 finding 返工范围一致；含既有 WIP 提交的完整分支变更集（分叉点..HEAD）= 6 文件，与完成区「修改文件」逐项一致，无越界/漏提/多提。
- 受管清单：`.tao/.manifests.toml`（subdirs 含 `tasks`、`recursive=false`，任务书不入清单）与 `toolchain/.manifests.toml`（component `patch_dir`，补丁文件非逐文件登记）；本次两处改动均为「修改」（非增/删/改名），无需同批清单登记；`python3 sdd/flow/check_manifests_guard.py` 结果 PASS（rc=0）。
- finding 处置：reviewer 两条 finding（阻断：`__munmap(map, size)` 未初始化 `size` UB；文档：ra0 缺口措辞）在完成区与「第 2 轮 engineer 自审」均落处置与复验证据（新增失败路径探针 + 注入第 3 路 + 「待裁定」段）。
- 抽核：series 30/31/32 = `pthread_attr_setstack`/`pthread_cancel`/`pthread_create` 字典序正确；`pthread_create.c.patch` 为标准 git diff（index 行 `087f620..b2ef82a`），修复行与 reviewer 修法一致；无任务号/日期/辩解型注释。

### 第 2 轮 reviewer 验收

- 变更集/快照对账：`BASE=$(git merge-base HEAD master)`=42db488d9，分叉点..HEAD = 6 文件（两新补丁 `A`、`pthread_arch.h.patch`/`series`/`changelog.md`/任务书 `M`），与完成区「修改文件」逐项一致；`git status --porcelain -uall` 验收前后均空（0 行）；6 目标文件 md5 前后一致（series be69677e、changelog 47294fda、pthread_arch.h.patch 0df5f27b、pthread_create.c.patch de56ebb9、pthread_attr_setstack.c.patch 26c93d3b、任务书 0bd5ef70）；run.sh md5 c5012bd0 未变；任务书引用的 4 个提交号 `git cat-file -t` 全 commit，私有树 HEAD=f6c264e 与完成区一致；私有/共享 musl `git status` 均空，共享 `pthread_create.c` 无 `PTHREAD_MEMRAS_SIZE` 标记。
- 证据脚本审核：run.sh 以 cwd `git rev-parse --show-toplevel` 推根并与 `git worktree list` 首项比对，仓库根实跑主工作树拒绝 rc=2（自写 harness 自证 `MAIN=CWD` 后 `refusing to run in the main worktree`）；默认段/注入段独立 phase 目录（phase-default/phase-inj1/2/3），断言均有可达 FAIL，无恒真、无同源自比；变更集现场派生=未提交∪BASE..HEAD。
- 重跑默认段（仓库根执行运行期证据目录内的 `run.sh --default`，`DADAO_ALLOW_CONCURRENT=1`）：rc=0（53 pass/0 fail）；探针 O0/O2 全绿（`top` 16 对齐且 3 线程各异、`size=131072`/自定义 `196608`、`nz=-1 rw=1 slot0=1 err=0`、`raw child_sp=sp_top-0x10010 match=1`）；失败路径探针 `custom/default create rc=11`、`unmaplen==maplen`（0x10000/0x50000）`unmap_rc=0`；基线（共享旧 musl）O0/O2 rc=139 红；libc-test `functional/pthread*` + smoke 均 PASS。未设该环境变量时共享 gate.lock 被并发 install-host 占用，默认段受 writer-guard 干扰（环境干扰，非交付缺陷），以该变量重试 1 次后 rc=0。
- 重跑注入段（`run.sh --inject`）：rc=0（74 pass/0 fail）；三路注入均红→`cp`+md5 还原→重建回绿——route1（MemRAS=0）O0/O2 rc=139、route2（`__clone` 传 sp_top）rc=1 `BUG memras nonzero at 65278/65346`、route3（失败路径 `__munmap(map, 0)`）rc=1 `BUG custom-fail unmap_len=0x0 want=0x10000`，还原 md5 4a6764bf/69881cef 相等。
- 独立注入（reviewer 自选，临时源副本；`cp`+md5 还原，禁 checkout/restore/stash）：临时树把 `pthread_create.c` L412 `__munmap(map, map_size)` 改 `__munmap(map, size)`（md5 69881cef→b6105b7e），私有树内注入同值→重建→failpath 红（rc=1，`BUG custom-fail unmap_len=0x0 want=0x10000`、`BUG default-fail unmap_len=0x0 want=0x50000`，`DONE fails=4`）→ `cp` 还原 md5 69881cef 相等→重建→failpath 回绿（rc=0，`unmaplen=0x10000/0x50000`，`DONE fails=0`）；探针 `probe.c` 在该版本 rc=0（`DONE fails=0`，不因偶然 UB 值红），与「静态点位修复 + 失败路径探针」互证；reviewer 注入已还原（私有树 md5 69881cef 与注入前一致、status 空），临时副本已删。
- 门控（仓库根实跑，真实 rc）：`DADAO_SOURCE_ROOT=<私有源根> make check-patch-tree` rc=0（musl 32 patch、553 patches OK、0 problem）；`--source-state musl` rc=0（`OK HEAD=f6c264e21440 count=1 clean=True content=OK`）；`make_patch.py musl --source <私有源树>` 幂等 rc=0（0 written/32 unchanged，导出前后 md5 全等）；`check-index-blobs`/`check-component-changelog`/`check_run_artifacts.py`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check` 均 rc=0；`make _locked-check`（私有源根）rc=2，唯一红项 `check-milestones-fresh` 6 项（台账「待开始」m24-linux-003/m24-llvm-003/m24-infra-020/m24-gem5-009 与 m24-spec-006/m24-spec-007 有 worktree 未列进行中）——逐行归因均非本任务（m24-toolchain-002 已在「已验证」表行 40），其它 L1 项全 PASS（含 `check-musl-freshness` 86/86、`check-patch-tree` 553 patches OK、`check-builtins-freshness`）。
- **Finding 复核**：① 阻断（`__munmap(map, size)` 未初始化 `size`）——`pthread_create.c.patch` L163–164 已改 `__munmap(map, map_size)`，`map_size` 两路分支均定值（自定义=meta_alloc、默认=size），私有树 L412 一致；失败路径探针 + 注入第 3 路 + 独立注入三方互证，已修；② 文档（ra0 缺口写「待裁定」）——任务书已新增 `## 待裁定` 段（联调缺口、后续任务归属、请主会话确认），完成区改为指针，已修。
- 约束核验：仅改声明 6 文件、未动 spec/contracts/其它组件、未升版本号、未 commit/push；补丁由私有源树 `make_patch.py` 导出、series 字典序双向一致；注释/出处按 §9 抽查（修复行无新增注释、无任务号/日期/辩解型注释）；任务书无运行期/宿主路径（`check-knowledge-refs` rc=0）；临时目录按 §8 使用。
- **判决：Accepted**（快检查全量重跑 + 独立注入 + 长跑证据四步核过；`make check` 红项为无关台账基线红，逐行归因如上；ra0 联调缺口仍留「待裁定」交主会话，不判红）。

### 交叉复核（architect，/complete 2.5）

- 判决：**Accepted**（确认 reviewer 第 2 轮 Accepted，无阻断）。
- 阻断 finding 复核：`pthread_create.c.patch` L163–164 `__munmap(map, size)`→`__munmap(map, map_size)`；`size_t size, guard = 0, map_size = 0` 声明即初值；自定义栈分支 `map_size = meta_alloc`、默认分支 `map_size = size`，两路定值；mprotect 错误路径的 `__munmap(map, size)` 位于默认分支且 `size` 已赋值，非 UB；`new->map_size = map_size` 使自定义栈 join/detach 仅 unmap 元数据独立映射、不 unmap 用户栈，语义正确。
- 文档 finding 复核：`## 待裁定` 段（L42–44）含 ra0 联调缺口与后续任务归属（`m24-qemu-003`/`m24-linux-004`），完成区仅指针引用，未伪报完成（「不视为本任务已完成项」）。
- 约束/文件集复核：变更集 = 分叉点..HEAD 6 文件 + 未提交任务书，与完成区「修改文件」逐项一致（无越界/漏提/多提）；series 30→32 字典序正确（`pthread_attr_setstack`<`pthread_cancel`<`pthread_create`）；补丁无任务号/日期/辩解型注释（新增注释均为契约指针+不变量）；任务书无运行期/宿主路径（`check-knowledge-refs` rc=0）；完成区 7 行 ≤30；无版本号升级。
- 提交：档位 Accepted；本次仅提交任务书（reviewer 第 2 轮 Accepted 记录 + 本交叉复核记录）。
