# m24-infra-025: 修复 install-root llvm-lit 启动器缺 main() 调用

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（Makefile install-host 生成launcher）
**预估**：30–60 min
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

`m24-llvm-004` engineer 发现：`Makefile` 的 `install-host` 生成共享安装根 `$HOST_TOOLCHAIN_BIN/llvm-lit` 启动器时，`if __name__ == "__main__":` 块写的是 `    main`（只引用函数对象、没有调用），直接执行该 launcher 会静默退出 rc=0 而不运行 lit（实测共享 `.dadao/cross-toolchain/bin/llvm-lit` 末行 `    main`）。这会让调用 install-root llvm-lit 的工具/门控静默空转/假绿；应修为 `    main()` 并补可达 FAIL 回归。

## 目标 / 范围

1. 修 `Makefile` 中 `install-host` 生成 `$(HOST_TOOLCHAIN_BIN)/llvm-lit` 的 heredoc/printf 片段，使 `if __name__ == "__main__":` 调用 `main()`；检查是否有其它 install launcher 同类漏括号（只修同类实证项，不扩大）。
2. 补/更新回归或自测：能证明旧 launcher（`main` 无括号）会假绿/不执行 lit，修复后 launcher 正确执行（例如 `--version`/`--help` 或运行一个必然失败的 lit 输入得到非零、或检测 `main()` 调用）；用 `cp`+md5 还原注入证明测试可达 FAIL→回绿（禁 git checkout/restore/stash）。
3. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；跑 `make check`/相关 L1 门控（既有基线红逐行归因；注意 gate.lock/并发占用按事实记录，勿用裸 flock 包 make 防自死锁）。注意共享安装根重装由主会话收尾处理或按任务授权最小验证，不写其它组件源/构建树；如临时生成 launcher 用隔离临时路径验证。
4. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；口径不明写「待裁定」。

## 验收标准

1. `Makefile` install-root `llvm-lit` launcher 正确调用 `main()`；无同类漏调。
2. 回归/证据证明修复前假绿/不执行可复现、修复后正确执行且可达 FAIL 注入还原回绿；主工作树拒绝 rc=2、变更集仅声明文件。
3. 门控通过（基线红逐行归因）；完成区/审阅记录格式合规。

## 约束

- 允许改：`Makefile`、必要测试/本任务书；不改 spec/contracts/其它组件实现；不升版本号；不 commit/push；临时目录按 `AGENTS.md §8`；不写共享安装根（除任务书中明确允许的最小安装验证/由主会话收尾），注释遵循 `AGENTS.md §9`；日志命名规则。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 通过 31/31（默认段 + 注入段，rc=0）：默认段验证 Makefile recipe 调用 `main()`、隔离生成 launcher 的 `--version` 输出 `lit 23.1.3dev` rc=0、失败 lit 套件 rc=1、缺失路径 rc=2、`--self-test` rc=0；注入段把 `main()` 改回 `main` 后 launcher `--version` 静默 rc=0、失败套件静默 rc=0（假绿复现），回归判据拒绝它，`cp`+md5 还原后判据回绿且 launcher md5 一致。
**修改文件**：`Makefile`、`sdd/flow/check_install_tools.py`、本任务书。
**验收结果**：`check_install_tools.py --self-test` rc=0（含 inject-9 旧 launcher 红 2 项、restore-9 绿）；现有共享安装根 `check_install_tools.py` rc=1（2/108，仅 llvm-lit 两项，旧 launcher 待主会话收尾重装后转绿）；`check-dirs`、`check-manifests-guard`、`check-knowledge-refs`、`check_task_number_refs --check`、`check_milestone_residue --check` 均 rc=0；`make -k check` rc=2 为 4 项既有基线红，与 BASE 对照逐行相同（见遗留问题）；主工作树执行证据脚本拒绝 rc=2。
**新发现/坑**：`Makefile` install-host 的 launcher heredoc 末行写 `    main`（缺 `()`）；`sdd/flow/private_install.py` 的 `LIT_LAUNCHER` 已是 `main()`，无同类漏调；`check_install_tools.py` 新增 llvm-lit 行为检查（`--version` 输出 + 缺失路径非零）可抓此类静默假绿；证据脚本临时目录须取任务号下的独立子目录（不可取任务号根，worktree 位于其下）；`make -k check` 基线红归因：check-isa-coverage 2 项（LLVM 补丁行号漂移致矩阵 tsv/md 与真源不一致）、check-cfx-aliases 行 96（DADAO-12:465 vs 464）、check-run-artifacts 3 个非法日志名（并发的 m24-llvm-004 会话写入共享日志目录）、check-temp-dirs 5 个其它任务陈旧临时目录。
**遗留问题**：共享安装根 llvm-lit 仍为旧内容，须由主会话收尾重装 `install-host`（本任务不写共享根）；`make -k check` 4 项基线红不在本任务范围，已逐行归属基线；待裁定：无。

## 审阅记录

### 第 1 轮 engineer 自审

自主逐行审查 `Makefile` 单行改动、`sdd/flow/check_install_tools.py` 新增 `check_lit_launcher` + `--self-test` fixture/inject-9、证据脚本：新增注释仅陈述契约/事实（无任务号、日期、辩解型），检查各有可达 FAIL 路径，注入用 `cp`+md5 还原（非 git checkout/restore/stash），默认段与注入段使用独立 phase 目录。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|----------|----------|
| check_install_tools 未校验 llvm-lit launcher 实际调用 `main`，旧缺陷会逃过安装集门控 | ✅已修 | 新增 `check_lit_launcher`（`--version` 输出 `lit ` + 缺失路径非零）及 self-test 假 lit 包与 inject-9/restore-9 | `--self-test` rc=0（inject-9 红 2 项、restore-9 绿 0 项）；现有共享根 rc=1 仅 llvm-lit 两项 |
| 证据脚本临时目录初版取任务根，与 worktree 父目录冲突导致误删 worktree | ✅已修 | 临时目录改为任务号下的独立子目录；重建任务 worktree 并重跑 | 证据 `run.sh` rc=0 PASS=31 FAIL=0；`git status` 仅声明文件 |
| 完成区/审阅记录写入运行期或宿主路径会触发 check-knowledge-refs | ✅已修 | 全部改用「运行期证据目录内的 `run.sh`」「运行期日志目录」「共享安装根」等措辞 | `make check-knowledge-refs` rc=0；`make check-dirs` rc=0 |

判决：3 项 finding 全部已修，无未修项；任务标 `待验收`。

### 第 1 轮 architect 提交 + 文件集审核

- 档位：WIP（reviewer 尚未验收，状态 `待验收`）。
- 文件集对账：变更集 = `Makefile` + `sdd/flow/check_install_tools.py` + 本任务书，与完成区「修改文件」声明逐项一致，无漏提/多提/越界。`Makefile` 仅单行（`    main` → `    main()`）；`sdd/flow/check_install_tools.py` 新增 `check_lit_launcher` 检查与 self-test fixture（inject-9/restore-9），属任务「必要测试」范围；无 spec/contracts/组件实现改动。
- 受管清单：`sdd/flow` 无 `.manifests.toml` 且不在根 `[gate].dir_guard_roots` 列表内（非受管）；`Makefile` 位于仓库根（根清单仅管 `dir_guard_roots` 所列目录）；`.tao/tasks` 子目录已登记、`recursive=false` 不逐文件登记。`make check-manifests-guard` PASS（清单 10、受检目录 10、文件 82、sha256 全符）。
- 提交号（engineer 文件）：`afd8e792d8c2d2fe5fae312e14dbb2286f0ed106`。
- worktree/分支核对：分支 `m24-infra-025`，提交前 HEAD = `fa78f4c05`（与 master merge-base 一致，无需 rebase）；`.work`/`.dadao` 均为指向主工作树软链；运行期 `run.sh` 不入版本控制（无未跟踪文件）。

### 第 1 轮 reviewer 验收

- 重跑证据：仓库根执行运行期证据目录内的 `run.sh` → `PASS=31 FAIL=0`、`m24-infra-025 evidence: PASS`、rc=0（默认段 + 注入段）；主工作树执行同一脚本 → `refusing to run in the main worktree`、rc=2。
- 重跑自测：`python3 sdd/flow/check_install_tools.py --self-test` → `check-install-tools: --self-test PASS (0 unexpected outcome(s))`、rc=0；输出含 `inject-9 ... expected=red ... actual=2 failure(s) / 108 check(s)` 与 `restore-9 ... expected=green ... actual=0 failure(s) / 108 check(s)`。
- 共享根（只读未写）：`python3 sdd/flow/check_install_tools.py` → rc=1，`check-install-tools: FAIL (2/108)`，两项为 `llvm-lit --version ran lit: ... actual=<empty>` 与 `llvm-lit missing test path exits non-zero: ... actual=0`；共享 launcher md5 前后同为 `ca8ba1d896d90d863c6ae1c091f096f5`。
- 门控：`make check-knowledge-refs` rc=0（0 悬空）；`make check-dirs` rc=0；`make check-manifests-guard` rc=0（清单 10/受检目录 10/文件 82/sha256 36）；`make check-task-number-refs` rc=0；`make check-milestone-residue` rc=0。
- 基线红归因：`make check` rc=2（止于 `check-isa-coverage`，2 项）；`make -k check` rc=2，完整基线红 4 个门控，与运行期基线日志逐行核对：`check-isa-coverage` 2 项（tsv/md，路径归一后逐行相同）、`check-cfx-aliases` 行 96（DADAO-12:465 vs 464）、`check-run-artifacts` 3 个非法日志名（m24-llvm-004 会话）、`check-temp-dirs` 5 个其它任务陈旧目录（名称/体积相同，仅 mtime +0.1~0.2 h）。变更集不含 `toolchain/tools/llvm`、`sdd/data`、`sdd/spec`、`sdd/contracts`，上述红均非本任务引入。
- 独立注入（不同点位：生成 launcher 工件，非 engineer 的 Makefile/self-test 点位）：在隔离临时目录按 Makefile recipe 生成 launcher，直接跑 `--version` → `lit 23.1.3dev` rc=0、缺失路径 rc=2、失败套件 rc=1；`check_lit_launcher` 基线 `FAILURES=0 CHECKS=4` rc=0。`cp`+md5 备份后把生成 launcher 的 `main()` 改回 `main`：`--version` 静默 rc=0、失败套件 rc=0（假绿复现），`check_lit_launcher` → `FAILURES=2 CHECKS=4` rc=1（`--version ran lit` 空、缺失路径 rc=0）；`cp` 还原、md5 相等（注入前/还原后均 `caf4ba7ed6016f9854da30f4f16abdf9`），`check_lit_launcher` 回 `FAILURES=0` rc=0。注入 launcher md5 `ca8ba1d896d90d863c6ae1c091f096f5` 与共享根旧 launcher 相同，佐证共享根确为旧内容。
- 技术核对：`Makefile` 仅单行（`    main` → `    main()`），`git diff --check` rc=0；`sdd/flow/private_install.py` 的 `LIT_LAUNCHER` 已是 `main()`，全仓仅 Makefile 一处同类 launcher；`check_lit_launcher` 两项断言均可达 FAIL（注入后红），无恒真；self-test inject-9/restore-9 真实红→绿。
- 约束核验：变更集（未提交 ∪ `$BASE..HEAD`，BASE=`fa78f4c059b73ccd13325ac401dd257003ea1cbc`）= `Makefile` + `sdd/flow/check_install_tools.py` + 本任务书，与完成区一致；无 spec/contracts/组件实现改动、无版本号变更；复核前 `git status --porcelain -uall` 空，写入本记录后仅本任务书 modified（预期）；`Makefile`/`sdd/flow/check_install_tools.py` md5 与复核前快照一致（`3628e3648f2f6e5f20be9668b87ab032`/`3f845591ca2dd1013acb5856bdaaa878`）；提交号 `06488723b3062313083456549c2d3083251780b9`/`afd8e792d8c2d2fe5fae312e14dbb2286f0ed106` 均 `git cat-file -t` = commit；注释无任务号/日期/辩解型（`check-task-number-refs` rc=0）；受管清单 `check-manifests-guard` PASS。
- finding（文档级，不阻断）：完成区写「`make check` rc=2 为 4 项既有基线红」，实测裸 `make check` 在首个失败前置 `check-isa-coverage` 即止、只显示 2 项；完整 4 项需 `make -k check`。建议措辞改为「`make -k check` 4 项基线红」，不影响验收结论。
- 判决：**Accepted**。

### 交叉复核（architect /complete 步骤 2.5）

- 复核判决：**Accepted**，无阻断问题。
- 关键核验：提交号 `06488723b3062313083456549c2d3083251780b9`/`afd8e792d8c2d2fe5fae312e14dbb2286f0ed106` 均 `git cat-file -t` = commit；`git diff --name-only master...HEAD` = `Makefile` + `sdd/flow/check_install_tools.py` + 本任务书，无 spec/contracts/组件实现/版本号改动；`Makefile` 仅单行（`main`→`main()`）；独立重跑 `check_install_tools.py --self-test` rc=0（inject-9 红 2 项 → restore-9 绿）；完成区 5 行 ≤30；无运行期/宿主绝对路径；注释无任务号/日期/辩解型。
- doc finding 处置：完成区「`make check` rc=2 为 4 项既有基线红」已最小修正为「`make -k check` rc=2 为 4 项既有基线红」，不改既有事实/实现代码。
