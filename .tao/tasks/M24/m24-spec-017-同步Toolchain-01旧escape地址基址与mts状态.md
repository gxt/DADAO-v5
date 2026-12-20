# m24-spec-017: 同步 Toolchain-01 旧 escape 地址基址与 -multiple-to-single 状态

**模块**：spec
**项目里程碑**：M24
**依赖**：用户 2026-12-20 裁定授权改册（Toolchain-01 §3.1/§8）；`m24-spec-014/015` 已同步契约与文档
**可并行分片**：否（共享 `sdd/spec/Toolchain-01-汇编语言.md`/`contract-asm.md`）
**预估**：30 min
**档位**：小改（≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-20 对 `m24-spec-014/015` 留下的两处待裁定授权改册：

- `sdd/spec/Toolchain-01-汇编语言.md §3.1` 仍把 `异常现场基址 ::= "excp_cause_ip"` 列为地址表达式基址（注「仅 escape 使用」），但现 §2.4/§5 已规定 `escape cfxHA` **只有一个操作数**、`imms18` 必为 0（SBZ，非 0 ⇒ ILLI）、无地址表达式/偏移；§附录 0.5.4-rc 仍有旧 `escape imms20∈{0,4,8}/cg9 帧选择` 条目。
- `§8` 仍写 `-multiple-to-single`「v5 汇编器尚未实现（`Unknown command line argument`）」，但现行 LLVM 补丁已实现且默认关闭、启用时四条拒绝规则（`Toolchain-02 §4.2`、`contract-asm §8/§11` 已同步）。
- 同步面：`sdd/contracts/contract-asm.md §3.1` 仍列 `异常现场基址 ::= "excp_cause_ip"` 及「仅 escape 使用」注（因该段以前对齐未改的 spec §3.1）；`docs`/`.tao/knowledge/MEMORY.md` 等非 spec 旧口径已由 `m24-spec-015` 处理（核对无新残留即可）。

## 目标 / 范围

1. 修改 `sdd/spec/Toolchain-01-汇编语言.md`（用户授权改册；**版本号保持 0.5.4-rc 不升号**，在 0.5.4-rc 未发布变更记录内记录内容订正）
   - §3.1：删除地址表达式的 `异常现场基址 ::= "excp_cause_ip"` 产生式与基址枚举中的该项，`基址 ::= rb寄存器`；保留/必要时补一句 `escape` 不使用地址表达式（与 §2.4/§5 一致）。
   - §8：把 `-multiple-to-single` 状态改为现行口径——已实现（`llvm-mc` 选项）、**默认关闭**、启用时把多寄存器指令展开为同助记符单寄存器指令并遵守四条拒绝规则（`rb0` 基址/偏移寄存器 `rd0`/偏移寄存器落在被访问寄存器区间内/`ldm.*` 基址落在写入目的区间内），与 `Toolchain-02 §4.2` 对齐；保留「转换过程保持助记符不变」语义。
   - 附录 `0.5.4-rc`：订正旧 `escape imms20∈{0,4,8}/cg9 帧选择` 条目为现行 `escape cfxHA`（单操作数、`imms18=0` SBZ、非 0 ⇒ ILLI、出口意图取 `cg5 rc0–rc3`，与 §5/`DADAO-12 §5.1` 一致），并追加本次 §3.1/§8 内容订正记录（不写任务号/日期/ADR 装饰，按该册既有体例）。
2. 同步 `sdd/contracts/contract-asm.md §3.1`（最小同步、**版本号保持 0.5.3 不升号**，在文末变更记录追加内容说明）：删除 `异常现场基址` 产生式/条目与旧注记，注明 `escape` 不使用地址表达式（[Toolchain-01 §3.1] 指针保留）；核对 `contract-asm §8/§11` 已为现行 `-multiple-to-single` 状态无需改，其余契约/spec 无旧 escape 地址基址残留（可 grep `excp_cause_ip`/`multiple-to-single`）。
3. 验证与证据：grep/脚本证明改后 `sdd/spec/Toolchain-01` §3.1/附录无旧 `excp_cause_ip` 地址基址与旧 `imms20∈{0,4,8}`/cg9 帧选择口径、§8 无「尚未实现」且含默认关闭+四条拒绝；`sdd/contracts/contract-asm` §3.1 无旧基址且与 spec 一致；`python3 sdd/tools/check_spec_refs.py`（或对应 spec/contract 门控，以实际脚本名核对）、`check_asm_prose.py`/`check_asm_list_consistency.py`/`check_asm_list_drift.py`、`check_knowledge_refs`、`check_milestones_fresh`、`check_task_number_refs --check`、`make check`（L1）真实 rc=0；独立注入 ≥1 路（如回退 §8 为旧「尚未实现」或回填 §3.1 旧基址→检查脚本/断言 FAIL→`cp`+md5 还原回绿）；运行期证据目录内 `run.sh` 默认+注入、主树拒绝 rc=2、变更集口径；完成区≤30行、无运行期/宿主路径（运行期细节留日志）；第 1 轮自审写任务书、`**状态**` 改 `待验收`；不 commit/push；不改代码/补丁/版本号/清单/其它 spec/contracts；不改 `sdd/data`；临时目录/日志命名按 `AGENTS.md §8`；勿用 `git add -A`/`git checkout/restore/stash`/裸 `flock`。

## 验收标准

1. Toolchain-01 §3.1/§8/0.5.4-rc 与 `contract-asm §3.1` 旧口径清零并与现行 `Toolchain-01 §5`/`Toolchain-02 §4.2`/`contract-asm §8/§11`/`DADAO-12 §5.1` 一致；版本号未升。
2. 检查/门控全绿、注入可达 FAIL→还原回绿、证据与完成区/自审合规、变更集仅允许文件、无越界。

## 约束

- 允许改：本任务书、`sdd/spec/Toolchain-01-汇编语言.md`、`sdd/contracts/contract-asm.md`、运行期证据/日志（不入库）。
- 不 commit/push/merge；不改其它 spec/contracts/版本；不跑长跑/板测/构建/硬件操作；临时目录按 `AGENTS.md §8`；日志命名规则。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
