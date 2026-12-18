# m24-spec-006: 补齐 validate_encoding 字段覆盖检查

**模块**：spec
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（sdd 编码校验工具）
**预估**：30–60 min
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #65（局部复现）：`sdd/tools/validate_encoding.py` 没有实现文档所说的字段覆盖检查；现有 263 条编码数据无误。需补齐字段覆盖校验（如按 `sdd/data/opcodes.yaml` / 契约定义检查每条指令所有字段被覆盖、无遗漏/重叠/越界），并确保现有数据通过、负例/注入能失败。

## 目标 / 范围

1. 先读 `sdd/tools/validate_encoding.py`、相关规范/契约/数据（`sdd/data/opcodes.yaml`、编码契约/文档）确认文档承诺的字段覆盖检查口径；写能失败的本地负例/自测（例如人为遗漏某字段/越界字段在测试 fixture 上必须报错）。
2. 实现字段覆盖检查，保持现有 263 条数据通过；明确失败信息（文件/指令/字段）；不改 `opcodes.yaml` 数据与其它编码语义；不升 spec 版本号；如工具接入 Makefile 门控/自测需最小同步并记录。
3. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：在测试 fixture/校验器临时副本制造字段遗漏或重叠使检查红，还原回绿；验证现有真实数据无 regression。
4. 门控：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`validate-encoding`/相关 spec 门控/`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 允许改：`sdd/tools/validate_encoding.py`（及必要测试/文档/任务书）；不改 `sdd/data/opcodes.yaml` 语义/其它组件；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8；注释遵循 `AGENTS.md` §9。

## 完成区

（待填写）

## 审阅记录

（待填写）
