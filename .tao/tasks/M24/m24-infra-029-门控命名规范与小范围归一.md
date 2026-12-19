# m24-infra-029: 门控命名规范与小范围归一

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-028`（同改 `Makefile`，串行）
**可并行分片**：否（Makefile/命名规范单写者）
**预估**：1 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-19 指出门控目标/脚本命名混乱，选择「先定规范 + 小范围归一」：
- `Makefile` 有 80 个 `check-*` 目标，但 L1 `_locked-check` 依赖里尚有三个非 `check-` 前缀：`manifest-check`（词序反）、`validate-vectors`、`validate-encoding`；`test-*` 与 `check-*` 两类执行型目标边界不清。
- `check_*.py` 脚本分布在 `sdd/tools`、`sdd/flow`、`sim/tools`、`tdd/tools`、`hdl/tools`、`kernel/tests`、`toolchain/tools` 等，缺「跨组件门控放哪」的明文规则；`process-07` 只登记层次不定义命名/落点。
- 无机械门控防止新目标再用 `validate-*`/`*-check` 或 L1 混入非 `check-*`。

## 目标 / 范围

1. 在 `sdd/process/Process-07-门控分层规范.md` 增加「门控与测试目标命名 / 脚本落点规范」小节（并在需要处更新该文档中的旧名引用）：
   - `check-*`：门控/验证入口（静态一致性、执行收口或观测报告谓词），可单独 `make`，有明确退出码判据；**L1 `_locked-check` 依赖必须全部为 `check-*`**；新建门控一律 `check-<对象>`。
   - `test-*`：测试驱动/执行套件（供 check-* / L2 / L3 聚合调用或手动调试），**不是独立门控名、不得进入 L1 `_locked-check`**；现役白名单 `test-codegen`、`test-elf`、`test-m6`、`test-picolibc-smoke`、`test-repro`；新增正式门控用 `check-*`，新增纯测试驱动须显式更新白名单与文档。
   - 禁止门控名：`validate-*`、`<对象>-check`（如 `manifest-check`）；旧名只允许列为兼容 alias（转发到新 `check-*` 并 stderr 提示 deprecated），不得再作为依赖使用。
   - 脚本落点：跨组件/通用静态门控 → `sdd/tools/check_*.py`；仓库/流程/清单/目录/新鲜度/运行产物门控 → `sdd/flow/check_*.py`；组件专用探针/测试驱动可留在组件目录（`sim/tools`、`tdd/tools`、`hdl/tools`、`kernel/tests`、`toolchain/tools` 等）；跨组件门控（如 syscall ABI 检查）应放 `sdd/tools`。新门控须在 Process-07 表登记层次/脚本实际路径，归属 L1 则同时入 `_locked-check`。
2. 小范围归一（`Makefile`）：
   - `manifest-check` → `check-manifest`（`sdd/flow/manifest_check.py` 不变），更新所有内部依赖（`fetch`/`fetch-refs`/`apply-series`/`_locked-build-*`/`_locked-check` 等）、`.PHONY`、help 文本；保留 `manifest-check` 为兼容 alias（转发到 `check-manifest`，stderr 打印 deprecated 提示）；
   - `validate-vectors` → `check-vectors`（脚本 `tdd/tools/validate_vectors.py` 不变，路径不搬），更新 `.PHONY`/help/`_locked-check`；保留 `validate-vectors` alias；
   - `validate-encoding` → `check-encoding`（脚本 `sdd/tools/validate_encoding.py` 不变），更新 `.PHONY`/help/`_locked-check`；保留 `validate-encoding` alias。
   - 其余 `test-*` 白名单与既有 `check-*` 目标名不改；不大规模搬家、不改 ADR/归档/已合并任务书/组件补丁内历史文本（旧 alias 仍可用）。
3. 新增 L1 机械门控 `check-gate-naming`：
   - 脚本 `sdd/flow/check_gate_naming.py`，在 Makefile 增 `check-gate-naming:` 目标并加入 `_locked-check`、`.PHONY`、help；在 Process-07 gate 表新增对应 L1 行（源路径指向脚本）。
   - 断言（全部基于现场解析 Makefile，非写死清单）：① `_locked-check` 依赖非空、无重复、全部匹配 `check-*`；② Makefile 顶层目标不得出现 `validate-*` 或 `*-check`（仅 `LEGACY_ALIASES` 三项白名单）；③ 顶层 `test-*` 目标集合 ⊆ 现役白名单；④ 三个 legacy alias 存在、不在 L1 依赖中，且对应 canonical `check-*` 目标存在。
   - `--self-test`：内置 fixture good + 反例注入（L1 出现 `validate-foo`/重复项、顶层新增 `test-foo`/`validate-foo`/`foo-check`、legacy alias 缺失或进入 L1）各自可达 FAIL，good 回绿。
4. 证据脚本落运行期证据目录内 `run.sh`：默认段校验新目标/alias/旧名告警/门控自测/`make check`；注入段（改动 Makefile 或 fixture：如把 `check-vectors` 依赖改成 `validate-vectors`、新增 `test-foo`、删 alias）→ `check-gate-naming` 红 → `cp`+md5 还原 → 回绿；主工作树拒绝 rc=2；变更集口径。
5. 门控：`make check-gate-naming`、`make check-manifest`/`make manifest-check`、`make check-vectors`/`make validate-vectors`、`make check-encoding`/`make validate-encoding`、`make check-knowledge-refs`/`check-dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check-index-blobs`/`check-test-reports`/`make check`（既有基线红逐行归因）；完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释遵循 `AGENTS.md §9`。

## 验收标准

1. Process-07 明文规定 `check-*`/`test-*` 命名、禁止项、alias 与脚本落点规则；规范可机械执行。
2. 三个 L1 例外更名完成且旧名 alias 可用（stderr 提示 deprecated）、内部依赖全用新名；其余目标不改名。
3. `check-gate-naming` 进 L1，`--self-test` 与证据注入可达 FAIL、还原回绿；`make check` 通过或既有基线红逐行归因。
4. 证据脚本默认+注入 rc=0、主工作树拒绝 rc=2、变更集仅声明文件；完成区/审阅记录格式合规。

## 约束

- 允许改：`Makefile`、`sdd/flow/check_gate_naming.py`（新增）、`sdd/process/Process-07-门控分层规范.md`、本任务书；不改 spec/contracts/组件补丁/版本号；不改 ADR/归档/已合并任务书/历史文档；不 commit/push；不搬家/不改名其它脚本与目标；不升版本号。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
