# m24-infra-003: 文档与外围瘦身、任务号清理（docs/fpga/contracts/manifests/idl/spec）

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-001`
**可并行分片**：否
**预估**：2–3 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

任务号分布：`docs/` 191、`fpga/` 34、`contracts/` 21、`manifests/` 12、`idl/` 8、`spec/` 2。`docs/` 还有较多「为什么这样定/这样做合理」的事后论证段，与用户要求的瘦身方向一致。

## 目标 / 范围

1. 清 `docs/ fpga/ contracts/ manifests/ idl/ spec/` 正文任务号（`mNN-<module>-NNN` 与旧式 `PREFIX-NNN[l]`）。
2. `docs/` 瘦身：删除事后辩解/重复论证/过程叙述；保留规范、流程、判据、指针；`DDLN/` 讲义保留教学方法但删自证合理段落。
3. `contracts/`、`manifests/`、`idl/`、`spec/` 只做任务号/装饰性引用清理，不改语义与版本号；不触碰 DDLN 的技术真源定位。
4. `fpga/` 清任务号 + 注释瘦身，不改约束文件/引脚/时序参数。

## 验收标准

1. `python3 tools/infra/check_task_number_refs.py --check docs/ fpga/ contracts/ manifests/ idl/ spec/` rc=0。
2. `make check` rc=0（重点 `check-spec-refs`/`check-spec-numbering`/`check-spec-purity`/`check-contracts-*`/`check-manifests-guard`/`check-knowledge-refs`/`check-arch*`）。
3. `git diff --stat` 仅上述目录与本任务书；无 `toolchain/ sim/ kernel/ components/ userland/ firmware/ tools/ tests/` 改动。
4. 语义零变化：`git diff -U0` 中无契约字段/规范值/引脚/时序数值变化；可用 `grep -E "^[-+].*(0x|ns|MHz|mm|pin)"` 抽查并说明。
5. 可达 FAIL：临时把一条任务号写回任一被清文件 ⇒ `--check` 命中；还原（`cp`+md5）后回绿。
6. 证据脚本正例/反例、主工作树 rc=2；完成区 ≤30 行、无运行期路径。

## 约束

- 只改上述目录与本任务书；不改 Makefile、门控脚本、组件补丁、测试向量。
- 不升 spec/契约/组件版本号；不 commit、不 push；临时目录按 `AGENTS.md` §8。
- 文档改动以「删」为主，不新增解释性长文。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
