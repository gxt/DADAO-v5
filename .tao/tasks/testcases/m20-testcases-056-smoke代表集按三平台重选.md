# m20-testcases-056: smoke 代表集按三平台重选

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-infra-012`（L2/L3 四引擎抽样已落地，每路每 corpus ≥1 例）
**可并行分片**：否（单点：`tests/arch.yaml` + `Makefile` `_locked-check-arch-smoke` + `l2_run.py` arch qemu 池 + 文档，单一写者强串行）
**预估**：3–5 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（QEMU/gem5/chipyard 三承载；chipyard RTL 不进 L2/L3，按需私有 sim 证据）

## 背景

`discussing.md`「check-arch-smoke 与 check-arch 的代表集重选」待办（用户 2026-11-22 选 A，至今无独立任务书）。现状：

- `check-arch-smoke` 与 `check-arch` 共用同一代表集（`tests/arch.yaml` 的 `level: smoke`），smoke 只跑 `--level smoke --platforms qemu --cache-model off`——**三承载里只有 QEMU 有 smoke 代表集**，gem5 的 timing/caches 语义、chipyard RTL 的 cfx/umon 路径在 smoke 层完全缺位。
- 现 `level: smoke` 共 12 条：`arch-umon-001`..`010`（perm/reserved/semihosting/trap）+ `arch-cache-003`（拒绝面）+ `arch-cache-004`（`cache-model=off` 机器维度）。`check-arch`（L3）跑 `--level all` 全量（QEMU）。
- cfx5 的 `on` 用例走按需 `check-arch-vast`（RTL 后端，`m16-chipyard-018` 承担；**尚未成为 Makefile 目标**），RTL 仿真不进 L2/L3。
- `m20-infra-012` 已把 gem5/chipyard 纳入 L2/L3 的**四引擎抽样**（每路每 corpus ≥1 例），但那是「seed 抽样覆盖」，不是「smoke 代表集」——smoke 代表集按 QEMU/gem5/RTL 各自重选的口径仍未落地。

## 目标 / 口径（用户 2026-11-22 选 A）

smoke 代表集**按三平台分开**，每平台**少量但覆盖该平台独有的语义**，不追求数量：

- **QEMU**：全功能（功能完备、最快，smoke 覆盖语义面稍广）；`check-arch-smoke` QEMU 段控制在 ≤5 min（L2 300 s 护栏口径）。
- **gem5**：timing/caches 的 **PTW / cache 路径**（gem5 独有价值 = `--cpu-type timing` + `--caches` 的时序/TLB/cache 建模，QEMU 与 RTL 都测不到）。
- **chipyard RTL**：**cfx / umon 路径**（RTL 独有 = 真实 cfx 通道/umon 指令语义，QEMU/gem5 是功能近似）。

> 平台语义差异：QEMU/gem5 是功能近似，chipyard RTL 是真实 cfx 通道——「逐槽签名三平台一致」只在功能重叠处成立；三平台 smoke 各测其独有路径，**不要求三平台同一集合**。

## 范围

1. **盘点**：现 `check-arch-smoke` 代表集（`tests/arch.yaml` 全部 `level: smoke` 12 条）与 `tests/arch.yaml` 的 `level`/`platforms` 现状；`Makefile` `_locked-check-arch-smoke`（[1/3] `run_arch --level smoke --platforms qemu --cache-model off` + [2/3] 25-service + [3/3] PTW/TLB carrier）、L2 `l2_run.py` arch qemu 池（`level: smoke`）、L3 `l3_run.py` 的 `arch` cell（qemu 全量 / gem5 FS atomic+timing / chipyard Vast 抽样）。
2. **按口径重选**：三平台分开、每平台少量但覆盖独有语义（QEMU 全功能、gem5 timing/caches 的 PTW/cache、chipyard RTL 的 cfx/umon），不追求数量；给出每平台代表例清单与选例理由。**选例结果作为本件中间产物，最终落 `tests/arch.yaml` 前经用户/主会话确认**（`discussing.md` 原口径「选完由用户确认」）。chipyard 代表例须从 RTL 实际可跑的 cfx 选（PLAN.md §10 记录 RTL 缺口：cfx0/2/15/32/34 完全缺、cfx5 只有阵列面）。
3. **更新**：`tests/arch.yaml` 的 `level: smoke` 与 Makefile 代表集。现 `level: smoke` + `--platforms` 只表达「该 case 在三平台跑 / 只 QEMU」，**不原生表达「每平台各自代表集」**——须确定表达方式（扩字段 / 分 smoke 层级 / Makefile 分平台目标 / 挂 l2·l3 arch cell），并保持 `check-tests-index`（L1 静态）对 `machine`/`kind`/字段白名单的校验同步（如字段需要）。
4. **文档**：`docs/Process-07`（L2/L3 门控分层里 arch smoke 口径）或 `tests/arch/PLAN.md`（arch scope 落点）记「三平台分开重选」口径与理由。

## 验收标准

1. `make check-arch-smoke`（QEMU 段）rc=0，墙钟 ≤5 min（或按现 300 s 护栏口径），日志贴真实 rc 与墙钟。
2. gem5 / chipyard 各自代表例 `run_arch --platforms gem5[,chipyard]` **真实 rc=0**（无 Vast 红——不选已知红例如 `arch-cache-003/004`、`arch-power-001/002`、`arch-umon-012/013`）；若受 sim 重建影响，用私有 sim 证据并写明（证据须真实构建/运行，禁伪造）。
3. 注入：删某平台全部代表例 ⇒ 对应门控**能红**（可达 FAIL；计数现场派生，禁写死条数）；`cp`+md5 还原回绿（禁 git 还原）。
4. `check-tests-index` / `check-patch-tree` / `check-issues` rc=0。
5. 证据 `run.sh`（主工作树拒绝执行 rc=2）；不提交 git；完成区 ≤30 行；日志命名 `<TASK-ID>-<purpose>.log`（如 `m20-testcases-056-smoke-qemu.log`）。

## 约束

独立 worktree（分支 `m20-testcases-056`）；只改 `tests/arch.yaml` + `Makefile`（arch smoke 相关目标/变量）+ `l2_run.py`（如改 arch qemu 池）+ `docs/Process-07` / `tests/arch/PLAN.md`（文档）+ `check-tests-index`（如字段白名单需要）+ 本任务书；**不改** spec/契约/RTL 语义/期望值（`contracts/`、`spec/`、`components/` 零改动）；`cp`+md5 还原，禁 git 还原；不提交 git；任务树 `.work`/`.dadao` 必须主工作树软链；完成区 ≤30 行、无运行期路径。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
