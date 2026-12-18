# m24-hdl-001: 修复 tsi_host --settle-probe 吞动作

**模块**：hdl
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（单文件 host 工具）
**预估**：30–60 min
**档位**：小改（复核 ≤20 min）
**状态**：已验证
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

**测试结果**：通过 153/153（host 全量）；157/157（vast DDR 全量）；新回归用例注入旧早退条件后 4/13（9 失败），还原重建后 20/20。
**修改文件**：`hdl/host/dadao_tsi_host.cc`、`tdd/unit/host/check_dadao_tsi_host.py`、本任务书。
**验收结果**：证据脚本（运行期证据目录内的 `run.sh`）默认+注入 rc=0（PASS=24 FAIL=0）；主工作树调用 rc=2；注入恢复旧条件红→`cp`+md5 还原→重建回绿；变更集仅上述声明文件。`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check-task-number-refs --check`/`check-milestone-residue --check` 均 rc=0。`make -k check` rc=2 为既有基线红：`check-patch-tree`（20 项均 chipyard 共享源树，与声明文件无关）、`check-temp-dirs`（5 项均为其它任务陈旧目录）。
**新发现/坑**：`--settle-probe` 早退条件除 `--wait-exit` 外还漏 `--rearm`/`--semihost-vast`，已一并纳入动作集；其它早退点（`--read`/`--read-md5`/`--write`/`--rearm`/`--exit-after-release`/linux/ddr）与 `--help` 语义一致。`hdl/host/README.md` 用法段未列 `--settle-probe`/`--wait-exit`，属文档存量差异，未越界修改。
**遗留问题**：无（`make check` 两项基线红属并行/共享环境存量，不属本任务）。

## 审阅记录

### 第 1 轮 engineer 自审

逐行审查 `hdl/host/dadao_tsi_host.cc` 早退分支、`tdd/unit/host/check_dadao_tsi_host.py` 新用例与证据脚本；核对 `usage()` 各动作语义与所有 `return 0` 早退点。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 早退条件漏 `--wait-exit`（原清单项）及 `--rearm`/`--semihost-vast` | ✅已修 | 新增 `has_followup_action` 合并全部后续动作（loads/writes/reads/read_md5s/wait_words/wait_exit/linux/exit_after_release/semihost_vast/rearm），仅无动作时返回 0 | 新用例 20/20；注入旧条件红 4/13，还原重建回绿 |
| 回归用例未覆盖零块超时、越界组合与 `--read` 动作覆盖 | ✅已修 | 用例覆盖 committed/zero/out-of-range/`--read`/`--rearm`/`--semihost-vast` | host 全量 153/153 通过 |
| 首轮证据日志名含 `inj:inj:` 被 `check-run-artifacts` 判非法 | ✅已修 | 去掉 run_zero 调用名中的重复 phase 前缀并删除首轮旧日志 | `make -k check` 无 check-run-artifacts 红 |
| 证据脚本 known-red 解析误把其它门控 assertion 汇总行计入 patch-tree | ✅已修 | 仅取 `check-patch-tree:` 前缀断言行并校验归属 chipyard | 脚本默认+注入 PASS=24 FAIL=0 |
| 证据脚本未自检主工作树拒绝 rc=2 | ✅已修 | 增加主工作树调用检查（rc=2 且拒绝文案匹配） | 脚本 PASS=24 FAIL=0 |

判决：全部 finding 已修，可标「待验收」。

### 第 1 轮 architect 提交与文件集审核

- 档位：WIP（reviewer 未验收）
- H1：`14f5097eb3ff1a37075e52ca715362db2bb7ba53`
- 文件集对账：`git status --short -uall` 与 `git diff --stat 9c04f33bb` 仅 3 文件 = `hdl/host/dadao_tsi_host.cc`、`tdd/unit/host/check_dadao_tsi_host.py`、本任务书；与完成区「修改文件」及任务范围逐项一致，无越界/漏提/多提。显式 staging（未用 `git add -A`/`git add .`），`git diff --cached --name-only` 与声明对账一致。
- 抽核：任务书无运行期/宿主路径（`check-knowledge-refs` rc=0）；早退条件覆盖全部后续动作（loads/writes/reads/read_md5s/wait_words/have_wait_exit/linux_mode/exit_after_release/semihost_vast/rearm），仅无动作时返回 0，与 `--help` 各动作一致；新回归用例 `case_settle_probe_actions` 已注册 CASES；两源文件无任务号/日期/辩解句。
- 门控 rc：`check-knowledge-refs`=0、`check-dirs`=0、`check-manifests-guard`=0、`check_task_number_refs.py --check`=0、`check_milestone_residue.py --check`=0。

### 第 1 轮 reviewer 验收

- 输入绑定：BASE=`9c04f33bb969f0791b351374aeadd59604179476`（`git merge-base HEAD master`）；`git diff --name-only $BASE..HEAD` = 3 声明文件（`hdl/host/dadao_tsi_host.cc`、`tdd/unit/host/check_dadao_tsi_host.py`、本任务书）；`git cat-file -t` 工程师声明 commit `14f5097eb3ff1a37075e52ca715362db2bb7ba53`/`20a884660a9a5030805eb33c9b3e129c85890124` 均=commit，与 `git rev-parse HEAD`（`20a884660a9a5030805eb33c9b3e129c85890124`）对账一致。
- 重跑（仓库根执行运行期证据目录内的 `run.sh`）：默认段 `RUN_EXIT=0`，PASS=24 FAIL=0（含 `check-host-full` 153/153/0、`check-vast-ddr` 157/157/0、五门控 rc=0、change-set=equal）；注入段恢复旧早退条件红 4/13/9 → `cp`+md5 还原 → 重建回绿 20/20/0。
- 主工作树拒绝（reviewer 独立实跑）：主工作树内执行 `run.sh` → rc=2，`refusing to run in the main worktree`。
- reviewer 独立注入（与证据脚本不同的反例：删除 `rearm` 谓词）：注入前 cc md5 `3056ba7069eb0b55f9759c8aebdcca0f`；重建 rc=0，新用例 11/13、2 FAIL（`settle-probe + rearm cleared VERSION/MAILBOX`、`settle-probe + rearm printed rearm line`），rc=1；`cp` 还原后 md5 相等、`git status --porcelain -uall` 空；重建 rc=0，`--only=settle-probe,settle-probe-actions` 20/20，rc=0。
- reviewer 独立重跑：`check_dadao_tsi_host.py` 全量 153/153，rc=0；`check_knowledge_refs.py` rc=0；`check_dirs.py --strict-worktrees` rc=0；`check_manifests_guard.py` rc=0；`check_task_number_refs.py --check` rc=0；`check_milestone_residue.py --check` rc=0。
- `make -k check`：rc=2，错误集逐行归属既有基线红（`check-patch-tree` 20 项 chipyard 共享源树 assertion ⑨/⑥；`check-temp-dirs` 5 项其它任务陈旧目录），无任何行指向 3 声明文件。
- 约束核验：范围仅 3 声明文件，未触 spec/contracts/其它组件，未 commit/push ✓；早退谓词覆盖 loads/writes/reads/read_md5s/wait_words/have_wait_exit/linux_mode/exit_after_release/semihost_vast/rearm，与 `usage()` 各动作一致，纯 probe 仍 rc=0、带动作组合不再吞动作 ✓；回归用例六路径（wait-exit committed rc=0 / zero ≥280 ms rc=3 / out-of-range rc=2、read、rearm 清零、semihost idle TIMEOUT rc=5）可达 FAIL ✓；改动文件无任务号/日期/辩解句（grep 无命中；脚本存量 `/tmp/opencode/dadao-tsi-host` 默认 scratch 为 BASE 既有，非本次新增）；证据脚本具仓库根判据（主树拒绝 rc=2 实跑）、独立 phase 目录、变更集=未提交 ∪ `$BASE..HEAD` ✓。
- 快照对账：注入前后 `git status --porcelain -uall` 一致（空）；cc/py/证据脚本 md5 前后一致（cc `3056ba7069eb0b55f9759c8aebdcca0f`、py `2f9629fce7df8ff4669c117f564ad216`、脚本 `5614e260f385fa37b77d6e6c14b29e1f`）；任务书 md5 `4e2b9f4dae7322be22f79fe66b42bae6`（写入本记录前；写入后仅追加本段，无其它改动）。
- 判决：**Accepted**。快检查全量重跑 + 独立注入（红→还原→回绿）+ 主工作树拒绝全部通过，工程师声称数字与实测一致（PASS=24/FAIL=0、153/153、20/20、拒绝 rc=2）；主会话可将任务状态改「已验证」。
