# m24-llvm-009: 修复聚合返回的填充/位域/联合体 ABI 分类

**模块**：llvm
**项目里程碑**：M24
**依赖**：第三轮复审报告第 2 节第 1 项；`m24-spec-011`（已合入 Toolchain-02 等，spec/contracts 基线）
**可并行分片**：否（共享 LLVM 补丁、ABI spec/契约）
**预估**：3–5 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

第三轮复审发现（中）：`clang/lib/CodeGen/Targets/DADAO.cpp.patch` 的 `consumeReturnBanks` 直接遍历 LLVM `StructType` 元素，编译器插入的填充（如 `struct { int a; _Alignas(8) int b; }` 的 `[4 x i8]`）被当作成员计数，导致按 `DADAO-21 §3.4.3` 应走 `rd8`/`rd9` 的聚合错误走 `sret`；位域结构同样受填充影响。现行 `DADAO-21 §3.4.3`/`contract-abi §6.1` 也未明文规定填充、位域与 union 的返回分类，需要同步补规范。

## 目标 / 范围

1. 按用户确认的 ABI 口径（见「待裁定」）修复 `clang/lib/CodeGen/Targets/DADAO.cpp.patch`：
   - 返回分类按 C 声明成员/字段遍历，跳过编译器插入的匿名填充，不再通过 LLVM struct elements 把 padding 记槽；
   - struct/array 递归；位域按确认口径处理；union 按确认口径处理；仍保留每 bank K=8、16 B 值偶-奇配对、超限 sret 等既有规则；
   - 同步 `sdd/spec/DADAO-21-ABI-应用程序二进制接口.md` §3.4.3 与 `sdd/contracts/contract-abi.md` §6.1（版本号保持 0.9.5，不升号；变更记录合规），写明填充/位域/union 规则；
   - 新增/更新独立测试向量（覆盖 `Pad`/`Pad8`、位域、union、混合聚合、16B/对齐、sret 边界；新增用例须独立 oracle，不从 LLVM 反推）；补丁经 `make_patch` 重导出并 `check_patch_tree` 私有源口径通过。
2. 私有源/构建验证（不写共享源/共享安装根；用 `sdd/flow/private_source.sh llvm-project m24-llvm-009` 或等价隔离构建）：重建 clang/llvm 相关工具（真实日志/EXIT），编译 `pad.c`/`ret.c` 等复审复现程序确认 `Pad`/`Pad8`/位域/union 返回寄存器/sret 与规范一致，O0/O1/O2 的 QEMU/gem5 运行或等价独立验证；独立注入至少 1 路（如把填充再次计入/改坏分类→红灯→`cp`+md5 还原重建回绿；禁 git checkout/restore/stash）。
3. 门控：`check_patch_tree`（私有源口径与共享未 replay 归因）、`check_spec_*` 相关（spec/contract 改动须同步 `.manifests.toml` sha 与契约版本不升）、`make check`（L1；环境基线红逐行归因）；证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；完成区≤30 行、无运行期/宿主路径；第 1 轮自审写任务书；`**状态**` 改 `待验收`；不 commit/push。

## 待裁定（用户确认后才改语义）

位域与 union 的返回分类（需用户确认；推荐方案 A，与 §3.2.3 参数分类一致）：
- A（推荐）：struct/array 按 C 声明顺序递归遍历，跳过编译器填充；具名位域按其声明类型作为一个成员占对应 bank 槽（匿名/零宽位域不占槽）；union 不展开，按 `sizeof(T)` 向上取整 8 B 块全部进 RD（≤64 B）或 sret（>64 B）。
- B：其它口径（例如位域按存储单元合并、union 按最大成员类型分 bank），待用户指定后按 B 实现并写入 spec。

## 验收标准

1. `consumeReturnBanks` 不再把 padding 元素当成员；显式对齐填充/位域/union 返回与确认后的规范一致（独立测试实跑 rc=0，且反向注入可达 FAIL）。
2. `DADAO-21 §3.4.3` + `contract-abi §6.1` 明确填充/位域/union 返回规则，版本号保持 0.9.5、清单 sha 一致；补丁经 `make_patch` 重导出且私有源 `check_patch_tree` OK。
3. 门控与证据脚本（默认+注入+主树拒绝 rc=2）合规；完成区/自审格式合规；无越界/无共享根污染。

## 约束

- 允许改：本任务书、`toolchain/llvm-project/patches/clang/lib/CodeGen/Targets/DADAO.cpp.patch`（及必要 LLVM/changelog）、相关测试向量/文档、`sdd/spec/DADAO-21-*`、`sdd/contracts/contract-abi.md`、`sdd/spec/.manifests.toml` sha、运行期证据目录。
- 不写共享源/构建/安装根；不物理硬件操作；不 commit/push；临时目录按 `AGENTS.md §8`；勿用 `git add -A`/`git checkout/restore/stash`；日志命名规则。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
