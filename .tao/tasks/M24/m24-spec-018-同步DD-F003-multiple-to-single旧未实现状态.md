# m24-spec-018: 同步 DD-F003 的 -multiple-to-single 旧「尚未实现」状态

**模块**：spec
**项目里程碑**：M24
**依赖**：`m24-spec-017`（Toolchain-01 §8 改册）与 `m24-spec-014/015`（旧口径同步）发现的 DDLN 残留
**可并行分片**：否（单文档）
**预估**：15 min
**档位**：小改（≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

`m24-spec-017` reviewer 审查时发现 `docs/DDLN/F-编译工具/DD-F003-编译工具--汇编器与MC层.md` 第 140 行仍写 `-multiple-to-single`「本项目的这一选项尚未实现，属已知缺口」。实际 LLVM 补丁已实现该选项（默认关闭、启用时四条拒绝规则；`sdd/spec/Toolchain-02-工具链约定.md §4.2` 与 `sdd/contracts/contract-asm.md §8/§11` 为现行口径，`m24-spec-014` 已同步）。按用户 2026-12-20 规则「若发现新问题，立任务修复」，立此最小同步任务。

## 目标 / 范围

1. 修改 `docs/DDLN/F-编译工具/DD-F003-编译工具--汇编器与MC层.md` 第 7 节「当前状态」行（及同节如有明显旧口径残留）：改为现行事实——已实现 `llvm-mc -multiple-to-single` 选项、默认关闭、启用时展开为同助记符单寄存器指令并遵守四条拒绝规则（`rb0` 基址/偏移寄存器 `rd0`/偏移寄存器落在被访问寄存器区间内/`ldm.*` 基址落在写入目的寄存器区间内），指向 `sdd/spec/Toolchain-02-工具链约定.md §4.2` / `sdd/contracts/contract-asm.md §8`；不新增任务号/日期等装饰（DDLN 为对外讲义，保持原有风格；可保留「为什么需要」语义）。
2. 验证与证据：grep 该文档无旧「尚未实现/已知缺口」（针对该选项）；运行期证据目录 `run.sh` 默认+注入（回退旧句→文本断言/检查 FAIL→`cp`+md5 还原回绿；主树拒绝 rc=2、变更集口径）；门控 `check_knowledge_refs`/`check_manifests_guard`（如 docs 受管则核清单）/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check` L1 rc=0；完成区≤30行、无运行期/宿主路径；第 1 轮自审写任务书、`**状态**` 改 `待验收`；不 commit/push；仅改任务书 + 该 DD-F003 文档（若发现其它同文件残留须最小同步并披露）；不跑长跑/板测/构建/硬件；临时目录与日志命名按 `AGENTS.md §8`；勿用 `git add -A`/`git checkout/restore/stash`/裸 `flock`。

## 验收标准

1. DD-F003 该选项状态与 `Toolchain-02 §4.2`/`contract-asm §8/§11` 一致、无「尚未实现」旧口径、无装饰违规；文档风格/其他节未破坏。
2. 证据默认+注入（FAIL→还原回绿）、门控/L1 合规、变更集仅允许文件、完成区/自审合规。

## 约束

- 允许改：本任务书、`docs/DDLN/F-编译工具/DD-F003-编译工具--汇编器与MC层.md`、运行期证据/日志（不入库）。
- 不 commit/push/merge；不改 spec/contracts/代码/补丁/版本/清单（除非该 docs 目录受管且确需同步清单，须如实说明）；不跑长跑/板测/硬件；临时目录按 `AGENTS.md §8`；日志命名规则。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
