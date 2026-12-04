# m20-linux-020: LTP 子集阶段 3（其余子集）

**模块**：linux
**项目里程碑**：M20
**依赖**：无（与 `m20-linux-018`（阶段 1）、`m20-linux-019`（阶段 2）并行，文件隔离，见「范围」）
**可并行分片**：是（按子集分片；各子集文件不相交，写 `candidates-stage3*.yaml` / `suite-stage3*.yaml` 分片；运行按节点并行）
**预估**：1–2 天（用户 2026-12-04 给定口径；60 个 runtest 子集盘点 + 大规模执行，量级远大于阶段 1 的 6–8 h）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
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
4. `make check-patch-tree` 与 `make check-issues` rc=0（不引入补丁树/issue 门控回归）。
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（按轮次追加）
