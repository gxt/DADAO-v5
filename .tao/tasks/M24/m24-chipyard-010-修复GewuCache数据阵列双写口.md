# m24-chipyard-010: 修复 GewuCache 数据阵列双写口

**模块**：chipyard
**项目里程碑**：M24
**依赖**：无（基于已合入 `m24-chipyard-009`；同组件串行）
**可并行分片**：否（同组件 RTL 单写者）
**预估**：1–2 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

2026-12-19 第二轮复审 #54（仅修一部分）：功能已改，但 `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuCache.scala.patch` 的数据阵列仍有两处独立 `write`（patch 行 249、255），与同文件「只有一个写口」设计矛盾，可能无法映射到 BRAM。建议合并为一处写口，重跑综合看 BRAM 数（复审未做 RTL 仿真/综合，须本任务实测）。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh chipyard m24-chipyard-010` 建私有源（不写共享源/构建），先核对 `GewuCache.scala` 两处写口与既定单写口设计/tag/valid 原子提交语义；合并为单写口（保持 `m24-chipyard-009` 整行原子提交、失败保留 victim 行语义不变）。
2. `make_patch.py` 重导出补丁（禁手改 `.patch`），更新 `hdl/chipyard/changelog.md`；补足/更新 GewuCache 单元 RTL 测试（覆盖 denied/corrupt 失败保留 victim、正常写回）与必要的 Wrapper/综合检查（重跑 testchipip/dadao-gewu 模块综合若能执行，记录 BRAM 数 vs 改前或说明工具链/时间限制并如实记录）。保持 `series` 不变。
3. 重建私有 WumingVastConfig 或用最小 Elaborate/Verilator 编译/GewuCache 单元仿真验证语义；跑 `arch-cache-001/002`、`arch-ptw` 回归代表（私有构建按证据脚本/任务流程）；注入红→`cp`+md5 还原重建回绿。
4. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；门控 `check-chipyard-decode`/`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check`（基线红逐行归因；勿用裸 flock 包 make）。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释 §9；不干扰 longrace/其它任务；#24 CFXMEM 需用户裁定不在本任务。

## 验收标准

1. GewuCache 数据阵列只有一处写口，保持原子行提交/失败保留语义；私有 RTL 编译/单元仿真通过，BRAM/综合结果按实测记录；既有 cache/ptw 回归不回归。
2. 补丁非手改导出、`series` 不变、版本未升、无 spec/contracts 越界；注入红→还原回绿；证据脚本与门控合规。

## 约束

- 允许改：`hdl/chipyard/patches/**`（私有树导出）、`hdl/chipyard/changelog.md`、必要测试/任务书；不改 spec/contracts/其它组件；不升版本号；不 commit/push；不写共享源/构建/安装根。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
