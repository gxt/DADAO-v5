# m20-integ-009: 构建/运维/跑批 B 批（writer 护栏 / 门控前置 / 组杀 / 计数基线）

**模块**：integ
**项目里程碑**：M20
**依赖**：`m20-integ-007`
**可并行分片**：否（同目录单写者）
**预估**：8–9 h（逐条 1–2 h，合计 ~14 h × 0.6 ≈ 8.4 h）
**档位**：大改（多文件/跨脚本，复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

`m20-integ-007` 判定的可自动处理项中，属「构建/运维/跑批」面的一批。范围以 `tools/infra/**`、`tools/testcases/**`、`docs/Process-*`、`Makefile` 为主。**注意**：本批有 3 条（462/465/m20-050）落点在 `tests/arch/common/**` 或 `tests/unit/linux/**`，与 `m20-testcases-034`（C 批，也写 `tests/arch/**`）存在潜在同目录写者，见「协作与写者」。

## 接口规范（逐条：id → 现码证据 → 要改的文件:行 → 验收命令）

| id | 现码证据（file:line） | 要改 | 验收命令 |
| --- | --- | --- | --- |
| ISS-left-016 | `tools/linux/suite/run_suite.py` 全文无 writer_guard/start_guard（grep 0） | 跑批入口接 `writer_guard.start_guard(component=linux)` | `grep -n start_guard tools/linux/suite/run_suite.py` ⇒ 命中；有活跃写者时拒绝启动（rc≠0） |
| ISS-left-017 | `tools/infra/sync_node_repo.sh` 无 `--reset-components`、不按 manifest base 重置组件源树 | 加 `--reset-components`（按 `components.lock.toml` base 重置+重建），或固化进 nodes.md | `tools/infra/sync_node_repo.sh --help` 出现 `--reset-components`；或 `grep -n reset nodes.md` |
| ISS-431 | `tests/ee-tiny/run_inst_tiny.py:474-475` 默认 work-dir 共享 `harness/inst-asm`，全文无 flock | 按 task-id/pid 派生 work-dir 或启动加文件锁 | 两批并发不再互覆；`grep -n 'flock\|work_dir' tests/ee-tiny/run_inst_tiny.py` 命中派生/锁 |
| ISS-389 | 全仓无建 worktree 脚本；`.opencode/commands/dispatch.md` 无 `.work`/`.dadao` 软链步骤；`tools/infra/check_dirs.py` 不检测任务树内 `.work` 非软链 | dispatch 建树步骤加软链 + check_dirs 增一条 | `grep -n '.work' .opencode/commands/dispatch.md` 出现软链步骤；check_dirs 对「任务树内 .work 非软链」报警 |
| ISS-left-010 | `tools/infra/check_issues.py` 无总条数/分册 open 数基线 | 加 `--expect` 计数文件（删除/迁移须同步计数） | 删一条 open 后 `check_issues.py --expect …` rc≠0；还原 rc=0 |
| ISS-left-023 | `tools/infra/check_musl_freshness.py` 只覆盖 lib/libc.so、libc_pic.a（:17/:29），不含静态 lib/libc.a、lib/crt1.o | 两静态产物纳入同一 stamp 校验 | 改源树戳后 `check_musl_freshness` 对静态产物报红；重建后绿 |
| ISS-462 | `tests/unit/linux/k2_irq_probe.py:256,264` 直接 apply_config_lines + make_vmlinux 写共享构建树且不登记 | `make_defconfig`/`make_vmlinux` 入口自身登记写者 | `grep -n start_guard/register tools/linux/make_vmlinux.py`（或 defconfig 入口）命中；并发写被护栏拒绝 |
| ISS-464 | `Makefile` 仅 :1425 定义 check-disk、无 build-* 前置；tools/infra 无证据到期归档脚本 | build-* 挂 check-disk 前置 + 证据按里程碑归档脚本 | `make -n build-qemu`（例）前置含 check-disk；归档脚本存在且 rc=0 |
| ISS-465 | `tests/arch/common/runlimit.py:105-119`、`tools/testcases/proc_reap.py` 已有组杀，但无统一 kill-after、无 debug-start/debug-end 断言 | 跑批入口统一 kill-after + `-D` 调试窗口断言 | `grep -rn 'kill-after\|debug-start' tools/testcases tests/arch/common` ⇒ 命中；注入超时无遗留子进程 |
| ISS-m20-050 | `tests/arch/common/platform.py:323-328` subprocess.run 无 start_new_session（超时只杀载体）；runlimit 组杀未被 arch 驱动统一用 | `_collect` 走 runlimit/组杀 + 收尾校验无遗留子进程 | 超时后 `pgrep -f qemu-system-dadao\|gem5.opt` ⇒ 0 遗留；收尾自检项存在 |
| ISS-left-008 | `tools/infra/check_patch_tree.py:284-360` 只验 series↔patch↔源树一致，无补丁自身完整性自检 | check_patch_set 增廉价自检（文件尾/括号平衡/index blob） | 构造缺闭合行补丁 → `check_patch_tree` 红；还原回绿 |
| ISS-left-019 | `.opencode/agents/engineer.md`、`docs/Process-0*.md` 无「证据脚本按 git rev-parse --show-toplevel 推根、等于主工作树则拒绝」规则 | engineer/reviewer 规范各加一条 + 证据脚本模板自带自检 | `grep -rn 'show-toplevel' .opencode/agents docs/Process-0*.md` 命中该规则 |

## 协作与写者

- 本批 462/465/m20-050 落点涉 `tests/arch/common/**`、`tests/unit/linux/**`：与 C 批（`m20-testcases-034`，写 `tests/arch/**`）**须串行**（C 批开工须等本批这 3 条完成或本批整体完成）；其余条目只碰 tools/infra、tools/linux、tools/testcases、Makefile、docs，与 C 批/`m20-testcases-033` 无同目录冲突。
- 与 `m20-integ-008`（A 批）无同目录写者（A 碰 tools/llvm、check_temp_dirs，B 碰 tools/infra 其余脚本），可并行。

## 验收标准

1. 逐条跑通上表「验收命令」，贴真实 rc 与关键输出。
2. 每条须有可达 FAIL 自证（改坏 → 红 → `cp`+md5 还原 → 绿），证据 `run.sh`。
3. 范围对账：`git status -uall` 只含上表列文件 + 任务书；不改 `components/**` 源码/补丁（462 只改 tools/linux 入口登记，不动组件补丁）。
4. 收尾跑受影响门控：`python3 tools/infra/check_issues.py`、`check_patch_tree`（涉 left-008）、`check_musl_freshness`（涉 left-023）、`make check-disk` rc=0。

## 约束

独立 worktree（分支 = `m20-integ-009`）；不提交 git；还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径；**新发现按 `ISS-m20-057` 起登记**。

## 完成区

**测试结果**：`make check`（L1）rc=0（改动后连跑两轮）；证据 `run.sh` rc=0 —— 复核前 45 项 [PASS]，补 `389` 注入（3 项）与 `431` 清理断言（2 项）后现场 **50 项 [PASS]**；注入面据实：**7 条**做「改坏 → 红 → `cp`+md5 还原 → 绿」（left-016 / 462 / left-017 / 431 / left-023 / 464 / 389），**4 条**用现场构造的反例（left-010 少一条 open 的计数基线、left-008 截断补丁副本、465+050 的 self-test leader-only 杀与无窗口 dump、left-019 主工作树执行拒绝），不改被测源码；各门控自测 rc=0（`check_musl_freshness --self-test`、`archive_evidence --self-test`、`run_group --self-test`、`check_patch_tree` 全仓 rc=0、`check_writer_guards` 27/27）。
**修改文件**：`tools/linux/suite/run_suite.py:407/423`、`tools/infra/writer_guard.py:530`、`tools/linux/make_defconfig.py:247/312`、`tools/linux/make_vmlinux.py:231`、`tools/infra/sync_node_repo.sh:41`、`tests/ee-tiny/run_inst_tiny.py:161/494`、`tools/infra/check_dirs.py:242/313`、`.opencode/commands/dispatch.md:69-70`、`tools/infra/check_issues.py:60-137` + 新 `manifests/issues-counts.lock.toml`、`tools/infra/check_musl_freshness.py:102`、`Makefile:155-156/1441` + 新 `tools/infra/archive_evidence.py`、`tools/testcases/run_group.py`（新）+ `tools/testcases/lib/run_qemu_test.py:438/463` + `tests/shared/signature.py:125`、`tools/infra/check_patch_tree.py:147`、`.opencode/agents/engineer.md:95` / `reviewer.md:99` / `docs/Process-07:229`、`tools/infra/check_writer_guards.py:83`、`.tao/knowledge/issues-m20.yaml`（+057/058/059）。
**验收结果**：left-016 rc 75（有写者）/2（无写者）；left-017 `--help` 命中、未知选项 rc=2；431 两批 work-dir 不同、注入共享目录重现缺陷、两处 work-dir `rm -rf` 后不存在（无残留）；389 默认 warn rc=0、`--strict-worktrees` 命中 m19-chipyard-013 rc=1，**注入（关掉 worktree 检查）⇒ strict 转绿 rc=0，还原后再次 rc=1**；left-010 少一条 open rc=1、真基线 rc=0；left-023 触碰源文件 rc=1、还原 rc=0；462 有写者 rc=75、登记随退出清除；464 `make -n build-qemu|linux-vmlinux` 首行 check_disk、归档 dry-run rc=0；465/050 真 `qemu -d cpu` 无窗口 rc=3、有窗口超时后 `/proc` 零遗留；left-008 截断补丁报 2 problem、原补丁 0；left-019 主工作树执行 rc=2。
**新发现/坑**：① `manifests/issues-counts.lock.toml` 多会话并行会互相打红，收尾须 `--update`（ISS-m20-058）；② 现场有 `m19-chipyard-013` 真实 2.3 G `.work`（ISS-m20-057，strict 门控命中它，故 L1 默认只 warn）；③ `run_qemu_test.py` 的 YAML 载体已退役（ISS-m20-059），真正跑 qemu 的是 `tests/shared/signature.py`，组杀接在那里才有效；④ musl 静态产物判据用「源文件 mtime 不新于产物 + stamp 一致」，不用 sysroot 副本（suite 直接从 `.work/source/musl/lib` 链接）；⑤ check_dirs 的任务树检查必须容忍**别人**的在用/遗留 worktree，否则 L1 恒红。
**遗留问题**：**留 C 批**：`ISS-462` 的 `tests/unit/linux/k2_irq_probe.py` 直调点、`ISS-465` 的 `tests/arch/common/runlimit.py` 统一 kill-after 接线、`ISS-m20-050` 的 `tests/arch/common/platform.py::_collect` 组杀 —— 本次均不改 `tests/arch/**`，改在入口侧（`make_defconfig`/`make_vmlinux` 自登记、`run_group` 提供机制、`signature.run` 接线）；C 批接线后 `runlimit` 可直接 import `tools.testcases.run_group`。

## 审阅记录

#### 第 1 轮 engineer 自审

逐文件审查（逻辑/惯用法/防造假），判决与处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `register_writer` 在同进程二次调用会被判「并发写者」而拒绝 | ✅已修 | 把「记录持有者 pid == 本进程」判为 nested（返回 []） | 证据 462「registration writes and clears its record」 |
| `run_group.run` 起草时的 survivors 重扫分支是死代码、`__import__("tempfile")` | ✅已修 | 删死分支、顶部 `import tempfile`、kill 后单次扫描 | `run_group --self-test` 7/7 PASS |
| 仅杀 leader 后 `kill_group` 取不到 pgid（leader 已收尸） | ✅已修 | 新增 `kill_pgid(pgid)`，`kill_group` 回退 `proc.pid` | self-test「leader-only kill leaves survivors」+ 清理回绿 |
| `check_musl_freshness` 初版比对 sysroot 副本 ⇒ 现场 2 项 FAIL（sysroot `libc.a` 与构建树不同、无 `crt1.o`），判断错误 | ✅已修 | 改为「构建树产物存在 + 源文件 mtime 不新于产物 + source stamp 一致」 | `--self-test` 含 inject-8/9/10 全 PASS，真树 rc=0 |
| `patch_integrity` 初版把小括号也算平衡 ⇒ 现存 36 problem 假红（字符串/注释内括号） | ✅已修 | 只查花括号，先剥离字符串/字符常量与行注释 | 全仓 `check_patch_tree` rc=0；截断补丁 2 problem |
| `archive_evidence --apply` 不带 `--milestone` 会搬走全部证据 | ✅已修 | `--apply` 必须配 `--milestone`，否则 rc=2 | 实跑 rc=2 |
| `check_issues --update` 只在形状校验前执行，可能掩盖错误 | ⏸延后 | 计数更新是显式动作，输出只写计数文件；形状错误下一次运行仍报 | `--update` 后紧跟 `check_issues` rc=0 |
| `check_dirs` 严格模式接进 L1 会因**别人**的 worktree 恒红 | ❌不修（设计） | 默认 warn、`--strict-worktrees` 才 ERROR | 证据 389 两支 rc 实测 0/1 |
| `tests/shared/signature.py` 不在任务书文件表内（属实现所需的最小接口面：真正跑 qemu 的驱动） | ✅已修（披露） | 仅替换 `run()` 内部实现，签名/返回值不变（`rc=-2` 超时语义保持） | 真 qemu 运行 rc=33 + 8 B 签名流；证据 050 超时 rc=-2 |


#### 第 1 轮 reviewer 验收

**重跑记录**（仓库根相对路径；退出码取 `cmd; echo $?`，不用管道取码）

- 运行期证据目录内 `run.sh` ⇒ **rc=0**；`[PASS]` **45** 行、`[FAIL]` **0** 行，末行 `evidence: PASS (12 issues covered)`；连跑两轮同值（完成区写「48 项」，见 finding ①）。
- `make check` ⇒ **rc=0**，末行 `repository checks (L1): PASS`；`make check-knowledge-refs` ⇒ rc=0（写入本记录后重跑亦 rc=0）。
- 门控：`check_issues` rc=0（60 open / 62 closed / 122 条）、`check_patch_tree` rc=0（12 patch set / 468 patches OK）、`check_musl_freshness` rc=0、`check_writer_guards` 27/27 rc=0、`make check-disk` rc=0、`check_dirs` 默认 warn rc=0。
- **组杀（审查自造超时，非复用证据脚本）**：`signature.run('sleep 300 & 孙进程 & exec 孙进程', timeout=1.5)` ⇒ `rc=-2 blob=b'' elapsed=1.5s leftover=[]`（扫描排除自身与祖先）；真 `qemu -d cpu -dfilter` 超时 3 s ⇒ `rc=-2 qemu_leftover=[]`；无 `-dfilter` ⇒ 抛 `DebugWindowError`；`exit 7` ⇒ `rc=7 blob=b'ABCD'` ⇒ **签名与 `rc=-2` 语义未被替换破坏**（`log`/`out` 通道、超时清空 blob 与旧实现同口径）。
- **写者锁（审查自造活写者 pid）**：`run_suite --only nosuch` ⇒ **rc=75**（空状态目录 ⇒ rc=2）；`make_vmlinux` ⇒ **rc=75**；`make_defconfig` ⇒ **rc=75**；均打印 `writer-guard: REFUSED`，且 `register_writer` 位于 `main()` 首段（先于写共享构建树）。
- **464**：`make -n build-qemu / install-host / install-cfx-aliases / linux-vmlinux` 首行均为 `python3 tools/infra/check_disk.py --path .`；`archive_evidence --apply`（不带 milestone）⇒ **rc=2**；`make archive-evidence MILESTONE=M19` ⇒ rc=0。
- **left-010（独立注入）**：删 `issues-m20.yaml` 一条 open ⇒ `check_issues` **rc=1**（`COUNT: issues-m20.yaml open expected=18 actual=17`）；`cp` 还原后 md5 `390cdaba…` 相等 ⇒ **rc=0**。
- **left-008（三类各造一例 + 仓库级注入）**：无尾换行 ⇒ `file does not end with a newline`；`@@` 头行数 +1 ⇒ `has 0/4293 lines (expected 0/4293)`；新文件花括号 `2:1` ⇒ `unbalanced braces`；干净补丁 ⇒ `[]`。再截掉真补丁 1 字节 ⇒ `check_patch_tree` **rc=1**（`patch integrity: … does not end with a newline`），`cp`+md5 `ecf901b7…` 还原 ⇒ **rc=0**。
- **431（并发自测）**：两批 `DADAO_TASK_ID=REVCONC-A/B` 同跑 `--scan-only` ⇒ rc0/0，work-dir 分别 `harness/inst-asm/REVCONC-A` 与 `…/REVCONC-B` 且均存在；不带 task id 两进程 ⇒ `pid1477580` / `pid1477582`。
- **重复 id 自测**：向 ledger 追加一条重复 id ⇒ `check_issues` **rc=1**（`DUPLICATE id: … first seen in …`）；还原 ⇒ rc=0。

**范围/还原**：`git status -uall` 审前/审后均 **23 行逐行相同**、逐文件 md5 逐行相同；**无 `tests/arch/**` 改动**；越界项 `tests/shared/signature.py` + `tools/testcases/run_group.py` 已在完成区披露，经上实测签名与 `rc=-2` 语义不变；未提交 git；注入还原全程 `cp`+md5（未用 checkout/restore/stash）。

**约束核验**：独立 worktree、分支 = 任务号 ✓；完成区/记录无运行期路径 ✓；462 只改 tools/linux 入口登记、`components/**` 零改动 ✓；新发现落在 `.tao/knowledge/issues-m20.yaml` ✓（号段问题见下）。

**阻断（合并前必须处理）——编号撞号**：`m20-integ-007` 已把 **`ISS-m20-053`** 登为「nohup 附注入 README」，本批又登 `053`（`m19-chipyard-013` 的私有构建目录为真实目录、非软链）+ `054`/`055`；实测 `check_issues` 对重复 id 判 **rc=1** ⇒ 两任务先后合入必红，且 `m20-integ-008`/`034`/`035` 任务书同样写「从 `ISS-m20-053` 起登记」。**要求**：本批三条改号（建议 **`056/057/058`**，或与 007 协调后顺延 `054/055/056`），并同步改任务书完成区/新发现中对这三个号的引用；号段统一分派请架构师裁定。

**非阻断 finding（architect 收尾改）**：① 完成区「`run.sh` 48 项 PASS」实测 **45**；② 完成区「12 条各含注入→红→还原→绿」中 389（只用 strict 真红）、465/050（只用 self-test）无「改坏→还原」注入；③ 证据脚本的 `rmdir` 因 `log/` 子目录非空而静默失败，每次证据运行在共享 harness 下留一个空壳目录。

**判决：Needs Revision** —— 仅因上「阻断」的编号撞号；其余验收命令在我自己的重跑下全部通过，约束无其它违反。

#### 第 2 轮 engineer 自审（返工处置）

| finding（第 1 轮 reviewer） | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 编号撞号：`053` 被 `m20-integ-007`、`054` 被 `m20-integ-008`、`056` 被主会话占用 | ✅已修 | 本批三条改为 `ISS-m20-057`（m19-chipyard-013 私有 `.work`）/`ISS-m20-058`（计数基线多会话冲突）/`ISS-m20-059`（`run_qemu_test.py` 无活调用方）；同步改约束行「按 `ISS-m20-057` 起登记」、完成区③条与修改文件串 | `check_issues` rc=0（60 open / 62 closed，无 DUPLICATE）；三号在 `.tao/knowledge/issues-m20.yaml` 各出现一次 |
| 完成区「48 项 PASS」实测 45 | ✅已修 | 完成区改为「复核前 45 项；补 389 注入（3）+ 431 清理断言（2）后现场 50 项 [PASS]」 | `run.sh` 逐项打印，`grep -c '\[PASS\]'` = 50，rc=0 |
| 「12 条各含注入」不实（389、465/050 无改坏-还原） | ✅已修 | 据实写「7 条做 cp+md5 注入、4 条用构造反例」，并给 389 补注入 | 见下条 |
| 389 缺可达 FAIL 注入 | ✅已修 | `run.sh` 新增：`sed` 关掉 `check_task_worktree_links(...)` ⇒ `--strict-worktrees` 转 **rc=0**（缺陷重现）；`cp` 还原（md5 `f7ca4a72…`）⇒ 再跑 **rc=1** | `[PASS] 389 inject: check disabled => strict run green` + `[PASS] 389 restored: strict run red again` |
| 证据脚本 `rmdir` 静默失败、留空壳目录 | ✅已修 | 431 两处 `rmdir` → `rm -rf`，并加两条断言「清理后 work-dir 不存在」 | `[PASS] 431 cleanup: per-run work dirs removed` + `[PASS] 431 inject cleanup`；运行后 `inst-asm/m20-integ-009-*` 不存在 |

#### 第 2 轮 reviewer 验收

- **阻断已解除（编号撞号）**：本批三条改号为 `ISS-m20-057`（m19-chipyard-013 私有 `.work`）/`ISS-m20-058`（计数基线多会话冲突）/`ISS-m20-059`（`run_qemu_test.py` 无活调用方）；约束行、完成区③、修改文件串同步更新。
- **主会话复验**：`check_issues` **rc=0**（60 open / 62 closed，**无 DUPLICATE**）。
- **返工项核对**：证据项数 45→50（补 389 注入 3 项 + 431 清理断言 2 项）；389 补 cp+md5 注入（关检查 ⇒ strict 绿、还原 ⇒ 红）；431 残留目录清理 `rmdir` → `rm -rf` + 「清理后不存在」断言。
- **判决：Accepted**。
