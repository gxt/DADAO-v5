# m20-testcases-020: cfx1 jmon 不实现（矩阵收口）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-integ-001`/`m20-integ-002`（矩阵与三方实测已完成）
**可并行分片**：否（矩阵/适用性/检查器单一语义，改 `tests/data/cfx/` 一处）
**预估**：≤30 min（改两 TSV + README + 重跑检查器 + 注入证据；无引擎改动）
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景（用户 2026-11-29 裁定）

用户裁定：**Vast 不实现 cfx1（jmon）**。当前 `tests/data/cfx/cfx-register-matrix.tsv` 与 `cfx-platform-applicability.tsv`
把 cfx1（jmon）标为 Vast `implemented`（Tiny 已是 `not-applicable`）。`m20-integ-002` 三方实测中 gem5 实现、QEMU 与
RTL 均返回 `CFXREG`（`ISS-m20-017`/`ISS-m20-018` 的 cfx1 部分）。本件按裁定把矩阵收口为 `not-applicable`，
**不改任何引擎**（`ISS-m20-017` 与 `ISS-m20-018` 的 cfx1 部分随之关闭，由主会话更新 issue）。

## 目标

1. `cfx-register-matrix.tsv`：cfx1（jmon）全部行的 `vast` 列由 `implemented` 改 `not-applicable`（`tiny` 已为 `not-applicable`，核后不动）。
2. `cfx-platform-applicability.tsv`：cfx1 行 `vast` 列改 `not-applicable`；`basis_vast` 写依据「用户 2026-11-29：Vast 不实现 cfx1」（可解析引用）；`note` 同步。
3. `tests/data/cfx/README.md` 平台期望段同步（Vast 期望实现列表去掉 cfx1；「平台期望（cfx 级）」节更新）。
4. `tools/integ/check_cfx_coverage.py` 重跑 rc=0（矩阵/适用性/派生一致）。

## 范围（真源与落点）

- `tests/data/cfx/cfx-register-matrix.tsv`、`tests/data/cfx/cfx-platform-applicability.tsv`、`tests/data/cfx/README.md`。
- **不改** `tools/integ/check_cfx_coverage.py` 本身（只重跑）、不改引擎（qemu/gem5/RTL）、不改 `spec/`/`.tao/contracts/`。

## 约束

独立 `git worktree`（分支 = `m20-testcases-020`）；不提交 git；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径；还原一律 `cp`+md5；本件**不改引擎**（gem5 当前仍实现 cfx1，属矩阵裁定后的引擎侧跟进，另立任务，不在本件）。

## 验收（逐条贴真实 rc）

1. 矩阵/适用性一致：cfx1 在矩阵与适用性两表均 `vast=not-applicable`，`basis_vast` 引用「用户 2026-11-29」；README 同步。
2. `python3 tools/integ/check_cfx_coverage.py` rc=0。
3. **可达 FAIL ≥1 路**：注入「把 cfx1 Vast 改回 implemented」⇒ checker 红（派生不一致）；`cp`+md5 还原后回绿。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
