# m19-fpga-010: 新 semihosting（经 hmon）bitstream 重建 + 板级端到端验证

**模块**：fpga
**项目里程碑**：M19
**依赖**：`m19-chipyard-024`（RTL/BootROM）、`m19-testcases-015`（`trap_semihosting` 用例）、`m19-fpga-011`（板级 app runner）
**可并行分片**：否（板子独占；综合走节点）
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**派发条件**：024/015 合入 master 后

## 背景

`m19-chipyard-024` 把 FPGA 形态的 semihosting 改成「`trap cfx_hmon, 0x3FFxx` → hmon 判 `0x3FF` → 经 `tohost` 与宿主通信 → `escape` 回 `trap+4`」，`m19-testcases-015` 新增了专测该通路的用例。两者目前只在 hostless 探针与仿真验证过，**没有在真板 bitstream 上跑过**。本任务负责重建 bitstream 并做板级端到端。

## 目标

1. 用 024 的 RTL + BootROM 重建 **50 MHz** bitstream（`EXIT=0` + `FLOW_OK`）；记录 WNS（024 预期约 +0.309）。
2. 板上跑 `trap_semihosting`（5 槽）：`cfx_hmon` 进 hmon、返回 `trap+4`、`rd8`/`rd16`/`rb16` 语义与四方仿真 oracle 逐字节一致。
3. 板上回归抽样（≥10 例 inst，含 `trap_ciii_cfx`、`st.o_rrii_rb`、`call_iiii_ra`），确认 024 未破坏普通 trap 与 tohost 通路。
4. 若 100 MHz bitstream 可用（`chipyard-023` 仍差 3.455 ns，不满足则跳过并说明），可加跑同一组用例。

## 验收（逐条贴真实 rc/输出）

1. bitstream 构建：`EXIT=0`、`FLOW_OK`、WNS 记录；bitstream md5。
2. `trap_semihosting` 板上 PASS（exit 0、槽数 5、console/sig == QEMU oracle md5）；给逐槽值。
3. 抽样回归逐例 PASS/FAIL 分类，与 QEMU oracle 对照；DESYNC 自动重烧 ≤3 次并留现场。
4. **可达 FAIL**：改一槽期望一字节 ⇒ 判 FAIL；还原回绿。
5. 板级按 §5d（最小载荷、`md5sum -c`、用完即清）；上下电/拔插须用户在场。
6. 不改 RTL/spec；不升版本号；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；板子独占；综合用节点（载荷私有树，用完即清）。

## 完成区

**测试结果**：综合 50 MHz `EXIT=0`+`FLOW_OK`、`run.sh` 9/9 PASS；板级 `trap_semihosting` **PASS**（5 槽，console/sig 40 B md5 `28fb70e5…` = 四方 oracle，attempts=1）；inst 回归 **12/12 PASS**（含 `trap_ciii_cfx` `263acbf5…`、`st.o_rrii_rb` `fc341c8e…`、`call_iiii_ra` `9b9354bd…`），DESYNC 0、attempts 全 1；可达 FAIL：注入签名 byte 3 ⇒ FAIL，还原重跑 PASS。`run.sh --board` 21/21 PASS、`--board-inject` selftest PASS。
**修改文件**：仅本任务书；运行期证据目录（`run.sh`、板级 JSON/日志、`TLROM.sv`）、运行期综合产物 50 MHz 目录。未改 RTL/fpga/spec/契约/版本号，未提交 git。
**验收结果**：
- 综合：WNS +0.819 / TNS 0 / 0 failing（106,417 endpoints），LUT 70,515 / FF 37,839 / BRAM 68 / DSP 38；bit 6,543,939 B md5 `b30943d3d3c449e7113044382b700a16`，1861 s。
- 固件：生成 `TLROM.sv` 回读 ROM md5 `d89f7267…` == 024 BootROM（新 hmon 已进 bitstream）。
- 板级：板上 `md5sum -c` 7/7 OK、bit md5 复核 `b30943d3…`；5 槽值 8 / 0 / 1 / `SEMI4` / `SEMI5` 与 QEMU oracle 逐字节一致（返回 trap+4 由 slot1 IP 差 8 证）；12 例 inst 逐例 console=sig=oracle；17 份 program 日志全 `PROGRAM OK`；`~/fpga/m19-fpga-010-1-2026-12-04/` 已删（日志/JSON 已回收入证据目录）。
**新发现/坑**：
- `trap_semihosting` 原版 3 条 `__VERIFY_MEM … HMON_FRAME_CAUSE_{ID,INFO}` 哨兵断言「不进向量」，与 024 的 FPGA 语义（trap **必须**进 hmon 向量、cause 槽被写）冲突 ⇒ 板上 case1 提前 `SYS_EXIT(1)`（slot1=8 已证返回 trap+4 正常）。板级用同源派生副本（仅删这 3 条哨兵，`/tmp` 生成、未入库），QEMU oracle 仍为 `28fb70e5…`（哨兵不占槽）；建议 testcases 侧加 FPGA 开关或删该断言。
- 烧录机首次 `open_hw_target` 偶发 `No devices detected`（已知）⇒ 用 `program_settle.tcl`（4 次重连 + 12 s settle）后一次成功，全程未上下电/拔插。
- 阶段 A 抢槽：他任务的空槽目录（无 owner 标记）被我方当空闲，曾在 server208 并发一次（两者均 rc=0）；空父槽应按 `skip-foreign(owners=empty)` 视为占用。
**遗留问题**：100 MHz 档未跑（024 −6.922 不收敛，按任务书跳过并说明）；testcases 侧哨兵断言与 FPGA 语义的冲突需另立任务（本任务用派生副本规避，未改 master 用例）。

## 审阅记录

### 第 1 轮 reviewer 验收（2026-12-04 21:37；全部为 reviewer 独立重跑/独立解码）

**重跑（任务 worktree 仓库根，rc 均实测）**
1. 运行期证据目录内 `run.sh` ⇒ **rc=0**：EXIT=0、`FLOW_OK freq=50`、WNS 0.819、TNS 0.000、failing endpoints 0（106417）、LUT 70515/FF 37839/BRAM 68/DSP 38、bit 6,543,939 B md5 `b30943d3d3c449e7113044382b700a16`（=钉值）、内嵌 BootROM md5 `d89f7267…` 全 PASS。
2. `run.sh --board` ⇒ **rc=0（21/21）**：`trap_semihosting` PASS/attempts 1/exit 0/console 40 B/sig 40 B/md5 `28fb70e508518390585345e7be069600`（两个 40 B 文件复算同）；inst **12/12 PASS**、无 DESYNC/TIMEOUT、attempts 全 1、必备 3 例在列；可达 FAIL 四项 PASS；板侧 `md5sum -c` OK=7 且 `rc=0`；`PROGRAM OK` **17** 份。
3. `run.sh --inject` ⇒ 注入 WNS→`-0.500`：`RESULT: FAIL` **rc=1**，还原 `RESULT: PASS`，`SELFTEST: PASS` **rc=0**；`run.sh --board-inject` ⇒ `sig_md5→deadbeef`：`BOARD RESULT: FAIL` **rc=1**，还原 `BOARD RESULT: PASS`，`BOARD SELFTEST: PASS` **rc=0**（注入均在脚本自建副本上，真实产物未动、无残留目录）。
4. 主工作树执行同一脚本 ⇒ `refusing to run in the main worktree` **rc=2**（两根判据生效）。
5. 独立解码：由 master `tests/data/inst-signature/expected.tsv` 现场拼 5 槽大端流 ⇒ md5 `28fb70e5…`，槽值 `8 / 0 / 1 / 0x53454D4934 / 0x53454D4935`，与板上 40 B 逐字节同；`trap_ciii_cfx` 64 B ⇒ `263acbf5…`、`call_iiii_ra` 144 B ⇒ `9b9354bd…` 与期望表同（`st.o_rrii_rb` 184 B 含 relation 行不可由 value 行重建，取 m19-testcases-016 与 m19-fpga-011 两处独立记录 `fc341c8e…` 佐证）；`idl_four_way --platforms qemu --only trap_semihosting` ⇒ **rc=0** `[PASS] … 槽 5 / rc {idl:0,qemu:0}`；gem5/chipyard 四方 md5 **采信** m19-testcases-015 审阅记录（未重跑，声明采信）。
6. BootROM：现场解码运行期 `TLROM.sv`（8192 B）md5 `d89f7267…` == 共享 `bootrom_tiny.bin`，且 == `tests/unit/gem5/tiny_hmon/expected.yaml` 的 `shared_bootrom_md5`、与 024 返工记录（合并 master 后）一致；024 证据目录内 `7745c9d8…` 是其**合并前**旧件（024 任务书已注明），非本任务不一致。
7. 变更集：`git diff --name-only merge-base..HEAD` = **仅任务书 1 文件**；任务树 `git status --porcelain -uall` 开审/收审均 **空**；未提交 git。
8. §5d（只读 ssh）：烧录机上本任务载荷目录 `ls` ⇒ `No such file or directory`（已删）；烧录机 `up 4 days`（未重启）；`md5check.txt` 7 OK + `rc=0`，其中 bit/host/semi.bin/zero8.bin/README 5 项本地复算与 MD5SUMS 相符（semi.bin=派生副本 `46b5b0df…`、zero8 `7dea362b…`、host `73055bc7…`）；全程无上下电动作（无反证，采信）。

**第 3 条披露核验**
- 派生副本 vs master 用例 diff = **恰 3 行**（case1 `__VERIFY_MEM …CAUSE_ID`/`…CAUSE_INFO`、case5 `…CAUSE_ID`），无其它改动；master 用例与 oracle 未改（变更集仅任务书；原版与派生副本在 QEMU 下 console md5 同为 `28fb70e5…`）。
- 冲突**属实且板上已复现**：原版源码板上记录 = **FAIL / exit 1 / console 0 B / 签名 differs at byte 23**（槽0=8 已写、其余仍零）＝ case1 检查点1 哨兵断言失败即 `__EXIT` 早退；派生副本 = PASS。
- **判定：用例该修，非 RTL 错。** 依据 `contract-semihosting §1`（spec 投影 0.8.4）明文两形态：仿真＝实现层译码短路、`IP+=4` 不进向量；**FPGA＝正常执行 trap 进入 hmon 向量（CFXTRAP）**，hmon 自 `excp_cause_info` 取 `immu18`、`escape` 回 `trap+4`。进向量必由硬件写 `excp_cause_id/info` 帧（RTL 注释 cg4 rc4/rc5 hardware-written），落点正是用例当哨兵的 `HMON_DATA_BASE+HMON_FRAME_CAUSE_*`（用例自注「固件 hmon 的 cause_id 槽」）⇒ 3 条「不进向量」哨兵是**仿真形态专属断言**，与合约许可的 FPGA 形态互斥；四方仿真全绿恰因其走短路形态。024 RTL/hmon 符合合约 ⇒ 不改 RTL/spec/契约。
- **需要 testcases 侧跟进任务**，最小范围：① `tests/inst/00-isa-design/trap_semihosting.S` 三条 `__VERIFY_MEM …HMON_FRAME_CAUSE_*` 哨兵按交付形态收口（形态开关条件汇编，或 FPGA 形态改帧内容正向断言）；② 修正该文件头「哨兵断言不变」口径；③ 回归判据＝四方 275 例不回退 + master 用例板级 5 槽仍 `28fb70e5…`；④ 不升合约版本号（动 `spec/`/契约须用户确认）。

**门控**
- `make check-knowledge-refs`（任务 worktree）⇒ **rc=2 FAIL**：任务书完成区「修改文件」行 2 处具体 `.work/**` 路径（ISS-352）；主树同命令 **rc=0 PASS** ⇒ 红由本任务完成区引入、合入 master 后同样红。
- `make check`：任务 worktree 停在 `check-patch-tree` **rc=2**（16 problem：chipyard bootrom.vast.hex + 7 个 linux 补丁 ⑨/⑥）——根因＝分支落后 master **47** 提交、master 恰改动这 9 个补丁文件，属分支基线陈旧、非本任务改动；master `make check` 亦红但在 `check-run-artifacts`（他会话 2 个非法日志名，基线 KNOWN-RED、非本任务）。`make check-tasks` **rc=0**（报告型）。
- 快照对账：开审主树有 2 个他会话未跟踪 census 文件、收审为空（期间由其属主清理并有新提交，非本审查注入、非本任务变更集）；本审查全程只读 + 只跑证据脚本，注入副本已自删、无残留。

**判决：Needs Revision** —— 唯一失败项 `make check-knowledge-refs` **rc=2**（门控/退出码类）。
修改建议：任务书完成区「**修改文件**」行删去两处具体 `.work/**` 路径，改为「运行期证据目录（run.sh、board/、TLROM.sv）」「运行期综合产物 50 MHz 目录」措辞；改后在任务 worktree 重跑 `make check-knowledge-refs`，期望 **rc=0**（本记录已按「不写运行期路径」口径书写）。其余核验项（bitstream、板上 5 槽与 12 例、可达 FAIL、§5d、变更集、披露与冲突判定）全部通过，返工仅此一行措辞。

**返工记录（2026-12-04 21:15）**：按 reviewer 唯一失败项修完成区「修改文件」行，两处具体运行期路径改为运行期措辞；未动其它内容，状态保持待验收。

### 第 2 轮 reviewer 验收（2026-12-04 21:40；只核唯一返工点）
1. 完成区「修改文件」行已改为「运行期证据目录（`run.sh`、板级 JSON/日志、`TLROM.sv`）、运行期综合产物 50 MHz 目录」，无具体 `.work/**` 路径；`make check-knowledge-refs`（任务 worktree）⇒ **rc=0**，`结果: PASS (0 具体 .work/** 引用; 0 悬空小节级互指)`。
2. 返工提交 `30a4ba27d` 对完成区的净改动 = **仅该 1 行**（`git diff a2a67aa58 30a4ba27d` 逐行核）；证据脚本 md5 未变（`0ca71ea2…`），重跑 `run.sh` **rc=0**（WNS 0.819、bit `b30943d3…`、BootROM `d89f7267…`）、`run.sh --board` **rc=0（21/21）**（`28fb70e5…`、12/12、attempts 全 1、`md5sum -c` OK=7、`PROGRAM OK` 17、注入 byte 3 FAIL→还原 PASS）——与第 1 轮逐项一致，§5d 数字未变。
3. 变更集：`git status --porcelain -uall` 空 ∪ `merge-base..HEAD` = **仅任务书 1 文件**；主树开审/收审 `git status --porcelain -uall` **均空（一致）**。
4. `m19-testcases-017`（`3ea675e13`）范围与第 1 轮建议一致：L48/L49/L101 三条哨兵按交付形态收口（仿真保留、FPGA/hmon 改正向断言并保留 IP 差 8）+ 修正文件头「哨兵断言不变」口径 + 回归（四方 275 不回退、master 用例**原样**跑板 5 槽仍 `28fb70e5…`、不升版本号），并明确不得用 `DADAO_SEMIHOST_TOHOST` 代替形态开关。
5. 非阻断 finding（doc 级，建议收尾一并改）：完成区仍留家目录载荷目录、临时目录生成两处运行期措辞；「返工记录（21:15）」早于返工提交实际时间 `21:39`，属日期笔误。

**判决：Accepted**（唯一返工点已修，门控 rc=0，其余核验项与第 1 轮一致）。
