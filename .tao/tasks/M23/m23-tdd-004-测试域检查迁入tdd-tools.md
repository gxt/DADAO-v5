# m23-tdd-004: 测试域检查迁入 `tdd/tools/`

**模块**：tdd
**项目里程碑**：M23
**依赖**：无
**可并行分片**：否（改 `Makefile` 等共享文件，与 `m23-sdd-003`/`004` 串行）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证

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

**测试结果**：全部通过；验收脚本（运行期证据目录内的 `run.sh`）27/27 PASS，`make check` rc=0（无基线红）；3 脚本直接调用与 `--self-test` 全 rc=0；`make check-run-artifacts`/`check-test-reports`/`check-case-ledger` 全 rc=0；`check-dirs`/`check-task-number-refs`/`check-knowledge-refs`/`check-manifests-guard` 全 rc=0；`check_case_ledger.py --write` 重生成 md5 幂等（仅表头 2 行改路径）。
**修改文件**：`Makefile`；`sdd/process/Process-07-门控分层规范.md`；`sdd/process/Process-08-测试运行产物与日志组织规范.md`；`tdd/case-ledger.tsv`；`tools/infra/check_case_ledger.py`→`tdd/tools/check_case_ledger.py`；`tools/infra/check_test_reports.py`→`tdd/tools/check_test_reports.py`；`tools/infra/check_run_artifacts.py`→`tdd/tools/check_run_artifacts.py`；`tools/infra/remote.py`（消费方 import 路径）；`.tao/tasks/M24/m24-testcases-001-rd0源用例补齐.md`、`m24-testcases-002-04册D位rd0补齐.md`、`m24-testcases-003-08册D位rd0补齐.md`、`m24-testcases-004-09-10册D位rd0补齐.md`、`m24-testcases-005-FP转换与rd2rf的rd0源.md`、`m24-testcases-006-cs的rd0源补齐.md`、`m24-testcases-009-shl.o左移63全1用例.md`、`m24-testcases-010-修正shr.uo注释两处错误.md`（8 份待派任务书字面路径机械替换，越界披露）。
**验收结果**：`git diff -M --summary <BASE>` = 3 rename（96%/100%/100%），旧 3 文件不存在；3 脚本行数不变（272/253/696），Process-07 行号锚点仍有效；活文件旧路径 0 命中（`git grep` rc=1，豁免仅 `.tao/archive/**` 与本任务书，逐条见证据脚本输出）；`.tao/tasks/M24/` 旧路径 16→0 命中（`git grep` rc=1）；`check-knowledge-refs`/`check-task-number-refs`/`check-milestones-fresh`/`make check` 全 rc=0；注入 `Makefile` 改回 `tools/infra/check_case_ledger.py` ⇒ `make check-case-ledger` rc=2 红，`cp`+md5（`e2d812c511e9b0fc2173bbab2df8c44e`）还原后 rc=0 绿；`tools/infra/remote.py --help` rc=0。
**新发现/坑**：待派任务书路径须随迁，不做历史豁免口径（M24 待派 8 份已机械替换）；`tools/infra/remote.py` 以 `sys.path` 从旧目录 `from check_run_artifacts import TASK_ID`，迁脚本须同批改指向 `tdd/tools`（已改为 `REPO_ROOT / "tdd" / "tools"`）；`tdd/case-ledger.tsv` 表头含脚本自指路径，改 `HEADER` 须同批 `--write` 重生成（本次仅表头 2 行变化）；`tdd/.manifests.toml` 仅登记 `ee-tiny` 子树，迁入 `tdd/tools/` 不需改清单。
**遗留问题**：无。

## 审阅记录

#### 第 1 轮 engineer 自审

审查范围：逐行核对 8 个改动文件（3 rename + Makefile + 2 份 Process 文档 + case-ledger.tsv + remote.py）；核对 `ROOT = parents[2]` 深度、共享库 import 指向 `tools/infra` 保留、无逻辑/判据/阈值改动、无新增注释与任务号、未越界（仅 remote.py 为 import 引用必需更新并已披露）。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| remote.py 从旧目录 import `check_run_artifacts` 将断链 | ✅已修 | `sys.path.insert` 指向仓库根 `tdd/tools` | `remote.py --help` rc=0；模块导入冒烟 rc=0 |
| 改 `HEADER` 自指路径会使入库清单漂移 | ✅已修 | 同步 `HEADER` 与提示文案并 `--write` 重生成 | 清单 diff 仅表头 2 行；重跑 `--write` md5 幂等；`check-case-ledger` rc=0 |
| Process-07 行号锚点是否位移 | ✅已核对 | 未改脚本逻辑行；行数 272/253/696 不变 | `wc -l` 与 BASE 一致 |
| 旧路径残留与历史豁免边界 | ✅已核对 | 仅改活文件；历史任务/归档未动 | 活文件 0 命中（rc=1）；豁免清单逐条输出 |

判决：无未修 finding，状态置 `待验收`。

#### 第 2 轮 engineer 自审（架构师审计返工）

架构师审计指出：`.tao/tasks/M24/` 下 8 个待派任务书仍引用旧脚本字面路径，不该按 `.tao/tasks/**` 通配豁免。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| M24 待派 8 份任务书旧路径 16 处残留 | ✅已修 | 逐文件机械替换为 `tdd/tools/check_case_ledger.py`（不改语义/状态/其它路径） | `git grep` M24 旧路径 16→0（rc=1），新路径计数 16 |
| 证据脚本豁免过宽（整目录 `.tao/tasks/**`） | ✅已修 | 排除面收窄到 `.tao/archive/**` + 本任务书，新增 M24 0 命中断言 | 重跑 `run.sh` 全 PASS |
| `check-milestones-fresh` 等 L1 回归 | ✅已核对 | 仅任务书文本替换 | `check-knowledge-refs`/`check-task-number-refs`/`check-milestones-fresh`/`make check` rc=0 |

判决：无未修 finding，状态保持 `待验收`。

#### 第 1 轮 reviewer 验收

**变更集**：`git diff -M --summary e032efaa3` = 17 项（3 rename + 14 M），与完成区「修改文件」逐项一致。3 脚本 rename（96%/100%/100%），旧位置 `tools/infra/` 下 3 文件不存在（ls rc=2）；行数 272/253/696 与 BASE 一致。`check_case_ledger.py` 仅 6 行注释/路径改动（3 Usage + 2 HEADER + 1 fix-hint），逻辑不变；另 2 脚本 0 行改动。`tdd/case-ledger.tsv` 仅表头 2 行改路径。`tools/infra/remote.py` 一行 `sys.path.insert` 改指 `tdd/tools`（import 必需，已披露）。`Makefile` 3 目标路径替换，旧路径 0 命中。`Process-07/08` 仅路径替换，行号锚点（6-25/299-347/44-47/13-27/137-165）内容仍有效。8 份 M24 任务书 16 处纯路径替换（16 删 16 增，无其它改动）。

**重跑记录**（全部 rc=0）：
- `python3 tdd/tools/check_case_ledger.py` rc=0；`--self-test` rc=0（5/5 PASS）
- `python3 tdd/tools/check_test_reports.py` rc=0；`--self-test` rc=0（6/6 PASS）
- `python3 tdd/tools/check_run_artifacts.py` rc=0；`--self-test` rc=0（11/11 PASS）
- `make check-case-ledger` rc=0；`make check-test-reports` rc=0；`make check-run-artifacts` rc=0
- `make check-dirs` rc=0；`check-task-number-refs` rc=0；`make check-knowledge-refs` rc=0；`make check-manifests-guard` rc=0
- `make check` rc=0（repository checks L1 PASS）
- `python3 tools/infra/remote.py --help` rc=0
- 证据脚本 `run.sh` rc=0（27/27 PASS）

**独立注入**：`Makefile` 第 2325 行 `tdd/tools/check_case_ledger.py` → `tools/infra/check_case_ledger.py` ⇒ `make check-case-ledger` rc=2 红；`cp` 还原 md5 `e2d812c511e9b0fc2173bbab2df8c44e` 一致 ⇒ `make check-case-ledger` rc=0 绿。

**旧路径判据**：`.tao/tasks/M24/` 旧字面 0 命中（grep rc=1）、`tdd/tools/check_case_ledger.py` 16 处；全仓活文件旧路径 0 命中（豁免仅 `.tao/archive/**` + 本任务书，逐条无通配）。

**约束核验**：只迁 3 脚本与引用/文档 ✓；不动其它 `tools/infra` 文件与共享库 ✓；不改 `tdd/tools/` 既有脚本逻辑 ✓；不改门控判据/阈值/脚本逻辑 ✓；不 commit/不 push ✓；完成区 ≤30 行、不写运行期路径 ✓；证据脚本放运行期证据目录 ✓。

**判决**：Accepted

#### 提交审计（architect）

**档位**：`WIP:`（任务「待验收」，reviewer 未验收）。
**文件集对账**：显式暂存 17 项（3 rename + `Makefile` + `Process-07/08` + `tdd/case-ledger.tsv` + `remote.py` + 8 份 M24 任务书 + 本任务书），与完成区「修改文件」逐项一致；无未跟踪、无漏/多/越界（8 份 M24 为已披露的路径机械替换、`remote.py` 为已披露 import 必需改动）。
**重点核**：8 份 M24 任务书 16 删 16 增，仅 `tools/infra/check_case_ledger.py`→`tdd/tools/check_case_ledger.py` 字面替换；`.tao/tasks/M24/` 旧路径 0 命中、新路径 16 处；3 脚本行数 272/253/696 不变；Process-07/08 行号锚点仍有效。
**抽核 rc**：`make check` rc=0；3 脚本 `--self-test` PASS；`check-dirs`/`check-task-number-refs`/`check-knowledge-refs`/`check-manifests-guard`/`check-milestones-fresh` rc=0；注入 `make check-case-ledger` 红→`cp`+md5 还原绿。
**结论**：一致，提交 `WIP: m23-tdd-004 测试域检查迁入 tdd/tools`。
