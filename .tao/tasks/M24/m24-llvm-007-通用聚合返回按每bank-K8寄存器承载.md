# m24-llvm-007: 通用聚合返回按每 bank K=8 寄存器承载

**模块**：llvm
**项目里程碑**：M24
**依赖**：无（基于已合入 `m24-llvm-003/004/005/006` 的共享补丁集；同组件串行）
**可并行分片**：否（同一 `llvm-project` 补丁集单写者）
**预估**：2–4 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-19 裁定：`m24-llvm-006` 观察的「混合聚合返回容量口径」选 **B**——按契约 `contract-abi.md` §6.1 / `DADAO-21` §3.4.3 的「多返回值/聚合返回按声明顺序各 bank 自 8 递增、每 bank 上限 K=8，超容量或无法承载才 sret」修正实现。

现状（`m24-llvm-006` reviewer 复现）：混合聚合 `struct { double a[4]; long b[4]; void *c[4]; }`（96B，按 bank 计 RF 4 槽 + RD 4 槽 + RB 4 槽，各 ≤K=8）被 Clang `toolchain/llvm-project/patches/clang/lib/CodeGen/Targets/DADAO.cpp.patch` 的 `classifyReturnType()` 以 `MaxAggregateBits = 64B` **总大小阈值**降为隐藏 sret 指针；caller/callee 一致但不符合上述每 bank K=8 口径。需保持 HFA/HPA、`i128`/`f128` 配对、参数 64B/8 槽限制及 9 叶子 HFA (>8) / >64B 无法承载者仍 sret 等既有行为不回归。

## 目标 / 范围

1. 先写能失败复现：在 `sdd/flow/private_source.sh llvm-project m24-llvm-007` 私有源/私有构建（不写共享源/构建/安装根）用当前 clang/llc 复现 96B 混合聚合（及若干每 bank ≤8 的混合聚合）返回走 sret；确认契约条款与后端 `CanLowerReturn`/`RetCC_DADAO` 现状，定位 Clang 前端分类/coercion 与 LLVM lowering 需要的最小改动。
2. 修复实现：按每 bank K=8（RD/RB/RF 独立计数，含 f128/i128 偶号配对、HFA RF 每叶子槽、HPA RB 每叶子槽的既有规则）支持通用聚合返回：
   - 在不超过每 bank 8 槽且可承载时可寄存器返回（不得破坏参数 64B/8 槽限制、HFA/HPA/指针/i128/f128 既有返回规则）；
   - 任一 bank 超 8 或无法承载（含 >64B 且无相应 bank 容量、9 叶子 HFA、既有 `m24-llvm-006` 9×float/9×double 边界）仍正确降级 sret（`rb16` 隐藏指针，返回时保持 `rb16`，后续地址参数自 `rb17` 起）；
   - caller/callee 在 O0/O2 下对上述所有用例一致；用 `make_patch.py` 重导出补丁（禁手改 `.patch`），更新 `toolchain/llvm-project/changelog.md`，新增/更新 `toolchain/tests/unit/llvm/**` 可达 FAIL 向量（lit CodeGen + E2E O0/O2 运行探针，覆盖 96B 混合聚合寄存器返回、跨 bank 声明序、K=8 边界/降级 sret、既有 HFA/i128/显式 sret 不回归）。
3. 验证：私有源根 `check-patch-tree` 0 problem、`--source-state llvm-project` clean/base+1/content=OK、`series` 保持 100；修复前红/修复后绿；至少 2 路独立注入（如撤掉每 bank 统计/退回总大小阈值/破坏 bank 分配）→ 对应向量红→`cp`+md5 还原重建回绿；受影响 lit/E2E 兼容集与 `make check-module COMPONENT=llvm` 不回归（仅既有基线红 `data-directive-unique-set.s` 逐行归因）。
4. 门控与证据：`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`check_tests_index`/`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集口径。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；若发现契约口径仍有歧义写「待裁定」，不改 spec/contracts、不升版本号；不 commit/push；临时目录按 `AGENTS.md §8`；日志命名规则；注释遵循 `AGENTS.md §9`。

## 验收标准

1. 96B 混合聚合（RF/RD/RB 各 4 槽）及代表性每 bank ≤8 混合聚合按契约寄存器返回，caller/callee O0/O2 运行一致；任一 bank >8 或无法承载者仍正确 sret。
2. 既有 HFA/i128/f128/显式 sret/参数 64B 限制与 `m24-llvm-006` 向量不回归；新增向量非恒真、注入红→还原回绿。
3. 补丁经私有源 `make_patch.py` 重导出、`series` 100 不变、版本未升、无 spec/contracts 越界；门控与证据脚本合规。

## 约束

- 允许改：`toolchain/llvm-project/patches/**`（私有树导出）、`toolchain/llvm-project/changelog.md`、`toolchain/tests/unit/llvm/**`（必要测试/清单）、本任务书；不改 spec/contracts/QEMU/gem5/RTL/内核/userland；不升版本号；不 commit/push；不写共享源/构建/安装根。
- 若确需共享安装根重装，不自行执行，由主会话后续统一处理；不干扰其它任务/longrace；勿用裸 flock 包 make。

## 完成区

**测试结果**：私有安装根新增 CodeGen lit 1/1、E2E lit 1/1（O0/O2 运行）+ 既有 HFA/i128/sret 向量 3/3 PASS；CodeGen+E2E 兼容集 122/122 PASS；全量 check-lit 218/219（仅既有基线红 `DADAO-MC :: data-directive-unique-set.s`）；`check-module COMPONENT=llvm` 仅同一条基线红（test-codegen 19/19、check-instrinfo 0 errors、cfx-alias-table OK）；私有源 `check-patch-tree` 0 problem（14 patch set / 553 patches OK）、`--source-state` clean/base+1/content=OK、`series` 100；运行期证据目录内 `run.sh` 默认段 24/24、3 路独立注入各 6/6、收尾 2/2、主工作树拒绝 rc=2，注入均先红（前端回退总阈值→E2E 红；撤指针标志→CodeGen 红；合并三 bank 计数→CodeGen 红）→`cp`+md5 还原重建回绿；`make -k check` 仅 `check-patch-tree`（共享源未 replay，恰 2 个改动补丁文件 × ⑥⑨ 4 行）与 `check-temp-dirs`（他任务陈旧临时目录 `suite-rebuild-probe`），逐行归因且私有源下 `check-patch-tree` 绿。
**修改文件**：`toolchain/llvm-project/patches/clang/lib/CodeGen/Targets/DADAO.cpp.patch`、`toolchain/llvm-project/patches/llvm/lib/Target/DADAO/DADAOISelLowering.cpp.patch`、`toolchain/llvm-project/changelog.md`、`toolchain/tests/unit/llvm/lit/CodeGen/DADAO/abi-return-mixed-aggregate.ll`、`toolchain/tests/unit/llvm/e2e/{abi_return_mixed_aggregate.c,abi_return_mixed_aggregate_probe.s,abi_return_hfa_i128.c}`、`toolchain/tests/unit/llvm/e2e/lit/{abi_return_mixed_aggregate.test,abi_return_hfa_i128.test}`、本任务书。
**验收结果**：补丁由私有树 `make_patch.py` 重导出（禁手改）；`series` 100 不变、仅 2 个补丁正文变；私有源 `check-patch-tree` 0 problem、`--source-state` OK；门控 `check_component_changelog`/`check_index_blobs`/`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_tests_index`/`gen_isa_coverage --check` 全 rc=0；未改 spec/contracts/版本号；无契约歧义/待裁定。
**新发现/坑**：① `RetCC_DADAO` 的 `CCIfPtr` 依赖返回值成员的 pointer 标志，而通用 Return/CallResult lowering 只为整返回指针置位；`markF128Halves` 从 `OrigTy` 补标志后混合含指针聚合与 HPA 返回才落 RB（此前误落 RD，Mix8 甚至在 llc 内 `unable to allocate function return #16` 崩溃）。② 后端补丁前置插入行会移动 `llvm-isa-backend-matrix` 证据行号（本任务将 `DADAOISelLowering.cpp` 净行数保持为 0 增量，矩阵无需重生成）；前端 `DADAO.cpp` 非矩阵扫描文件可自由增行。③ 9×float 前端分类随每 bank K=8 规则由 direct IR 变 sret IR，机器 ABI 与运行结果不变，需同步更新既有向量 IR 断言。
**遗留问题**：共享源树 `llvm-project` 仍为本任务合入前补丁集，`make check` 的 `check-patch-tree` 4 行红属未 replay（合入后主会话按 Process-01 重放/重建）；不自行写共享源/构建/安装根。无其它遗留。

## 审阅记录

### 第 1 轮 engineer 自审

- 逐行审查：`consumeReturnBanks` 与后端 `CanLowerReturn` 的叶子展平/每 bank K=8/16B 偶奇配对规则一致（struct/array 递归、指针 RB、f32/f64 RF、其余整数 RD、f128/i128 跳过奇槽）；`classifyReturnType` 仅聚合分支改用该计数，参数 64B/8 槽与 HFA/HPA/i128/f128 既有分支未动；`markF128Halves` 只从 `OrigTy` 补 pointer 标志（DADAO 默认地址空间 0），不改变非指针/128 位路径。
- 注释复核符合 AGENTS §9：仅留契约指针、不变量与踩坑事实，无任务号/日期/辩解型；测试与探针非恒真（每条 CHECK/比较均有可达 FAIL，三路注入实测可达）。
- 证据脚本含主工作树拒绝 rc=2、独立 phase 目录、变更集=`未提交∪$BASE..HEAD`、`cp`+md5 还原、无 `tee` 吞码。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 后端补丁增行致 `gen_isa_coverage --check` 证据行号漂移（范围外） | ✅已修 | 压缩 `markF128Halves` 注释并单行补指针标志，使 `DADAOISelLowering.cpp` 净行数零增量 | `gen_isa_coverage --check: PASS`；矩阵未改 |
| 9×float 前端 IR 形状随每 bank 规则改为 sret，既有 `abi_return_hfa_i128.test` 断言过时 | ✅已修 | 更新该向量 IR 期望与说明注释 | 该 E2E vector PASS；compat 122/122 |
| 证据脚本 `make check` 红项提取带 `]`、且首条 patch 红行因上游输出无换行被 `^` 漏抓 | ✅已修 | `sed` 提取失败 target、`grep -oE` 提取 4 条 patch 问题 | 重跑全段 `SUMMARY fails=0`（默认 24/24、注入各 6/6、收尾 2/2） |

### 第 1 轮 architect 提交留痕

- 档位：**WIP**（状态 `待验收`，reviewer 尚未验收）。
- 首个提交号（engineer 文件，原样 `git rev-parse HEAD`）：`4790f212652a113e402f349fb0a678b90a8da723`。
- 文件集对账：显式 staging 9 个 engineer 文件，`git diff --cached --name-only` 与完成区「修改文件」逐项一致（2 补丁 + changelog + 新增 4 测试文件 + 改 2 既有测试文件），无漏提/多提/越界；变更集与 `git status --porcelain -uall`/`$BASE..HEAD`（`BASE=cba4f4808`）核对为同一 10 文件集合（含本任务书）。
- 补丁核对：2 补丁经私有源 `make_patch.py` 重导出（`index`/hunk 行数自洽——clang 补丁 `594→641` 行、lowering 补丁 `3312` 行不变且净行数零增量）；`series` 100 行不变；私有源 `--source-state` content=OK/clean（engineer 复验）。
- 语义核对：clang 返回分类按每 bank K=8（`consumeReturnBanks`：指针→RB、f32/f64→RF、其余整数→RD、f128/i128 偶奇配对）；参数 64B/8 槽、HFA/HPA/i128/f128 既有分支未动；后端 `markF128Halves` 从 `OrigTy` 补 pointer 标志（指针落 RB）；`abi_return_hfa_i128.test` 9×float 前端 IR 断言同步为 sret（机器 ABI 不变）合理。
- 测试非恒真：新增 lit CodeGen（`RET_PSEUDO` 钉寄存器/`rb16` sret）与 E2E（C 自检 + 汇编探针，每条比较可达 FAIL）；无任务号/运行期路径/辩解型注释；无 `[[file]]` 受管清单需更新（`toolchain/.manifests.toml` 为 component 清单）；无 spec/contracts/版本号越界。
- finding 处置：3 项（行号漂移/9×float 断言/红项提取）均已在第 1 轮自审中标记 ✅已修并附复验证据，无未处置 finding。

### 第 1 轮 reviewer 验收（2026-12-19）

- **输入绑定**：任务分支 HEAD `1ea0d384a5756b836acda330e5014710cb43d4df`、`BASE=cba4f4808a5dd1c68024201028594534a9d95b5c`；变更集（未提交 ∪ `$BASE..HEAD`）=10 文件，与完成区「修改文件」逐项一致；私有源 `check-patch-tree` 0 problem（14 patch set / 553 patches）、`--source-state llvm-project` OK（content=OK/clean=True）、`series` 100 且与 BASE 无 diff；无 spec/contracts/清单/版本号改动。
- **补丁非手改**：以私有源 `git diff --no-renames 0d261d1ca552 HEAD -- <path>` 与两补丁正文逐字比较（index 行规范化后）均相等；index blob 哈希与私有源文件一致（8fd06b655…/09eed8621…）；`check-index-blobs` rc=0。
- **独立重跑证据脚本**：仓库根执行运行期证据目录内 `run.sh`（默认+3 路注入+收尾），`LIT [new] expected=pass actual_rc=0`、`SUMMARY fails=0`；默认段 24/24、3 路注入各 6/6（18/18）、收尾 2/2，退出码 0；主工作树拒绝 rc=2；`make check`/`make -k check` 均 rc=2，仅 `check-patch-tree`（共享源未 replay，恰⑥/⑨ ×2 补丁文件 4 行）与 `check-temp-dirs`（他任务 `suite-rebuild-probe`），无额外失败 target。
- **独立运行（非采信 engineer）**：私有安装根 llvm-lit 自选 6 例（新 CodeGen、新 E2E、既有 HFA/i128、ret_pair_abi、sret_rb16、abi_fixes）6/6 PASS rc=0；`make check-module COMPONENT=llvm` 仅既有基线红 `DADAO-MC :: data-directive-unique-set.s`（218/219）、`test-codegen` 19/19、`check-instrinfo` 0 errors、`cfx-alias` OK，共享工具 md5 前后不变。
- **独立语义复核**：`llc -march=dadao -O0 -stop-after=finalize-isel` 实测 RET_PSEUDO：mixed96=`rf8-rf11,rd8-rd11,rb8-rb11`、inter=`rd8,rb8,rf8,rd9,rb9,rf9`、mix8=`rf8-rf15,rd8-rd15,rb8-rb15`、hpa8=`rb8-rb15`、mix9rd/rf/rb=`rb16`、pairmix=`rf8,rf10,rf11,rd8,rd10,rd11`；另造边界 C 实测前端 IR+MIR：RF8_RD1 direct、RF9 sret、RD7_I128 sret、RD6_I128 direct、I128x2 direct、F128x4 direct、F128x5 sret、P8 direct、P9 sret、RF8_I128 direct、RD7_F128 direct、RF7_F128 sret，均与 `contract-abi §6.1`/`DADAO-21 §3.4.3` 每 bank K=8 与 16B 偶奇配对一致。
- **独立注入（非 engineer 3 路）**：后端 `retDADAOEvenPair` 偶奇配对搜索改 `++I`（允许奇号起对）；`ninja llc`+`install-host-private` 重建后 `abi-return-mixed-aggregate.ll` rc=1（pairmix 实测 `rf8,rf9,rf10,rd8,rd9,rd10`，期望 `rf8,rf10,rf11,rd8,rd10,rd11`）→ `cp`+md5 还原（md5 一致）→ 重建 → 新 CodeGen+新 E2E+既有 HFA/i128 3/3 PASS rc=0。
- **门控重跑**：`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_component_changelog`/`check_tests_index`/`gen_isa_coverage --check` 均 rc=0；共享源 `check-patch-tree` 4 行红属未 replay，按事实归因。
- **注释/任务号**：新增/改动测试与补丁注释仅契约指针/不变量/踩坑事实，无任务号/日期/人名；任务书无运行期/宿主路径（`check_knowledge_refs` rc=0）。
- **非阻断观察**：`markF128Halves` 补 pointer 标志同时使 HPA 参数（数组叶子为 ptr）由 RD 改落 RB，与 `contract-abi §6.4`「HPA 经 RB」一致；changelog 仅写「HPA 返回同修」，建议收尾补一句参数侧。
- **判决**：**Accepted**。快检查与长跑证据两路均核过（输入绑定+抽样+独立注入全过），无违反约束；主会话可将状态改为「已验证」。

### 交叉复核（architect，/complete 步骤 2.5，2026-12-19）

- **判决**：维持 **Accepted**。核对 reviewer 验收无遗漏关键验收项、无约束违反、无过严过松。
- **关键核验**：`git diff master...HEAD` =10 文件与完成区「修改文件」逐项一致（2 补丁 + changelog + 新增 4 测试 + 改 2 既有测试 + 本任务书）；3 个 commit 号（`1ea0d384a…`/`4790f2126…`/`cba4f4808…`）`git cat-file -t` 均 commit 实存；`series` 100 不变且与 BASE 无 diff；补丁 index blob 哈希（`8fd06b655`/`09eed8621`）与私有源一致、2 补丁非手改；`sdd/spec|contracts|version|.manifests.toml` 零改动；`check-manifests-guard` PASS（toolchain 为 component 清单，无 `[[file]]` 需登记）；`consumeReturnBanks`（指针→RB/f32,f64→RF/整数→RD/f128,i128 偶奇配对）+ 后端 `markF128Halves` 补 pointer 标志语义与 `contract-abi §6.1`/`§6.4`/`DADAO-21 §3.4.3` 一致；参数 64B/8 槽与 HFA/HPA/i128/f128 既有分支未动；新增 lit/E2E 向量非恒真（逐条 CHECK/比较可达 FAIL，独立注入实测可达）；O0/O2 证据与 3 路独立注入齐备；无任务号/运行期路径/辩解型注释。
- **observation 处置**：非阻断观察「HPA 参数侧同修」——已在 changelog `m24-llvm-007` 摘要 ② 句末最小补「与参数侧」三字（`HPA 返回同修`→`HPA 返回与参数侧同修`），仅文档、不改既有事实/实现；本任务提交一并携带。
- **文件集对账**：显式 staging = changelog + 本任务书（交叉复核记录），与本次未提交 diff 一致；无漏提/多提/越界。
