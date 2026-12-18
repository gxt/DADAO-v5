# m24-infra-022: 修复流程脚本清理补丁与节点同步问题

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（多文件流程脚本）
**预估**：3–5 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单剩余明确应修项（第 6/7 节）：

1. **#36**：清理脚本会删除仍在使用的私有树（`sdd/flow/clean_stale_tmp.py:32-39,75-110`，局部复现）；识别活跃任务（`git worktree list` + 台账/私有树标记等），git 失败时拒绝删除，不得误删运行中任务私有树。
2. **#37**：补丁生成遇到改名会漏掉删除（`sdd/flow/make_patch.py:155`、`sdd/flow/check_patch_tree.py:387`，局部复现）；导出/校验加 `--no-renames`（或等价明确处理删除+新增），保证改名被完整表达。
3. **#40**：安装根参数写成祖先目录时整树删除（`sdd/flow/private_install.py:367,427-428`，局部复现）；拒绝共享根的祖先目录/危险路径，只允许任务私有根。
4. **#41**：一台节点 scp 失败后放弃其余节点（`sdd/flow/sync_node_repo.sh:129`，局部复现）；逐节点记录失败并继续其余节点，最终汇总非零，不静默中止漏同步。
5. **#62**：prune 删掉 `refs/dadao/patched/*` 后不重建（`sdd/flow/fetch.py:171`、`sdd/flow/sync_cache.py:257-263`，推理）；清理后重建 refs 或避免删除在用 refs，保证后续查询/校验可用。

## 目标 / 范围

1. 逐项先写/跑隔离 stub 或单元复现确认（不连真实节点、不删真实树；本地临时 fixture）；确认后修改上述脚本/必要测试。
2. 验证：活跃私有树不被删除且陈旧树处理符合预期；改名补丁生成/校验能正确包含删除+新增并被 `check_patch_tree` 接受；祖先安装根被拒绝；节点同步某台失败仍继续其余并汇总失败；prune 后 refs 重建可用。不破坏既有脚本 CLI/退出码/门控语义。
3. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：每项至少 1 路（共 ≥5 路）撤修复后测试红，还原回绿。
4. 门控：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、相关脚本自测/`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；口径不明写「待裁定」。

## 约束

- 允许改：`sdd/flow/clean_stale_tmp.py`、`sdd/flow/make_patch.py`、`sdd/flow/check_patch_tree.py`、`sdd/flow/private_install.py`、`sdd/flow/sync_node_repo.sh`、`sdd/flow/fetch.py`、`sdd/flow/sync_cache.py` 及必要测试/本任务书；不改 spec/contracts/其它组件；不 commit/push；临时目录按 `AGENTS.md` §8。
- 清理只限自己的 PID/进程组与隔离测试目录；不连真实节点、不干扰当前 longrace/并行任务。

## 完成区

（待填写）

## 审阅记录

（待填写）
