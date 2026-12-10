# m20-testcases-020: cfx1 jmon 不实现（矩阵收口）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-integ-001`/`m20-integ-002`（矩阵与三方实测已完成）
**可并行分片**：否（矩阵/适用性/检查器单一语义，改 `tests/data/cfx/` 一处）
**预估**：≤30 min（改两 TSV + README + 重跑检查器 + 注入证据；无引擎改动）
**档位**：小改（复核 ≤20 min）
**状态**：已验证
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

**测试结果**：证据脚本（运行期证据目录内 `run.sh`）13/13 PASS、`EVIDENCE: PASS`；基线 checker rc=0（10 项 PASS，`cfx01 jmon: vast=0`）。
**修改文件**：`tests/data/cfx/cfx-register-matrix.tsv`（cfx1 全部 64 行 vast→`not-applicable`）、`tests/data/cfx/cfx-platform-applicability.tsv`（cfx1 vast→`not-applicable`，补 `basis_vast`/`note`）、`tests/data/cfx/README.md`、`tests/data/cfx/three-way-report.md`（历史实测加裁定说明）、`tools/integ/check_cfx_coverage.py`（见遗留）、本任务书。
**验收结果**：
- `python3 tools/integ/check_cfx_coverage.py` → **rc=0**、`PASS all checks`；`INFO cfx01 jmon: tiny=0, vast=0, qemu_user=0`。
- 注入 1（applicability `1 jmon` vast→`implemented`、basis→`—`）→ **rc=1**（`FAIL platform-derive`、`FAIL consistency`）；`cp` 还原 md5 `e748b7827b2bb85d3137fc6f3735f97e` → rc=0。
- 注入 2（矩阵首条 cfx1 `implemented` 行 vast→`implemented`）→ **rc=1**（`FAIL platform-derive`）；`cp` 还原 md5 `fd54f3a580ae0dcd97a79f7af8ff51dd` → rc=0。
- `make check-knowledge-refs` → rc=2：2 条均为 `m20-infra-007` 任务书的运行期目录引用（HEAD 基线同 2 条，本件新增 0），KNOWN-RED。
**新发现/坑**：① 原 `consistency` 断言「`arch=implemented` 不得三平台全未实现」与用户裁定直接冲突（cfx1 三平台均不实现），不改 checker 无法 rc=0；已最小改为「三平台全未实现时每平台须有可解析 basis」，仍保留可达 FAIL（删 basis 即红）。② `contract-see §3`/`Kaiwu §3` 仍写 Vast 实现 cfx1，矩阵按用户裁定先行，spec 面待同步（本件禁改）。
**遗留问题**：checker 超出任务书「不改」范围（必要偏离，请主会话/审查者裁定是否接受）；spec/契约的 cfx1 Vast 表述待同步；gem5 仍实现 cfx1，属引擎侧跟进、另立任务。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 全 64 行改 vast（含 16 行 arch=reserved）是否必要 | ✅已修 | 不仅 48 行 implemented；reserved 行也改，否则 platform-derive 红 | checker rc=0；`64/64` 行 vast=not-applicable |
| checker 放宽后是否会掩盖“全未实现” | ✅已修 | 全未实现时逐平台校验 basis，缺失即 FAIL | 注入 1 置 basis=— → consistency 红（2 FAIL） |
| basis 引用与用户裁定冲突 | ✅已修 | basis 保留 `contract-see §3` + 用户裁定，note 写明待同步 | applicability-basis/note 检查 PASS |
| 历史实测是否被改写 | ✅已修 | 只在结论 1 加裁定说明，保留原实测 | `report-history-note` PASS |
| `check-knowledge-refs` 基线红 | ⏸延后 | 属 `m20-infra-007` 范围，不改 | HEAD 与本件同为同 2 条 |

**判决**：所有本件 finding 已处置，状态置 `待验收`。

### 第 1 轮 reviewer 验收

**重跑记录（均 reviewer 本人执行，命令取真实退出码）**
1. `python3 tools/integ/check_cfx_coverage.py` → **rc=0**、10 项 PASS；`INFO cfx01 jmon: tiny=0, vast=0, qemu_user=0`；
   `platform-derive: 753 rows … (1 documented exception)`、`consistency: … (48 row(s) documented as implemented on no platform)`。
2. 证据脚本（运行期证据目录内 `run.sh`）→ **rc=0**、`13/13 PASS`、`EVIDENCE: PASS`；`restore-md5=e748b7827b2bb85d3137fc6f3735f97e`、
   `restore-matrix-md5=fd54f3a580ae0dcd97a79f7af8ff51dd`，与完成区所记 md5 逐字相同。
3. 矩阵核：cfx1 共 **64 行**（48 `arch=implemented` + 16 `reserved`），`vast` 全 `not-applicable`（64/64）；
   `tiny` 列与 HEAD 逐行 `diff` 相同；`git diff` 变更行 `cut -f2 | sort -u` 仅 `jmon`，其它 cfx 未动。
4. 注入（`cp` 备份 + md5 还原，串行执行）：
   - INJ1 applicability `1 jmon` vast→`implemented`、basis→`—` ⇒ **rc=1**，`FAIL platform-derive`(64) + `FAIL consistency`(48)；还原回 rc=0。
   - INJ2 矩阵首条 cfx1 行 vast→`implemented` ⇒ **rc=1**，`FAIL applicability` + `FAIL platform-derive` + `FAIL consistency`；还原回 rc=0。
   - INJ3（补测新分支自身）仅 `basis_vast`→`—` ⇒ **rc=1**，`FAIL consistency: implemented nowhere without basis for ['vast']`；
     INJ4 basis→不可解析引用 ⇒ **rc=1** 同两项 ⇒「无依据/依据不可解析的 not-applicable」在断言级可红。
   - 全部还原后两文件 md5 = 注入前值、checker rc=0（中途一次并行注入互相干扰，已串行重跑并核对现场）。
5. `make check-knowledge-refs` → **rc=2**，2 条红均出自 `m20-infra-007` 任务书第 49/51 行的运行期日志目录引用；
   该文件不在本件变更集（`git diff --name-only` 不含）⇒ 基线红、本件新增 0。

**约束核验**
- 矩阵/适用性/README/three-way-report 同步 ✅（README Vast 段改「10 个非 reserved cfx + cfx1 裁定」；报告保留原实测并加裁定注）；
  `basis_vast` 含「用户 2026-11-29」+ 可解析 `contract-see §3` ✅。
- 范围 ✅：`git status --porcelain -uall` 仅 6 项 = 4 个 cfx 数据/说明 + checker + 本任务书；无 `spec/`、`.tao/contracts/`、引擎改动 ✅。
- 不改引擎 ✅；完成区 11 行 ≤30、任务书全文无运行期路径（`.work`/`/tmp`/绝对路径扫描 rc=1）✅；证据脚本落在运行期证据目录 ✅。
- **checker 偏离（任务书写「只重跑不改」）**：reviewer 判 **接受**——原断言「`arch=implemented` 不得三平台全未实现」与用户裁定直接冲突，
  不改无法 rc=0；改后为「三平台全未实现 ⇒ 每平台须有可解析 basis」，**非放宽**：`has_basis`+`basis_error` 双重校验，INJ3/INJ4 实测可红，
  原「实现方之外须显式 basis」分支未动，`documented_nowhere` 计数现场派生。
  **建议**：不采用 checker 内 cfx1 特例白名单（checker 应数据驱动，写死 ID 会在 cfx1 将来实现或再裁定时漂移）；若要收紧，
  把「documented_nowhere 的 cfxha 集合 = {1}」作为数据侧期望写进 README/门控，而非硬编码进代码。
- issue 处置建议（本件未改 `issues-m20.yaml`，由主会话执行）：`ISS-m20-017` **整条可关**（其处置本就含「或按用户裁定改矩阵」）；
  `ISS-m20-018` 仅关 **③ Vast cfx1 jmon**，① RTL Vast cfx3/cfx4 mode rows、② RTL Tiny cfx3/cfx63 **仍开**。

**判决：Accepted**（engineer 未提交，提交由 architect 执行）
