# m20-infra-002: cfx 生成器与门控迁移

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-spec-002`（别名/契约冻结）；M16/M17 收口后派发
**可并行分片**：否（工具/生成器单写者）
**预估**：2–4 h
**档位**：中改
**状态**：已验证

## 背景

`m20-spec-001` 的 cfx 重排会改变 cfx 别名、opcodes/legality 投影、case-ledger、签名与检查脚本。本任务维护 `tools/`/门控的生成器与迁移工具；不改 spec/引擎。

## 范围

- `tools/infra/`、`tools/spec/`、`tools/testcases/` 中 cfx 别名/opcodes/legality/ledger/signature 的生成器与检查器；
- 生成物/门控的版本与输出路径；迁移脚本/索引（如需要）；
- `Makefile` 中仅与这些生成器相关的门控接线（不改其它目标）。

## 验收

1. 生成器从新契约生成 cfx 别名/opcodes/legality/ledger/signature，结果可复现（重复生成 md5 不变）。
2. 相关 L1/L2 门控真 rc；生成物无旧编号/旧名称残留；`check-temp-dirs` 不因本任务新增残留。
3. 至少一条可达 FAIL（旧输入/旧别名注入 ⇒ 红；`cp`+md5 还原后回绿）。
4. 证据落运行期证据目录内 `run.sh`。

## 约束

独立 worktree（分支 = `m20-infra-002`）；不提交 git；不改 `spec/` 正文、引擎、内核；`Makefile` 只做最小接线。

## 完成区

**测试结果**：15 门控中 14 项 rc=0（`check-cfx-aliases`/`check-cfx-alias-table`/`check-cfx-vectors`/`check-opcodes-repro`/`check-legality-drift`/`check-legality-invariants`/`check-rule-refs`/`validate-encoding`/`check-case-ledger`/`check-tests-index`/`check-inst-macro-scope`/`check-knowledge-refs`/`check-private-dirs`/`check-writer-guards`），另 `check-no-residue`/`check-dirs` rc=0；`check-temp-dirs` rc=2 = 干净 master 基线红，规范化易变 mtime 后逐行 diff rc=0（3 项均为他任务 /tmp 目录）。
**修改文件**：新增 `tools/spec/cfx_allocation.py`（cfxha 分配派生单一真源）；`tools/spec/generate_opcodes.py`、`tools/spec/check_legality_invariants.py`（含 R1 源码级守卫 1c）、`tools/spec/gen_legality_list.py`（旧写死表达式/区间 → 合约派生）；`tools/gem5/check_b6.py`（范围外，按任务「硬编码真源一并迁」）；`tools/testcases/generate_lit_vectors.py`（注释订正）、`tools/testcases/validate_m5_vectors.py`（R2 注释订正）；`Makefile`（`check-cfx-aliases` 前挂派生自检，3 行）。
**验收结果**：可复现 —— 两次生成 md5：别名 `ecd33efd…`、运行时表 `b689506d…`、opcodes `8d2c5ce8…`、ledger `400008dd…`、signature `bb7aadb6…`、legality 渲染 `50964784…`（均不变）。生成物旧口径残留 grep（cfx_llc/UART0-1/cfx33-34/35–61/cg5 rc8–rc11）0 命中。注入/还原 4 路（证据 `run.sh` 全绿，日志分红/绿后缀、退出清理备份临时目录）：① `cfx_llc 33` 入合约 → `check-cfx-aliases`+`check-legality-invariants` 红（md5 `ecd33efd…`→`0675f94b…`）；② 旧表达式入 opcodes.yaml（5 处）→ `check-opcodes-repro`+invariants 红（`8d2c5ce8…`→`b17fdaad…`）；③ 旧区间 35–61 入 legality 描述 → invariants 红（`4629e4cb…`→`1efd0c56…`）；④ R1 守卫：旧区间抄回 `gen_legality_list.RULE_SUMMARY` → invariants 红（`98a6370d…`→`a439b6d5…`）；四路 `cp`+md5 还原后全回绿。
**新发现/坑**：`check_b6.py` 的 `_CFX` 是第三处写死真源（旧分配，已 stale），不在任何 Make 目标却会误导后续 gem5 任务；`gen_legality_list.RULE_SUMMARY` 的旧区间在 cfx 章被 override，故门控一直绿而未暴露。**R1 选 (b)**：该值是「非 cfx 章」的全局兜底摘要（`CHAPTER_RULE_SUMMARY` 仅覆盖核芯功能扩展章），删除会丢失默认摘要，故保留但改从 `cfx_allocation` 派生，并在 `check-legality-invariants` 增 1c 源码级断言（dict 取值 == cfx_allocation 导出），D4 注入可达红。`tests/unit/llvm/lit/MC/DADAO/cfx2-escape-frame.s:60` 注释仍写 `cg5 rc8–rc11`（源文件，非生成物，属 llvm/testcases 任务）。
**遗留问题**：`tools/testcases/arch/*`（m18 arch probes）与 `tools/qemu/generate_atomics_vectors.py` 仍含 cfx33/cg5 rc8–11/35–61 旧口径——属硬件语义探针/组件生成器，需 arch 覆盖矩阵任务迁移；本次未改。生成物残留目前由证据脚本 `run.sh` 把关，未新增永久 L1 门控（避免超出「最小接线」）。
**Accepted 后订正**：R1 选 (b)——`gen_legality_list.RULE_SUMMARY` 保留并从 `cfx_allocation` 派生，`check-legality-invariants` 1c 断言其取值；D4 注入回旧区间即红。R2——`validate_m5_vectors.py:94` 注释改新口径（已处理）。R3——证据脚本红/绿路径日志改 `-red`/`-green` 后缀、退出前清理备份临时目录。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 `codes_from_text` 只认区间，单编号保留会抛异常 | ✅已修 | 正则改可选区间 + 单编号分支 | `cfx_allocation --self-test` 含 `text/single`，rc=0 |
| F2 `gen_legality_list` 仍写死旧区间 35–61 | ✅已修 | 改 `reserved_text(load_allocated())` 派生 | `check-legality-drift` rc=0 |
| F3 描述括号正则可能错配 | ✅已核 | 首个「保留」即区间句；D1/D3 注入按预期红 | 证据 D1/D3 日志 |
| F4 `check_b6.py` 第三处写死真源（范围外） | ✅已修 | 按任务「硬编码真源一并迁」改合约派生 | import 取值 = `cfxha <= 5 \|\| … \|\| cfxha >= 61` |
| F5 arch probes/qemu 生成器旧口径 | ⏸延后 | 非本任务静态范围（硬件语义探针） | 已登记遗留，待 arch 任务 |
| F6 生成物残留仅证据脚本把关 | ❌不修 | 派生门控已覆盖别名/表达式漂移；新增永久门控超出最小接线 | D1/D2 证明可达 FAIL |

#### 第 1 轮 reviewer 验收

**判决：Accepted**（以下均为 reviewer 现场重跑，非采信完成区转述）

**重跑记录**
1. 证据：仓库根执行运行期证据目录内的 `run.sh`（`ROOT=$PWD`）→ `==== m20-infra-002 证据：全部通过 ====`，exit=0（A 自检 / B 六链 md5 / C 残留 0 / D1–D3 注入红·还原绿 / E 净效果 0，逐项 PASS）。
2. 14 门控现场重跑（`make -s <g>` 取自身退出码）：check-cfx-aliases / -alias-table / -vectors / check-opcodes-repro / check-legality-drift / check-legality-invariants / check-rule-refs / validate-encoding / check-case-ledger / check-tests-index / check-inst-macro-scope / check-knowledge-refs / check-private-dirs / check-writer-guards **全 rc=0**；另 check-no-residue、check-dirs rc=0。
3. 可复现（reviewer 独立各跑两次）：别名 `ecd33efd…`、运行时表 `b689506d…`、opcodes `8d2c5ce8…`、ledger `400008dd…`、signature `bb7aadb6…`、legality 渲染 `50964784…`，run1/run2/pre 三值一致；生成后 `git status --porcelain -uall` 与开工快照逐行 diff rc=0，目标文件 `md5sum -c` 全 OK。
4. 注入①（合约 §1 `cfx_pmem 32→33`，注入前 md5 `ecd33efd…`）：check-cfx-aliases rc=2（MISMATCH 32 vs 33）、check-opcodes-repro rc=2、check-legality-invariants rc=2（语义报错「缺 33 多 32」）；`cp`+md5 还原回 `ecd33efd…` 后三项回 rc=0。
5. 注入②（`gen_legality_list.py` 派生改回写死 `6-14、16-31、35-61`，md5 `98a6370d…`→`a439b6d5…`）：check-legality-drift / -invariants / check-spec-drift / check-opcodes-repro / check-cfx-aliases / check-rule-refs **全 rc=0（不变红）**，`--dry-run` md5 仍 `50964784…`；已按 md5 校验还原 `98a6370d…` 并回绿 → 见 R1。
6. `check-temp-dirs`：本件 rc=2，与干净 master 现场输出**逐行 diff rc=0**（两份日志 md5 同 `6edac222…`；3 项均为他任务临时目录，非本件）。

**约束核验**
- 单一真源：`cfx_allocation.py` 从合约 §1 标量表（`## 1.` 段，解析失败 fail-closed）派生 expr/保留区间/集合；四个脚本的写死值已删（grep `cfxha <=`、旧区间在 tools/ 内 0 命中，余项见 R2 与自检）。改合约区间 ⇒ 生成器与门控必红（见 4）。
- 范围：`Makefile` 仅 +3 行（`check-cfx-aliases` 前挂 `--self-test`），无其它目标改动；`check_b6.py` 自行扩改 5 行、非任何 Make 目标、导入实测取值 `cfxha <= 5 || cfxha == 15 || cfxha == 32 || cfxha >= 61`，属「硬编码真源一并迁」，判合理。
- 老口径：6 份生成物 + 门控 grep `cfx_llc|UART0|UART1|cfx33|cfx34|35–61|cg5 rc8–rc11` = 0；engineer 登记的范围外残留（`tools/testcases/arch/*`、`tools/qemu/generate_atomics_vectors.py`、`cfx2-escape-frame.s:60`）确认存在、确不在本件静态范围、且未被本件改动。
- 任务书无 `.work/`/临时/绝对路径；完成区「修改文件」7 项与 `git status` 逐行一致；`.work/` 未入库；未提交 git。

**findings（不阻断，交 architect）**
- R1 `gen_legality_list.RULE_SUMMARY["encode_cfx_reserved"]` 是**死值**（cfx 章被 `CHAPTER_RULE_SUMMARY` 覆盖，写死/派生产物与门控都无变化）⇒ 自审 F2「`check-legality-drift` rc=0」不能证明该改动有效；该点无可达 FAIL（任务只要求 ≥1 条，D1–D3 已满足）。建议收尾补源码级检查（tools/ 内禁写死 cfx 区间）。
- R2 `tools/testcases/validate_m5_vectors.py:94` 引用注释仍写旧区间 `6-14, 16-31, 35-61`（仅注释、非真源、非门控、未被本件改动），且未登记遗留 ⇒ 文档级，请 architect 顺手订正。
- R3 证据 `run.sh` 红路与绿路日志同名互相覆盖，红因留不住（reviewer 已另存语义报错）；任务临时目录在运行期证据根下，收尾须清，否则 `check-temp-dirs` 2 h 后新增 1 项违规。

#### Accepted 后订正（R1/R2/R3）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| R1 `RULE_SUMMARY` 死值不可达 FAIL | ✅已修 | 选 (b)：保留并从 `cfx_allocation` 派生（该值是「非 cfx 章」全局兜底摘要，删除会丢默认）；`check-legality-invariants` 新增 1c：断言 `RULE_SUMMARY["encode_cfx_reserved"]` == `cfx_allocation` 导出值 | D4 注入回旧区间 → invariants rc=2（`98a6370d…`→`a439b6d5…`），`cp`+md5 还原回 rc=0 |
| R2 `validate_m5_vectors.py:94` 旧区间注释 | ✅已修 | 改 `6-14, 16-31, 33-34, 35-60` | `grep '35-61' tools/` 0 命中 |
| R3 证据日志同名覆盖 / 临时目录 | ✅已修 | 日志 `gate-<门控>-<tag>.log`（`-red`/`-green`）；证据与日志落运行期证据目录（非 `/tmp`），备份目录 `.backup` 退出时 `rm -rf` | 证据目录 14 个分路径日志 + `run-output.log`；`.backup/` 不存在 |
