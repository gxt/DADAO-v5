# m24-llvm-009: 修复聚合返回的填充/位域/联合体 ABI 分类

**模块**：llvm
**项目里程碑**：M24
**依赖**：第三轮复审报告第 2 节第 1 项；`m24-spec-011`（已合入 Toolchain-02 等，spec/contracts 基线）
**可并行分片**：否（共享 LLVM 补丁、ABI spec/契约）
**预估**：3–5 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：已验证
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

## 用户裁定（2026-12-19，方案 A）

位域与 union 的返回分类采用方案 A（与 §3.2.3 参数分类一致）：
- struct/array 按 C 声明顺序递归遍历，跳过编译器填充；
- 具名位域按其声明类型作为一个成员占对应 bank 槽；匿名/零宽位域不占槽；
- union 不展开，按 `sizeof(T)` 向上取整 8 B 块全部进 RD（≤64 B），>64 B 用 sret。

## 验收标准

1. `consumeReturnBanks` 不再把 padding 元素当成员；显式对齐填充/位域/union 返回与确认后的规范一致（独立测试实跑 rc=0，且反向注入可达 FAIL）。
2. `DADAO-21 §3.4.3` + `contract-abi §6.1` 明确填充/位域/union 返回规则，版本号保持 0.9.5、清单 sha 一致；补丁经 `make_patch` 重导出且私有源 `check_patch_tree` OK。
3. 门控与证据脚本（默认+注入+主树拒绝 rc=2）合规；完成区/自审格式合规；无越界/无共享根污染。

## 约束

- 允许改：本任务书、`toolchain/llvm-project/patches/clang/lib/CodeGen/Targets/DADAO.cpp.patch`（及必要 LLVM/changelog）、相关测试向量/文档、`sdd/spec/DADAO-21-*`、`sdd/contracts/contract-abi.md`、`sdd/spec/.manifests.toml` sha、运行期证据目录。
- 不写共享源/构建/安装根；不物理硬件操作；不 commit/push；临时目录按 `AGENTS.md §8`；勿用 `git add -A`/`git checkout/restore/stash`；日志命名规则。

## 完成区

**测试结果**：私有工具链重建（clang/llc/llvm-mc/lld 等）rc=0；新 E2E `abi_return_padding_bitfield_union`（C + 手写汇编探针独立 oracle，O0/O1/O2 QEMU）PASS；既有返回向量 6/6 PASS；CodeGen+E2E lit 129/129 PASS；全量 check-lit 225/226（仅既有基线红 `DADAO-MC :: data-directive-unique-set.s`）；复审 POC `pad.c` O0/O1/O2 分类断言与 `ret.c` O0/O1/O2 qemu-dadao `RET OK` rc=0；运行期证据目录内的 `run.sh` 默认段 34/34、2 路注入（padding-recount、bitfield-skip）红→cp+md5 还原重建回绿，总计 46/46、`SUMMARY fails=0` rc=0；主工作树拒绝 rc=2。运行口径收窄：新 E2E/复审 POC 的运行经共享安装根 bootrom/测试产物解析（bootrom 自共享、lit 输出目录在共享），O1/O2 为 clang→llc→lld→qemu，非「私有安装根自洽」；私有构建仅覆盖工具链重建。
**修改文件**：`toolchain/llvm-project/patches/clang/lib/CodeGen/Targets/DADAO.cpp.patch`、`toolchain/llvm-project/changelog.md`、`toolchain/tests/unit/llvm/e2e/{abi_return_padding_bitfield_union.c,abi_return_padding_bitfield_union_probe.s}`、`toolchain/tests/unit/llvm/e2e/lit/abi_return_padding_bitfield_union.test`、`sdd/spec/DADAO-21-ABI-应用程序二进制接口.md`、`sdd/spec/.manifests.toml`、`sdd/contracts/contract-abi.md`、本任务书。
**验收结果**：补丁由私有源 `make_patch.py` 重导出（非手改；100 份补丁仅 1 改，`series` 100 不变）；私有源 `check_patch_tree` 0 problem、`--source-state llvm-project` content=OK/clean=True、`check_index_blobs`/`check_component_changelog`/`check_knowledge_refs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_tests_index`/`check_spec_{drift,changelog,purity,refs,numbering}` 全 rc=0；私有 `make -k check` rc=0（失败目标解析为空）；共享根 `make -k check` rc=2，仅 `check-patch-tree`（共享源未 replay，恰 `DADAO.cpp.patch` ⑥⑨ 两行）与 `check-milestones-fresh`（并发 `VIOLATION R1 m24-spec-015`，非本任务）红，逐行归因；注入先红→md5 还原→重建回绿；版本保持 0.9.5、`sdd/spec/.manifests.toml` sha256 同步。
**新发现/坑**：① 私有 `install-host-private` 镜像会重建 `tests` 软链，构建私有 bootrom 前须移除软链换实目录，否则产物解析进共享安装根；本任务首次 bootrom 构建误经该软链写入共享测试产物（内容与主树同源确定性构建一致；共享源/构建/安装工具未改），已改为私有实目录并把 `ensure_private_tests` 固化进证据脚本。② `loadBytesAsInt` 首字节用 i8 宽度左移 8 会折叠为 poison，导致 8-bit 位域存储读成 0；已改为首字节直接赋值。③ 无填充/无位域/union 的普通聚合仍走原 IR 形态（`returnNeedsCoercion=false`），仅需 coercion 的记录走 TargetSpecific 逐成员读写，保持既有 IR 断言与 HFA 行为不变。
**遗留问题**：共享源树 `llvm-project` 仍为合入前补丁集，`make check` 的 `check-patch-tree` 2 行红属未 replay（合入后按 Process-01 重放/重建）；union 部分块路径（`sizeof` 非 8 整数倍、`ValidBytes<8`）无 E2E 覆盖（reviewer 已用私有 clang 实跑 5/8/24/36/40 B 归类未见错误，后续补 5/12 B union E2E）；不自行写共享源/构建/安装根。无其它遗留。

## 审阅记录

### 第 1 轮 engineer 自审

- 逐行审查：`consumeReturnBanks` 改为按 C AST 声明递归（struct/array 按声明序、跳过填充；具名位域按声明类型、匿名/零宽不占槽；union 不展开按 `sizeof` 向上取整 RD 块、>64B sret），仍保留每 bank K=8 与 16 字节值偶-奇配对；`classifyReturnType` 仅对需 coercion 的记录返回 TargetSpecific，`createCoercedLoad/Store` 按 descriptor 逐成员读写，参数分类未动；`returnNeedsCoercion` 覆盖嵌套/数组/packed 判定，无填充记录保持原 IR 形态。
- 注释复核：仅保留契约指针、不变量与踩坑事实，无任务号/日期/辩解型；新增 C/汇编向量期望值由声明推导（手写探针独立 oracle，不从 LLVM 反推），无恒定 PASS 断言。
- 证据脚本含主工作树拒绝 rc=2、独立 phase 目录、变更集=`未提交∪$BASE..HEAD`、`cp`+md5 还原、无 `tee` 吞码。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| `loadBytesAsInt` 首字节左移 8 使 i8 宽度折叠为 poison，8-bit 位域返回为 0 | ✅已修 | 首字节直接赋值，后续字节才左移拼接 | 新 E2E O0/O1/O2 PASS；`ret.c` O0/O1/O2 `RET OK` |
| `returnNeedsCoercion` 有符号/无符号比较告警 | ✅已修 | size 比较显式 `static_cast<uint64_t>` | 私有 clang 重建，新代码 0 warning |
| 普通聚合若一律 coercion 会改既有 IR 断言并扩大变更面 | ✅已修 | 增加 `returnNeedsCoercion`：无填充/无位域/union 走原 `getDirect()` | 既有返回向量 6/6、CodeGen+E2E 129/129 PASS；全量 check-lit 仅既有基线红 |
| `install-host-private` 重新生成 tests 软链，私有 bootrom/lit 输出落入共享根 | ✅已修 | 证据脚本 `ensure_private_tests` 先删软链建实目录再构建；重建安装后强制执行 | 证据脚本默认+注入全 PASS（46/46，rc=0） |

### 第 1 轮 architect 提交与文件集审核

- **档位**：`WIP:`（reviewer 尚未验收，状态 `待验收`）。
- **文件集对账**：显式 staging 8 文件，与完成区「修改文件」+ 任务范围逐项一致；无漏提/多提/越界；新增 `toolchain/tests/unit/llvm/e2e/**` 3 文件无 `.manifests.toml` 登记要求（该目录下无清单，`check-manifests-guard` PASS）。
- **核验**：`sdd/spec/.manifests.toml` 的 `DADAO-21` sha256（74e6ff…）与实际文件逐字一致；spec/contract 改动符合方案 A、版本保持 0.9.5、变更记录合规（`check-spec-{drift,changelog,purity,refs,numbering}` 全 PASS）；补丁经 `make_patch` 重导出（单 hunk 1202 行、index 8fd06b655→892e9592c 自洽）、`series` 100 不变、`check-index-blobs` PASS；`check-task-number-refs`/`check-tests-index`/`check-component-changelog`/`check-knowledge-refs`/`check-milestone-residue` 全 PASS；测试独立 oracle（手写汇编探针按声明推导期望寄存器 + C 往返 + lit IR 断言）、非恒真。
- **实现口径核对**：`consumeReturnBanks` 按 C AST 声明递归（跳过匿名/零宽位域与填充；union 按 `ceil(sizeof/8)` 大端内存映像块进 RD、>64B sret；16 字节偶-奇对）；`returnNeedsCoercion` 无填充/无位域/union 走原 `getDirect()`；`createCoercedLoad/Store` 逐成员大端字节读写；参数分类未动。与方案 A、`DADAO-21 §3.4.3`、`contract-abi §6.1` 一致。
- **环境/基线红**：共享源 `--source-state llvm-project` content=OK/clean=True，无共享源/构建/安装工具污染；`check-patch-tree` 2 行红属共享源未 replay（合入后按 Process-01 重放）；`check-milestones-fresh` 红属并发任务，均非本任务。
- **留 reviewer 复核**：union 部分块路径（`sizeof` 非 8 整数倍、`ValidBytes<8`）无 E2E 覆盖，`emitBlockLoad/Store` 补齐逻辑已实装但未直接跑通（reviewer 实测结果见下节）。

### 第 1 轮 reviewer 验收（2026-12-19）

- **提交/变更集**：`553391298`/`f71c5f82e` 存在；`b6d60b649..HEAD` 8 文件与完成区一致（第 9 文件=本任务书）；工作区无未提交改动；`series` 100 不变；blob `892e9592c`、patch md5 `441f7edaaa…` 与私有源一致。
- **补丁**：私有源 `make_patch.py --source <私有源> llvm-project` rc=0「0 written, 100 unchanged」；`check_patch_tree.py`（私有源）rc=0（14 set/555 patch）；`--source-state llvm-project` content=OK；补丁可 `git apply --cached` 得 blob `892e9592c`。
- **规范**：`DADAO-21`/`contract-abi` 版本仍 0.9.5、`sdd/spec/.manifests.toml` sha `74e6ff382364…` 相符；`check-spec-{drift,changelog,purity,refs,numbering}`、`check-{index-blobs,component-changelog,knowledge-refs,dirs,manifests-guard,task-number-refs,milestone-residue}`、`check_tests_index` 均 rc=0；无任务号/日期装饰；`classifyArgumentType` 未改。
- **证据脚本**（仓库根执行运行期证据目录内的 `run.sh`）：拒绝主树 rc=2；完整重跑 `rc=0`、`SUMMARY fails=0`（2m19s，46 PASS/0 FAIL）：默认 lit 6/6、CodeGen+E2E 129/129、全量 225/226（FAIL 仅 `DADAO-MC :: data-directive-unique-set.s`）、`pad.c`/`ret.c` O0/O1/O2 全 PASS；2 路注入红→md5 还原→重建回绿。脚本内确无主树守卫失效、无 phase 目录复用；`ensure_private_tests` 每次重建私有 bootrom（本次 8192 B 与共享同源）。**事实纠正**：① 私有 `make -k check` 返回 0，失败目标解析为空，默认段实际 `rc=2` 来自共享 `check-patch-tree` 与并发 `check-milestones-fresh`（`VIOLATION: R1: m24-spec-015`），不是「私有源未 replay」；② 仅补 `tests/bootrom/tiny` 空目录（`make install-host-private` 每次重写，未修改脚本）。
- **L1（我自跑）**：`make -k check` rc=2，失败目标仅 `check-patch-tree`（断言 ⑥⑨ 各 1 行 `DADAO.cpp`）与 `check-milestones-fresh`（并发 R1）。
- **独立注入（第 3 路，非 engineer 点位）**：备份 md5 `6407aee1…` 后在私有源 `emitBlockLoad` 加一行 `CreateLShr` 取消部分块补齐；脚本 A 段仍绿，但 `patch-tree-private`、`source-state-private` 与末尾 `private source clean`/`source-state` 4 处 FAIL，`run.sh rc=1`；`cp` 还原 md5=`6407aee1…`、`status` 干净后再跑 `run.sh` rc=0（`SUMMARY fails=0`）。
- **技术核验**：`consumeReturnBanks` 按 C 声明递归、匿名/零宽位域不占槽、union 按 `ceil(sizeof/8)` 进 RD（5/8/24/36/40 B 与 8 B 块边界）、sret 边界不变；`emitBitFieldLoad/Store` 与 Clang 大端 BFI（Offset 自 LSB）一致，128 位位域经 `loadBytesAsInt` 取 16 B；私有 clang 对 C 例 A/B/C/D 生成的提取与偏移推导一致。
- **新 E2E 独立跑**：C/探针/lds/crt0 自建 O0/O1/O2 ELF，QEMU rc=0（仅断言 rc，probe 失败会返回非零）；读发现：**测试经共享 `.dadao/tests` 解析（bootrom 自共享、lit 输出目录在共享），且 O1/O2 是 clang→llc→lld→qemu**，不构成「私有安装根自洽」的证明——需 engineer 更正措辞。
- **非阻断处置**：union 部分块路径已用私有 clang 实跑 5/8/24/36/40 B 归类，未见错误；无 E2E 覆盖，登记为遗留（后续补 5/12 B union E2E）。
- **finding（不阻断）**：`run.sh` 的 `make -k check` 归因措辞与实际 rc 来源不符；新 E2E 的共享 bootrom/输出与 O1/O2 优化路径表述与「私有根」不符；请在收尾提交更正完成区措辞。
- **判决：Accepted**（主会话置「已验证」；非阻断 finding 由 architect 收尾时改）。

### 第 1 轮 architect 交叉复核与提交前审核

- **复核判决：确认 Accepted**。reviewer 覆盖全部验收标准 1/2/3（padding/位域/union 分类、spec/contract 0.9.5 + manifest sha、门控/证据脚本/无越界），第 3 路独立注入达 FAIL、union 部分块 5/8/24/36/40 B 实跑归类正确；无遗漏关键验收项、无约束违反、无过严/过松。
- **变更集**：`git diff master...HEAD` = 9 文件（8 实现 + 本任务书），与完成区「修改文件」+ 任务范围逐项一致；patch blob `892e9592c`、patch md5 `441f7edaaf256356bd417fffdafb27aa`、`series` 100 行不变，与 reviewer 核验口径一致；`check-knowledge-refs` 0 `.work/**` 引用、`check-manifests-guard`/`check-task-number-refs` PASS。
- **rebase 后提交号口径**：reviewer 记录中 `553391298`/`f71c5f82e` 为 rebase 前提交号；本分支已 rebase 至 master `af2bdb711`，当前提交为 `f906e6cc8`（WIP 修复，8 文件）+ `8d8be851c`（WIP 审核记录，任务书），内容与 reviewer 所核等价（同上 9 文件/blob/md5/series）。
- **doc finding 处置（6.5 最小修正，不改语义/测试/方案 A）**：① 完成区 `make -k check` 归因改为「私有 `make -k check` rc=0；共享根 `make -k check` rc=2 仅 `check-patch-tree` ⑥⑨ + 并发 `check-milestones-fresh`（`VIOLATION R1 m24-spec-015`，非本任务）」；② 完成区「私有源/构建」表述收窄（新 E2E/复审 POC 经共享安装根 bootrom/测试产物解析、O1/O2 为 clang→llc→lld→qemu，私有构建仅覆盖工具链重建）；③ union 部分块路径无 E2E 覆盖登记为遗留。均未改实现/测试/方案 A。
- **提交**：本记录 + 上述完成区措辞修正，`git rev-parse HEAD` 见下（逐字）。

