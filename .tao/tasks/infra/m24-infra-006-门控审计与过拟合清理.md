# m24-infra-006: 门控审计与过拟合清理（retirement / 行锚 / 条目数）

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-001`
**可并行分片**：否
**预估**：2–3 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-12：排查「针对某一行代码或某个条目数专门加的门控」，该删的删，不确定的交用户裁定。已先期定位到 `kernel/tests/unit/linux/check_k5.py`/`check_k6.py` 的 §4a retirement 锚点：它们断言 `docs/Process-07` 某行含特定任务号与旧/新文案，属文档行锚 + 一次性迁移表，已随阶段完成失去判据价值，且会随文档改动误红。

## 目标 / 范围

1. **审计**：遍历 L1/L2 门控（Makefile `_locked-check*` + `tools/**/check_*.py` + `kernel/tests/unit/linux/check_*.py`），按下列三类产出清单（写进本任务书「审计结论」）：
   - A 结构性/通用判据（保留）：集合双向、现场派生、schema/形状、fail-closed；
   - B 明确过拟合（本次删除）：文档行/标题锚、一次性 retirement 表、绑定单一任务号或单一历史文案的断言；
   - C 不确定（交用户裁定，不删）：条目数锁、单行权限/顺序锚、任意数量下限等。
2. **删除 B 类（本任务确定项）**：
   - `check_k5.py`：§4a.2 文档锚（`"4a.2" in doc and "m14-linux-029" in doc`）及随后对 `RETIREMENTS` 的文档行覆盖断言；删除 `RETIREMENTS` 表与相关 helper（若仅服务该断言）。
   - `check_k6.py`：§4a.3/§4a.4 文档锚、`RETIREMENTS`/`AUDIT` 的文档行覆盖断言；删除仅服务这些断言的表/helper。
   - 保留 K5/K6 的运行判据（启动、退出码、无 panic、配置 pin 等）；**不得**削弱功能门控。
3. **C 类清单**（不删，报告给用户）：至少含 `check_issues` 计数锁（`manifests/issues-counts.lock.toml`）、`check_hmon_cfx_perm`（单条权限宏 + 顺序）、`check_se_path_resolution` 的 `len(shared) >= 20` 下限、`check_ptewriteback`/`check_wuming-cycles`（若为单特性）、`check_arch_self_test` 的 `expected.yaml`、`check_manifests_guard` 文件清单；逐条写「它锁什么、为什么可能过拟合、删除/保留的代价」。
4. 不改 `tools/` 下门控脚本（由 `m24-infra-002` 在跑）；本任务只动 `kernel/tests/unit/linux/` 两个文件与本任务书。

## 验收标准

1. `git diff` 仅 `check_k5.py`、`check_k6.py`、本任务书；删除的断言/表可逐条指认，功能判据未动。
2. `python3 -m py_compile kernel/tests/unit/linux/check_k5.py kernel/tests/unit/linux/check_k6.py` rc=0。
3. 能实跑的门控实跑并贴 rc：`check_k5/k6` 若需要运行期日志则给 setup 错误说明；至少 `--selfcheck`/`--self-test`（若有）与 `make check` rc=0。
4. 反证：临时把一条保留的功能断言改错 ⇒ 对应 gate 红（若可运行）；`cp`+md5 还原后回绿。
5. 审计清单 A/B/C 三类齐全，B 类每条有「删了什么/为何」；C 类含代价。
6. 证据脚本正例/反例、主工作树 rc=2；完成区 ≤30 行、无运行期路径。

## 约束

- 只改 `kernel/tests/unit/linux/check_k5.py`、`check_k6.py`、本任务书；不碰 `tools/`、`tests/`、spec/契约、其它内核脚本。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
