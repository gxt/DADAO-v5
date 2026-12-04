# m20-testcases-056: smoke 代表集按三平台重选

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-infra-012`（L2/L3 四引擎抽样已落地，每路每 corpus ≥1 例）
**可并行分片**：否（单点：`tests/arch.yaml` + `Makefile` `_locked-check-arch-smoke` + `l2_run.py` arch qemu 池 + 文档，单一写者强串行）
**预估**：3–5 h
**档位**：中改（复核 ≤40 min）
**状态**：待验收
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

**测试结果**：通过 16/16；失败原因：无（证据 `run.sh` 的 `run6`/`run6-inj` 两 phase 全绿）。
**修改文件**：`Makefile`、`tests/arch.yaml`、`tests/arch/PLAN.md`、`tools/testcases/check_tests_index.py`、本任务书
**验收结果**：
- 返工基线：`git merge master` 到 `7d2b55e9e`（含 `m20-testcases-057` 的 `profiles` schema、058 与 chipyard-019）；本任务在其上重做，arch 条目 `profiles: [vast]` 原样保留；`smoke_platforms` 作为 `profiles` 之外的 arch 附加可选字段并入 057 白名单（profiles 校验未改）。
- 选例（同首轮，按新 schema 重落）：QEMU 11 例 = umon-001/003/005/010、umon-011、ptw-002、ptw-011、cache-001、hart-001、pmem-001、time-001；gem5 2 例 = ptw-002（timing，3 槽）+ cache-001（timing+caches，21 槽）；chipyard 2 例 = ptw-006（A/D 回写签名）+ cache-001（cfx5 阵列面）。
- `check-arch-smoke` rc=0，QEMU 段墙钟 78 s（≤300 s；另一次含 install 前置/排队的实测 281 s，不用于判据）。
- `check-arch-smoke-gem5` rc=0；`check-arch-smoke-chipyard` rc=0（用 master patch set 重建的私有 Vast sim，guard 窗口 md5 `51f62459…` == canonical）。
- `check-tests-index`（含 `--self-test` 51 例）、`check-patch-tree`（12 sets / 485 patches，默认共享源树）、`check-issues` 均 rc=0。
- 注入：删全部 gem5 代表例 ⇒ gem5 门控 rc≠0（空代表集消息）；`cp`+md5 还原（md5 回 `fe178548…`）⇒ 回绿 rc=0；证据分 `run6` / `run6-inj` 独立 phase。
- 证据：运行期证据目录内的 `run.sh`（主工作树拒绝执行 rc=2）；状态 `待验收`；未提交 git。
**新发现/坑**：① **schema 并行教训**：057 与本任务并行改同一索引；本任务首轮基于 e966 旧 schema（platforms/machine）落盘，返工为 `profiles` + `smoke_platforms`。跨 schema 任务应在目标 schema 合入后再落，或先 merge 再实现（任务书写的「单一写者强串行」与实际并行不符）。② chipyard 共享源树曾被在途任务以未合并补丁集重放，默认 `check-patch-tree` 短暂红；chipyard-019 合入后回 485/0。③ 私有 sim 重建：Java 17、`RISCV` 作 make 变量传入、firtool 1.62.1 入 PATH；hex 资源随 `.classpath_cache/chipyard.jar` 打包，换 hex 必须删 jar 重 assembly + elab。④ `run_arch --cache-model` 不向 driver 透传（ctx 未带）；故 PTW 走 timing、cache 走 case 级 caches。
**遗留问题**：无（`check-patch-tree` 默认在 chipyard-019 合入后已 485/0；`check-private-dirs`/`check-run-artifacts` 的既有环境红不属于本任务文件）。
**复核**：第 1 轮 Needs Revision（分支基/profiles schema）→ 第 2 轮 Accepted（2026-12-04；QEMU 71 s、gem5/chipyard 各 2 例、485/0、注入空集 rc=2/还原绿）

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-04）

自主逐行审查新增 Makefile 两目标、`tests/arch.yaml` 字段/选例、`check_tests_index.py` 校验与 self-test、`PLAN.md` 口径。判决：无未修 finding。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 self-test「重复 smoke_platforms」注入假绿（PyYAML 重复键取后值 ⇒ rc=0） | ✅已修 | 删该注入，改「非字符串值」注入 | self-test rc=0 |
| F2 Makefile `$(shell python -c …)` 被 make 括号截断 | ✅已修 | 改为 recipe 内 `$$(python3 -c …)` 现场派生 | 两门控按 yaml 派生 2 例、rc=0 |
| F3 证据 log/work 目录不能分 phase | ✅已修 | 三变量改 `?=` | `runN` / `runN-inj` 目录独立 |
| F4 误在主工作树编辑 3 文件 | ✅已修 | cp 回任务树；主树用 HEAD blob `cp`+md5 还原（非 git 还原） | 主树 `git status` 干净；md5 对账 |
| F5 `--cache-model on` 未使 ptw-002 开 caches（`ctx` 不透传） | ✅已修（口径） | 去掉误导 flag；PTW timing、cache 走 case 级 caches | gem5 实测 rc=0；新发现④ |
| F6 共享 sim TLROM 与 canonical 差 2 B | ⏸延后 | 用私有 sim 作证据；组件漂移留主线 | guard 全等；chipyard rc=0 |

### 第 2 轮 engineer 自审（2026-12-04，返工）

复核意见两条阻断均成立：分支基落后 + 与 057 的 `profiles` schema 冲突。处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F8 首轮基于 e966 旧 schema（platforms/machine） | ✅已修 | merge master `7d2b55e9e`；arch.yaml 以 `profiles: [vast]` 重落；`smoke_platforms` 只加进 arch 白名单 | index rc=0、self-test 51 例 rc=0 |
| F9 完成区旧结论「主树 replay 后 485/0」 | ✅已修 | 按现场重写；chipyard-019 合入后默认 `check-patch-tree` 实测 485/0 | 485 patches OK、rc=0 |
| F10 任务书称单一写者强串行，实际与 057/058 并行 | ✅已修（教训） | 记入「新发现①」 | — |
| F11 Makefile 冲突（master 新增 linux-shell 等） | ✅已修 | 以 master Makefile 为底重放三个改动块 | 三门控实跑 rc=0 |
| F12 QEMU 墙钟含 gate 排队/install 前置 ⇒ 判据误导 | ✅已修 | 证据先取 gate 锁再计时；干净复跑 78 s | run6 QEMU 78 s |
| F13 私有 sim 首次重建仍嵌旧 hex（classpath jar 缓存） | ✅已修 | 删 `.classpath_cache` 重 assembly + elab | guard `51f62459…` == canonical |

### 第 2 轮 reviewer 验收（2026-12-04）

**判决：Accepted**（第 1 轮两条阻断均已消除；以下全部为本人重跑，退出码取被检命令自身）
- **schema 合并**：`tests/arch.yaml` 50 条全 `profiles: [vast]`，无 `machine`/`platforms` 残留；`smoke_platforms` 仅加进 `ALLOWED_FIELDS["arch"]`，057 的 profiles 校验零改动；`check-tests-index` rc=0（515 条）、`--self-test` rc=0 **51/51**（新增 8 类注入 case21–28 全 rc=1；057 的 `[user]`/`[tiny,user]`/`[windows]`/arch 非 vast/缺 profiles 注入仍 rc=1）
- **选例**：QEMU 11 / gem5 2（ptw-002、cache-001）/ chipyard 2（ptw-006、cache-001）；`cache-003/004`=full；已知红 power-001/002、umon-012/013 不在任一集合；`level: smoke` 无缺 qemu、`full` 无含 qemu
- **自跑**：`check-arch-smoke` rc=0、71 s、`run_arch: PASS（11 case × 1 平台）`；`-gem5` rc=0 `PASS (2 case(s))`（3/21 槽）；`-chipyard` rc=0 `PASS (2 case(s))`，**默认共享 sim**（未设 `CHIPYARD_SIM`），guard 窗口 `[0,0xe048) md5 51f624596669936ad72e0c7925d2862d` 与我按 canonical `bootrom_vast.bin` 独立复算值一致；`check-patch-tree` rc=0 `12 patch set(s), 485 patches OK`（阻断 1 消除：分支已同步 master `7d2b55e9e`）
- **静态**：`check_issues.py` rc=0（4 open / 206 closed）、`check-writer-guards` rc=0（35/35）、`check-knowledge-refs` rc=0
- **独立注入（`cp`+md5，禁 git 还原）**：删全部 gem5 代表例（2 条）⇒ `check-arch-smoke-gem5` rc=2「无 smoke_platforms 含 gem5 的代表例」；`cp` 还原 md5 回 `fe178548…` 与注入前逐字相同 ⇒ 复跑 rc=0 `PASS (2 case(s))`
- **约束**：变更集恰 5 文件与完成区一致；`spec/`·`contracts/`·`components/`·`manifests/`·`.tao/contracts/` 零改动；`.work`/`.dadao` 为主树软链；未提交 git（HEAD 仍 `7d2b55e9e`、无暂存）；无 `checkout/restore/stash`、无 `pkill -f`；完成区 14 行 ≤30、任务书无运行期路径；审阅前后 `git status` + `md5sum -c` 对账全 OK。无遗留 finding。
