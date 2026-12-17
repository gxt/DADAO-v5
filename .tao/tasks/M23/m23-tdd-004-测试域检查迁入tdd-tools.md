# m23-tdd-004: 测试域检查迁入 `tdd/tools/`

**模块**：tdd
**项目里程碑**：M23
**依赖**：无
**可并行分片**：否（改 `Makefile` 等共享文件，与 `m23-sdd-003`/`004` 串行）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

## 背景

`tools/` 顶层只余 `tools/infra/`，用户 2026-12-17 裁定按“被守护的资产”三分：测试域检查迁 `tdd/tools/`、规范/契约域检查迁 `sdd/tools/`、其余留在 `sdd/flow/`（后两件为 `m23-sdd-003`/`m23-sdd-004`）。本件只迁测试域 3 个检查脚本。

## 目标

1. `git mv` 迁 3 个脚本到 `tdd/tools/`：
   - `tools/infra/check_case_ledger.py` → `tdd/tools/check_case_ledger.py`
   - `tools/infra/check_test_reports.py` → `tdd/tools/check_test_reports.py`
   - `tools/infra/check_run_artifacts.py` → `tdd/tools/check_run_artifacts.py`
2. 更新自身相对定位与引用（`ROOT = parents[2]` 深度不变，`tdd/tools` 与 `tools/infra` 同为仓库根下两层；但脚本内自指路径如 `tools/infra/check_case_ledger.py` 的 Usage/生成物注释、`sys.path.insert(.../ "tools" / "infra")` 若指向共享库则保持指向 `tools/infra` 不变）。
3. 更新 `Makefile` 中 3 个目标的脚本路径（如 `check_case_ledger`、`check_test_reports`、`check_run_artifacts` 及 help/成员列表）、`tdd/tools/README.md`/`tdd/README.md` 等活文档、`.opencode`/`sdd/process`/`AGENTS.md`/`.tao/knowledge` 中出现在活文件里的旧路径（历史任务书/归档/ADR/补丁/changelog 豁免）。
4. 不改任何门控判据、阈值、脚本逻辑。
5. 注意 `tdd/tools/` 下已有 `check_test_artifacts.py`；迁移后名字无冲突。

## 验收标准（逐条贴真实 rc/输出）

1. `git diff -M --summary <BASE>` 显示 3 个脚本 rename（内容仅路径/自述改动）；`tools/infra/` 下 3 文件不存在。
2. 3 个脚本直接调用与 `--self-test`（有则跑）rc 不变；对应 `make` 目标 rc=0。
3. `make check` rc=0（环境红按基线错误集逐行 diff 证明）；`check-dirs`、`check-task-number-refs`、`check-knowledge-refs`、`check-run-artifacts`、`check-manifests-guard` rc=0。
4. 活文件旧路径 `tools/infra/check_case_ledger.py`、`check_test_reports.py`、`check_run_artifacts.py` 0 命中（豁免逐条登记、无通配）。
5. 注入：把 `Makefile` 一处目标脚本路径改回 `tools/infra/...` ⇒ 对应 `make` 目标 rc≠0；`cp`+md5 还原回绿。
6. 完成区 ≤30 行、不写运行期路径；证据脚本放运行期证据目录。

## 约束

- 只迁这 3 个脚本与其引用/文档；不动其它 `tools/infra` 文件与共享库；不改 `tdd/tools/` 既有脚本逻辑。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-tdd-004/`。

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
