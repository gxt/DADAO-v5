# m20-linux-020: LTP 子集阶段 3（其余子集）

**模块**：linux
**项目里程碑**：M20
**依赖**：无（与 `m20-linux-018`（阶段 1）、`m20-linux-019`（阶段 2）并行，文件隔离，见「范围」）
**可并行分片**：是（按子集分片；各子集文件不相交，写 `candidates-stage3*.yaml` / `suite-stage3*.yaml` 分片；运行按节点并行）
**预估**：1–2 天（用户 2026-12-04 给定口径；60 个 runtest 子集盘点 + 大规模执行，量级远大于阶段 1 的 6–8 h）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：主控机构建（`JOBS=32`；qemu system `-M kaiwu-vast`）+ 节点 `--skip-build` 并行（节点用空闲者：018 占 ics150–180、019 占 server207/208，本阶段取其余空闲者；`remote.py status` 查空闲、`sync_node_artifacts.sh` 对齐产物）

## 用户裁定（2026-12-04）

> 全量 LTP 分三阶段推进。阶段 3 = **其余子集**（`network`/`containers`/`crypto`/`cve`/`open_posix_testsuite`/`realtime`/`controllers`/`fs_bind` 等，即 runtest 66 个子集中除 `mm`/`fs`/`syscalls-ipc`/`sched`/`syscalls` 外的部分）；与阶段 1/2 并行，文件隔离。

## 背景

- 阶段 1（`m20-linux-018`）跑 `mm`/`fs`/`syscalls-ipc`/`sched`（机械计数 267 条）；阶段 2（`m20-linux-019`）跑 `syscalls`（约 1922 条，最大）。阶段 3 = **其余全部** runtest 子集。
- 实测 `runtest/` 目录 = **65 个子集文件**（+`Makefile` = 66 项；用户说「66 个」为量级）。排除 5 个已占子集后，阶段 3 = **60 个 runtest 子集**（见「范围」清单）。
- 现状基线：`tests/unit/linux/suite/ltp/suite.yaml` 的 14 例全 PASS、`triage.yaml` 空（`m18-linux-006`，`m20-testcases-053` 证其稳定）。本任务目标**不是全绿**，而是**逐子集真实盘点 + 选可跑子集真实执行 + 分诊**：稳定 PASS 入 `suite-stage3.yaml`（供汇总任务并表），其余按类登记，不改内核/测试语义。
- 关键判断：阶段 3 的 60 个子集绝大多数是**重依赖/需特殊设施**的（网络栈、cgroup/namespace、crypto 内核模块、块设备/SCSI、KVM、NUMA、IMA/SMACK/TPM 等），在 qemu Vast 单机 + 静态 busybox 镜像下预期大面积 **TCONF/UNSUPPORTED/SUITE_ENV**。因此**可行性盘点先行**，是阶段 3 的核心交付物。

## 范围

### 阶段 3 子集清单（60 个 runtest 子集）

按依赖面分组（机械枚举自 `runtest/`，排除 `mm`/`fs`/`syscalls-ipc`/`sched`/`syscalls`）：

- **网络/设备族（22）**：`net.features` `net.ipv6` `net.ipv6_lib` `net.multicast` `net.nfs` `net.rpc_tests` `net.sctp` `net.tcp_cmds` `net.tirpc_tests`、`net_stress.{appl,broken_ip,interface,ipsec_dccp,ipsec_icmp,ipsec_sctp,ipsec_tcp,ipsec_udp,multicast,route}`、`can` `uevent` `watchqueue`
- **容器/隔离/安全（10）**：`containers` `controllers` `capability` `cve` `smack` `ima` `tpm_tools` `fs_bind` `fs_perms_simple` `fs_readonly`
- **crypto（1）**：`crypto`
- **块/IO/内存/文件（10）**：`dio` `dma_thread_diotest` `fcntl-locktests` `ltp-aio-stress` `ltp-aiodio.part1` `ltp-aiodio.part2` `ltp-aiodio.part3` `ltp-aiodio.part4` `scsi_debug.part1` `hugetlb`
- **CPU/热插拔/电源（5）**：`cpuhotplug` `hyperthreading` `power_management_tests` `numa` `thermal`
- **内核 misc/杂项（6）**：`kernel_misc` `commands` `crashme` `input` `pty` `smoketest`
- **其它（6）**：`kvm` `math` `nptl` `staging` `sysfs` `tracing`

（合计 22+10+1+10+5+6+6 = **60**；上述分组为架构师预分类，**以工程师盘点为准**，逐条核对 `runtest/<子集>` 实际条目数。）

### 用户点名但**不是 runtest 子集**的独立 harness（需单独判断）

`open_posix_testsuite`、`realtime`、`network`（`testcases/network`）是 `testcases/` 下的**独立构建/运行 harness**（open_posix 自带 `configure`/`Makefile`，realtime 走 `testcases/realtime/run.sh` + 各 `run_auto.sh`，network 走 shell 脚本 + server/client 对），**不走** `runtest/<子集>` → `build_ltp.py` 的 `testcases/<dir>/<prog>` 路径。本任务把它们纳入**盘点**，默认分类「需单独 harness / 明确不适用」（见「待裁定」），除非盘点发现轻量路径可跑。

### 文件隔离（硬约束）

- **只写**：`tests/unit/linux/suite/ltp/candidates-stage3.yaml`（或按子集分片 `candidates-stage3-<子集>.yaml`）+ `tests/unit/linux/suite/ltp/suite-stage3.yaml`（或分片）。
- **不得改**：`suite.yaml`、`triage.yaml`、`candidates-stage1.yaml`（阶段 1）、`suite-stage2.yaml`（阶段 2）及任何 018/019 写的文件；**最终并表（`suite-stage3.yaml` → `suite.yaml`）留给汇总任务**，本任务不并。
- 运行用 `run_suite.py --suite ltp --expect <候选 yaml> --skip-checks`（`--expect` 加载任意候选文件，`suite_cases.load_cases` 严格 schema：`format: 1` + `cases:[]`，每例 `id`/`kind: ltp`/`dir`/`prog`/`timeout`/`expect`/`note` 等，unknown key 报错）。

## 接口规范

### 输入

- `.work/source/ltp/runtest/<60 子集>` + `testcases/{open_posix_testsuite,realtime,network}/`（盘点对象）。
- 现有机制：`tools/linux/suite/{build_ltp.py,run_suite.py,suite_cases.py,suite_paths.py}`、`tests/unit/linux/suite/check_suite.py`、`tools/infra/{remote.py,sync_node_artifacts.sh}`。
- 参考（只读）：`tests/unit/linux/suite/ltp/README.md`（分诊四类口径）、`m20-linux-018` 任务书（候选派生/参数处理/helper/datafiles 依赖处理法）。

### 输出

- `tests/unit/linux/suite/ltp/candidates-stage3.yaml`（或分片）：阶段 3 可跑候选，严格 `load_cases` schema；每例 `note` 写盘点依据 + 预期 TCONF 面。
- `tests/unit/linux/suite/ltp/suite-stage3.yaml`（或分片）：稳定 PASS 用例（`id`/`kind: ltp`/`dir`/`prog`/`timeout`/`expect: PASS`/`note`）。
- 盘点表（60 子集三分类：可跑 / 需配置 / 明确不适用 + 逐子集条目数、依赖、预期 TCONF 面）：落任务书完成区 + 运行期证据目录 `inventory-stage3.md`（不入库富表，避免与 `load_cases` schema 冲突；见「待裁定」）。
- 运行期 `results.json`/`summary.txt`/逐启 console（落运行期证据目录）。

### 约束

- 不改 `components/linux/**`、`components/ltp/**`（如需适配，补丁走 `components/ltp/patches` 一文件一补丁 + `docs/Process-01`）、`tests/**` 判据、`spec/`、`.tao/contracts/`、QEMU 模型；不改版本号；不套用 RISC-V/x86/ARM 经验（DADAO 页 64 KiB、大端）。
- 独立 worktree（分支 `m20-linux-020`）；实现阶段不提交 git（本件只建任务书）；还原一律 `cp`+md5。
- 构建期单写者：`.work/source/ltp` + 共享 suite 根单写者——**构建只在主控机做一次**，节点只 `--skip-build` 跑；若 018/019 并发改 `.work/source/ltp`，用 `DADAO_LINUX_SOURCE`/`DADAO_LINUX_BUILD` 私有重放树（见 `README.md`「复现与复评」）。

## 执行步骤（三步）

1. **可行性盘点**：逐子集统计条目数、依赖（网络/容器/root/内核 config/时间）、预期 TCONF 面；产出「可跑 / 需配置 / 明确不适用」三分类表；先甄别低依赖者（建议 `crypto`/`cve`/`math`/`nptl`/`pty`/`fcntl-locktests`/`fs_perms_simple` 等，及 `open_posix_testsuite` 中低依赖单测）。
2. **选可跑子集执行**：主控机构建 → `sync_node_artifacts.sh` 对齐 → 节点 `--skip-build` 并行（空闲节点分片），每条 `PASS/TCONF/FAIL/SKIP/TBROK` 记 verdict；**TCONF 必须写原因**。
3. **入子集 + 分诊**：稳定 PASS（两轮 verdict 一致）写入 `suite-stage3.yaml`；非 PASS 按 triage 四类（`KERNEL_BUG`/`TEST_ADAPT`/`UNSUPPORTED`/`SUITE_ENV`）登记到候选文件 `note` / 盘点表；不并表。

## 验收标准

1. 盘点表完整：60 runtest 子集（+ 用户点名 3 个独立 harness）逐子集「条目数 / 依赖 / 预期 TCONF 面 / 三分类」；三分类判据在 `note`/盘点表写明。
2. 选中的可跑子集在 qemu Vast 上真实跑完：贴 `summary.txt`/`results.json` 统计（总条数、PASS/TCONF/FAIL/SKIP 计数、退出码）。
3. 每条非 PASS 有分诊记录：**TCONF 逐条写原因**，FAIL 按类登记；稳定 PASS（复跑两轮一致）入 `suite-stage3.yaml`，其条数与现场一致。
4. `make check-patch-tree` 与 `python3 tools/infra/check_issues.py` rc=0（不引入补丁树/issue 门控回归）。
5. 证据脚本固定名 `run.sh`（落运行期证据目录），含**复跑一次**（两轮 verdict 一致才判稳定 PASS）。
6. 文件隔离核验：`git status` 只出现 `candidates-stage3*.yaml`/`suite-stage3*.yaml` + 任务书；`suite.yaml`/`triage.yaml`/`candidates-stage1.yaml` 未动（`git diff --stat` 逐项对账）。
7. **不接 L2/L3**（用户口径：先跑通再评估）；体例：完成区 ≤30 行；日志 `<TASK-ID>-<purpose>.log`；不提交 git。

## 待裁定

1. **子集数口径**：用户说「66 个子集」，实测 `runtest/` 为 **65** 个文件（+`Makefile`）；排除 5 个已占子集后阶段 3 = **60** 个。本任务书按 60 推进，若口径有误请主会话转达。
2. **`open_posix_testsuite`/`realtime`/`network` 是否纳入阶段 3 执行范围**：三者非 runtest 子集、独立 harness，`build_ltp.py` 走不到。默认：纳入盘点、分类「需单独 harness / 明确不适用」，不为其另立构建路径（另立属新范围，须用户裁定）。若用户要真跑 open_posix/realtime，需先定其构建/运行 harness。
3. **`candidates-stage3.yaml` schema**：`--expect` 走 `load_cases` 严格 schema（顶层仅 `format` + `cases`），装不下「逐子集盘点富表」。默认：可跑候选进 `candidates-stage3.yaml`（严格 schema），盘点三分类表落运行期 `inventory-stage3.md` + 任务书完成区。若用户要盘点表入库为独立 yaml，请指定其 schema 与落点。
4. **节点跑 linux 套件复用粒度（与 019 待裁定 2 同源）**：阶段 1（018）为本地单机；019 已列同一未决口径——`run_suite.py --skip-build` 只跳「构建 LTP 二进制 + 造镜像」，仍会 `build_kernel`（把 cpio 嵌进 vmlinux），节点复用主控机预构建 vmlinux + 批 cpio 需确认机制（copy 预构建产物 + `--skip-kernel` 类开关，或扩展 runner）。本阶段沿用 019 的解决（先核其结论），不另行改共享 runner；`sync_node_artifacts.sh` 的 `FILES` 是否覆盖 linux 套件产物（kernel/initramfs/LTP 二进制 + 运行期 suite 根）需工程师现场核对，缺则记 finding（不改仓库时用 `remote.py collect` 回收结果）。
5. **`nptl` 归属**：`runtest/nptl` 属线程库相关，本阶段 3 按「其余子集」纳入盘点，但大量用例依赖 glibc/pthread 语义，预期高 TCONF；若用户认为应并入阶段 2（syscalls 族）请转达。

## 完成区

**测试结果**：60 子集 / 2459 条目全部盘点（`inventory-stage3.md`）；实跑 13 子集 128 条；
主控机 2 轮 + 节点队列（slot=10：批 1 = 13 shard/128 例、墙钟 130 s、load 3.37；批 2 仅重排
11 条 PASS、2 shard、132 s）逐例 verdict **0 差异**：PASS 11 / TCONF 98 / TBROK 19。
稳定 PASS 11 条入 `suite-stage3.yaml`；非 PASS 逐条给分诊类 + 原因（§6.2）。
**修改文件**：`tests/unit/linux/suite/ltp/candidates-stage3.yaml`（128 例，expect=实测）、
`tests/unit/linux/suite/ltp/suite-stage3.yaml`（11 稳定 PASS）、
`tests/unit/linux/suite/ltp/inventory-stage3.md`（盘点+逐条分诊）、本任务书（状态/完成区）。
**验收结果**：`run.sh` PASS（默认 16 项 / `--rerun` 18 项）；`run.sh --rerun` 另跑第 4 轮逐例
0 差异；盘点 60 子集 = 可跑 3 / 需配置 28 / 不适用 29 + 3 个独立 harness；合并 master 后
`check-patch-tree` 485 patch(es) OK **rc=0**（KNOWN-RED 见下）；`python3 tools/infra/check_issues.py` rc=0；
节点队列 slot=10、批 1 并发 10 路 qemu（13 片）、墙钟 130 s、load 3.37；批 2 只重排 PASS/不稳定项（无轮次屏障）。
`run.sh` 含注入反例（suite 多一例 → FAIL → cp+md5 还原 → 回绿）。
**复核**：第 1 轮 Accepted（2026-12-04；run.sh 16 项+`--rerun` 0 差异、128 例 PASS 11/TCONF 98/TBROK 19、
队列 slot=10/130 s）。
**KNOWN-RED**（分支基线红，非本轮引入）：reviewer 复跑时分支基线（19:14）早于 master 19:40 合入的
`m20-chipyard-019`（`bootrom.vast.hex` canonical hex 回灌，ISS-m20-699），`check-patch-tree` 现 485/2（2 条均
chipyard 断言⑨⑥）；ISS-m20-699 已关。本件已 `git merge master`，合并后复跑 `check-patch-tree` = **485/0 rc=0**。
**新发现/坑**：① `suite_init.c` `MAX_CASES=64`，单次 boot 超 64 例静默截断（128 例首跑 64 MISSING），
阶段 2/汇总必须分片；② supervisor 不转发 argv（`fs_perms_simple`/`fcntl-locktests`/`dio` 带参 tag 不可跑）；
③ `DADAO_LINUX_BUILD` 只移动内核树，suite root 由 `build.parent` 派生，必须把 build 放进私有父目录，
否则与 018/019 同写共享 `.work/build/linux-suite`（本任务首轮踩到，已隔离）；④ 节点旧版 writer
registry 按组件名登记，并发 shard 需 per-shard `DADAO_WRITER_STATE_DIR`（各自私有 build root 故无共享写）；⑤ 他人 `install-host`
持写者时 `run_suite` rc=75（不是缺陷）；⑥ LTP arch/信号表无 `dadao`（hugemmap15/34/35、thermal 为 TEST_ADAPT）。
**遗留问题**：需配置 28 子集（内核 CONFIG/镜像挂载/块设备，清单见 inventory §8）留后续；
12 条构建缺口（watchqueue 9 = `KEYCTL_JOIN_SESSION_KEYRING` 缺失，crypto 3 = `struct mmsghdr` 重定义）
需 LTP 适配或 uapi 补齐；`suite-stage3.yaml` → `suite.yaml` 并表留给汇总任务；不接 L2/L3。

## 审阅记录

（按轮次追加）

### 第 1 轮 engineer 自审（逐行审查改动与证据脚本）

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| 首次把私有 build 放在 `.work/build/<name>`，suite root 仍由 parent 派生到共享 `.work/build/linux-suite`（与 018/019 同写） | ✅已修 | 私有根改 `.work/build/m20-linux-020/linux`，suite root 随之隔离；早先共享写只重建了同源二进制/build-report，未改源码 | 后续 4 轮全部在私有 root；`inventory §9` 记录该坑 |
| `suite_init.c` `MAX_CASES=64`，128 例单文件首跑 64 例 MISSING（静默截断） | ✅已修 | 主控 3 片（≤58）、节点队列 13 片（≤10）；`run.sh` 断言每片 ≤60 且并集=候选 | `run.sh` "128 cases, 3 shards, all <= 60"；首跑 64 MISSING 日志在 `round1.log` |
| 节点 checkout 旧于 master，writer registry 按组件名（`linux`）登记，并发 shard 互相判为写者 | ✅已修 | 每 shard 独立 `DADAO_LINUX_BUILD` + 独立 `DADAO_WRITER_STATE_DIR`（私有树，无共享写） | q1 13 片/slot10 全 rc=0；`q1-queue.json` |
| 其它会话 `install-host` 持写者时 `run_suite` rc=75（非本任务缺陷） | ✅已修 | 固定 `SUITE_QEMU` 到冻结副本 + `--allow-concurrent`（仅私有树/冻结二进制）；`run.sh` 保留 75 重试记录 | `run-sh-rerun.log` 第 4 轮 rc=0、逐例 0 差异 |
| 节点 runner 无 `--no-heartbeat/--task-id` 参数 | ✅已修 | 节点调用去掉这两个参数（`node_queue.py`） | q1/q2 全 PASS rc=0 |
| `inventory §7` 构建缺口原先只贴 `make: Leaving...` 末行，无信息 | ✅已修 | 改为根因（mmsghdr 重定义 / KEYCTL_JOIN_SESSION_KEYRING 未声明） | `inventory-stage3.md §7` |
| 注入反例若只改期望集合、不动文件，则不构成"注入→还原"链 | ✅已修 | `verify_stage3.py --inject` 物理插入一条 known-TCONF 用例，C/K 检查失败；`run.sh` cp 备份 + md5 还原 | `verify-inject.log` rc=1；md5 `f9072ac0…` 前后一致；还原后绿色 |
| 队列批 2 只重排 PASS/不稳定项（本轮无 FAIL），TCONF/TBROK 不重跑 | ✅已按用户口径 | `make_retry.py` 规则显式；`merge_queue.py` 要求重排 verdict 一致 | q2 11 条 PASS、2 片、132 s、0 差异 |

自审判决：无未修 finding；状态保持 `待验收`。

### 第 1 轮 reviewer 验收（2026-12-04 20:30）

**判决：Accepted**（5 条 finding；F1 属分支基线红，交 architect 合并前处置）

**重跑记录**（仓库根执行运行期证据目录内的 `run.sh` 及同目录脚本，全部由 reviewer 执行）
- `run.sh` → `run.sh: PASS (all checks green)` **rc=0**，16 项 PASS（完成区写「17 项」→ F2）
- `run.sh --rerun` → `fresh re-run round 3 | rc=0`、`round 1 vs fresh round 3: 128 cases, 0 verdict difference(s)`，18 项 PASS，**rc=0**
- `make check-patch-tree` → **rc=2**：485 patch(es) / 2 problem(s)，均 chipyard `bootrom.vast.hex` 断言⑨⑥（根因见 F1）
- `make check-issues` → **rc=2**（Makefile 无该 target，F4）；`python3 tools/infra/check_issues.py` → **rc=0**（205 closed / 5 open）
- 在主工作树执行同一 `run.sh` → `refusing to run in the main worktree` **rc=2**（ISS-left-019 仓库根判据实测通过）

**独立注入（reviewer 自做，非 engineer 自检）**
- 注入 A：`suite-stage3.yaml` 追加 1 例非稳定 PASS → `[FAIL] verify_stage3`、`run.sh: FAIL: 2 check(s)` **rc=1**
- 注入 B：`candidates-stage3.yaml` 改 1 例 `expect` → 同样 **rc=1**
- `cp` 还原（未用 git restore）→ md5 `f9072ac0…` / `e5a9fd42…` 与注入前逐位相等，重跑回绿 **rc=0**

**盘点 / 实跑 / 队列（我方独立重算，不采信完成区）**
- 盘点表 60 行、条目合计 **2459**，与 `inventory.json` 逐子集全等；三分类 **可跑3 / 需配置28 / 不适用29**；§4.1 逐子集依赖 60 条 + §5 三独立 harness 只分类
- 非 PASS **117** 条逐条有分诊类 + 原因，与 round-1 的 98 TCONF + 19 TBROK 一一对应（0 漏、0 串、0 verdict 冲突）
- `round-1/2/node` 各 128 例、`PASS 11 / TCONF 98 / TBROK 19`、逐例 0 差异；`suite-stage3.yaml` 11 例 == 现场两轮稳定 PASS 集合；candidates `expect` == round-1 verdict 全等
- 队列 `q1-queue.json`：slots=10 / 13 片 / 每片 ≤10 例 / 按 `-timeout_sum` 长片先发（q1-1 1260 s 首发）/ 墙钟 130 s / load 峰值 3.37；批 2 仅 11 条 PASS、2 片、132 s、0 差异
- 首轮 11 片尝试（`node-results`）128 例与 round-1 亦 0 差异 → F3 是口径过期，非数据造假
- 文件隔离：`git status -uall` 仅 4 项（3 个新文件 + 本任务书）；`suite.yaml`/`triage.yaml` md5 == HEAD；stage1/2 文件本分支不存在（018/019 未合入），分支无实现提交（`git log master..HEAD` 0 行）

**约束核验**：未改 `components/**`/`spec/`/`.tao/contracts/`/测试判据 · 未提交 git · 无 `git checkout/restore/stash`、无 `pkill -f` · 坑①–⑥（`MAX_CASES=64` 截断、supervisor 不转 argv、suite root 派生、per-shard writer state dir、rc=75、LTP arch 信号表）已入完成区，处置为分片 + 私有树隔离，未掩盖问题

**Finding**
- **F1（门控 rc，非本轮引入，交 architect 定夺）**：分支基线 19:14 创建，早于 master 19:40 合入的 `m20-chipyard-019`（回灌 `bootrom.vast.hex.patch`），分支内旧 patch 与共享 chipyard 源树（`git status` 0 行、hex mtime 18:15）不匹配 ⇒ 断言⑨⑥。
- F1 佐证：本轮未跑 `build-bootrom`、0 个 `components/**` 改动、master ref 已领先 11 提交；master 上同命令 **485/0 rc=0**；019 同 2 条、018 更旧基线 3 条。**禁止 `replay_source.sh chipyard`**（会用旧 patch 覆盖共享树、回退 chipyard-019 的 canonical hex 并藏起症状）。
- F1 正解：合并前 `git archive master components/chipyard | tar -x` 同步（017 先例），或合入 master 后复跑应 485/0，届时 `run.sh` 中 `485/2` 预期须同步改回 `485/0`。
- **F2（文档）**：完成区「`run.sh` PASS（17 项）」实为默认 16 项 / `--rerun` 18 项。
- **F3（文档）**：`inventory` §6.3「11 shard / 并发 11 路」与 §3、完成区的 13 片 / slot=10 不符，属首轮尝试的过期口径，需改写。
- **F4（文档）**：验收标准 4 的 `make check-issues` 无该 target（rc=2 No rule），实际门控为 `tools/infra/check_issues.py`（rc=0）。
- **F5（记账）**：按 AGENTS §4 基线红判据，完成区需显式记 KNOWN-RED + issue（现仅「均为已知 chipyard」），architect 收尾补。

**判决**：**Accepted** —— 16/18 项重跑、注入→FAIL→还原→回绿、盘点 60/2459/3-28-29、117 条分诊、128 例 0 差异、队列 slot=10 / ≤10 例 / 130 s / load 3.37 均以我方真实输出为准成立；F1 为分支基线红且其修复与硬约束「文件隔离」冲突，非交付物缺陷，留 architect 定夺。
- 本记录写入后复跑 `make check-knowledge-refs` → **rc=0**（`结果: PASS (0 具体 .work/** 引用; 0 悬空小节级互指)`）。
