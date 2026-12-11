# m21-testcases-013: 随机差分——覆盖/收敛报表

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-010`
**可并行分片**：是（报表只读 trace，与 011/012 文件不交）
**预估**：3–4 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

调研 §7.1 的 007：先报表、后门控。要能看到“每个 op 最小执行次数、每条规则最小触发次数、收缩后长度直方图”，避免随机流只跑常见指令。

## 范围

1. `tests/fuzz/coverage.py`：读 trace/清单，现场统计每 op 执行数、每 legality 规则触发数、收缩长度直方图；输出 JSON/文本。
2. 与 `tests/fuzz/run.py` 集成（`--report`）。

## 验收

1. 报表覆盖 263 个 id（缺哪个就列哪个）与 18 条规则；计数现场派生、不写死。
2. 人为删掉某个 op 的样例 ⇒ 报表列出该 op 覆盖为 0（可达 FAIL 的证据）。
3. 只改 `tests/fuzz/`；不改 `spec/`/`contracts/`；不提交/不 push；完成区 ≤30、无运行期路径。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 全绿 60/60（单元 14/14；主线 IDL 6 例、trap 6 例 `--report` 集成均 rc=0）；qemu 腿 2 例 `--report` 与既有 fuzz 单测 6 个脚本**另跑** rc=0（不在 `run.sh` 内，reviewer 补跑均绿）。
**修改文件**：
- `tests/fuzz/coverage.py`（新增）：op/规则/直方图三张表 + JSON/文本摘要 + `--require-*` 反例入口。
- `tests/fuzz/test_coverage.py`（新增）：宇宙/计数/异常归因/直方图/目录发现/CLI 共 14 项。
- `tests/fuzz/run.py`：`--report` 集成（coverage.json + 文本摘要，不改批跑退出码）。
- 本任务书（状态/完成区/自审）。
**验收结果**：
- 宇宙现场派生：263 op（与 `contracts/opcodes.yaml` 直读计数相等）、18 规则（同）；主线 6 例覆盖 117 op、146 个缺口逐条列出；规则 11/18 覆盖、7 个缺口。
- 计数对账：报表各 op 计数之和 + 未解码 == trace 记录数（现场独立重算）；top op 计数独立重算一致；`zero` 与 `universe-covered` 相等。
- trap 6 例：`excp_malign/ialign/undi/rasof/rasuf` 运行期各 1，`encode_sbz` 运行期 1 且其余 ILLI 规则为 0；`--require-rule` 五项 rc=0。
- 注入（删掉 top op 单份 trace）：md5 改变、rc=1、该 op 计数 0 且入缺口；`cp` 还原 md5 相同、rc=0、计数回正。
- 反例（未知 id 记录）：`计数+未解码==记录数` 断言变 mismatch、`unknown_ids` 记名（可达 FAIL 证明）。
- 子集（跑不含最稀疏 op 的 3 例）：rc=1、该 op 0 覆盖；`--report` 集成：report.json 带 coverage 段、路径/宇宙对账通过；主工作树执行 rc=2。
**新发现/坑**：
- 构造覆盖会被 prologue/epilogue 与 `swym` 填充抬高 ⇒ 报表另给主体槽内计数（`body_counts`/`constructed_body`），缺口按总数判。
- 随机体量下不存在「只在 1 例出现的 op」（6 例时最稀疏也出现 3 例）⇒ 子集演示选「出现例数最少」的 op 再跑其余例。
- ILLI 异常归因不能只按 fault 位（会把全部 ILLI 规则各记 1）⇒ 先按指令字 `catalog.check` 的 `Violation.rule_id` 归因，动态规则才回落 fault 位。
- 宿主可能装有同名 `coverage` 包 ⇒ `run.py` 校验导入模块的 `__file__` 指向本目录。
**遗留问题**：无。阈值/门控未接入 `check-isa-fuzz`（本件只报表）；`check-temp-dirs` 报的是其它会话的陈旧临时目录（非本任务产物，环境红）。

## 审阅记录

#### 第 1 轮 engineer 自审

审查范围：`coverage.py`/`test_coverage.py` 全量 + `run.py` diff 逐行；证据脚本 60 项。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 规则运行期若只按 fault 位归因，ILLI 会把 8 条规则都记 1 | ✅已修 | 先按 faulting 指令字 `catalog.check` 的 `Violation.rule_id` 归因；同 fault 多规则且字不可判 ⇒ 只进 `unattributed`（`ambiguous-fault`） | `test_05`/`test_07b`；trap 报告 `runtime_illi_not_attributed_to_others=0` |
| 多路径一次传给 `--trace` 触发 argparse 报错 | ✅已修 | CLI 保持单值可重复；证据脚本每路径重复 `--trace` | 子集步骤 rc=1、该 op 覆盖 0 |
| 「单例独有 op」不存在（每个 op 至少出现在 3 例） | ✅已修 | 子集演示改为「出现例数最少的 op + 跑其余例子」 | 子集 3 例、rc=1、覆盖 0 |
| 宿主 site-packages 可能同名 `coverage` 包 | ✅已修 | `run.py` 校验导入模块 `__file__` == 本目录文件 | 集成步骤 8 全绿 |
| 无收缩产物时直方图来源不明 | ✅已修 | 退化为清单主体长度并写 `source` 字段 | `test_09`；报表 `shrink_source=manifest`、bins 对账 |
| 填充/prologue 抬高构造覆盖 | ✅已修 | 增加 `body_counts`/`constructed_body` 并进文本摘要 | 报表首行与规则明细行 |
| 单测生成 `__pycache__` | ✅已修 | 测试文件加 `sys.dont_write_bytecode` | 运行后目录内无 `__pycache__` |

判决：全部 finding 已修，无未修项；状态置「待验收」。

#### 第 1 轮 reviewer 验收

重跑（均本人执行，退出码取自命令本身）：
- 运行期证据目录内的 `run.sh` → `PASS=60 FAIL=0`、`ALL CHECKS PASSED`，rc=0（51 s）。
- `python3 tests/fuzz/test_coverage.py` → `Ran 14 tests … OK`，rc=0；既有 6 个 fuzz 单测（idl/layout/qemu/rules/shrink/trap）逐个 rc=0。
- `run.py --engine idl --seed 21013 --count 3` 无/有 `--report` → rc 均 0；report.json 除 `coverage` 段与 workdir 路径外逐字段相同 ⇒ 不改批跑退出码。
- `run.py --engine qemu --seed 21013 --count 2 --report` → rc=0（完成区「qemu 腿 2 例」实测成立，但 run.sh 未含该步）。

独立复算（本人脚本，不复用 run.sh 断言）：
- 契约直读：`opcodes.yaml` 263 id（唯一）、`legality_rules.yaml` 18 规则（唯一）；主线 6 trace 共 1896 条记录。
- 逐 op 执行计数与报表全等（263/263 True）、body 槽内计数全等（首跑漏解 hex pc 误报，按 `_pc_value` 口径复算后全等）。
- 抽 3 op：`set.zw_rwii_rd` 81（6 例）、`add.sw_orrr_rd` 9（3 例）、`xor.o_orrr_rd` 14（6 例），报表==重算。
- 抽 3 规则 constructed：`dst_dual_same` 92（body 92）、`dst_rb0` 185（body 95）、`encode_sbz` 241（body 169），均与按 `rule_refs` 重算相等 ⇒ 非写死。
- 主线覆盖 117/263、缺口 146；规则 11/18、缺口 7 条逐条列出；shrink `source=manifest`、`bins={'256': 6}`。

异常归因（trap 12 条异常逐条亲查）：
- ILLI（swym `0x47881000`）经 `catalog.check` 只得 `encode_sbz`，其余 12 条 ILLI 规则 runtime=0（未各 +1）。
- MALIGN/IALIGN/UNDI/RASOF/RASUF：编码通道无违反、fault 唯一 ⇒ 各归一 1，`unattributed=[]`；ILLI 多规则且字不可判 ⇒ `ambiguous-fault` 不猜（`test_07b`）。

独立注入（非脚本内置 op）：删 `xor.o_orrr_rd` 2 条记录 ⇒ `--require-op` rc=1、计数 0、入缺口；`cp` 还原 md5 与备份相同 ⇒ rc=0；不带 `--require-op` rc=0（报表不设阈值）。

约束核验：改动仅 4 文件（`tests/fuzz/coverage.py`、`tests/fuzz/test_coverage.py`、`tests/fuzz/run.py`、本任务书）；`spec/`/`contracts/`/`Makefile` 0 改；`check-isa-fuzz` 未接任何阈值；HEAD 仍 `96b079fb0`、无 stash/push；完成区 21 行、任务书无运行期路径；263/18/117/146/92 等计数在代码与测试中均未写死；注入阶段用独立 phase 目录。

finding（非阻断，交 architect 收尾处理）：① 完成区「qemu 腿 2 例 `--report`」「既有 6 个单测 rc=0」未进 `run.sh`（本人补跑均绿，建议补一步或改措辞）；② `run.sh` 第 8 步只比路径串、不验文件存在（存在性由第 2/3 步覆盖）；③ 注入只删单份 trace，完成区「全部记录」措辞偏大（多 trace 0 覆盖已由第 7 步子集覆盖）；④ `test_coverage.py` 注释「ILLI 有 8 条规则」实为 13 条（注释笔误）。

判决：**Accepted**（重跑 60/60、单测 14/14，独立复算/归因/注入全对上，无阻断项）。
