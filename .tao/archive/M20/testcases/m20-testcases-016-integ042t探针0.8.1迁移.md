# m20-testcases-016: integ042t 探针 0.8.1 迁移（cause cg5→cg4 / 删 NONPTW / 出口意图 cg5 rc8-11→rc0-3）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-spec-002`（已验证：cfx 规格正文与契约迁移 0.8.1；本件迁移目标即其对同步异常现场 cg4、退出意图 cg5 rc0-3、`excp_cause_id` 字段的重定义）
**可并行分片**：否（单文件 `tools/testcases/arch/min_rom_probe_integ042t.py`，26 用例共用一个 ROM/观测通道）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证

## 背景

`m20-testcases-006`（cfx 向量与四方迁移）复核发现漏项：`tools/testcases/arch/min_rom_probe_integ042t.py` 仍是 **0.8.0 口径**（最后被 `m18-testcases-005`/`m16-qemu-001` 触碰，**未被 `m20-spec-002` 的 0.8.1 迁移覆盖**），在 0.8.1 树上 **18/26 FAIL**（reviewer 空闲机复跑，load 0.69，非负载抖动）。

该文件属 `tools/testcases/arch/`（Min ROM 探针），**不在 006 范围**（006 = `tests/inst/11-cfx` + `tests/arch`），故单列本件。共 26 用例（`--list` 现场确认）。

**旧口径清单（现场 grep，仓库根，`tools/testcases/arch/min_rom_probe_integ042t.py`）**：

**A. 同步异常现场 cause 坐标 cg5 → cg4**（`spec/DADAO-12` §3.5；handler 自己触发 CFXREG 故障环，转储实证 `CFX03 CID=4 CINFO=0x7a0c510b` = `cfx2rd(3,5,4,11)`）：
- 常量 `CG5_CAUSE_ID_RC, CG5_CAUSE_INFO_RC, CG5_CAUSE_IP_RC = 2, 4, 3`（L129）。
- 读点 `cfx2rd(..., 5, ...)`：L322-323 `PMEM_CFXREG_HANDLER`、L326-327 `HMON_CFXREG_HANDLER`、L332-334 `HMON_FRAME_HANDLER`、L756 `build_smon_handler`。
- **新坐标（§3.5 表）**：`cg4 rc2` = cause_ip、`rc4` = cause_id、`rc5` = cause_info（另有 `rc0`=prev_run_mode、`rc1`=prev_cfx_code、`rc3`=prev_intr_mask；本件只需 id/info/ip 三字段）。

**B. `NONPTW = 1 << 57` 已删**（§3.5：`excp_cause_id` `[63:32]` 保留**必须全 0**，删高位子原因位图）：
- `NONPTW = 1 << 57`（L123）、`CAUSE_WYDES = 0xFFFF_FFFF_0000_0000`（L121）。
- 使用点 `cause_id_expect(CAUSE_CFXMEM, NONPTW)`：L428、L441、L1062。
- `cause_id_expect`（L126-128）掩码同步：新口径 cause_id 仅 `[15:0]` one-hot 有意义，`[31:16]`/`[63:32]` 全 0（`CAUSE_CFXMEM = 1<<1`、`CAUSE_CFXREG = 1<<2` 本身不变）。

**C. smon 出口意图 cg5 rc8–rc11 → cg5 rc0–rc3**（§3.6：`cg5` 只承载出口意图 `rc0`–`rc3`，`rc4`+ 全部保留）：
- `cfx2rc(SMON_HA, 5, 8, 30)`（target run mode，L746）、`rc9`（target cfx_hart，L748）、`rc10`（resume ip，L750）；注释「cg5 rc8-rc11」（L738-741）。
- **新坐标（§3.6）**：`cg5 rc0`=escape run mode、`rc1`=escape cfx code、`rc2`=escape ip、`rc3`=escape intr mask。

**D. 依赖 fault handler 的用例**（handler 迁 cg4 后自愈，但须逐条核对无其它 0.8.0 残留）：
- `cfx5_cache_noop`（L1017）、`cfx6_reserved_cfxmem`（L1053）、`pmem_cg15_reserved_cfxreg`（L1066）。
- 这些用例的 cfx 编号本身在 0.8.1 均成立（`cfx_cache=5`、`cfx6` reserved、`cfx_pmem cg15 rc5` reserved；§4.6/§1/§4.8），失败根因是 handler 读 cg5 cause；迁移后逐条核对其 cfx 面坐标仍与 §4.6/§4.8 一致。

**载体已核无旧槽（不在本件范围）**：`node_probe_prelude.py`（`cfx_pmem cg15 rc0-4` DMA、`cfx_ptw cg9/8/12`、`cfx_hmon cg3 rc15` 均 0.8.1）与 `machine_profile.py`（几何/dump 布局，无 cfx 寄存器坐标）。同目录其它 integ 探针（如 `integ047t` L118、`integ050t` L133 仍 `CG5_CAUSE_*`）亦疑似 0.8.0，但**本件只覆盖 integ042t**，其余归后续任务。

## 范围

- 主：`tools/testcases/arch/min_rom_probe_integ042t.py`（上述 A/B/C/D 迁移 + 同步注释/docstring）。
- `node_probe_prelude.py`/`machine_profile.py`（carrier）已核无旧槽，不改；工程师若复核发现旧槽则披露并报主会话，不在本件擅自扩范围。
- **不改** `tests/arch/**`（归 006）、`spec/`、`contracts/`、`.tao/contracts/`、引擎、`Makefile`。

## 验收

1. `tools/testcases/arch/min_rom_probe_integ042t.py` 内旧槽 grep = 0：`cg5` 当 cause（`cfx2rd/cfx2rc` 到 `cg5` 读 cause 的残留 + `CG5_CAUSE_` 常量名）、`NONPTW`/`1 << 57`/`1<<57`、出口意图旧槽 `cfx2rc(SMON_HA, 5, 8/9/10/11, ...)` 及注释「cg5 rc8-rc11」（按现场实测旧槽清单，`grep -rn` rc=1）。
2. `python3 tools/testcases/arch/min_rom_probe_integ042t.py` rc=0，输出 `26/26 passed`（给出修前 18/26 FAIL 名单 + 修后 26/26；跑前先 `--list` 确认 26 用例）。
3. 证据脚本落运行期证据目录内 `run.sh`，含「注入旧槽（如 `cfx2rd(3, 4, CG4_CAUSE_ID_RC, ...)` 改回 `cfx2rd(3, 5, ...)`）⇒ FAIL → `cp`+md5 还原 → 回绿」≥1 路可达 FAIL（捕被检命令自身退出码，禁 `tee` 吞码）。
4. 不改 `tests/arch/**`、`spec/`、契约、引擎、`Makefile`；`git status` 变更集 == `min_rom_probe_integ042t.py` + 任务书（越界披露）。

## 约束

独立 worktree（分支 = `m20-testcases-016`）；不提交 git；术语 bank = 寄存器组；Spec-first（新坐标从 `spec/DADAO-12` §3.5/§3.6/§4.6/§4.8 派生，不从 QEMU 实现反推）；只动任务书列出的文件；运行期证据目录用 `/tmp/opencode/m20-testcases-016/`。

## 完成区

**测试结果**：修前 18/26 `rc=1`（8 FAIL：sram_oob_cfxmem、sram_old_offset_cfxmem、pmem_dma_capture、pmem_dma_masked_pending、pmem_dma_ack_w1c、cfx5_cache_noop、cfx6_reserved_cfxmem、pmem_cg15_reserved_cfxreg）；修后 `26/26 passed` `rc=0`（`--list` 现场 26 条）。
**修改文件**：`tools/testcases/arch/min_rom_probe_integ042t.py`；本任务书（状态/完成区/自审）。任务书为派单提交卡在工作树外，已按派单内容同步进本 worktree（未提交）。
**验收结果**：A/B/C 全部落地：cause 读点 `cg5`→`cg4`（rc2/4/5，8 处 `cfx2rd`）；删 `NONPTW/CAUSE_WYDES`，`cause_id_expect` 校验 `[31:16]`/`[63:32]` 全 0；smon 出口意图 `rc8-11`→`rc0-3`；旧槽 grep 6 项均 0（脚本逐项断言）。证据脚本（运行期证据目录内 `run.sh`）`ALL CHECKS PASSED`：注入 `cfx2rd(3,4,...)`→`cfx2rd(3,5,...)` 后该用例 FAIL（rc=1），`cp` 还原后 md5 `95f54f0a…`→`86cb7134…`→`95f54f0a…`（前后一致），复跑回绿。
**新发现/坑**：A–D 之外另有 0.8.1 必要迁移（均在主文件、已修）：`excp_async_num` `cg4→cg7`（§3.8）；rc14 同时是进入模式上限，异步用例在 hypv 须设 3（§5.4）；`cg16 rc18` ack 位是源子事件 bit0（非 cfxha 位）；异步进入不清 pending，故 capture 期望改为 bit32；smon handoff 的 trap/vector/掩码按调用者模式行 `cg3`、出口意图目标模式取 hypv；同步诊断分支 `escape imms18` 须 0。另：`run_case` 把 `DUMP-CAPPED` 也报成 TIMEOUT，且 ack 用例的 dump 超上限；改为仅在有寄存器断言时 `-d cpu`，自检用例只捕退出码。
**遗留问题**：同目录 `integ047t`/`integ050t` 疑似仍为旧口径（未核实、不在本件范围，待后续任务）；无其它未完成项。

## 待裁定

- A–D 之外的 0.8.1 迁移（见「新发现/坑」）是否为后续同类探针任务的固定范围？本件为达成 26/26 一并修复，未改 tests/arch、spec、契约、引擎。

## 审阅记录

#### 第 1 轮 engineer 自审
- 逐行核对 `cause_id_expect` 三掩码与 §3.5；确认 `[63:32]` 期望 0 非恒真（注入旧 NONPTW 会 FAIL）。✅
- 逐条核对 8 处 cause 读点与 handler 所属 cfx（PMEM/ cfx3/ smon），无残留 `cg5` cause 读。✅
- 异步链路逐状态复查：rc14=hypv → hart 入口 hypv → trap smon 走 cg3 行 → smon 出口意图 rc0-3 目标 hypv/hart → 恢复。中途实证 `0x7e`（CFXPERM）、`0x63`（pending 期望旧口径）、dump 上限，均定位并修复。✅
- 证据脚本：断言均有可达 FAIL；注入用 `cp`+md5 还原（非 git）；还原后全绿；无 `tee` 吞码。✅
- 变更集 = 探针 + 任务书；未动 `tests/arch/**`、spec、契约、引擎、`Makefile`。✅

#### 第 1 轮 reviewer 验收（2026-11-29；独立 worktree、分支 `m20-testcases-016`；全部命令由 reviewer 自己在仓库根以相对路径执行）

**判决：Accepted**（下列 F1–F4 为文档级 finding，交 architect 收尾改，不阻断）

**重跑记录（真实输出/退出码）**
1. `python3 tools/testcases/arch/min_rom_probe_integ042t.py --list` ⇒ rc=0，`wc -l` = **26** 条，与 `--list` 逐行一致。
2. `python3 tools/testcases/arch/min_rom_probe_integ042t.py` ⇒ 尾行 `26/26 passed`、`EXIT=0`；还原后再跑一次同样 `26/26 passed`、`FULL_EXIT=0`。
3. 旧槽 grep（`CG5_CAUSE_`、`NONPTW|1 *<< *57`、`CAUSE_WYDES`、`cfx2rd\([^,]+, *5,`、`cfx2rc\([^,]+, *5, *(8|9|10|11),`、`rc8`）⇒ 每项 `got=0 rc=1`；`cfx2rc(SMON_HA, 5, …)` 仅 `0/1/2`；`cfx2rd(…, 4, CG4_CAUSE…)` 现场计数 **8**；`cause_id_expect` 3 个调用点、返回 `LOW16`+`[31:16]=0`+`[63:32]=0` 三掩码（非恒真）。
4. 证据脚本：仓库根执行**运行期证据目录内的 `run.sh`** ⇒ 逐项 `PASS`、尾行 `ALL CHECKS PASSED`、`RUNSH_EXIT=0`；跑完探针 md5 仍 `95f54f0a…`，`git status` 无新增。
5. 修前基线复现（可选项，已做）：`git show HEAD:…` 落成同目录临时副本跑 ⇒ `18/26 passed`、`PRE_EXIT=1`、8 条 FAIL 名单与完成区逐条相同（sram_oob_cfxmem / sram_old_offset_cfxmem / pmem_dma_capture / pmem_dma_masked_pending / pmem_dma_ack_w1c / cfx5_cache_noop / cfx6_reserved_cfxmem / pmem_cg15_reserved_cfxreg）；副本跑完即删。
6. reviewer 独立注入 A（旧槽错位：行 333 `HMON_FRAME_HANDLER` 读点 `cg4`→`cg5`）：注入前 `cp` 备份并记 md5 `95f54f0a…`，注入后 `a98c4355…` ⇒ `FAIL sram_oob_cfxmem TIMEOUT`、`INJ_A_EXIT=1`；还原**前复查备份 md5 仍为 `95f54f0a…`** 再 `cp` ⇒ md5 回 `95f54f0a…`、`REST_A_EXIT=0`。
7. reviewer 独立注入 B（错位断言：`need_eq(a, 12, 1, 0x69, "hart_entry")` → `2`）⇒ `FAIL pmem_dma_capture exit exp=0x0 got=0x69`、`INJ_B_EXIT=1`；`cp` 还原 + md5 `95f54f0a…` ⇒ 回 `26/26 passed`。**期望值未被改成实测值**（两处注入均只改被测产物，还原后 md5 与派单时完全相同）。
8. 快照对账：验收前后 `git status --porcelain -uall` 均恰为 2 行 —— ` M tools/testcases/arch/min_rom_probe_integ042t.py`、`?? .tao/tasks/testcases/m20-testcases-016-…md`；与完成区「修改文件」声明一致；注入备份、临时副本均已清除（`grep` 无残留）。
9. `make check-knowledge-refs`（写入本记录后重跑）⇒ `结果: PASS`、`GATE_EXIT=0`。

**约束核验**：变更集 = 探针 + 任务书 2 个文件（`git diff --stat` 仅 1 文件 `+74/−52`），未动 `tests/arch/**`、`spec/`、契约、引擎、`Makefile` ✅；新坐标逐条对到 `spec/DADAO-12` 正文而非 QEMU 反推 ✅；未执行任何 git 写操作 ✅；术语 bank=寄存器组 ✅。

**额外改动逐条 spec 依据（均判必要，缺任一条对应用例在 0.8.1 树上必红）**
- `excp_async_num` cg4→cg7：§3.8 表 `cg7 rc4 = excp_async_num`（「原 cg4 内容」）、§4.7 末句。
- rc14 进入模式上限、异步用例设 hypv：§5.4「运行模式上限 = 同一 `cg15 rc14`（当前模式 ≤ rc14 才进入，默认 2 ⇒ 默认不打断 hypv）」；用例 `prev_mode` 期望 `MODE_H=3` 与之一致。
- `cg16 rc18` ack 位改源子事件 bit0：§4.9「`cg16 rc17`/`rc18` 位 = 该源子事件，PMEM_DMA 当前只有 bit0（传输结束）」、§5.4「位 = 该源子事件」。
- 异步进入不清 pending、capture 期望改 bit32：§5.4「异步进入不清，只有 `cg16 rc18` 的 W1C 才清」+「`cg15 rc5` 是原始 pending 汇总，位 = 源 cfxha」（PMEM_DMA = 32）。
- smon handoff 的 trap/vector/掩码走 cg3：§4.1–§4.4 各模式行 `<mode>_cfxtrap`/`<mode>_excp_vector`、§5.2 步骤 6「跳转至目标 cfx 的 `<mode>_excp_vector`(rc15)」——由 rc14=hypv 推出调用者模式行 = hypv = cg3。
- 诊断 `escape imms18` 改 0：§5.1「`escape cfxHA` 的 `imms18` 必须为 0（SBZ），非 0 ⇒ `ILLI`」（原 `escape(SMON_HA, 1)` 必炸）。

**`-d cpu` 跳过判定：不属掩盖问题。** 该跳过只作用于 `exp` 仅含 `exit` 键的 3 个自检用例（`{"exit": EXIT_PASS}` 现场 3 处：capture / masked_pending / ack_w1c），其余 23 例仍 `dump=True`。这 3 例的 `exp` 从未含 `rd*`/`pend32`/`cid32`/`asyncn32`，**dump 里本来就没有一条断言**；`-d cpu` 只是宿主侧观测通道（`node_probe_prelude.run(dump=…)` 决定是否加 `-d cpu -D`），它的唯一副作用是 dump 超上限时 `runlimit` 返回 `(None,"DUMP-CAPPED")`、被 `run_case` 误标成 TIMEOUT（假失败）。去掉后真实故障仍全被抓：用例内 `need_eq` 不等即 `exit_seq(0x62..0x83)` ≠ `EXIT_PASS(0)` ⇒ FAIL（注入 B 实证 `got=0x69`）；guest 挂死 ⇒ `runlimit` 超时 ⇒ `rc is None` ⇒ TIMEOUT；QEMU 崩溃 ⇒ `rc<0` ⇒ `exit≠0` ⇒ FAIL。代价仅是失败时少了宿主侧寄存器现场（排障需临时加 dump 回跑），属可用性损失，不是判定弱化。

**Finding（文档级，不阻断，交 architect）**
- F1 本任务书「审阅记录」有两处重复的「第 1 轮 reviewer 验收」标题；本轮填第一处，第二处空占位请收尾删除。
- F2 探针 docstring L10 `PMEM_DMA = 1 << 8 maskable), §3.6 (1<<8 owned by cfx_pmem)`、L25 `cg15 rc4/rc4` 是 0.8.0 旧注释（0.8.1：源身份 = 源 cfxha 32、cg16 子事件 bit0；捕获组 rc4 = 源集合、rc5 = pending 汇总）。纯注释，未被任何断言引用（`PMEM_DMA = 1 << 8` 无对应代码常量）。
- F3 `run_case` 仍把 `DUMP-CAPPED` 报成 `TIMEOUT`（非本件引入；23 个仍需 dump 的用例仍可能被误标，但两者都是 FAIL，不影响判定），建议后续单独修标签。
- F4 任务书「约束」段写死了临时目录绝对路径，按「任务书不写运行期路径」应改成「运行期证据目录」措辞。
