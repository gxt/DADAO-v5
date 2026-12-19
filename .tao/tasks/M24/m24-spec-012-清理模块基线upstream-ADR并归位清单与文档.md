# m24-spec-012: 清理模块基线/upstream ADR 并归位清单与文档

**模块**：spec
**项目里程碑**：M24
**依赖**：`m24-spec-011`（正在归档 5 份边界 ADR、更新 `.tao/archive/adr/README.md` 与 `MEMORY.md`；本任务须在其合入后执行/合并前 rebase）
**可并行分片**：否（共享 `.tao/adr/`、`.tao/archive/adr/README.md`、`.tao/knowledge/MEMORY.md`）
**预估**：1–2 h
**档位**：中改（≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-19 裁定：**已有 `.manifests.toml` 作为组件基线/上游身份唯一真源，不需要每个模块在 ADR 中再保留一份 baseline/upstream 文档**。现行部分 ADR 只是重复清单中的仓库/commit/浅克隆字段，且已产生漂移（例如 ADR-0006 仍写 LLVM 23.1.1/`6dfe1677…`，而 `toolchain/.manifests.toml` 已是 23.1.3/`0d261d1c…`；旧清单路径也已过时）。这些 ADR 不会参与 `fetch`/`apply-series`/`check-manifests-guard` 门控，保留会形成第二真源和过期文档。

用户同意把现有 baseline/upstream ADR 做一次清理：迁移其中非清单的独有决策到组件文档/知识记录后归档；今后不再按模块新立 baseline/upstream ADR，基线变更只改 `.manifests.toml` + 组件 `changelog.md`（或组件 README 说明）。

## 目标 / 范围

1. **审计 7 份候选 ADR**（均在 `.tao/adr/`）：`adr-0006-llvm-baseline.md`、`adr-0008-qemu-baseline.md`、`adr-0022-embench-upstream.md`、`adr-0023-picolibc-upstream.md`、`adr-0024-chipyard-baseline.md`、`adr-0033-ansibench-corpus.md`、`adr-0047-gem5-baseline.md`。
   - 逐份区分「清单已有（repository/commit/shallow/shallow_ref/patch_dir/patch_series/role/子模块快照等）」与「清单未承载的独有选择理由/范围边界」；
   - 独有内容迁入合适落点：组件 `README.md`/`changelog.md`、`.tao/knowledge/MEMORY.md`，或（仅必要时）在对应 `.manifests.toml` 注释中补一句；**不把 commit/仓库等基线值重复抄到文档**（唯一真源仍是清单）；
   - 重点检查：ADR-0006/0008 旧基线与浅镜像边界（现清单/组件 README 已说明的无需重复）；ADR-0023 的 `1.8.12` vs `main`/`1.8.12-1` 选版理由（能留组件 README 或 MEMORY 的简短理由即可）；ADR-0024 的 lite 子模块策略与 Chipyard 工具链隔离 `D3/D4`（迁移到 `hdl/chipyard/README.md` 或 `MEMORY.md`，若已有则核对）；ADR-0033 的 ansibench「仅计时/冒烟、不作正确性 oracle；仅 CoreMark CRC 为唯一自校验」边界（迁移到 `tdd` 组件/测试文档或 `MEMORY.md`）；ADR-0047 的 gem5 角色（清单 `role` 已部分承载，独有内容归位后归档）。
   - 每份迁移后在任务书/自审记录列出「迁到哪里/为何无需迁」。
2. **归档**上述 7 份 ADR 到 `.tao/archive/adr/`（正文不改，仅移动；`git mv` 或等价）；更新 `.tao/archive/adr/README.md`：
   - 预期从 `m24-spec-011` 后的计数（41 归档 + 30 保留）变为 **48 归档 + 23 保留**（以现场实际为准，双向核对文件集合）；
   - 在已归档表逐项加入 7 份，判据/理由写明「基线/上游由 `.manifests.toml` 锁定（唯一真源），原 ADR 为重复记录/已漂移，独有内容已迁至组件文档/知识记录」；保留表删除对应 7 行；更新标题计数与说明（若需扩展归档判据表述，最小补充「清单/组件文档已承载」口径，不弱化既有 A/B 判据）。
3. **清理指针与规则**：
   - 全仓 grep 这 7 个 ADR 的引用：活文档（`*README.md`、`MEMORY.md`、任务书/流程/契约等非历史正文）若以它们作为「活跃决策依据」则改指清单/迁移落点；归档文件与历史 changelog/归档正文不改；确保 `check_knowledge_refs`/`check_archive` 解析正常；
   - `.tao/knowledge/MEMORY.md` 补充/核对：组件基线与上游身份以 `.manifests.toml` 为唯一真源，不按模块另立 baseline/upstream ADR；组件基线变更只改清单 + 组件 changelog；
   - 若合适，在 `AGENTS.md` ADR 政策段补一条最小规则（不超过 1–2 行）：组件基线与上游锁定以 `.manifests.toml` 为唯一真源，不再按模块单立 baseline/upstream ADR（若改动 AGENTS，须保持与现有 ADR 政策一致，不扩范围）。
   - 保持 `ADR-0005`（组件锁多源 schema/选源规则）、`ADR-0002`、`ADR-0016`、`ADR-0027` 等非 baseline/upstream 政策类 ADR 不动。
4. **清理 `m24-spec-011` 移交的非阻断残留**（不阻断该任务，但随本次归档/规范同步一并收口）：
   - **F-A（旧 ADR 直链）**：将活跃文档中的 `.tao/adr/adr-0004-test-machine.md` 等已归档 ADR 直链改为归档路径或稳定 `ADR-NNNN` 引用（按门控可解析口径）；至少包括 `sdd/contracts/contract-see.md`、`sdd/contracts/contract-elf.md`、`sdd/contracts/contract-linux-boot.md`、`sdd/process/Process-03-ADR编写规范.md`、`tdd/inst/README.md`、`tdd/inst/schema.md`、`tdd/tools/arch/min_rom_probe_042t.py`；全仓 grep 上述 5 份已归档 ADR 及其他已归档 ADR 的直链，只改活跃文档（历史 `.tao/archive/**`/changelog 不改）；同步检查相关契约来源头/版本不变。
   - **F-B（`-multiple-to-single` 旧状态）**：更新 `sdd/contracts/contract-asm.md` §8/§11 的「尚未实现/未实现」表述为与 `sdd/spec/Toolchain-02-工具链约定.md` 一致的现行状态（已实现、默认关闭、四条拒绝规则、补丁/lit 指针；版本号保持不变，按需在变更记录记内容改）；`Toolchain-01` §8 若仍有旧状态句，仅记入任务书「待裁定/遗留」不越权改 spec（需用户另行授权改册）。
5. **验证与证据**：
   - 运行期证据脚本置于运行期证据目录内 `run.sh`：默认段核 7 份归档 blob 与迁移前一致、`README` 索引 48/23 双向一致、独有内容落点存在、受影响门控（`check_archive`、`check_knowledge_refs`、`check_manifests_guard`、`check_dirs`、`check_task_number_refs --check`、`check_milestone_residue --check`、`make check` L1）全 PASS、变更集口径、主工作树拒绝 rc=2；注入段 ≥2 路（如临时删除/改坏归档索引或迁移落点段落→FAIL→`cp`+md5 还原→回绿；禁 `git checkout/restore/stash`）。
   - 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；只改任务书、ADR/归档索引、组件 README/changelog、MEMORY/AGENTS（必要）、清单注释（仅必要）、运行期证据；不改代码/补丁/spec/contracts/版本号/组件 pin；不 commit/push（提交权归 architect）。

## 验收标准

1. 7 份 baseline/upstream ADR 均已归档、正文 blob 逐字节不变；归档/保留集合与 README 索引双向一致（预期 48/23，以现场计数为准）；`MEMORY.md`/组件文档承接全部独有决策，无活跃指针悬空。
2. 不重复抄录 `.manifests.toml` 已有基线值；未改动组件 pin/源码/测试/spec/contracts/版本号。
3. `make check`（L1）与相关知识/归档/清单门控全绿；证据脚本默认+注入（≥2 路）可达 FAIL→还原回绿、主工作树拒绝 rc=2；完成区/自审格式合规。

## 约束

- 允许改：本任务书、`.tao/adr/`（7 份移出）、`.tao/archive/adr/`（7 份移入 + `README.md`）、`.tao/knowledge/MEMORY.md`、`AGENTS.md`（仅必要最小规则）、相关组件 `README.md`/`changelog.md`、对应 `.manifests.toml` 注释（仅必要，不改 pin/结构）、`sdd/contracts/contract-{see,elf,linux-boot,asm}.md`（仅 F-A/F-B 链接/状态同步，不改语义/版本）、`sdd/process/Process-03-ADR编写规范.md`、`tdd/inst/{README,schema}.md`、`tdd/tools/arch/min_rom_probe_042t.py`（仅 F-A 链接）、运行期证据目录。
- 不合并/不 push/不物理硬件操作；临时目录按 `AGENTS.md §8`；日志命名按 `AGENTS.md`；勿用 `git add -A` 或 `git checkout/restore/stash` 还原。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
