# m24-infra-007: 删除过拟合门控（按用户 2026-12-12 裁定）

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-002`（tools/ 清理）、`m24-infra-003`（docs/sim 生成器清理）；两者合入后再派
**可并行分片**：否（Makefile 共享）
**预估**：2–3 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-12 裁定：除 `check_manifests_guard` 外，其余「针对某一行/某个条目数」的门控都可以删除。本任务删除以下 5 组，保留 `check_manifests_guard` 不动。

## 删除清单（逐项）

1. **`check_issues` 条目数锁**
   - 删除 `manifests/issues-counts.lock.toml` 与 `tools/infra/check_issues.py` 的计数基线逻辑（`--expect`/`counts_by_ledger`/`check_counts`/`--update` 中仅服务计数的部分）；**保留** ID 形状/唯一性/分册/`resolved_by`/`closed_in` 字段校验。
   - 删除 `docs/Process-07` 中「issue 计数基线按合并态重算」整段与相关 MUST；`docs/Process-04` 只保留 `check_issues.py` 形状校验的引用。
2. **`check_hmon_cfx_perm`**
   - 删除 `tools/testcases/arch/check_hmon_cfx_perm.py` 与 `Makefile` `_locked-check-inst-asm` 内的调用；不改 hmon 固件本身。
3. **`check_se_path_resolution` 的 20 行下限**
   - 只删 `len(shared) >= 20` 这一条阈值断言；保留四引擎路径解析探针与逐行一致性判据。
4. **`check-pte-writeback`**
   - 删除 `Makefile` 目标/帮助/`_locked-check` 成员，删除 `sim/tools/gem5/check_pte_writeback.py`；`sim/gem5/changelog.md` 作为历史审计保留不改。
5. **`check-wuming-cycles`**
   - 删除 `Makefile` 目标/帮助/相关 phony 列表；保留 `sim/tools/gem5/gen_wuming_cycles.py` 生成器本身与 `--check` 之外的生成能力。
   - 同步删除 `docs/gem5-minor-cycle-layering.md`、`docs/core-wuming-cycle-model.md` 中「门控」表述（改成「生成器」或删句）。
6. **`check-arch-self-test`**
   - 删除 `Makefile` 目标/帮助/`_locked-check` 成员；保留 `tools/testcases/arch/run_arch.py`（`check-arch`/`check-arch-smoke` 仍用）。
7. **不动** `check-manifests_guard`（`.manifests.toml` 文件清单门控保留）。

## 验收标准

1. `make check` rc=0（删除后 L1 自洽；若某删除导致别处悬空引用，逐项修）。
2. 目标已不存在：`make -n check-pte-writeback`、`make -n check-wuming-cycles`、`make -n check-arch-self-test` 均报 `No rule to make target`（或等价证明）。
3. 全仓 grep 这些目标/脚本名：Makefile、`docs/`、`tools/`、`sim/` 内只允许 `.tao/**`、`changelog.md`、历史归档残留；其余 0。
4. `check_issues.py` 形状校验仍 rc=0（构造一条坏 `closed` 缺 `closed_in` ⇒ FAIL，证明未削弱）；`check_se_path_resolution` 跑一次 PASS，`check-manifests_guard` 仍 PASS。
5. `make check` 内不再有被删目标；`GATE_LOCKED_TARGETS`/帮助文本同步。
6. 可达 FAIL：对保留的 `check_issues` 形状/`check-manifests_guard` 各做 1 次注入→FAIL→还原；证据脚本正例/反例、主工作树 rc=2。
7. 完成区 ≤30 行、无运行期路径。

## 约束

- 只改 `Makefile`、`tools/infra/check_issues.py`、`tools/testcases/arch/check_hmon_cfx_perm.py`（删除）、`tools/testcases/se/check_se_path_resolution.py`、`sim/tools/gem5/check_pte_writeback.py`（删除）、`docs/{Process-07,gem5-minor-cycle-layering,core-wuming-cycle-model}.md`、`manifests/issues-counts.lock.toml`（删除）、本任务书。
- 不改 spec/契约、组件补丁、测试向量；不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
