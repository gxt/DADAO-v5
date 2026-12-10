# m20-integ-014: semihosting 标准句柄 handle2 → 宿主 stderr（裁定 B，ISS-m20-554）

**模块**：integ
**项目里程碑**：M20
**依赖**：`m20-gem5-018`（gem5 semihosting 单写者串行；其按 A 实现的 handle1/2 同 console 需调 B）、`m20-integ-012`（契约 SEE/SBI 0.8.4 / Kaiwu 0.4.11 现行基线）
**可并行分片**：否（跨契约 + qemu/gem5 两引擎共用同一期望值与证据 `run.sh` 收口；RTL 只作基准不改）
**预估**：2–3 h
**档位**：中改（复核 ≤40 min；跨组件契约文本 + 2 引擎 sink 改动 + 三平台测试改造）
**状态**：已验证
**执行环境**：本地（组件补丁在私有树 apply/导出/构建，共享树只读；三平台冒烟按需派节点）

## 背景（用户 2026-12-04 裁定 B，`ISS-m20-554`）

semihosting 标准句柄 1/2 的 sink 归属此前未在契约/规范中定义：RTL `WumingSemi init_gfiles()` 把 `SYS_WRITE(handle 2)` 落**宿主 stderr**；qemu/gem5 则把未打开 handle 1/2 都写 `--console-out`（同 `SYS_WRITEC`）。`contract-semihosting §3` 只定「写缓冲区到文件 / 返回未写字节数」、`spec/Kaiwu §5.3` 只定 ISTTY 的 isatty，均未规定 1/2 的 sink。`m20-gem5-018` 已按 A（1/2 同 console）实现 gem5，其探针以「console == expected（含 handle2）」为判据。

用户裁定 **B**：**handle 1 → console（stdout sink）、handle 2 → 宿主 stderr**。RTL 现行为即 B，**不改**；需改 qemu/gem5 的 handle2 走向、把口径写进契约，测试按「console 比 handle1、stderr 比 handle2」两路断言。落点即本任务。

## 范围

1. **契约 + 规范（版本号不升）**：
   - `contract-semihosting.md §3` 服务表下补一条口径：**未打开的标准句柄 `1` → console（stdout sink，同 `SYS_WRITEC`/`SYS_WRITE0`）；未打开的标准句柄 `2` → 宿主 stderr**；已打开句柄仍以打开者优先、行为不变。附录 B 变更记录补一条（标「版本不变（用户未认可升号）」）。
   - `spec/Kaiwu-测试机运行环境.md §5.3` 服务表下同步上述 sink 口径；文末「附录：版本与变更记录」补对应条目。
   - **版本号不升**：属 v5 内容注记（与同日 2026-12-04 cfx_hmon 收紧、2026-12-04 SEE/SBI 0.8.4 逐条同口径），不改 SEE/SBI 0.8.4、不改 Kaiwu 0.4.11、不改 `spec/.manifests.toml` 的 sha（仅 Kaiwu 册与 semihosting 契约内容变 → 若 `check-spec-drift`/`check-manifests-guard` 要求重算 sha 则重算，版本号仍不动）。
2. **qemu**：`semihosting/arm-compat-semi.c` 的 `common_semi_std_out()` 现对未打开 1/2 都路由到 `console_out_gf`。改为：未打开 **1** 仍走 `console_out_gf`（不变）；未打开 **2** 改写**宿主 stderr**（新路径，不占 `console_out_gf`）；已打开句柄行为不变（仍走 `semihost_sys_write`）。`SYS_WRITEC`/`SYS_WRITE0`/`SYS_ISTTY`/`SYS_CLOSE` 的句柄判定同步改口径（ISTTY 对未打开 1/2 的 isatty 语义不受 sink 归属影响，仅确认不回归）。
3. **gem5**：`src/arch/dadao/semihosting.cc` 的 `callDadaoWrite()` 现把未打开 1/2 整块写 `console`。改为：未打开 **1** 仍写 `console`（不变）；未打开 **2** 改写 `stderr`（`std::fwrite(..., stderr)` + `std::fflush(stderr)`，或 `std::cerr`）；已打开句柄仍走 `BaseSemihosting::callWrite`（不抢占 `SYS_OPEN` 后句柄）。返回口径不变（未写字节数 / 短写 `EIO`）。
4. **探针（证据 `run.sh`）**：分两路采集——**console/stdout 一路**、**stderr 一路**；期望分别比对：console 只比 handle1（+`SYS_WRITEC`/`SYS_WRITE0`），stderr 只比 handle2。`handle0` 仍丢弃（不出现在任一路）。同步把 `m20-gem5-018` 探针「console == expected（含 handle2）」的旧判据改为两路断言（其 `run.sh` 为运行期证据、不入库，本件在证据目录内重建/复用，不改已合入的 gem5-018 任务书）。
5. **关 issue**：`.tao/knowledge/issues-m20.yaml` 的 `ISS-m20-554`（`status: closed` / `closed_in: M20` / `resolved_by: m20-integ-014`）+ `check_issues.py --update` 重算 `manifests/issues-counts.lock.toml`。

## 验收

1. 三平台（qemu / gem5 / RTL）**handle1 内容一致**、**handle2 内容一致**，且 handle2 都在 **stderr 侧**、handle1 都在 **console 侧**；RTL 不改即基准（其 handle2 已落宿主 stderr）。贴真实逐字节/逐行对拍输出。
2. 注入（gem5 把未打开 handle2 改写回 console，或 qemu 把 handle2 路由回 `console_out_gf`）⇒ 红（stderr 侧缺失 handle2）；`cp`+md5 还原 ⇒ 绿（贴真实 rc）。
3. 门控 rc=0：`check-patch-tree`（私有树 **480 patches OK / 0 problem**）、`check-spec-drift`、`check-contract-spec-facts`、`check-arch-smoke`；`check-issues` rc=0。
4. 证据 = 运行期证据目录内固定名 `run.sh`（两路采集 → 注入 FAIL → `cp`+md5 还原 → 回绿并对账 md5）。

## 约束

跨组件（契约/spec 文本 + qemu/gem5 引擎）：改 `components/**` 补丁在私有树 apply/导出/构建（`tools/infra/private_source.sh`）；独立 worktree（分支 `m20-integ-014`）、**不提交 git**（由 architect 收尾显式 staging 提交）；还原 `cp`+md5（还原后重建，避免假绿）；完成区 ≤30 行、审阅记录每轮 ≤40 行；无运行期路径；日志命名 `<TASK-ID>-<purpose>.log`；新 issue 号段由主会话派单指定（本次只关 `ISS-m20-554`）。

## 说明（边界）

1. **RTL 零改动**：RTL `WumingSemi init_gfiles()` 已是 handle2→stderr，本件仅以它作 oracle 基准，不改 chipyard。
2. **已打开句柄优先不变**：`SYS_OPEN(":tt")` 等打开后，句柄 1/2 若被 guest 实际打开，仍走打开者（文件/终端），sink 归属仅作用于**未打开**的 1/2；`SYS_OPEN` 首个句柄仍从 1 分配（不占号位口径不变）。
3. **版本号不升**：与 2026-12-04 同日两处裁定（cfx_hmon 收紧、SEE/SBI 0.8.4）同口径，均为「内容注记、版本不变（用户未认可升号）」，不升 0.8.4 / 0.4.11。
4. **`m20-gem5-018` 探针为运行期证据、不入库**：本件在证据目录内重建两路断言，不改已合入的 gem5-018 任务书正文；若主会话要求把两路断言固化为入库探针（`tools/testcases/arch/`），另行立任务，本件只做证据级两路断言。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` rc=0，32 passed / 0 failed。三平台两路探针：console 均 2117 B 且逐字节一致；handle2 均 19 B 且只在 stderr 侧；handle0 两路均无。注入（gem5 未打开 handle2 回 console）⇒ 两路校验 rc=1（红），`cp`+md5 还原并重建 ⇒ rc=0（绿）。
**修改文件**：`.tao/contracts/contract-semihosting.md`、`spec/Kaiwu-测试机运行环境.md`、`spec/.manifests.toml`（仅 Kaiwu sha）、`.tao/knowledge/issues-m20.yaml`、`manifests/issues-counts.lock.toml`、`components/qemu/patches/semihosting/arm-compat-semi.c.patch`、`components/gem5/patches/src/arch/dadao/semihosting.cc.patch`、本任务书（状态/完成区/审阅记录）。收尾同步 master 未触碰组件 36 文件（dirty tree 拒 `git merge` 后按「同步未触碰组件」路径 `git archive master` 逐文件；含 m20-linux-016 的 linux/gem5 补丁、m20-qemu-009 的 `run_m5_e2e.py` `-dfilter` 修复、其余任务书/工具/测试/台账；squash 后 no-op，不随本件提交）。
**验收结果**：`check-patch-tree` = `12 patch set(s), 480 patches OK`（0 problem）；`check-spec-drift` PASS；`check-contract-spec-facts` PASS（A 类 58 项 0 失败）；`check-issues` rc=0（12 open / 181 closed）；`check-manifests-guard` PASS。`check-arch-smoke` 在本基线为 KNOWN-RED：10 个 umon 用例因 `run_m5_e2e.py` 的 `-d cpu` 缺 `-dfilter`（ISS-465）失败，失败集与 pristine 基线逐行相同（24 行 `diff` 为空，按 AGENTS §4 判定）；已合入 master（08:22），合并后 `check-arch-smoke` rc=0（reviewer 在 ff-only 临时树实测 36/36）。
**新发现/坑**：qemu 的 host stderr sink 用独立静态 `GuestFD{type=GuestFDHost, hostfd=2}` 传给 `semihost_sys_write_gf` 最省改动，且不占 `console_out_gf`；gem5/RTL 的 stderr 夹带引擎诊断（gem5 banner、WumingSemi log），两路断言必须提取 handle2 payload 而非整文件相等；`make_patch` 会重写 qemu 3 个无关补丁的 `index` 新 blob 哈希（源内容未变），本任务已用 `git apply -R` 逐字节还原，避免夹带。
**遗留问题**：`check-arch-smoke` 严格 rc=0 依赖 `m20-qemu-009` 的 `-dfilter` 修复合入；该文件不在本任务范围，未改。
**复核**：第 1 轮 Accepted（2026-12-04；32/0、独立注入 qemu handle2 回 console ⇒ 9 FAIL/还原绿、三平台 console 2117 B/handle2 19 B stderr）。

## 审阅记录

### 第 1 轮 engineer 自审

逐行审查 qemu `common_semi_std_out`/`semihosting_arm_compatible_init`、gem5 `callDadaoWrite`、契约/规范文本、issue 关闭与证据脚本。判决：in-scope 全部已修；唯一未绿为 out-of-scope 基线红（见下表）。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| qemu 未打开 handle2 若复用 `console_out_gf` 会把字节送回 console | ✅已修 | 独立静态 `GuestFDHost{hostfd=2}`，`common_semi_std_out` 改返回 `GuestFD*`，SYS_WRITE 按句柄选 sink；已打开句柄仍先走 `callWrite` | qemu 探针 console=2117 B、stderr=19 B，逐字节对拍通过 |
| gem5 未打开 handle2 仍写 `console` | ✅已修 | `callDadaoWrite` 未打开 2 用 `FILE* sink=stderr`，1 仍 `console`，`fflush(sink)` | gem5 两路校验 PASS；注入回 console ⇒ verify rc=1；还原 ⇒ rc=0 |
| handle0 可能被标准句柄回退误收 | ✅已修 | 仅 `handle==1/2` 命中 std_out，0 仍走 `BaseSemihosting::callWrite`/`semihost_sys_write` | 两路 capture 均无 handle0 payload |
| 契约/规范口径与 SYS_CLOSE「仍指向原控制台」矛盾 | ✅已修 | `§3` 新增 sink 口径并把 SYS_CLOSE 改为「原 sink（1→console、2→stderr）」；附录补条目、版本不变 | `check-spec-drift`/`check-contract-spec-facts`/`check-spec-changelog` rc=0 |
| `make_patch` 夹带 3 个无关 qemu 补丁的 index 新哈希 | ✅已修 | 用 `git diff | git apply -R` 逐字节还原那 3 个补丁，只留 arm-compat-semi.c.patch | `git diff --stat` 仅 7 个任务文件；`check-patch-tree` 480/0 |
| `check-arch-smoke` 本基线红（`run_m5_e2e.py` 缺 `-dfilter`，ISS-465） | ⏸延后 | 不改 out-of-scope 文件；存 pristine 基线失败集并逐行 `diff`；另证套用 m20-qemu-009 待合入修复后 rc=0 | 基线/当前 `^  FAIL` 各 24 行，`diff` 空；临时套用修复的门控 log 为 PASS |
| 契约/规范版本号 | ✅不升 | 仅内容注记；`spec/.manifests.toml` 只重算 Kaiwu sha | `check-manifests-guard` PASS；`check-spec-drift` PASS |

### 第 1 轮 reviewer 验收（2026-12-04）

**重跑（全部由 reviewer 执行，不采信完成区转述）**：`git status --porcelain -uall` = 8 个已改文件、0 未跟踪，与完成区「修改文件」逐条对账一致，无越界改动（RTL/chipyard 零改动）。门控实测：`check-spec-drift` rc=0、`check-contract-spec-facts` rc=0（A 类 58 项 0 失败）、`check-spec-changelog` rc=0、`check-manifests-guard` rc=0、`check-index-blobs` rc=0（363 new-file OK）、`check-knowledge-refs` rc=0、`check_issues.py` rc=0（12 open / 181 closed）；`check_patch_tree.py`（`DADAO_SOURCE_ROOT` 指任务私有树）rc=0 = `12 patch set(s), 480 patches OK`、problem 行 0。
**证据脚本**：任务 worktree 内 `run.sh` → `EVIDENCE: 32 passed, 0 failed`、rc=0；console 2117 B 三平台 `cmp` 逐字节相等、handle2 19 B 三平台相等且只在 stderr 侧、handle0 两路均无；脚本自带 gem5 注入 → verify rc=1 → `cp`+md5（`a1200a02…`）还原 → 回绿。在主工作树执行同一脚本 → `refusing to run in the main worktree`、rc=2（ISS-left-019 守卫生效）。
**独立反例注入（reviewer 自做，非 engineer 自检）**：私有 qemu `common_semi_std_out` 未打开 2 改回 `console_out_gf`（`cp` 备份 md5 `01291653f0d73fc981e95e00f29979e1`）→ 重建 qemu → 同一 `run.sh` → `EVIDENCE: 23 passed, 9 failed`、RC=1（`console mismatch: expected 2117 B, got 2136 B`、`stderr handle2 count: expected 1, got 0`、`handle2 payload leaked onto the console`、`qemu two-stream verify … rc=1 FAIL`）；`cp`+md5 还原（相等、私有树 `git status` 为空）→ 重建 → 同一 `run.sh` `32 passed, 0 failed`、RC=0。
**KNOWN-RED 判定（第 6 项）**：门控载体日志根因实证为 `DebugWindowError: debug dump without -dfilter … (ISS-465)`，栈指向 `run_m5_e2e.py:317`（`-d cpu` 无 `-dfilter`）；`git diff HEAD master -- tools/testcases/arch/run_m5_e2e.py` = +6 行（master `cde9ff9cf` m20-qemu-009，08:22 合入，晚于本分支 HEAD 08:16，故分支侧确无该修复）。reviewer 在临时 detached worktree `git merge --ff-only master` 并套用本任务未提交改动 → `make check-arch-smoke` **rc=0**（`check-arch-smoke: PASS`，umon-001…010 全 PASS、36/36）；临时 worktree 已 `git worktree remove` 清除，任务分支 HEAD 与 8 个未提交文件零变化。
**约束核验**：独立 worktree、分支 `m20-integ-014`、全程未提交 git（reviewer 亦未提交）；版本号 0.8.4 / 0.4.11 未升，`spec/.manifests.toml` 仅 Kaiwu sha（新值与 `sha256sum` 实测 `23315ac4…` 一致）；还原一律 `cp`+md5（未用 checkout/restore/stash）、无 `pkill`；任务书正文无运行期路径；`ISS-m20-554` 的 `status/closed_in/resolved_by` 三字段正确。
**finding（非阻断，文档级）**：完成区「m20-qemu-009 待合入」现已过时（08:22 已入 master），收尾应改为「已合入 master，合并后 `check-arch-smoke` rc=0」。
**判决：Accepted** —— 验收命令块在我方重跑下全绿、硬约束无违反；唯一红为已实证可由合入 master 消除的基线红。
