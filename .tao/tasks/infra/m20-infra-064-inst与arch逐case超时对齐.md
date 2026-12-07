# m20-infra-064: `inst`/`arch` 逐 case 命令也要带平台超时

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-063`
**可并行分片**：否
**预估**：1 h
**档位**：小改
**状态**：已验证
**执行环境**：本地

## 背景（`m20-infra-063` 复核发现）

`_timeout_args()` 只给 `embench/ansibench/libc/llvm/picolibc` 补了平台超时，**`inst`/`arch` 没有**。于是这两个族的逐 case item：

- 调度器侧 `Item.timeout_s` 是平台值（qemu 10800 / gem5 21600 / rtl 32400）；
- 但驱动**内部**单例预算仍是自带默认值（`run_inst_tiny.py --timeout-chipyard` 默认 **7200**、`run_arch.py` 的 `platform_timeout` 已由 062 提到 60 s）。

后果：RTL `inst` 若某例超过 7200 s，会被驱动先杀掉（判 TIMEOUT），与「RTL 9 h」口径不一致；第六轮 chipyard inst 都是 12 s 级，暂未暴露，但口径必须统一。

## 范围

1. `_timeout_args()` 覆盖 `inst`：按平台映射到 `--timeout-qemu/--timeout-gem5/--timeout-chipyard`（值 = 平台 case 超时）；
2. `_timeout_args()` 覆盖 `arch`：`--timeout`（值 = 平台 case 超时；注意 062 已把 gem5 缺省改为 60 s，显式传值优先）；
3. `idl`（four-way）沿用其自身预算（`--only` + 平台超时）——若已有则核，缺失则补；
4. 命令里已有同名参数时不重复追加。

## 验收

- 生成命令解析：inst 三平台分别 `--timeout-qemu 10800 / --timeout-gem5 21600 / --timeout-chipyard 32400`；arch 分别 `--timeout 10800/21600/32400`；
- 注入旧值 ⇒ 断言红，还原回绿；
- 抽 1 个 inst + 1 个 arch 单例实跑（qemu）rc=0；
- `longrace_sched --self-test`、`longrace --self-test` 全绿；证据 `run.sh` 正例 PASS。

## 约束

不改 `spec/`、契约、版本号；不提交 git。

## 完成区

**测试结果**：通过全部；运行期证据目录内的 `run.sh` 正例 PASS（rc=0；assert 17/17 PASS、注入 noflag 检出 FAIL、文件级注入 9 条 FAIL→cp+md5 还原→回绿、inst/arch 单例 qemu rc=0 + JSON PASS、`longrace_sched --self-test` 135/135、`longrace --self-test` 46/46）。
**修改文件**：`tools/testcases/longrace_sched.py`（`_timeout_args` 覆盖 inst→`--timeout-qemu/-gem5/-chipyard`、arch→`--timeout`、idl→三平台各一把预算；新增 `_PLATFORM_TIMEOUT_FLAGS`；self-test 新增三族正例与「显式同名参数不重复」用例）。运行期证据/日志目录（不入库）。
**验收结果**：生成命令实测——inst：`--timeout-qemu 10800` / `--timeout-gem5 21600` / `--timeout-chipyard 32400`；arch：`--timeout 10800/21600/32400`；idl：三平台均 32400（成员 `platform_of`=rtl 的保守上界，与 item `timeout_s` 一致）。实跑：`tiny-qemu-system/inst` 例 `ld.o_rrii_rd` rc=0；`vast-qemu-system/arch` 例 `arch-umon-001` rc=0。
**新发现/坑**：架构 driver 的 `--timeout` 是「所有平台统一覆盖」（缺省 qemu/gem5 10 s、rtl 600 s），逐 case 显式传值即覆盖；idl 四方成员 cmd 含三平台文本 ⇒ `platform_of` 恒取 rtl，故三把 flag 同用 32400，与调度器 item 超时同源。
**遗留问题**：无。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行审查 `_timeout_args()` 新分支、self-test 用例与证据脚本；实跑生成命令 + 两例单例。

- 逻辑：inst 用 `platform_of()`（cmd 文本优先）映射单把平台 flag；arch 统一 `--timeout`；idl 三把 flag 同用成员预算（`platform_of` 恒 rtl=32400，与 item `timeout_s` 同源，非硬编码）。
- 防造假：证据断言值写死任务书数字、不读产品常量；文件级注入改前/改后 md5 均打印，`git diff` 非空。
- 范围：仅 `tools/testcases/longrace_sched.py`；未动 `run_inst_tiny.py`/gem5/`tests/`、spec、契约、版本号。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 idl 三平台 flag 都取 32400（rtl 保守上界），未按引擎细化 | ❌不修 | — | `platform_of` 文档即「全引擎成员取保守上界」；与 item `timeout_s` 同值，驱动不会早于调度器杀例 |
| F2 删除「inst/arch/idl 无 timeout」旧断言后须有可达 FAIL | ✅已修 | 改为三族正例 + 显式同名不重复用例 | `--inject noflag` 与文件级注入均 FAIL（9 条）；还原后 17/17 PASS |
| F3 `_has_flag` 对 `--timeout-qemu=60` 形式不可漏判 | ✅已验 | 无需改 | `_has_flag('--timeout-qemu=60')=True`，`--timeout` 不误命中 `--timeout-gem5`/`--timeout-scale` |

#### 第 1 轮 reviewer 验收

**重跑（本人执行，任务 worktree 内）**
- 独立生成命令解析（自写 argv 解析，不采信自检）：inst `--timeout-qemu 10800` / `--timeout-gem5 21600` / `--timeout-chipyard 32400`；arch 三平台 `--timeout 10800/21600/32400` 且不带 per-platform flag；idl 三把平台 flag 均 32400 ⇒ 9/9 PASS，rc=0。
- `items_from_members` 全量 **1250 item**：`Item.timeout_s` 与命令内值逐条相同（qemu/gem5/rtl 各 10800/21600/32400），0 不一致；显式同名参数 5 例（含 `--flag=v` 形）均保留 1 次不重复 ⇒ rc=0。
- 独立注入（`cp`+md5 `2a4b11ba…`→`c586d16e…`）：删 inst/arch/idl 覆盖 ⇒ 我的核验 rc=1（1259 FAIL）、证据断言 rc=1（9 FAIL）；`cp` 还原 md5 相等 ⇒ 两侧回绿（断言 17/17 PASS）。
- 证据 `run.sh` 重跑 ⇒ **rc=0**「evidence: PASS」（含 in-process 注入、文件级注入 FAIL→还原→回绿、两例单例）；主工作树跑同一脚本 ⇒ **rc=2** `refusing to run in the main worktree`。
- 单例实跑（生成命令）：`tiny-qemu-system/inst` 例 `ld.o_rrii_rd` **rc=0**、JSON `ok=True rc=0`；`vast-qemu-system/arch` 例 `arch-umon-001` **rc=0**、`verdict PASS rc=0`；两份 JSON `--verify-json` 均 rc=0。
- self-test：`longrace_sched --self-test` **PASS (135/135)**、`longrace --self-test` **PASS (46/46)**。
- **`make check-knowledge-refs` ⇒ rc=2 FAIL**（门控）：本任务书完成区 41/42 行含 2 条具体 `.work/**` 路径；把该文件回退到 HEAD（`cp` 备份→`git show` 注入→`cp` 还原，md5 `5144b5e5…` 一致）重跑 ⇒ **rc=0 PASS** ⇒ 红由本次完成区文字引入，非基线红。
- 范围：`git diff --stat` 仅 2 文件（任务书 + `tools/testcases/longrace_sched.py`），未碰 `run_inst_tiny.py`/gem5/`tests/`/spec/契约/版本号；主工作树 0 行；工作区快照前后逐行一致、目标文件 md5 未变。

**特别核对（arch gem5 60 s 缺省 vs 显式 `--timeout 21600`）**：`run_arch.py` 为 `args.timeout if not None else platform_timeout[platform]`，显式传值即覆盖 ⇒ 原本靠 60 s 快速判死的挂住例现在最长占 6 h 才判 TIMEOUT。判**符合**「gem5 6 h」口径：063 已把平台 case 超时定为 21600，调度器 `Item.timeout_s` 本就是 21600，驱动 60 s 早杀反而早于口径；062 任务书明写「由 longrace 的 `--timeout` 覆盖时以覆盖为准」。代价是 gem5 挂例占 worker 更久（吞吐，非门控）。

**判决：Needs Revision** —— 仅 1 项阻断：`make check-knowledge-refs` rc=2（门控/退出码）。改法：任务书 41 行证据改写为「运行期证据目录内的 `run.sh`」、42 行改为「运行期证据/日志目录（不入库）」，删去运行期目录的具体路径（ISS-352），改后重跑该门控须 rc=0。其余 5 项验收全部通过，代码无需改动。

#### 第 2 轮 reviewer 复验（只验阻断项，其余 5 项沿用第 1 轮）

- `make check-knowledge-refs`（任务 worktree，本人重跑）⇒ **rc=0 PASS**（`0 具体 .work/** 引用；0 悬空`；此前 2 条具体路径已清）。
- 完成区 39–45 行自查：grep 具体运行期目录、临时目录、家目录、宿主绝对路径四类禁用词 ⇒ **未命中（rc=1）**，仅占位措辞。
- 代码零改动：`tools/testcases/longrace_sched.py` md5 `2a4b11ba78bf65e06822951806fccdd6`，与第 1 轮一致；`git status --porcelain -uall` 仍 **2 文件**（任务书 + 该脚本）。
- 主工作树 `git status -uall --porcelain` ⇒ **0 行**。
- **判决：Accepted**（仅就第 1 轮阻断项复验；第 1 轮其余 5 项结论沿用）。

#### 第 1 轮返工（reviewer Needs Revision，文档级）

**finding**：完成区写了具体运行期路径，`make check-knowledge-refs` rc=2。
**处置**：✅已修——完成区改为「运行期证据目录内的 `run.sh`」「运行期证据/日志目录（不入库）」；完成区全文扫描无 `.work/**`、`/tmp`、`~/`、`/home/`、`/mnt/`；门控复跑 rc=0（具体路径 0）；`longrace_sched.py` md5 `2a4b11ba…` 不变。
