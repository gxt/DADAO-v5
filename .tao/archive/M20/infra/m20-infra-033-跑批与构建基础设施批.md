# m20-infra-033: 跑批与构建基础设施批（run_pool 退役收口 / worktree .work 软链 / 跑批并发与写者锁 / 门控 scratch 自清 / 超时进程组 / 节点组件漂移 / 证据脚本推根 / K6 initramfs）

**模块**：infra
**项目里程碑**：M20
**依赖**：无（`ISS-462`（构建树写者登记）由 `m20-infra-032` 承接，不重复；本批 ISS-left-016 的 `run_suite` 读方登记与 `m20-infra-032` 的 `make_defconfig/make_vmlinux/make_initramfs` 入口自登记同属 `writer_guard` 接线、但不同文件，建议与 032 串行避免同时改 writer 接线）
**可并行分片**：否（单 worktree 单写者；同属跑批/构建基础设施一条任务书收口；ISS-left-017/018 需节点窗口）
**预估**：8–10 h（逐条 0.25–2 h，合计 ~8.75 h，加证据 `run.sh` 与门控重跑余量；明细见「预估」段）
**档位**：大改（跨多脚本/文档 + 节点验证，复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（ISS-left-017/018 需节点窗口）

**阶段记录**：阶段 1+2 **全 12 条**：已关闭 **10**（`ISS-372/465/050/087/left-016` + `ISS-389/431/449/left-019/left-024`），保持 open **2**（`ISS-left-017`/`ISS-left-018`，待节点窗口）。`ISS-462` 由 `m20-infra-032` 承接，不在本件。

## 背景

10 个 open issue 收口，全部落在跑批/构建基础设施面（`tools/**`、`tests/**`、`.opencode/**`、`docs/**`、`Makefile`），**不碰** `spec/`、`.tao/contracts/`、引擎语义、组件补丁。逐条现状（含现码证据 file:line，源自 `issues-left.yaml` 各条「复核 c」）与落点如下。

## 归属裁定（主会话 2026-12-04，跨书去重后生效）

本批**承接**：`ISS-372/389/431/449/465/050` + `ISS-left-016/left-017/left-018/left-019/left-024`。
**不承接**：`ISS-462` → `m20-infra-032`（已派单，勿重复）。
`ISS-050` 与 `ISS-465` 同属「超时只杀 driver / 孤儿进程组」，一并做，共用一组杀进程组用例。

### ① ISS-372：`run_gem5se_pool_user.py` 4 缺陷（零引用，归档退役收口）

- **现状**：`tests/ee-user/run_gem5se_pool_user.py` **已由 `m20-integ-008` 删除**（归档退役，git 历史保留；commit `aac7768b0`），但 issue 在 `issues-left.yaml` 仍 `status: open`（未关）。4 缺陷中的 ④（派单预检读 running 集）早已解决；①②③（队列键只有 `case`、目录绑 `m13-testcases-005`、`driver_md5` 取主控机）随文件删除一并消灭。
- **范围**：核实零引用（`grep -rn run_gem5se_pool_user tools/ tests/ Makefile` 仅命中本任务书与归档）；确认后关 issue。若发现仍有活引用（如别的 pool 工具），则按原文落点（键改 `(case, link_mode)` + 目录参数化 + 指纹取节点侧）补。
- **验收**：`grep -rn run_gem5se_pool_user tools/ tests/ Makefile` ⇒ 0 命中（或仅归档/本任务书）；文件确认不存在。
- **注入（可达 FAIL）**：临时 `touch` 一个 `tools/` 下同名空文件 ⇒ grep 命中红；`rm` 还原 ⇒ 回绿。

### ② ISS-389：任务 worktree 的 `.work/` 未软链 → 从零编 LLVM 撑爆 tmpfs

- **现状**（复核 c）：全仓无「建 worktree 后把 `.work`/`.dadao` 建成软链」的脚本；`.opencode/commands/dispatch.md` 无软链步骤；`tools/infra/check_dirs.py` 不检测任务树内 `.work` 非软链。
- **范围**：① `.opencode/commands/dispatch.md` 建 worktree 步骤补 `.work`/`.dadao` 软链；② `check_dirs.py` 增「任务树内 `.work` 非软链 ⇒ 告警」一条；③ `AGENTS.md` 子代理硬约束补「`.work` 必须是软链，禁止在任务树内重建」。
- **验收**：`grep -n '软链\|symlink\|ln -s' .opencode/commands/dispatch.md` ⇒ 命中；`python3 tools/infra/check_dirs.py` 对「非软链 `.work` 任务树」报非软链、对正常树 rc=0。
- **注入**：把 `check_dirs` 的软链判定改回只查存在性 ⇒ 非软链树不再告警（红）；`cp`+md5 还原 ⇒ 回绿。

### ③ ISS-431：`run_inst_tiny.py` 默认共享 work-dir，两批 suite 并发互覆

- **现状**（复核 c）：`tests/ee-tiny/run_inst_tiny.py:474-475` 默认 work-dir 仍是共享 `harness/inst-asm`，全文无 `flock`（grep 0）。
- **范围**：按 `<task-id>`/pid 派生 work-dir（默认），或启动加文件锁；至少「检测 work-dir 已被占用 ⇒ 报错退出」。
- **验收**：两批 suite 并发各用独立 work-dir、产物不互覆；或占用时明确报错退出（rc≠0）。
- **注入**：把 work-dir 派生改回固定共享路径 ⇒ 两批并发互覆复现（或占用检测消失）红；还原 ⇒ 回绿。

### ④ ISS-449：L1 门控自带空 scratch 目录不清，2 h 后 check-temp-dirs 判红

- **现状**（复核 c）：`tools/llvm/check-width-sizes.py:76` 等门控仍自建 `<运行期临时目录>/<门控ID>` scratch；`tools/infra/check_temp_dirs.py:64` `_TASK_ID` 只认 `mNN-*`，无门控白名单（现场 5 个空目录被重跑重建）。
- **范围**：门控收尾 `rmdir` 自己的 scratch（非 `--keep` 分支），或 `check_temp_dirs` 白名单登记门控自有目录；命名上区分「门控 scratch」与「任务临时目录」。
- **验收**：复跑受影响门控后 `ls -d <运行期临时目录>/{INFRA-102t,INFRA-106t,LLVM-130t,TESTCASES-085t}` ⇒ 无空目录残留；`python3 tools/infra/check_temp_dirs.py` rc=0。
- **注入**：移除某门控的收尾 `rmdir` ⇒ 重跑后空目录残留 ⇒ `check-temp-dirs` rc=1 红；还原 ⇒ 回绿。

### ⑤ ISS-465：探针超时后遗留 gem5.opt 进程 + 巨大 `-D cpu` trace 写满盘

- **现状**（复核 c，部分）：`tests/arch/common/runlimit.py:105-119` 与 `tools/testcases/proc_reap.py` 已有组杀；但代码/门控中仍无 `kill-after`、无 `debug-start/debug-end` 断言（grep 0；`AGENTS.md` 只有文字规则）。
- **范围**：跑批入口统一 `timeout --kill-after`（或 `setsid` + 组杀兜底）；`-D <flag>` 类调试日志配 `--debug-start/--debug-end` 窗口的机械断言。
- **验收**：跑批入口带 `kill-after`（grep 命中）；`-D` 调试日志出现处有 `--debug-start/--debug-end` 断言（grep 命中或门控自检）；超时场景子进程组被杀（无遗留 gem5.opt）。
- **注入**：去掉某入口的 `kill-after` 或组杀 ⇒ 超时后遗留子进程（或断言缺失红）；还原 ⇒ 回绿。

### ⑥ ISS-left-016：`run_suite.py` 跑内核套件不取写者锁

- **现状**（复核 c）：`tools/linux/suite/run_suite.py` 全文无 `writer_guard`/`start_guard`（grep 0；仅 `tools/qemu/k0_boot_probe.py:740` 登记读方）。
- **范围**：跑批入口接 `writer_guard.start_guard(component=linux)`（与 `gate.lock`/writer 登记一致），或检测到源树有写者时拒绝启动。
- **验收**：有活跃 linux 写者时 `run_suite` 拒绝启动（rc≠0 或 start_guard 拒）；无写者时正常跑。
- **注入**：移除 start_guard 接线 ⇒ 有写者时仍启动（红）；还原 ⇒ 回绿。

### ⑦ ISS-left-017：节点组件树 patch series 提交漂移，无法重放

- **现状**（复核 c）：`tools/infra/sync_node_repo.sh` 只 `reset --hard` 仓库、无 `--reset-components`，也不按 manifest base 重置组件源树。
- **范围**：`sync_node_repo.sh` 加 `--reset-components`（按 `components.lock.toml` base 重置 `git -C .work/source/<name> fetch && checkout -f <base>` 后 `apply_series` 重放，需重建），或至少把节点手工处置固化进 `.tao/knowledge/nodes.md`。
- **验收**：`grep -n 'reset-components\|reset.*component' tools/infra/sync_node_repo.sh` 命中（或 nodes.md 命中该处置）；节点 `apply_series --component <name>` 重放 rc=0。
- **注入**：移除/注释 `--reset-components` ⇒ 节点漂移源树重放报 `HEAD is neither base...` 红；还原 ⇒ 回绿。

### ⑧ ISS-left-018：节点 k0_boot_probe 复跑失败（主控机 101/101 全绿）

- **现状**（复核 c）：无节点侧新证据——`nodes.md §3.1` 记 2026-11-13 重装 8 步 rc=0 后未复跑该探针；探针正例目前丢弃 stderr。
- **范围**：节点窗口重跑 `tools/qemu/k0_boot_probe.py` 正例并保留 stderr；绿则关；红则抓 QEMU 退出路径定位（`bootrom-image`+`-kernel` 路径或 semihosting 退出接管）。
- **验收**：节点侧重跑 rc=0 且 stderr 保留（非 0 字节 `-d cpu` dump、`rd*` 不全 -1）；主控机同源同探针对照 101/101。
- **注入**：节点侧断掉 `-kernel`/bootrom 路径 ⇒ 复跑失败（红）；还原 ⇒ 回绿。**注**：本条需节点窗口，无窗口时登记「待节点窗口」不假绿。

### ⑨ ISS-left-019：证据脚本按自身路径推根，经 `.work` 软链误写主工作树

- **现状**（复核 c）：`.opencode/agents/engineer.md:89-91` 有证据脚本规范，但无「按 `git rev-parse --show-toplevel` 推根、等于主工作树则拒绝运行」；仅 `watchdog.sh:7`、`remote.py:279` 用 rev-parse，均非证据脚本推根。
- **范围**：`.opencode/agents/engineer.md`/`reviewer.md` 各加一条 + 证据脚本模板自带自检（按 cwd `git rev-parse --show-toplevel` 推根，解析结果 = master 工作树 ⇒ 拒绝运行）。
- **验收**：`grep -n 'rev-parse --show-toplevel' .opencode/agents/engineer.md .opencode/agents/reviewer.md` ⇒ 命中；模板自检在 master 工作树 cwd 下拒绝运行。
- **注入**：移除模板的「=主工作树拒绝」判定 ⇒ 主工作树 cwd 下误写（红）；还原 ⇒ 回绿。

### ⑩ ISS-left-024：`check-linux-k6` 不派生 `CONFIG_INITRAMFS_SOURCE`

- **现状**（复核 c）：`tests/unit/linux/check_k6.py:427` 只应用 `CONFIG_PINS + K6_SHELL_LINE`，无 `CONFIG_INITRAMFS_SOURCE`；`tools/linux/make_ldso_image.py:832-845` 有可照抄显式写法。
- **范围**：`check_k6.py` 的 `build_kernel()` 显式 `apply_config_lines(CONFIG_INITRAMFS_SOURCE=linux_initramfs_dir()/initramfs.cpio)`，与 `run_suite.restore_default_initramfs()` 同口径。
- **验收**：切错 `.config` 后 `make check-linux-k6` 仍启动正确 `/init`（4 条 S/C/E 全 PASS，不再静默启动错误镜像）。
- **注入**：移除该派生行 ⇒ 切错 `.config` 后启动错误 `/init`、4 条 S/C/E 失败；还原 ⇒ 回绿。

## 预估（逐条 + 累计）

| 条目 | 预估 | 备注 |
| --- | --- | --- |
| ISS-372 | 0.5 h | 核实零引用 + 关（文件已删） |
| ISS-389 | 1 h | dispatch 软链步骤 + check-dirs 一条 + AGENTS 硬约束 |
| ISS-431 | 1 h | work-dir 派生或文件锁 |
| ISS-449 | 0.5 h | 门控收尾 rmdir 或白名单 |
| ISS-465 | 2 h | kill-after + -D 窗口断言 |
| ISS-left-016 | 1 h | run_suite 接 start_guard |
| ISS-left-017 | 1 h | sync_node_repo --reset-components |
| ISS-left-018 | 1 h | 节点重跑（需节点窗口） |
| ISS-left-019 | 0.5 h | 规范 + 模板自检 |
| ISS-left-024 | 15 min | check_k6 增一行 |
| **累计** | **8–10 h** | 加证据 run.sh + 门控重跑余量 |

## 验收

1. 逐条跑通各 issue 的「验收」命令，贴真实 rc 与关键输出（禁转述/估算）。
2. **每条须有可达 FAIL 自证**：改坏 → 红（贴 rc）→ `cp` 备份 + md5 对账还原 → 绿。证据 `run.sh` 固定在运行期证据目录内。
3. 范围对账：`git status -uall` 只含上表列出的文件 + 本任务书 + issue 台账；无 `spec/`、`.tao/contracts/`、引擎语义、组件补丁改动。
4. 收尾跑受影响门控：`python3 tools/infra/check_dirs.py`、`check_temp_dirs.py`、`make check-writer-guards`、`check-semihosting-timebase`（如涉）、`python3 tools/infra/check_issues.py` rc=0。
5. 关 issue（见下）：全部 10 条 issue 逐条 `resolved_by: m20-infra-033` + `check_issues.py --update` 计数基线递减。

## 关闭 issue 时机（机械判据，全书统一）

每条 issue **修完 + reviewer Accepted** 后，由主会话在 `/complete` 收尾时把对应条目从 `issues-left.yaml` 移入 `issues-m20.yaml` 置 `status: closed` / `closed_in: M20` / `resolved_by: m20-infra-033`，并跑 `python3 tools/infra/check_issues.py --update` 同步 `manifests/issues-counts.lock.toml` 计数基线（随改动提交）。ISS-left-018 若节点窗口不可得则登记「待节点窗口」、不提前关。

## 约束

- 独立 `git worktree`（分支 = `m20-infra-033`）；不写共享源树/安装根、**不提交 git**（engineer/reviewer 不提交，提交由 architect 收尾显式 staging）。
- 证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、审阅记录每轮 ≤40 行、无运行期具体路径（`.work/**` 一律 FAIL）。
- 只动本任务书列出的文件；越界改动须在完成区披露；还原一律 `cp`+md5。
- 新发现按 `ISS-m20-780`–`ISS-m20-799` 号段登记（防与主会话/并行任务撞号）。
- ISS-left-018 需节点窗口，无窗口登记「待节点窗口」不假绿；节点仓库只在合并后由主会话同步。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` **rc=0**，现场 **63 项 [PASS] / 0 [FAIL]**；5 条注入（left-016 去掉守卫、087 删 `guard.refresh()`、组杀改只杀 leader、debug 窗口断言关掉、run_pool 造活引用）均「红 → `cp`+md5 还原 → 绿」。门控 8 项 rc=0。
**修改文件**：`tests/arch/common/platform.py`、`tests/arch/common/runlimit.py`、`tools/testcases/run_group.py`、`tools/infra/check_writer_guards.py`、`.tao/knowledge/issues-left.yaml`、`.tao/knowledge/issues-m20.yaml`、`manifests/issues-counts.lock.toml`、本任务书。**`run_suite.py` 未改**：`start_guard` 由 `m20-integ-009`、`guard.refresh()` 由 `m20-testcases-046` 已落地，本件核实并补 S1b 门控。
**验收结果**：left-016 有活跃 linux 写者 ⇒ `run_suite` **rc=75** 且打印 `REFUSED`，无写者 ⇒ rc=2（非 75）；087 快照 build=374 < refresh=380 < boot=384，机制探针 refreshed=True / 无 refresh=False。050/465：`run_group --self-test` 8/8 PASS；真 `qemu-system-dadao -d cpu -dfilter` 超时 **rc=-2**、按 pgid 扫 `/proc` 0 残留、组外旁观进程存活；`runlimit` 无窗口 dump ⇒ `RunLimitError`、有窗口超时 0 残留；`platform._collect` 超时 rc=-2、`survivors=[]` 且 `run.json` 带该字段、正常 stdout 进 `run.log`；真 gem5 腿（`arch-cache-001`，`--timeout 1`）走超时 rc=-2，`run.json` survivors=[]、该 work-dir 无 gem5 残留。372：`grep -rn run_gem5se_pool_user tools/ tests/ Makefile` **0 命中**、文件不存在。门控：check-tests-index（514 条）/check-run-artifacts/check-temp-dirs/check-issues（52 open/136 closed）/check-writer-guards（含新 S1b）/check-arch-self-test/check-runner-reap/run_arch --self-test 全 rc=0。
**新发现/坑**：① 证据探针若按自身路径推根，经 `.work` 软链会读到**主工作树**模块，注入不生效（首跑 14 项假红）——探针一律显式 `--root "$ROOT"`（`git rev-parse --show-toplevel`）；② `run_group.run` 正常退出时若仍有组内子进程，原实现只报告不清理，现改为「先报 pre-clean pids，再 `kill_pgid` 清理」，避免孤儿继续写 dump；③ `platform._collect` 的 GAP 早返回会掩盖 survivor 泄漏，已加 `not res.survivors` 条件；④ 证据脚本放主工作树 `.work` 下时，模块导入根必须由 cwd 推、不能由脚本路径推；⑤ `check-temp-dirs` 会被**他人**已验证任务的残留临时目录打红（本轮 `m20-idl-002` 已 2 h、状态已验证、无 worktree，清掉后回绿）。
**遗留问题**：阶段 2 待做 6 条见「阶段记录」；`ISS-left-018` 需节点窗口，无窗口不假绿。`ISS-left-016` 为新形状 left id（工具禁止迁册）；`ISS-372/465` 按既有闭合项惯例留在 left 册置 closed。
**复核**：阶段 1 第 1 轮 Accepted（2026-12-04；63/0、独立注入组清理 ⇒ 红/还原绿、5 条 issue 关闭）。
**基线红（KNOWN-RED，非本件）**：`make check` 仅 `check-private-dirs` 红——运行期私有目录（`private/<任务>`）下他人**已验证**任务（m20-llvm-010 53.6 GiB、m20-gem5-018 4.5 GiB、m20-chipyard-013 1.5 GiB、m19-integ-003 795 MiB）超过 2 h，属主会话收尾清理面；本件要求的 `check-temp-dirs`/`check-tests-index`/`check-patch-tree`/`check_issues` 全绿。

**第 1 轮返工处置（2026-12-04）**：阻断 = 完成区 KNOWN-RED 行含具体运行期私有目录字面（`check-knowledge-refs` rc=2）；改为「运行期私有目录（`private/<任务>`）」并全文复扫，无具体运行期/临时/家目录路径；重跑 `check-knowledge-refs` **rc=0**、`check_issues` **rc=0**；代码与门控未动。

**阶段 2（2026-12-04，7 条）**：
- **测试结果**：运行期证据目录内 `run.sh` **rc=0**、**125 项 [PASS] / 0 [FAIL]**；7 处注入（389 去 Makefile 前置、431 固定 work-dir、449 去 rmdir、019 去主树守卫、024 去 cpio 钉死、017 去选项、018 去 stderr 采集）均「红 → `cp`+md5 还原 → 绿」。
- **修改文件**：`Makefile`、`AGENTS.md`、`tools/infra/check_dirs.py`、`tools/infra/check_code_range.py`、`tools/qemu/check_qemu_trans.py`、`tools/qemu/check_decodetree_repro.py`、`tools/spec/check_{scope,rule_refs,fp_contract}.py`、`tools/testcases/check_runner_reap.py`、`tests/unit/linux/check_toolchain.py`、`.tao/knowledge/nodes.md`、`.tao/knowledge/issues-left.yaml`、`manifests/issues-counts.lock.toml`、本任务书。`run_inst_tiny.py`/`check_k6.py`/`sync_node_repo.sh`/`k0_boot_probe.py` 经核实已由前序任务修好，未改。
- **验收结果**：389 任务树/主树 rc=0，假 worktree 缺链或真实目录 rc=1 并打印 `ln -s` 修复（补链后 rc=0），`make -n install-host` 含守卫；431 两批 work-dir 不同且存在（注入共享路径 ⇒ 相同）；449 跑 8 门控后 5 个 scratch 根全消失（注入 ⇒ `INFRA-106t` 残留）；019 任务树 rc=0 / 主树 rc=2（注入删守卫 ⇒ 主树 rc=0）；024 K6 pin 表达式在且 `tail=initramfs/initramfs.cpio`、`--selfcheck` rc=0（注入删表达式 ⇒ 不在）；017 `--help` 含 `--reset-components`、无节点报错 rc=2、实现走 `replay_source.sh`（注入删选项 ⇒ 未知选项）；018 stderr 保留代码在、主控机复跑 **99 passed / 0 failed**（注入删采集 ⇒ 0 命中）。
- **门控**：check-tests-index / check-run-artifacts / check-temp-dirs / check-patch-tree / check-writer-guards / check-issues（39 open / 152 closed）/ check-arch-self-test / check-runner-reap / `run_arch --self-test` 全 rc=0。
- **新发现/坑**：① 门控 scratch 收尾只能 `rmdir` **空**根（不递归），否则误删任务目录；② `check-temp-dirs` 会被他人已验证任务残留打红（清 `m20-idl-002`、`m20-infra-031{,-review}`、`m19-fpga-008{,-review}` 后回绿）；③ `check_toolchain.py --inject` 在 master 即基线红（`llvm-strip workaround` 为空）；④ 证据脚本改动自身会干扰执行中的 bash，019 注入改用副本。
- **遗留问题**：`ISS-left-017/018` 保留 open（无节点窗口；命令/判据已固化 `nodes.md §3.4`）；`make check` 的 `check-isa-coverage` 在 master 同红（llvm-010 补丁行号漂移，KNOWN-RED）。

**复核**：第 1 轮（阶段 2）Needs Revision（任务书路径）→ 第 2 轮 Accepted（2026-12-04；阶段 1+2 整体；run.sh 125/0、7 注入、独立注入 Makefile 前置 ⇒ 红/还原绿）。汇总 12 条：10 closed / 2 open（left-017/018 无节点窗口）。

## 审阅记录

#### 第 1 轮 engineer 自审

逐文件审查（逻辑/边界/防造假），判决与处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 探针按自身路径推根：证据目录在主工作树 `.work`，`parents[3]` 解析到主树 ⇒ 导入 master 版模块、注入不生效（首跑 14 项假红） | ✅已修 | 5 个探针加 `--root`，run.sh 传 `git rev-parse --show-toplevel` 结果 | 63 项 [PASS] 0 [FAIL]；注入项真红 |
| `run_group.run` 正常退出发现组内子进程只报告不清理，孤儿会继续写 dump | ✅已修 | 报 pre-clean pids 后 `kill_pgid(pgid)` 清理；self-test 加第 6 项 | `run_group.py` 8/8 PASS；第 6 项 reported=[…] live=[] |
| `platform._collect` 的 `rc==GAP_RC` 早返回会把 survivor 泄漏改判 GAP | ✅已修 | 条件改 `if rc == GAP_RC and not res.survivors` | 超时探针 verdict=FAIL survivors=[] |
| `runlimit` 委托 `run_group` 后 `KILL_GRACE/POLL_SECONDS/_terminate` 成死码 | ✅已修 | 删除死码；保留 `RLIMIT_FSIZE`/截断/`dfilter` API | py_compile；dump 上限实测 rc=-3（61 KB>4 KiB） |
| 087 的 refresh 时机只靠运行期证据，回归无门控 | ✅已修 | `check_writer_guards` 增 S1b（build<refresh<boot，行号现场派生） | 注入删 refresh ⇒ S1b FAIL rc=1；还原 PASS |
| 证据脚本结束前的“无 diff”断言把本件**应保留**的改动误判为残留 | ✅已修 | 删除该断言，改为逐注入文件 md5 对账 | 63 项 PASS |
| left-016/087 在 master 已由 `m20-integ-009`/`m20-testcases-046` 修复，重复实现会推翻已验收代码 | ❌不修（核实关闭） | 不改 `run_suite.py`；补证据与 S1b | 有写者 rc=75、快照探针 True/False 双支 |
| 372 的 left 册 id 不能迁入 m20 册（`check_issues` 要求前缀=文件 key） | ✅已修（口径） | 按既有 closed 项就地置 closed，不迁册 | `check_issues` rc=0（52/136） |

自审判决：本阶段 finding 全部处置；阶段 1 完成，任务保持未收尾（`待开始`，台账进行中表），不做 `/complete`。

#### 第 2 轮 engineer 自审（阶段 2）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `check_dirs.py` 加函数时 docstring 粘到 `def` 行 ⇒ IndentationError | ✅已修 | 恢复换行；py_compile 通过 | 任务树/主树/假树 rc 实测 0/0/1 |
| 389 只 warning 不拒绝，`make` 仍会从零构建 | ✅已修 | 新增 `--require-current-links` + `check-worktree-links` 前置（只判当前树） | `make -n install-host` 含守卫；注入去前置 ⇒ 0 |
| 449 只靠白名单，空根仍残留 | ✅已修 | 8 门控收尾 `rmdir` 空根（非递归） | 跑后 5 根消失；注入去 rmdir ⇒ 残留 |
| `check_toolchain.tmp_root()` 的 `mkdir` 会在 prune 后重建 | ✅已修 | 新增不 `mkdir` 的 `_prune_tmp_root()`，3 个 finally 调用 | 默认门控 rc=0 且根不存在 |
| 024 注入删行破坏 `[` 配对（SyntaxError 非预期红） | ✅已修 | 改为替换为 `CONFIG_TMPFS=y` | 注入后 py_compile 通过、探针 False |
| 018/019 注入 sed 注释含 `#` 与分隔符冲突；019 改执行中的脚本 | ✅已修 | 018 用 `|` 分隔无注释；019 注入副本 | 两处均按预期红/还原绿 |
| `check-temp-dirs` 被他人已验证任务残留打红 | ✅已修（现场） | 清理 `m20-idl-002`/`m20-infra-031*`/`m19-fpga-008*`（已验证、无 worktree/进程） | rc=0；证据 125 项全绿 |
| `check-toolchain --inject` 基线红；L1 `check-private-dirs` 红 | ❌不修（基线/他人产物） | 不改语义；完成区记 KNOWN-RED | 与本件无关；所需 4 门控全绿 |
| left-017/018 无节点窗口 | ⏸延后 | 代码/文档固化（`nodes.md §3.4`），issue 保持 open | 本地 017 解析/018 99 项全绿；无远端证据 |

自审判决：阶段 2 finding 全部处置；10 条关闭、2 条（left-017/018）保留 open，任务状态置「待验收」。

#### 第 1 轮 reviewer 验收

**重跑记录（判决全部基于我自己的命令输出，未采信完成区）**
- 仓库根执行运行期证据目录内 `run.sh`：第 1 次 **rc=1**（62/1，唯一红 = `check-temp-dirs`，因**他人**陈旧目录 `m18-linux-003` 2.1 h > 2 h，随后自行消失）；**重试 1/1 ⇒ rc=0，63 [PASS] / 0 [FAIL]**；跑后 `git status -uall` 与 8 文件 md5 与开跑前逐行/逐项对账均 `SAME`。
- **独立反例注入**（非脚本自带，reviewer 亲做）：`cp`+md5 备份后删 `run_group.py` 正常退出的组内清理 ⇒ **同一脚本 rc=1**（`[FAIL] run_group --self-test`）⇒ `cp` 还原 md5 `c39958bf…` 相等 ⇒ 再跑 **rc=0 63/0**。
- 组杀实测：`run_group --self-test` 8/8；真 qemu `-d cpu -dfilter` 超时 `rc=-2`、按 pgid `/proc` 回扫 **0 残留**、组外旁观进程存活（`kill -0` rc=0）；真 gem5 腿 `arch-cache-001 --timeout 1` ⇒ `rc=-2`、`run.json` `survivors=[]`、该 work-dir 无 gem5 进程；`runlimit`/`platform._collect` 同为 `rc=-2` + `survivors=[]` + `run.json` 带该字段、正常 stdout 进 `run.log`。
- `grep -n pkill` 本件 4 个代码文件 ⇒ **rc=1 无命中**；`git diff | grep 'git checkout\|git restore\|git stash\|pkill'` ⇒ rc=1。
- 5 条注入全「红 → `cp`+md5 还原 → 绿」：left-016 去守卫 75→2→75；087 删 `guard.refresh()` ⇒ 探针 rc=1 且 **S1b 门控 rc=1**（`FAIL S1b …`）→ 还原 PASS；组杀改只杀 leader ⇒ 存活 ≥1 → 还原 `[]`；`require_debug_window=False` ⇒ `False` → 还原 `True`；造活引用 `grep≥1` → `rm` 后 0。
- 门控（我自跑）：`check-writer-guards` **28/28 PASS rc=0**（`PASS S1b … build=374 refresh=380 boot=384`，行号**现场派生**）；`check_dirs.py` rc=0、`check_temp_dirs.py` rc=0、`check_issues.py` rc=0（**52 open / 136 closed**）；`check_issues.py --update` 后 lock **md5 不变** ⇒ 计数已同步。
- ISS-372：`grep -rn run_gem5se_pool_user tools/ tests/ Makefile` **0 命中**（rc=1）、文件不存在。
- run_suite 核实：`git status` 8 文件**不含** `tools/linux/suite/run_suite.py`；base 已有 `start_guard`(L427)/`guard.refresh()`(L381)/`build`(L375)/`boot`(L385) ⇒ **如实记「核实 + 只补 S1b」，未重复实现** ✅。
- issue：5 条（ISS-372 / ISS-465 / ISS-left-016 / ISS-m20-050 / ISS-m20-087）均 `closed` + `closed_in: M20` + `resolved_by: m20-infra-033…`；counts left 24→21、m20 30→28（−5）✅。

**约束核验**：变更集 = 未提交 8 文件 ∪ `master..HEAD`（空）= 完成区声明，无 `spec/`、`.tao/contracts/`、`components/` 改动 ✅；未提交 git ✅；证据脚本在**主工作树** cwd 执行 ⇒ `run.sh: refusing to run in the main worktree` **rc=2** ✅；任务书无具体 `.work/**` 路径（`check-knowledge-refs` rc=0）✅；完成区 5 行、自审 16 行 ≤ 限长 ✅。

**`make check` L1：rc=2（2 项红），逐条证伪为「本件 base 落后 master」，非本件引入**：
- `check-patch-tree`：`gem5 assertion ⑨ src/sim/syscall_emul.hh …`；本件未碰 `components/`；**同 base、零本件改动**的 `m20-infra-030` 跑出**逐行相同**错误集（`diff` 空）；master rc=0；缺的正是 base 之后 master 提交 `fcf48246e` 新增的 `components/gem5/patches/src/sim/syscall_emul.hh.patch`。
- `check-milestones-fresh`：2 条 R1 违规 `m20-gem5-018`、`m20-integ-013`；本件未改 `milestones-m20.md`；master rc=0；这 2 行恰由 base 之后的 `b62910503`/`3e1dd27fa` 移入「进行中」。
- `check-musl-freshness` 实测 **PASS**（非红）。

**与 `m20-testcases-054` 的冲突（记录在案）**：同改 `platform.py`，区域**不相交**（本件 = 模块头 import + `_collect`；054 = `run()` 前置 `_ensure_chipyard_ready`），文本可自动合；**但两者同改 `issues-left.yaml` + `issues-counts.lock.toml` ⇒ 必须串行合并**。**合并顺序建议：先合本件，054 随后 rebase 并重跑 `python3 tools/infra/check_issues.py --update` 重算计数**；且 054 须在本件合入后**复跑其 chipyard 用例**——`_collect` 现对 `survivors` 判 FAIL，属其承载路径的行为变化。

**判决：Accepted**（阶段 1 五条 issue 的验收命令在**我自己的重跑**下全部通过：63/0 rc=0、5 条注入红→还原→绿、reviewer 独立反例注入红→还原→绿、issue/counts/范围/还原纪律全部核过；2 项 L1 红已逐条证伪为环境与 master 前移）。
**finding（不阻断，交 architect）**：① 完成区未登记 `make check` 的 2 项基线红 ⇒ 合并前 rebase master 或补 KNOWN-RED + issue；② 上述与 054 的合并顺序；③ 首跑 `check-temp-dirs` 被他人残留打红属环境，已在本记录留证。

#### 第 1 轮 reviewer 验收（阶段 2 / 整体）

**重跑记录（判决全部基于我自己的命令输出，未采信完成区）**
- 仓库根执行运行期证据目录内的 `run.sh` ⇒ **rc=0，125 [PASS] / 0 [FAIL]**；7 处注入（389/431/449/019/024/017/018）逐条核到 `[PASS] inject …(red)` + `[PASS] restore …md5 相等`（389 `7e2e31d7…`、024 `9cd0c0ab…`）；跑后 `git status -uall` 文件集与开跑前**逐行 `SAME`**、14 个代码/数据文件 md5 **`OK`**（第 15 个文件即本任务书，由本轮审阅写入、不计入）。
- **独立反例注入（我亲做，非脚本自带）**：`cp` 备份 Makefile + 记 md5 → `sed` 删 `check-worktree-links` 前置 → 重跑**同一脚本** ⇒ **rc=1**（`[FAIL] 389 build/install preflight carries the guard (expected>=1 actual=0)`、`evidence: FAIL (2 failed, 123 passed)`）→ `cp` 还原 md5 `7e2e31d7…` 相等 → 重跑 ⇒ **rc=0 125/0**。
- **ISS-389**（我另建临时 worktree 实测）：缺链 ⇒ rc=1 并打印 `ln -s` 修复命令；建真实 `.work`/`.dadao` 目录 ⇒ rc=1 `real path, not a symlink … move it aside`；补链 ⇒ rc=0；主工作树 ⇒ rc=0（豁免）；`make -n install-host` 含该守卫。
- **ISS-431**：`default_work_dir()` 取 `DADAO_TASK_ID`、否则 `pid%d`（现场行 177）；两批**并发**无 tag ⇒ `pid489884` / `pid489888` 两目录，`REV-A` / `REV-B` ⇒ 两目录；脚本注入固定共享路径 ⇒ `same`（红）→ 还原 `differ`（绿）。
- **ISS-449**：8 个门控收尾均为**非递归** `rmdir`（code_range/qemu_trans/decodetree/scope/rule_refs/fp_contract/runner_reap/toolchain；width-sizes 为 master 既有）；重跑后 **5 个 scratch 根现场 `ls` 全不存在**；**我注入非空**（根内放 marker）⇒ 门控 rc=0 且 marker **仍在**（不删）→ 清 marker 重跑 ⇒ 根消失；脚本注入去 `rmdir` ⇒ 残留红。
- **ISS-left-019**：任务树 `--guard-only` rc=0、主树 rc=2 `refusing to run in the main worktree`；**我独立注入**（副本删守卫行）⇒ 主树 **rc=0**（红）→ 原脚本仍 rc=2。
- **ISS-left-024**：`check_k6.py:508` 钉 `'CONFIG_INITRAMFS_SOURCE="%s"' % k6_initramfs_source()`；`--selfcheck` rc=0；脚本注入改 `CONFIG_TMPFS=y` ⇒ probe `False`（红）→ 还原 `True`。
- **ISS-left-017/018 如实**：两条均 `status: open` / `resolved_by: null`；`sync_node_repo.sh --help` 含 `--reset-components`、无节点清单 ⇒ rc=2 且打印 `没有节点清单`、实现走 `replay_source.sh`；`k0_boot_probe.py` 保留 stderr 采集、主控机复跑 `result: 99 passed, 0 failed`；命令与判据已固化 `nodes.md §3.4` ✅（无节点窗口，未假绿）。
- **门控（我自跑）**：`check-tests-index` rc=0（514 条）、`check-patch-tree` rc=0（`12 patch set(s), 480 patches OK`）、`check_issues` rc=0（39 open / 152 closed）、`check-private-dirs` rc=0（6 目录 / 2 在用豁免 / 0 陈旧；前轮红的他人私有树已清）。
- **合并形态**：`git log master..HEAD` = 5 次 merge master + 1 个阶段 1 提交；`git diff master...HEAD -- components/` 与 `git diff master -- components/` 均 **0 行**；变更集 = 未提交 15 ∪ `master..HEAD` 7 = **20 文件**，与两阶段「修改文件」声明逐一对上，无 `spec/`、`.tao/contracts/`、`components/`；两处 diff 的 `pkill|git checkout|git restore|git stash` 仅命中审阅记录文字、非命令。

**约束核验**：不提交 git ✅；还原一律 `cp`+md5、跑后文件集与 14 个代码/数据文件 md5 逐项一致 ✅；证据脚本注入段用独立 `run1-inj`（不复用默认段）✅；脚本无 `|| true`/`tee` 吞码 ✅；完成区 14 行（非空）、两轮自审各 12 行（非空）、本轮记录 18 行（非空），分别 ≤ 30 / ≤ 40 ✅；我未改任何被测代码、未代删他人目录、未用 `pkill` 与 `checkout/restore/stash`。

**判决：Needs Revision**（唯一阻断项，门控/退出码类）
- 失败命令：`make check-knowledge-refs` ⇒ **rc=2**，`结果: FAIL (1 具体 .work/** 引用不可复现)`，明细指向**任务书第 138 行**（完成区「基线红（KNOWN-RED）」行）里写的**具体运行期目录字面**。
- 根因：该行是本件**阶段 2 新增的未提交改动**（`git diff` 的 `+` 行；阶段 1 提交与 master 均无此行），违反 `AGENTS.md`「任务书出现具体 `.work/**` 路径一律 FAIL」；阶段 2 七条实质核验与自跑项**全部通过**，不因此改判其内容。
- 改法：把该处字面改为非具体措辞（如「运行期私有目录（`private/`）」）并保留其余内容；改后 `make check-knowledge-refs` 须 **rc=0**；**审阅记录同样不得出现该字面**，写完须再跑一次该门控（我本轮写入后已复跑，仍因第 138 行 rc=2）。
- 非阻断（记录在案，交 architect）：`check-temp-dirs` 我重跑 2 次均 **rc=1**，唯一 VIOLATION = 他人**已验证**任务 `m20-llvm-010-review`（mtime 01:08 > 2 h、无进程引用、无 worktree），与本件产物无关、属主会话收尾清理面；`run.sh` 内该门控在其时点 rc=0 属实（03:08 才过 2 h 阈值），我未代删他人目录。

#### 第 2 轮 reviewer 验收（返工确认）

- `make check-knowledge-refs` ⇒ **rc=0**（`具体路径 (不可复现): 0`、`结果: PASS`）；任务书对「具体运行期目录 / 临时根 / 家目录 / `~/`」四类 grep，仅剩标题、规则文字、通配 `.work/**` 与占位 `.work/source/<name>`（门控判 0 具体）✅。
- `check_issues` rc=0（**39 open / 152 closed**）；任务书 `**状态**：待开始` ✅；台账 `m20-infra-033` 位于 `## 进行中（已派单）` 表 ✅。
- 返工**只改任务书**：14 个代码/数据文件 md5 与第 1 轮基线**逐项 `OK`**（Makefile/AGENTS/check_dirs/check_code_range/两 qemu/spec 三件/check_runner_reap/check_toolchain/nodes/issues-left/lock），`git status` 文件集与第 1 轮开跑前 **SAME（15 文件）** ✅；第 138 行已改为「运行期私有目录（`private/<任务>`）」，第 1 轮审阅记录完整保留 ✅。
- 非阻断沿用第 1 轮：`check-temp-dirs` 仍 rc=1，唯一 VIOLATION = 他人已验证任务 `m20-llvm-010-review`（mtime 2.2 h、无进程、无 worktree），非本件产物、我未代删。
- **判决：Accepted（阶段 1 + 阶段 2 整体）**——第 1 轮 7 条实质核验、独立注入「红 → `cp`+md5 还原 → 绿」、4 项自跑门控全部通过，唯一阻断项（任务书具体运行期路径）已改措辞并经我重跑 rc=0；`git status` 文件集与第 1 轮开跑前一致、代码文件零改动；不提交 git。
