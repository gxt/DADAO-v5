# m19-testcases-017: `trap_semihosting` 三条哨兵按交付形态收口

**模块**：testcases
**项目里程碑**：M19
**依赖**：`m19-spec-007`（两形态）、`m19-chipyard-024`（FPGA 经 hmon）
**可并行分片**：是（只动 `tests/inst/00-isa-design/trap_semihosting.S` 与必要宏；不与组件写者冲突）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**派发条件**：无

## 背景（`m19-fpga-010` 板级实测暴露）

`tests/inst/00-isa-design/trap_semihosting.S` 有 3 条「hmon 帧未被改写」哨兵断言：

- L48 `__VERIFY_MEM 1, HMON_DATA_BASE, HMON_FRAME_CAUSE_ID, SEMI_FRAME_SENT`
- L49 `__VERIFY_MEM 1, HMON_DATA_BASE, HMON_FRAME_CAUSE_INFO, SEMI_FRAME_SENT`
- L101 `__VERIFY_MEM 5, HMON_DATA_BASE, HMON_FRAME_CAUSE_ID, SEMI_FRAME_SENT`

它们断言的是**仿真形态**语义（译码短路、不进向量）。而 `contract-semihosting §1` 明文：**FPGA 形态正常执行 trap 进 hmon 向量（CFXTRAP）**，硬件必然写 `excp_cause_id/info` 帧 ⇒ 哨兵被破坏。板上实测：原版用例 case1 检查点 1 失败即早退（FAIL/exit 1/console 0B，槽0=8 已写），`m19-fpga-010` 只能用**删掉这 3 条的派生副本**跑板（未入库）。

## 目标

1. 用例按**交付形态**条件收口，不再是「仿真专属断言」：
   - 仿真形态（译码短路）：保留「哨兵不变」断言；
   - FPGA/hmon 形态：改为**正向断言**——帧被写成 CFXTRAP，且 `cause_info` 携带 `immu18[17:8]==0x3FF` 的标记；同时保留「返回 `trap+4`」的 IP 差 8 断言。
   - 形态开关用宏（如 `DADAO_SEMIHOST_VIA_HMON`，由板级构建定义），**不得**用 `DADAO_SEMIHOST_TOHOST` 代替（本用例要发**原始 trap**，不是 `SEMI_TOHOST`）。
2. 修正文件头注释中「哨兵断言不变」的旧口径。
3. 回归：四方 275 例不回退（仿真签名不变），master 用例在板上 5 槽仍 `28fb70e5…`（**用未修改用例直接跑板**，不得再派生副本）。

## 验收（逐条贴真实 rc/输出）

1. 仿真：`trap_semihosting` 四方（IDL/QEMU/gem5/chipyard）PASS，签名 `bafaa82e…` 不变；`check-idl 275/275`。
2. 板级：**master 用例原样**跑板 5 槽 PASS（console/sig 40 B `28fb70e5…`），INV 形态（hmon）断言生效；给板级日志。
3. **可达 FAIL ≥2**：① 把 hmon 形态期望的 `cause_info` 标记改错 ⇒ 板上/仿真红；② 仿真形态删一条哨兵断言 ⇒ 红；均还原回绿。
4. 门控：`check-case-ledger`/`check-tests-index`/`validate-vectors`/`check-inst-macro-scope`/`check-knowledge-refs` rc=0；`--data-only` rc=0（计数不变）。
5. 不改 RTL/spec/契约、不升版本号；不提交 git；主树零写入；完成区 ≤30 行；门控在完成区写完后重跑。

## 约束

独立 `git worktree`；**不提交 git**；板级按 §5d（最小载荷、用完即清、自动重烧 ≤3、不上下电）。

## 完成区

**测试结果**：仿真四方 PASS（槽 5，语义 md5 `bafaa82e…` 不变）；`check-idl 275/275`；板级 5 槽 PASS（`28fb70e5…`，attempts=1）；门控 6/6 + `--data-only` rc=0；可达 FAIL 3 路全部红→还原绿。
**修改文件**：`tests/inst/00-isa-design/trap_semihosting.S`（形态条件收口 + 文件头）；`tests/unit/host/board_inst_run.py`（板级定义 `DADAO_SEMIHOST_VIA_HMON`）；`tests/data/inst-signature/{expected.tsv,inputs.sha256}`（仅行号/输入 sha256 漂移，槽数 4700、语义 md5 不变）；本任务书。
**验收结果**：
- `run.sh full` rc=0（sim 9/9、gates 7/7、idl 2/2、board 19/19）；`check-inst-headers` rc=0（275 文件）。
- 板级：`run.sh board-run` rc=0；board 镜像 md5 `06f8d8df…` == VIA_HMON 构建、≠ TOHOST-only `8220445f…`；槽 `8/0/1/SEMI4/SEMI5`。
- 可达 FAIL：`run.sh inject` rc=0（删哨兵断言计数 3→2；删种子 ⇒ 四方 rc=1；均 `cp`+md5 回绿）；`BOARD_ATTEMPT_BASE=8 run.sh board-inject` rc=0（`0x7F0FFF00→0x7F0FFE00` ⇒ 板上 FAIL exit1 byte23；还原 ⇒ PASS `28fb70e5…`）。
- 约束：RTL/spec/契约未改、版本号未升、未提交 git；主树 `git status` 空；板级 §5d 载荷已删、未上下电。
**新发现/坑**：① `board_inst_run.py:Board.make_dir` 先 `cd` 后 `mkdir` ⇒ 目录须先手工建（本次 ssh mkdir）；② 首次 `open_hw_target` 偶发 No devices detected（人工重试 2 次：No devices ×1、settle wrapper 缺 program.tcl ×1），改用 4 次重连 + 12 s settle 的自包含 tcl 后，4 次板跑均编程 1 次成功、attempts=1；③ 改 `.S` 行号后须 `check_inst_sig.py --write` 同步 expected.tsv/inputs.sha256；仿真镜像仍逐字节等于 master（`09cb3d5f…`）。
**遗留问题**：`Board.make_dir` 顺序缺陷未修（超出本任务范围），证据脚本以预建目录绕过；board runner 现对所有板级镜像定义 VIA_HMON（仅本用例引用，其它镜像不变）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 板级构建只定义 TOHOST，本用例仍走 SEMI_TOHOST，违「不得用 TOHOST 代替」 | ✅已修 | board_inst_run.py 增加 `-defsym DADAO_SEMIHOST_VIA_HMON=1` | 板镜像 `06f8d8df…` == VIA_HMON 构建、≠ TOHOST-only `8220445f…` |
| F2 改 `.S` 导致签名数据行号漂移 | ✅已修 | `check_inst_sig.py --write` | `--data-only` rc=0（275/4700）；语义 md5 `bafaa82e…` 前后同 |
| F3 注入还原原用 `git diff` 空判据（工作树有正当改动，恒红） | ✅已修 | 证据脚本改为记录注入前后 `git diff` md5 对账 | `board-inject` rc=0（`2a387295…` 前后同） |
| F4 板目录创建缺陷致首次编程失败 | ⏸延后 | 未改 runner；证据脚本 ssh 预建目录 | 处置后 board-run/inject 均 rc=0；缺陷已记遗留 |
| F5 仿真断言是否真正可达 FAIL | ✅已验证 | `inject` 删哨兵种子/断言 | 删种子 ⇒ 四方 rc=1；删断言计数 3→2；还原回绿 |

**判决**：F1–F3/F5 已修并复验，F4 延后（非本任务范围、已有绕过）；无未修阻断项；状态置 `待验收`。

### 第 1 轮 reviewer 验收

**重跑**（仓库根执行运行期证据目录内的 `run.sh`，以下均为本会话真实输出/退出码）：
1. `run.sh full` **rc=0**：37 CHECK 全 PASS —— sim 9（四方 `[PASS]`、槽 md5 `28fb70e5…`、语义 md5 `bafaa82e…`、仿真镜像 == master `09cb3d5f…`）、gates 7（5 门控 + `--data-only` rc=0 + 275 镜像/4700 槽）、idl 2（`check-idl 275/275` rc=0）、board 19（板载 `06f8d8df…` == VIA_HMON 构建、≠ TOHOST-only `8220445f…`、bitstream `b30943d3…`）。
2. `run.sh inject` **rc=0**：删哨兵断言 ⇒ 形态检查 rc=1；删哨兵种子 ⇒ 四方 rc=1（`[FAIL] trap_semihosting … rc {idl:1,qemu:1}`）；两次还原 rc=0，源 md5 `9d55d619…` 前后一致。
3. **独立注入①**（hmon 标记 `0x7F0FFF00→0x7F0FFE00`，注入源 md5 `085ae6f1…` 与板上注入源同）⇒ `run.sh board` **rc=1**（payload ≠ VIA_HMON 构建，2 FAIL）；`cp`+md5 还原 ⇒ rc=0（19/0）。
4. **独立注入②**（删哨兵种子）⇒ `run.sh sim` **rc=1**，四方 `rc {idl:1,qemu:1,gem5:1,chipyard:1}`、签名 0≠40；还原 ⇒ rc=0（9/0）。两轮首跑遇并发 `install-host` 触发 writer-guard rc=75（环境干扰，各重试 1 次后如实红/绿，非交付物缺陷）。
5. 独立重建：双 `-defsym` 构建 = `06f8d8df…`（== 板载 payload）；TOHOST-only = `8220445f…`；注入源重建 = `b4f1eaf8…`（== 板上注入 payload）。

**核验**：
- `trap cfx_hmon, 0x3FF00` 实测编码 `7f0fff00` ⇒ 断言值即该指令编码字（`cause_info[17:8]==0x3FF`），非硬编码巧合；`cause_id=1` 即 `CFXTRAP(1<<0)`；板上注入首差 byte23（槽2 期望 1 得 0 = case1 断言早退）与 `__VERIFY_MEM`→`__EXIT` 语义一致。
- 开关：板级构建同时定义 TOHOST+VIA_HMON，`.S` 的 `.ifdef DADAO_SEMIHOST_VIA_HMON` 分支优先、TOHOST 只作签名/退出客户端；仿真无宏镜像逐字节 == master。仿真保留 3 条 `HMON_FRAME_SENT` 哨兵；hmon 正向断言 3 条 + `trap+4` IP 差 8 保留。
- 板级：`src` 即主用例（无派生副本），PASS/exit0/attempts=1/checks=5、console=sig 40 B `28fb70e5…`、program 日志 `PROGRAM OK`、注入与还原各 1 次烧录、远端板级目录已清。
- 数据：`expected.tsv` 仅行号漂移（值列 diff 为空、4705 行不变）、`inputs.sha256` 仅该文件 sha 变化；语义 md5 自跑 = `bafaa82e…`（与基线同）；`--data-only` rc=0。
- 变更集 = `git status` ∪ `merge-base..HEAD` = 5 文件（`tests/` + 本任务书）；无 RTL/spec/契约、无版本号升级；主树开审/收审 `git status` 均 0 行（HEAD 由他会话推进）；未提交 git；`check-inst-headers` rc=0（275 文件）。
- 门控 5 项 rc=0；本记录写入后复跑 `check-knowledge-refs` rc=0。

**遗留判断**：`Board.make_dir` 经 `_ssh` 先 `cd` 后 `mkdir` ⇒ 目录不存在时必然 SetupError，属共享基础设施的真实可复现缺陷，**应另立任务**修（mkdir 不加 `_cd` 前缀）；本任务预建目录绕过合理。

**判决：Accepted**
