# m20-infra-054: longrace 运行时正确性（孤儿模拟器 / arch 模式 / --jobs / 节点源树）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-053`
**可并行分片**：否
**预估**：3–5 h
**档位**：大改
**状态**：待验收
**执行环境**：本地 + 节点

## 背景（第四轮 2026-12-07 03:54–07:09，3655 例，PASS 3018/82.5%）

四个独立问题，都有盘上证据：

1. **超时后模拟器变孤儿**：worker 用 `start_new_session=True` 起 driver，模拟器又在自己的 session（`tests/shared/signature.py` 注释：setsid）。case 超时只 `killpg` driver 组 ⇒ **模拟器存活**。2026-12-07 07:45 在 ics150 复现：杀 8 个 driver 后留下 **8 个 qemu 秒级 100% CPU**；`server208` 上还留着 run 4 的 1 个孤儿（load 5.48）。
2. **arch 逐 case `--mode` 写死**：`run_arch: ERROR: --case arch-pmem-002 不允许 --mode hmon`（成员 base 固定 mode，用例要求别的模式）⇒ 21 例 `载体 rc=-2`。
3. **`--jobs` 对单 case 无用且有过度订阅**：实测 libc `basename` jobs=48 30.58 s vs jobs=1 27.20 s；embench `aha-mont64` jobs=8 30.60 s vs jobs=1 28.84 s。而 20 worker × jobs=48 = 960 并发对 40 核。
4. **节点缺 LTP/kselftest 源树**：`run_suite: SETUP ERROR: .work/source/ltp is not the LTP tree — run 'make fetch' first` ⇒ ltp 94 + kselftest 10 全红（环境，不是测试失败）。

## 范围

1. **杀整棵进程树**：case 超时/判死时，除 driver 进程组外，按 session/进程树清理模拟器；清理后做「遗留子进程校验」，残留即报红。验收要有「制造超时 → 无孤儿」证据。
2. **arch 模式**：逐 case 命令按用例自身模式（`tests/arch` 的 `modes`/`requires`）传 `--mode`，不得沿用成员固定值。
3. **`--jobs 1`**：逐 case 命令统一 `--jobs 1`（驱动接受该参数者），消除过度订阅。
4. **节点源树**：给出两种处理并在证据里体现——(a) 节点 `make fetch` 拉 LTP/kselftest 源树后这两类可跑；(b) 无源树节点把该成员标 `not-applicable（缺源树）`，不判红、不静默。

## 验收

1. 制造一次 case 超时（短周期注入）⇒ 超时后节点上无 qemu/gem5/sim 残留（逐节点 `ps` 证据）；
2. arch 21 例中至少 5 例（含 `arch-pmem-002`）逐 case 命令带正确 `--mode` 且 rc=0；
3. 生成命令里 `--jobs 1`；抽 libc/embench 各 1 例实跑确认；
4. LTP/kselftest：节点 fetch 后 `ltp-msgctl03` 等 3 例 rc=0；或在无源树节点输出 `not-applicable（缺源树）`；
5. 证据脚本「运行期证据目录内 `run.sh`」正例 PASS + 注入 FAIL；两套 self-test 全绿。

## 约束

不改 `spec/`、`.tao/contracts/`、版本号；不改测试语义；日志 `<任务ID>-<purpose>.log`；不提交 git。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-07）

判决：可交付，无未修 finding。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 超时只 `killpg(driver)`，setsid 模拟器残留 | ✅已修 | `_tree_snapshot`/`kill_tree`：先按 `/proc` ppid 树收集 driver+全部后代（含其 pgrp），SIGTERM→SIGKILL，再按 starttime 回扫 survivor；worker 超时与 `kill_child`/SIGTERM 均走它 | 7 节点探针 `rc=124 leaks=[]`、`RESIDUAL=no`、`ps` 无 marker；注入 killpg-only 后残留存活（检出） |
| arch 成员固定 hmon，smon/umon-only 用例 rc=2 | ✅已修 | `_arch_case_mode` 从 `tests/arch/modes.yaml` 取用例自身模式（hmon>smon>umon），逐 case 追加 `--mode` | `arch-pmem-002` ⇒ smon、`arch-pmem-003` ⇒ umon；5 例实跑 rc=0 |
| 单 case `jobs=48` 过度订阅且更慢 | ✅已修 | `_case_command` 用 `_JOBS_RE` 把任意 `--jobs N/=N` 改为 `--jobs 1`（仅驱动已接受该参数者） | libc basename 27.3 s、embench crc32 28.9 s，均 rc=0 |
| 节点缺 LTP 源树被当红 | ✅已修 | worker 识别两种 SETUP 缺源树签名，记 `NOT-APPLICABLE（缺源树）`；verdict/成员状态不红；报告 run.log 点名原因 | server207/208/zzx202/ics170/ics180 实跑 NA；ics150/160 有源树 SKIP；manifest rc=0 |
| 残留未报红 | ✅已修 | `member_final_status`：`leaks` 非空 ⇒ FAIL；scheduler 透传 `leaks` 并写 timeline `leak` | 自测 leaks rec ⇒ FAIL；无 leaks 同记录 ⇒ TIMEOUT（反例可达） |
| SIGTERM 杀死 worker 时可能漏树 | ✅已修 | worker 安装 SIGTERM/SIGINT/SIGHUP handler，先 tree-kill（不复入锁）再按默认动作退出 | 两套 self-test 全绿；evidence 的 stop 路径由 kill_child 覆盖 |

## 完成区

**测试结果**：通过 9/9 证据阶段；`longrace_sched --self-test` 123/123、`longrace --self-test` 45/45、`l3_run --self-test` 46/46；运行期证据目录内 `run.sh` rc=0（6m57s）。
**修改文件**：`tools/testcases/l3_run.py`、`tools/testcases/longrace_sched.py`、`tools/testcases/longrace.py`（入库）；运行期证据脚本与日志（不入库）。未提交 git。
**验收结果**：
- 超时无孤儿：7 节点各注入一次 `setsid` 模拟器超时，均 `rc=124 leaks=[]`、`RESIDUAL=no`、`ps` 无 marker；注入 killpg-only 后残留存活（rc=0 检出），随后清理并对原 worker 双次回绿。
- arch：21+ 用例 catalog 全部带用例自身 `--mode`；实跑 `arch-pmem-002/003/umon-001/ptw-001/hart-001` 均 rc=0（0.4–3.2 s）。
- `--jobs 1`：libc `functional/basename` 27.3 s、embench `crc32` 28.9 s，均 rc=0（不再 30.6 s 级）。
- 源树：无 LTP 树节点（server207/208/zzx202/ics170/ics180）实跑 `ltp-msgctl03` ⇒ `NOT-APPLICABLE（缺源树）`、成员 NOT-APPLICABLE、manifest rc=0；ics150/160 有树 SKIP。
- 残留即红：leaks rec ⇒ FAIL；同记录无 leaks ⇒ TIMEOUT（反例可达）。
**新发现/坑**：`scp` 不展开远端 `$HOME`，需用 `~/DADAO-v5`；worker 的 signal handler 不可再取 `state` 锁（会与主线程死锁），已改为锁外读取；`run_arch --case` 的 `--mode` 必须属于该 case 的 modes，否则 rc=2。
**遗留问题**：无（LTP 采用 (b) 无源树 not-applicable；未在节点执行 `make fetch`）。

### 第 1 轮 reviewer 验收（2026-12-07）

判决：**Accepted**（大改档 ≤60 min；下列命令与退出码均为本人重跑，非采信完成区）

**重跑记录**
1. 仓库根执行运行期证据目录内的 `run.sh` ⇒ `rc=0`（9 阶段，09:20:36→09:27:34，6m58s；各阶段日志 `[FAIL]` 计数 0）：parse（arch catalog **50** 例全带自身 `--mode`；libc/embench/llvm/idl 四成员 `--jobs 1`）、real-arch 5 例 rc=0（arch-pmem-002 smon 0.5s、arch-pmem-003 umon 0.4s、arch-umon-001 1.9s、arch-ptw-001 0.6s、arch-hart-001 3.1s）、real-jobs libc `functional/basename` 28.2s / embench `crc32` 28.8s 均 rc=0、nodes 7 节点 ×3 全 PASS（rc=124、leaks=[]、RESIDUAL=no、ps 无 marker）、na 5 节点 NA + ics150/ics160 有树 SKIP、leak-red 双向、inject（killpg-only ⇒ RESIDUAL=yes 检出）、regreen ×2、两套 self-test。
2. 主工作树执行同一 `run.sh` ⇒ `rc=2` 拒跑（先于任何写盘）。
3. `longrace_sched --self-test` rc=0（123/123）、`longrace --self-test`（45/45）、`l3_run --self-test`（46/46），与完成区数字一致。
4. 本人独立注入（审查者自建运行期脚本，20/20 PASS）：kill_tree 后 driver + setsid 孙子 + 同 pgrp 曾孙全灭、`leaks=[]`；**同机旁观者全部存活**（他人 session 的 sleep、本会话 pgrp 的 sleep、另一棵完整任务树的 driver+孙子+曾孙）；worker 收 SIGTERM ⇒ 15s 内 `rc=-15` 退出（无锁死）且其 driver 树全灭 ⇒ handler 确实走 `kill_child(use_lock=False)` → `kill_tree`。
5. NA 反例（13/13 PASS）：非该签名 SETUP ERROR（同样带 `make fetch`）/ 有关键词无 `make fetch` / 无关失败 ⇒ 理由均为空；端到端 worker rc=2 且无理由 ⇒ `member_final_status`=**FAIL**；签名 ⇒ NOT-APPLICABLE；另核 leaks⇒FAIL、无 leaks 超时⇒TIMEOUT、rc=127⇒FAIL。

**约束核验**
- 变更集 = 4 文件（3 代码 + 任务书），无 `spec/`、`.tao/contracts/`、版本号改动；未提交 git；开工/收尾 `git status` 与 4 文件 md5 逐行一致（我仅追加本审阅记录）。
- 收集依据：`/proc` ppid 树快照（杀前采集，防 driver 死后孤儿被 reparent）+ starttime 回扫防 pid 复用 + 组级重扫；排除 `pgrp<=1` 与 worker 自身 pgrp；SIGTERM(grace 2s)→SIGKILL，逐 pid 直杀仅限快照内后代 ⇒ 不伤同节点其它任务。
- arch 唯一真源：`tests/arch.yaml` 字段白名单无 `modes`，模式只在 `tests/arch/modes.yaml`（`run_arch` 双向核对、`sampling.py` 同源读取）；`_arch_case_mode` 取 hmon>smon>umon，无可用模式即 `CatalogError`（fail-closed）。
- `--jobs`：`--jobs 48` 与 `--jobs=8` 均改写为 `--jobs 1`，`--jobsX` 不误伤（本人探针实测）。
- 证据脚本：以 cwd 的 `git rev-parse --show-toplevel` 与 worktree list 首项比对，相等即 rc=2；断言均有可达 FAIL（nodes/inject/regreen 双向、leak-red 双向、na 有 `ran>0` 与「超时不得记 NA」反向保护）；阶段命令直接取自身退出码，无管道吞码。

**非阻断 finding（交 architect 定夺）**
1. `--scheduler static` 回退路径未同步修复：超时仍只 `killpg`、缺源树仍判红（默认 `workqueue`，Makefile 未引用 static）。
2. L3 worker 无 signal handler（本地 7200s 超时 `_kill_group`、liveness 用 SIGKILL），极端情形仍可能留树；L3 成员不含 ltp/kselftest，NA 只落 longrace 侧属预期。
3. 完成区「新发现/坑」写远端家目录形态 `~/…`（非宿主绝对路径，门控 PASS），建议措辞改为「远端仓库根」。
