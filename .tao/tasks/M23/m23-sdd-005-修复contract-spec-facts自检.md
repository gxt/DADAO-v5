# m23-sdd-005: 修复 `check_contract_spec_facts --self-test` 18/19

**模块**：sdd
**项目里程碑**：M23
**依赖**：`m23-sdd-004`（同改 `sdd/tools/check_contract_spec_facts.py`，须先合入）
**可并行分片**：否
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**依据**：`m23-sdd-003` 审计/验收发现；属 `m23-hdl-001` 改目录后既有基线红

## 背景

`sdd/tools/check_contract_spec_facts.py --self-test` 当前 **18/19**：唯一失败用例为 `--strict 忽略豁免 ⇒ rc=1`（实测 rc 不为 1）。该脚本的 `CODE_EXEMPTIONS` 仍登记 `sim/gem5/patches/src/arch/dadao/exec/b6.cc.patch`（`ISS-m20-048`），文件存在，但 `--strict` 用例的夹具/判定链路失效（需现场定位是夹具树扫描范围、豁免匹配条件还是 `--strict` 传播逻辑）。

## 目标

1. 查清 18/19 的根因（不以改期望值掩盖），修复脚本或自检夹具，使 **`--self-test` 19/19 rc=0**；若根因是 `CODE_EXEMPTIONS` 已过期（对应行为已落地、豁免该删），按脚本自带 STALE 提示口径删除并说明依据。
2. 保持直接调用（真实树）rc/输出语义与修复前一致，不改其它门控判据。
3. 若顺带发现 `CODE_EXEMPTIONS` 指向的旧 `components/` 类路径，如实记录并修到当前路径。

## 验收标准（逐条贴真实 rc/输出）

1. `python3 sdd/tools/check_contract_spec_facts.py --self-test` rc=0、19/19。
2. 真实树 `python3 sdd/tools/check_contract_spec_facts.py` rc=0；`--strict` 的真实树行为如实贴出。
3. `make check`、`check-dirs`、`check-knowledge-refs`、`check-comment-refs`、`check-task-number-refs` rc=0（环境红按基线错误集逐行 diff 证明）。
4. 注入：恢复修复前缺陷（如夹具/匹配回退）⇒ 自检回到 18/19 rc=1；还原后回绿。
5. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `sdd/tools/check_contract_spec_facts.py` 与其自检夹具/本任务书；不改 `sdd/contracts`/`sdd/spec`。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-sdd-005/`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
