# m24-llvm-007: 通用聚合返回按每 bank K=8 寄存器承载

**模块**：llvm
**项目里程碑**：M24
**依赖**：无（基于已合入 `m24-llvm-003/004/005/006` 的共享补丁集；同组件串行）
**可并行分片**：否（同一 `llvm-project` 补丁集单写者）
**预估**：2–4 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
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

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
