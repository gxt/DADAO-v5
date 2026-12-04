# m20-linux-019: LTP 子集阶段 2（syscalls）

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-linux-018`（**并行**，不共享输出文件：阶段 1 写 `suite.yaml`/`triage.yaml`/`candidates-stage1.yaml`，本阶段只写 `candidates-stage2.yaml`/`suite-stage2.yaml`；但共享 `.work/source/ltp` + `components/ltp/patches` 单写者写面、共享内核/安装根，构建动作须与阶段 1 串行协调，跑批可并行）
**可并行分片**：是（按 syscall 族分批，节点 server207/208 并行跑；文件面不相交）
**预估**：1–2 天（用户 2026-12-04 裁定口径）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：主控机串行构建一次内核 + 分批 initramfs，节点（**server207/208 优先**，ics150–180 归阶段 1）`--skip-build` 并行跑；构建 `JOBS=32`、测试 `--jobs` 按节点核数 ×3/4（64 核⇒48、40 核⇒30）

## 用户裁定（2026-12-04）

> LTP 分三阶段推进，阶段 2 = **`syscalls` 子集（1922 条）**，可分族/分批；**与阶段 1（`linux-018`）并行**，但要**文件隔离**避免互踩。

## 背景

`syscalls` 是 LTP `runtest/` 最大子集（机械计数 **1922 条**，与阶段 1 背景一致），覆盖文件/内存/进程/信号/时钟等各 syscall 族。阶段 1（`mm`/`fs`/`syscalls-ipc`/`sched`，267 条）已把「候选清单派生 → `run_suite.py --expect` 跑批 → 分诊四类 → 稳定 PASS 入子集」的骨架跑通；本阶段把同一骨架复用到 `syscalls` 全量，先跑「核心面」约 500 条，再扩全量，并在节点并行。目标不是全绿，而是**真实跑完 + 分诊**：稳定 PASS 与其余按类登记，最终并表由**后续汇总任务**做，本阶段不动正式 `suite.yaml`/`triage.yaml`。

## 文件隔离（硬要求）

- **只写**：
  - `tests/unit/linux/suite/ltp/candidates-stage2.yaml`（候选清单 + 分诊，落点与 schema 对齐阶段 1 的 `candidates-stage1.yaml`）
  - `tests/unit/linux/suite/ltp/suite-stage2.yaml`（或等价分批定义，如 `suite-stage2-<族>.yaml`）
- **禁改**：`tests/unit/linux/suite/ltp/suite.yaml`、`tests/unit/linux/suite/ltp/triage.yaml`、`tests/unit/linux/suite/ltp/candidates-stage1.yaml`（阶段 1 正在写）。
- **共享面协调**：`.work/source/ltp` + `components/ltp/patches` 与阶段 1 同组件单写者；内核/安装根共享，构建动作串行、跑批并行；不引入第三份 suite 定义去覆盖正式 `suite.yaml`。
- 最终并表（把阶段 2 稳定 PASS 并入正式 `suite.yaml`/`triage.yaml`）由后续汇总任务做，本阶段**不碰**。

## 范围

1. **候选生成**：从 `.work/source/ltp/runtest/syscalls` 机械派生候选清单——处理 `-a/-v/-p` 等参数、同一 `prog` 的多 tag（`open01_02`）、helper 依赖（`resource_files`、`*.sh` 脚本）、datafiles/`LTPROOT`/安装树依赖（标 `SUITE_ENV` 候选，不阻塞其余）；去重并落 `candidates-stage2.yaml`（「runtest 条目 → suite 字段（id/dir/prog/timeout/族）」映射 + 每条 verdict/排除原因）。
2. **按族分批**：把候选按 syscall 族（文件/内存/进程/信号/时钟/其它）分组；每族一「批」，先筛**核心面约 500 条**（每族取代表，优先不依赖安装树/helper 在 PATH 的用例）跑通，再扩**全量 1922**。
3. **跑批与分诊**：主控机构建一次内核 + 各批 initramfs；节点 `--skip-build` 并行跑每批；每条给 `PASS/TCONF/FAIL/SKIP` 等 verdict 与归类；**TCONF 必须写原因**；非 PASS 按 triage 四类（`KERNEL_BUG`/`TEST_ADAPT`/`UNSUPPORTED`/`SUITE_ENV`）分类 + 证据 + 复评条件，写回 `candidates-stage2.yaml`。
4. **不改内核/测试语义**；不改 LTP 上游源码（如需适配，补丁走 `components/ltp/patches` 一文件一补丁并说明，`docs/Process-01`；注意该目录与阶段 1 共享，加补丁须先核阶段 1 是否已占用同名文件）。

## 接口规范

- 输入：`.work/source/ltp/runtest/syscalls`（1922 条）；`tests/unit/linux/suite/ltp/suite.yaml`（阶段 1 在读，只读参考 schema）；构建器 `tools/linux/suite/build_ltp.py`、runner `tools/linux/suite/run_suite.py`、校验 `tests/unit/linux/suite/check_suite.py`；节点工具 `tools/infra/remote.py`、`sync_node_artifacts.sh`、`sync_node_repo.sh`。
- 输出：
  - `tests/unit/linux/suite/ltp/candidates-stage2.yaml`：候选清单（1922 条映射，含「族」字段用于分批 + 每条 verdict/排除原因/分诊依据）。
  - `tests/unit/linux/suite/ltp/suite-stage2.yaml`（或等价分批定义）：每批的 suite 定义，供 `run_suite.py --expect` 使用。
  - 运行期 `results.json`/`summary.txt`/逐启 console（落运行期证据目录，节点回传经 `remote.py collect` 汇总）。
- 约束：只写上述 stage2 文件；禁改 `suite.yaml`/`triage.yaml`/`candidates-stage1.yaml`；不改 `components/linux/**`、`tests/**` 判据、`spec/`、`.tao/contracts/`、QEMU 模型；不改版本号；不套用 RISC-V/x86/ARM 经验（DADAO 页 64 KiB、大端）；独立 worktree（分支 `m20-linux-019`）；实现阶段不提交 git；还原一律 `cp`+md5。

## 验收标准

1. 每批在节点真实跑完并回传结果：贴 `summary.txt`/`results.json` 统计（候选数、PASS/TCONF/FAIL/SKIP 计数、退出码）。
2. `check_suite.py` 对本阶段定义 rc=0；若需扩展 checker 支持多 suite 定义，先按「待裁定 1」说明方案再动手。
3. `make check-patch-tree` 485/0（或仅 chipyard 2 条已知）。
4. `python3 tools/infra/check_issues.py` rc=0。
5. 证据脚本固定名 `run.sh`（落运行期证据目录），含**节点调度**（host 列表、批次→节点映射）与**汇总**（各批统计合并 + 全量 1922 的 verdict 分布）。
6. **不接 L2/L3**（用户口径：先跑通再评估）。
7. 体例：完成区 ≤30 行；日志 `<TASK-ID>-<purpose>.log`；不提交 git。

## 待裁定 / 说明

1. **checker 多 suite 定义（已答复：选择 (b)）**：不注册 `ltp-stage2`、不改 `suite_cases.SUITES`/`suite_checks.run_checks`（已核 `git diff` 未改这两文件）；`check_suite.py --suite ltp --results <stage2 批次的 results.json>` 会按正式 `suite.yaml`（14 例）判红，属预期——本阶段一致性改由 `run.sh` 内的 `verify.py`（expect=ledger、分诊覆盖、计数重算、回读 LTP 源真值、批次覆盖）与 `audit.py`（逐例对回自身批次 results.json、节点 kernel/image=staged）逐条重算承担；阶段 2 定义只经 `run_suite.py --expect <stage2 定义>` 运行。
2. **节点 `--skip-build` 复用粒度（须先说明）**：`run_suite.py --skip-build` 只跳过「构建 LTP 二进制 + 造镜像」，仍会 `build_kernel`（把镜像 cpio 嵌进 vmlinux）。节点要复用主控机一次性构建的 vmlinux + 各批 cpio，需确认复用机制（copy 预构建 vmlinux + 批 cpio 后如何让 runner 认到，或扩展 runner 加 `--skip-kernel` 类开关）。开工前先说明节点侧复用方案。
3. **条数口径**：1922 = `runtest/syscalls` 机械条目数（含同一 `prog` 多 tag 与 helper）；「核心面约 500」为量级，以实际筛选为准。若口径有误请主会话转达。
4. **candidates-stage2 落点与 schema**：沿用阶段 1 `candidates-stage1.yaml` 的 schema（runtest 条目 → suite 字段映射 + verdict/分类），加「族」字段。若阶段 1 的 candidates 落点/schema 有变，本阶段跟随（文件隔离仍成立，只是 stage2 文件；但最终并表口径留给后续汇总任务）。

## 完成区

**测试结果**：候选 1552（任务书 1922 = 1959 非注释行含 370 空行），可建 1368；跑完 1173：PASS 692 / TCONF 174 / TBROK 231 /
FAIL 61 / SIGNAL 5 / TIMEOUT 3 / HOST_TIMEOUT 2 / MISSING 5；构建失败 195、镜像不可承载 184；核心面 495 全跑完，扩展面 678 在 server207。
**修改文件**：`tools/linux/suite/run_suite.py`（默认关闭的 `--reuse-kernel` + `SUITE_BOOTROM`，与 018 分支同名同语义）+
`tests/unit/linux/suite/ltp/{candidates-stage2,suite-stage2,triage-stage2}.yaml`（1552 行映射+族+verdict/分诊；1173 例 expect=实测；
481 行分诊 = KERNEL_BUG 81 / SUITE_ENV 387 / UNSUPPORTED 13）。
**验收结果**：仓库根执行运行期证据目录内的 `run.sh` → **PASS 19/19**（rc=0）：共享 loader 加载三文件、`verify.py`
（expect=ledger、分诊覆盖、计数重算、回读 LTP 源真值、批次覆盖）、`audit.py`（逐例对回自身批次 results.json、
节点 kernel/image=staged）、`check-patch-tree` 485 补丁仅 chipyard 2 条已知、`check_issues.py` rc=0、
`check_knowledge_refs.py` rc=0、复用自测（正常跑 PASS→复用同 verdict 且 vmlinux sha 不变→坏 bootrom rc=2）、注入（改 expect /
删 triage 行 → rc=1；cp+md5 还原 → rc=0）、1552 全量分布。
**checker 口径（待裁定 1 已答复，选择 (b)）**：不为 stage2 注册正式 suite、未改 `suite_cases.py`/`suite_checks.py`（`git diff` 可证）；
`check_suite.py --suite ltp` 只认正式 14 例 `suite.yaml`，对本阶段 results.json 判红（rc=1）属设计预期，一致性由 `run.sh` 内
`verify.py`/`audit.py` 按 stage2 三文件逐条重算承担。
**节点调度**：master 只串行构建（每 shard 13–18 s 出 vmlinux+initramfs）；server207 队列执行：第一批 20 片
= 19×30 例 + 1×3 例（peak 10，536 s），round2 只重排 89 个 FAIL/不稳定项、10 个 9 例 shard（9 slot，peak 9/9，
280 s，最长 shard 183 s），节点总墙钟 1076 s、load 0.68→5.79（64 核）；server208 由 M19 Vivado 占用，ics150–180 归 018。
**新发现/坑**：①「1922」=1959−37 注释（含 370 空行），真实条目 1552；②`ext-10` 的 `fanotify04` 在 1 GiB guest 下触发
`Kernel panic: System is deadlocked on memory`（OOM 无 killable），同 shard 后续 38 例 MISSING；`core-05` 的 22 例 MISSING
则无 panic（`getrandom01` 挂死、QEMU 被 SIGTERM）；③`getrandom01` 首轮 HOST_TIMEOUT、round2 PASS（ISS-m18-005 族，跨轮不稳定 20 例）；
④TBROK 前三因 `Failed to acquire device` 85、`Cannot parse kernel .config` 60、`Test killed(timeout?)` 15（镜像补 loop 设备 +
`/proc/config.gz` 可把大批 SUITE_ENV 变真 verdict）；⑤其他会话 `install-host` 窗口致 writer-guard rc=75，
处置=私有内核树+固定 qemu 副本+`--allow-concurrent`；⑥单镜像+cmdline 切片方案按用户裁定停止（合约限 32 MiB、内核无 cmdline），
`suite_init.c` 已 `cp` 还原（md5 与 master 一致）、`run_suite.py --slice` 已撤回，per-shard 镜像与 1173 条结果保留。
**遗留问题**：不并表（后续汇总任务）；不接 L2/L3；每例 wall time 未插桩（以 guest alarm 3 例 + 最长 shard 183 s 报）；节点仅用 server207；「外部 initrd」另立任务。
**第 1 轮返工处置**（reviewer Needs Revision，均记录级、未重跑跑批）：F1 ✅ 完成区改「仓库根执行运行期证据目录内的 `run.sh`」，
`check_knowledge_refs.py` FAIL→PASS 并纳入 `run.sh`（19/19）；F2 ✅ 待裁定 1 标「已答复：选择 (b)」+ 完成区「checker 口径」段；
事实订正 ✅ core-05 22 例 MISSING 无 panic（getrandom01 挂死/SIGTERM）、38 例属 ext-10（fanotify04 panic）、shard 19×30+1×3、
自测项名改为「normal run boots（image rebuilt; kernel built or reused）」。
**复核**：第 1 轮 Needs Revision（记录级 F1/F2）→ 第 2 轮 Accepted（2026-12-04；run.sh 19 项、注入 rc=1/还原绿、事实与原始 run 目录逐项对上）。

## 审阅记录

### 第 1 轮 engineer 自审（自主逐行）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 复用路径可能 boot 到与镜像不匹配的 vmlinux（无内核树可校） | ✅已修 | staging 总把 vmlinux+image 成对拷；`audit.py` 断言节点 `kernel.sha256`/`image.cpio_sha256` == staged 记录 | run.sh §3「node runs reused the staged kernel image and initramfs」 |
| 只存前 4000 字符，LTP 结论行在尾部 → 分诊读不到 TFAIL/TBROK | ✅已修 | `refresh.py` 重读各例自身 run 目录，存 head+tail | 分诊 KERNEL_BUG 66→81（`Test killed`/`SIGSEGV` 归位），verify 全绿 |
| `args` 把 tag 当 prog，1548 行伪 args | ✅已修 | 按 token 位置取（`tag prog [args]` / `;` 末段） | 渲染后仅 15 行有 args，与 runtest 多参数行数一致 |
| TBROK 一律 SUITE_ENV，掩盖内核侧击杀 | ✅已修 | `Test killed`/`SIGSEGV`/`SIGBUS` → KERNEL_BUG + 复评条件 | 同上，81 条 KERNEL_BUG 逐条带证据行 |
| 用例 host 归属丢失 | ✅已修 | render/audit/schedule 从 `node-dispatch.json` 取 host | 汇总 `hosts` 显示 core=master、ext/r2=server207 |
| audit 逐 attempt 比对，round2 后误报 | ✅已修 | 改为「按台账 batch 找到该例自己的 run 再比」 | audit PASS，且能点名 batch 漂移 |
| 其他会话 install-host 期间 guard rc=75 | ✅处置 | 私有 `DADAO_LINUX_BUILD` + qemu 副本 + `--allow-concurrent`（每次日志可见） | core-06..09 重跑全部 rc=0 |
| 单例 wall time 未插桩 | ⏸延后 | 需改 `suite_init.c`（共享文件，超出本任务范围） | 以 TIMEOUT 集合 + 最长 shard 报告 |

### 第 1 轮 reviewer 验收（2026-12-04）

**重跑记录（均在仓库根、相对路径执行，输出为本人终端原文）**
- 运行期证据目录内的 `run.sh` → `run.sh: PASS (18 checks)` **rc=0**（连跑两遍同结果）。
- 同一脚本在主工作树执行 → `refusing to run in the main worktree` **rc=2**（仓库根自证生效）。
- 独立注入（`cp`+md5 备份后删 `triage-stage2.yaml` 首行）→ `run.sh: FAIL (2/18 checks failed)` **rc=1**；`cp` 还原 + `md5sum -c` 三文件 OK，复跑 **rc=0**。
- 独立注入台账副本（改 1 个 verdict）→ `audit: FAIL (1 problem(s))` rc=1，干净副本 rc=0；`schedule.py --min-inflight 99` rc=1 / 默认 rc=0 —— 三个脚本均有可达 FAIL 路径，非恒真。
- `make check-patch-tree` → **rc=2**，`patches=485 problems=['2'] known=2`（仅 chipyard `bootrom.vast.hex` 两行）；`python3 tools/infra/check_issues.py` **rc=0**。
- `make check-knowledge-refs` → **rc=2 FAIL**，唯一违规 = 完成区「验收结果」行的具体运行期路径（见 F1）。

**独立重算（不用工程师的计数）**
- PyYAML 全量读 `candidates-stage2.yaml`：1552 行；PASS 692 / TCONF 174 / TBROK 231 / FAIL 61 / SIGNAL 5 / TIMEOUT 3 / HOST_TIMEOUT 2 / MISSING 5 / BUILD_FAIL 195 / ENV_EXCLUDED 184 = 1552，与声明 `counts` 逐项相等；`runtest/syscalls` 非空非注释 = 1959−370−37 = 1552 ✓（「1922」差异口径成立）。
- `triage-stage2.yaml` 481 行 = 1173−692；类 SUITE_ENV 387 / KERNEL_BUG 81 / UNSUPPORTED 13；evidence、case_output、recheck 无空值；TBROK 前三因现场统计 = loop 85、`Cannot parse kernel .config` 60、`Test killed` 15 ✓。
- 节点 38 个 run 全部 `kernel.reused=true`，kernel/image sha 与 staged 逐个比对 **0 mismatch**；调度命令行确含 `--skip-build --reuse-kernel`。
- 调度日志原文：`20 shard(s) in 536 s`、in-flight 峰值 10；`10 item(s) in 280 s wall, peak concurrency 9/9 slots`、`longest shard 183 s`；dispatch 38 次全 `server207`（master 495 / server207 678），`server208` 仅 stage 未派批（其上 vivado 进程仍存活，占用说法属实）。

**回退与隔离**
- `tools/linux/suite/suite_init.c` md5 与 master 逐字节相同；仓内 grep 无 `read_slice`/`--slice`/`image_sweep`；分支 0 提交，变更 = 任务书 + `run_suite.py` + 3 个 stage2 yaml（与「5 文件」声明一致）；`suite.yaml`/`triage.yaml`/stage1 未动；`run_suite.py` 改动全在 `reuse`/`SUITE_BOOTROM` 分支内，默认路径行为不变（自测正常跑 rc=0）。

**判决：Needs Revision**（两处均为文档/记录级改动，不需重跑跑批）
- **F1（阻断：L1 门控红）** `make check-knowledge-refs` rc=2，唯一原因是完成区「验收结果」写了被禁止的具体运行期证据路径（ISS-352）。改法：该行改为「仓库根执行运行期证据目录内的 `run.sh`（rc=0，18/18）」，重跑该门控须 rc=0（主工作树当前为 PASS，本分支不得把它带红）。
- **F2（阻断：验收标准 2 + 待裁定 1 未落地）** 实测 `python3 tests/unit/linux/suite/check_suite.py --suite ltp --results <stage2 某批 run>/results.json` → **rc=1**（S1/S2/S3a/S3f 四项红：它按正式 `suite.yaml` 14 例判，stage2 1173 例必不匹配）；而完成区与「待裁定」段**均未记录选择了 (b) 及理由**。改法：完成区补 2–3 行写明「验收标准 2 走待裁定 1 的 (b)：不注册 stage2 suite、未改 `suite_cases.py`/`suite_checks.py`（已核未改），一致性由运行期证据目录内 `run.sh` 的 `verify.py`/`audit.py` 逐条重算承担；`check_suite.py` 对 stage2 按设计 rc=1」，并在待裁定 1 标「已答复」。
- **非阻断 finding**：① 完成区把 core-05 那批 22 例 MISSING 归到 fanotify04 panic——实测该批 console **无 panic**（qemu 被 SIGTERM，起于 `getrandom01` 挂死），38 例那批才是 fanotify04 panic；②「20 个 30 例 shard」实为 19×30 + 3（`ext-10` 另 60 例单跑）；③ 自测项名 “builds the kernel” 实际日志为 `kernel: unchanged … skipped rebuild`。
- **finder 裁定建议（供 architect 定夺）**：`fanotify04` OOM panic（`System is deadlocked on memory`，一次毁掉整批 38 例）⇒ **建议新立 ISS**；`getrandom01` 跨轮不稳 ⇒ **已由 `issues-left.yaml` 的 ISS-m18-005 覆盖，只引用不新开**；TBROK 前三因（loop 85 / `/proc/config.gz` 60 / timeout 15）属镜像 SUITE_ENV 缺口 ⇒ **只留遗留 + 后续补镜像任务，不立 ISS**。

### 第 2 轮 reviewer 验收（2026-12-04，只核返工项 + 不回归，未重跑跑批）

**重跑记录（仓库根、相对路径，本人终端原文）**
- 运行期证据目录内的 `run.sh` → `run.sh: PASS (19 checks)` **rc=0**（19 条 `[OK]`、0 `[FAIL]`）；同脚本在主工作树执行 → `refusing to run in the main worktree` **rc=2**。
- `make check-knowledge-refs` → **rc=0**（`结果: PASS (0 具体运行期路径引用)`），且该门控已纳入 `run.sh` 第 4 段。
- `python3 tools/infra/check_issues.py` → **rc=0**（5 open / 205 closed）；`make check-patch-tree` → **rc=2**、`485 patches / 2 problem(s)`，两行均为 chipyard `bootrom.vast.hex`——查明为**分支基线旧**（基线 a4d68ef45 早于 master 修复该 patch 的 2ffa92d71，本分支未碰该文件），主工作树同命令 **rc=0 / 0 problem**，非本任务回归。
- 独立注入（`cp`+md5 备份后删 `triage-stage2.yaml` 首行）→ `run.sh: FAIL (2/19 checks failed)` **rc=1**；`cp` 还原 + `md5sum -c` OK → 复跑 **rc=0 / PASS 19**。验收前后 `git status -uall` 快照逐行相同、5 文件 md5 未变；`run.sh` 注入段用独立 `inject/` phase 目录，不复用默认 run 目录。

**返工项核验**
- F1 ✅ 消：完成区 `grep` 无具体运行期路径，门控 rc=0。
- F2 ✅ 落地：待裁定 1 已标「已答复：选择 (b)」并写明理由；完成区有「checker 口径」段；`git diff HEAD` 与 `git status -uall` 均无 `suite_cases.py`/`suite_checks.py`。
- 事实订正 ✅ 与原始 run 目录一致：core-05 首轮 60 例 = 22 MISSING + 1 HOST_TIMEOUT，console `kernel panic` 计数 **0**、尾行 `getrandom01` 起 → `terminating on signal 15`；ext-10 60 例 = **38 MISSING**，console 456 行 `ltp-fanotify04`、483 行 `System is deadlocked on memory`；第一批 20 shard ingest 合计 **573 例 = 19×30 + 1×3**，`20 shard(s) in 536 s`、in-flight 峰值 10。
- 不回归 ✅ 变更集仍 5 文件（`run_suite.py` + 3 个 stage2 yaml + 任务书）；禁改的 `suite.yaml`/`triage.yaml`/`candidates-stage1.yaml` 未动；完成区 28 行 ≤30；`--reuse-kernel`/`SUITE_BOOTROM` 仍默认关闭。

**判决：Accepted**

