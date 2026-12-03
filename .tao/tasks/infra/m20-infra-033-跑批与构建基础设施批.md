# m20-infra-033: 跑批与构建基础设施批（run_pool 退役收口 / worktree .work 软链 / 跑批并发与写者锁 / 门控 scratch 自清 / 超时进程组 / 节点组件漂移 / 证据脚本推根 / K6 initramfs）

**模块**：infra
**项目里程碑**：M20
**依赖**：无（`ISS-462`（构建树写者登记）由 `m20-infra-032` 承接，不重复；本批 ISS-left-016 的 `run_suite` 读方登记与 `m20-infra-032` 的 `make_defconfig/make_vmlinux/make_initramfs` 入口自登记同属 `writer_guard` 接线、但不同文件，建议与 032 串行避免同时改 writer 接线）
**可并行分片**：否（单 worktree 单写者；同属跑批/构建基础设施一条任务书收口；ISS-left-017/018 需节点窗口）
**预估**：8–10 h（逐条 0.25–2 h，合计 ~8.75 h，加证据 `run.sh` 与门控重跑余量；明细见「预估」段）
**档位**：大改（跨多脚本/文档 + 节点验证，复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（ISS-left-017/018 需节点窗口）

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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
