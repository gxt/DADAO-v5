# m24-hdl-001: 修复 tsi_host --settle-probe 吞动作

**模块**：hdl
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（单文件 host 工具）
**预估**：30–60 min
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #53（核对）：`hdl/host/dadao_tsi_host.cc:1290-1300` 中 `--settle-probe` 吞掉 `--wait-exit` 等动作并返回 0（纯 probe 早退条件/参数解析遗漏 `--wait-exit` 等标志），导致带动作的命令被误判为纯 settle probe 而提前成功返回。修复方向：只有真正的纯 `--settle-probe` 才可提前返回 0；凡带 `--wait-exit` 等动作必须继续执行并返回真实状态；若参数组合非法应报错非零。

## 目标 / 范围

1. 在任务 worktree 直接修改 `hdl/host/dadao_tsi_host.cc`（先写/跑能失败的 CLI 单测或最小 stub transport 复现：`--settle-probe` + `--wait-exit` 旧代码返回 0 未执行动作；修复后必须执行/返回真实结果）；核对所有提前返回条件与 CLI 文档/`--help` 一致；若有构建脚本/单测，按现有 `hdl/host` 编译方式构建验证（不写共享源/构建树；动态/编译产物按 `AGENTS.md` §8 清理）。
2. 验证正常纯 `--settle-probe` 仍可工作，错误组合/动作失败返回非零；不回归其它 host tool 功能。
3. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：恢复旧早退条件，对应测试必须红，还原重建回绿。
4. 门控：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `hdl/host/dadao_tsi_host.cc`（及必要测试/本任务书）；不改 spec/contracts/其它组件；不 commit/push；临时目录按 `AGENTS.md` §8；注释遵循 `AGENTS.md` §9。

## 完成区

（待填写）

## 审阅记录

（待填写）
