# m25-infra-001: 清理 check_contract_spec_facts --strict-comments 旧区间注记

**模块**：infra
**项目里程碑**：M25
**依赖**：无
**可并行分片**：否（跨 sim 补丁与 tdd 工具）
**预估**：2–4 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-22 批准本批 M25 任务：清理 `check_contract_spec_facts.py --strict-comments` 报出的注记性旧 `cfxha` 区间（当前输出「注记性旧值 13 处」，逐行列出 12 条，以脚本当前输出/代码为准；默认仅提示、`--strict-comments` 判 FAIL）。

涉及位置（当前树已核实）：
- `sim/gem5/patches/src/arch/dadao/node_cfx.hh.patch:530`（33-60）
- `sim/gem5/patches/src/arch/dadao/tiny_cfx.hh.patch:128`（33-60）
- `sim/qemu/patches/target/dadao/helper.c.patch:1116/1376`（35-61）
- `sim/qemu/patches/target/dadao/insn_trans/trans_ctrl.c.inc.patch:528/548`（35-61）
- `sim/tools/qemu/generate_atomics_vectors.py:447`（35-61）
- `tdd/inst/inventory.md:185`（35–61）
- `tdd/tools/arch/min_rom_probe_044t.py:351`（35-61）
- `tdd/tools/arch/min_rom_probe_integ038t.py:14`（35-61）
- `tdd/tools/integ/cfx3/gen_probe.py:66`（33-34）
- `tdd/tools/validate_m5_vectors.py:94`（33-34）

真源：`sdd/contracts/contract-isa.md` 与 `contract-see`/`contract-cfx-aliases` 的现行保留/已分配区间（`check_contract_spec_facts.py` 现场派生）；旧区间 `33-60/35-61/33-34` 只是注释/文档旧值，不得反向改门控口径或契约。

## 目标 / 范围

1. 清理上述注记性旧值：注释/文档改为与现行 `cfxha` 分配一致的表述（现行保留区见脚本输出 `A9 合约派生 reserved=...` 与 `contract-cfx-aliases`；若旧注释表述本义是历史快照则改为明确历史口径并给出准确现行区间）。不得删除有效说明，不引入新语义。
2. 组件补丁中的注释修改（gem5、qemu）必须按 `sdd/process/Process-01` 用私有源树重导出（`private_source.sh <component> <任务号>` + `make_patch.py`，禁手改补丁）；核 `check-patch-tree` 对应组件 0 problem，补丁除目标注释外无其它变化；共享源树 `replay_source.sh` → 重建/冒烟由主会话合入后执行（任务书如实记录）。
3. 非补丁文件（`sim/tools/qemu/generate_atomics_vectors.py`、`tdd/inst/inventory.md`、`tdd/tools/...`）直接最小改注释/文本，不改行为/期望/矩阵行集。
4. 若某处注释属不可清理的锁定内容，最多登记最小豁免并给依据（不得放宽计数、删检查或让默认/strict 判定失真）；优先全部清理。
5. 不改 `sdd/spec`/`sdd/contracts`/宏/用例期望/RTL；不改本批其它任务文件；`tdd/inst/inventory.md` 只改本次旧区间注记行。

## 验收标准

1. `python3 sdd/tools/check_contract_spec_facts.py --strict-comments` rc=0（注记性旧值 0 处，或每处豁免有最小依据且 strict rc=0）；`check_contract_spec_facts` 默认 rc=0。
2. 改动仅限上述 12 个位置的所在文件（+任务书）；补丁经私有树重导出、`check-patch-tree` 0 problem；行为/期望/矩阵行集无变化。
3. 可达 FAIL 注入（独立 phase 目录；`cp`+md5 还原）：至少 2 路——① 回退一处工具/文档注释为旧区间 ⇒ `--strict-comments` rc=1 并点名；② 回退一处补丁注释（或导出不一致）⇒ strict/补丁断言 FAIL；还原后回绿、md5 一致。
4. 一键证据脚本落运行期证据目录内的 `run.sh`：默认段与注入段 rc=0；主工作树执行拒绝 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD`（`BASE=$(git merge-base HEAD master)`）仅含声明文件。
5. 门控：`check-patch-tree`（本分支私有/主树基线归因）、`check-vectors`、`check-case-ledger`、`check-tests-index`、`check-inst-headers`、`check-inst-macro-scope`、`check-task-number-refs --check`、`check-milestone-residue --check`、`check-manifests-guard`、`check-dirs`、`check-knowledge-refs`（基线红按逐行 diff 归因）、`make check`（既有红逐行归因）。
6. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；不 commit/push。

## 约束

- 允许改：上述 12 个位置所在文件（`sim/gem5/patches/src/arch/dadao/{node_cfx.hh,tiny_cfx.hh}.patch`、`sim/qemu/patches/target/dadao/{helper.c.patch,insn_trans/trans_ctrl.c.inc.patch}`、`sim/tools/qemu/generate_atomics_vectors.py`、`tdd/inst/inventory.md`、`tdd/tools/arch/{min_rom_probe_044t.py,min_rom_probe_integ038t.py}`、`tdd/tools/integ/cfx3/gen_probe.py`、`tdd/tools/validate_m5_vectors.py`）、本任务书；不改其它文件。
- 不 commit/push；注入还原禁 `git checkout/restore/stash`；临时目录与日志命名按 `AGENTS.md` §8；注释按 `AGENTS.md` §9；组件补丁变更不写共享源树。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**新发现/坑**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
