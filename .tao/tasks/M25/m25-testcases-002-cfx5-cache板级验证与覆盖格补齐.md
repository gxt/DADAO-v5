# m25-testcases-002: cfx5 cache 板级验证与覆盖格补齐

**模块**：testcases
**项目里程碑**：M25
**依赖**：无
**可并行分片**：否（板级单板 + board runner/覆盖矩阵）
**预估**：3–6 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-22 批准 M25 含板级验证：补齐 `discussing.md`「M23/M24 归档遗留」的 Vast `cfx5 cache` board missing 格（当前 `tdd/arch/cfx-coverage` 矩阵 67 implemented / 3 missing / 2 n-a；另 2 格为 `cfx61 uart` 的 tests-arch/board，与待裁 `cfx_uart` 绑定，不在本任务范围）。

现状：`tdd/unit/host/board_cfx_run.py` 的 `REGISTRY` 尚无 cache/cfx5 注册项；cfx5 已有三方用例（`tdd/arch/cache/` 的 `arch-cache-001..004`、`cache_oracle.py` 单真源、`cache_rtl.S` RTL 承载）与板上 Vast FPGA 交付契约（`sdd/spec/Kaiwu`：power→hmon、hypv、EXIT_BLOCK at hmon+0x30、签名 at hmon+0x1000、无 semihosting）。M22 曾记录过未入库的一次性 cfx5 板上寄存器面探针 PASS（参考归档记录即可，不复用未入库脚本）。

## 目标 / 范围

1. 在 `tdd/unit/host/board_cfx_run.py` 增加 `cache`（cfx5）板级注册项与必要 defsym/载体适配：至少覆盖 `arch-cache-001`、`arch-cache-002`（若载体可自然覆盖 `arch-cache-003` 拒绝面可一并纳入；`arch-cache-004` 的 cache-model=off 无 RTL/板级开关，不纳入并在备注说明）。签名期望必须来自现有 `tdd/arch/cache/cache_oracle.py`（或同真源派生），槽序/期望不改、不新增语义；板上交付按 `sdd/spec/Kaiwu`（可使用现有 RTL 载体加板级收尾开关或新增板级载体，文件落 `tdd/arch/cache/` 或 `tdd/ee-vast/`，选择理由写入完成区）。
2. `--selftest` 覆盖新增 cache case：正常 PASS、翻转槽 FAIL（无硬件可跑）；`--list` 列出新增 case；既有 9 个注册项（含 ddr）selftest 回归不破。
3. 更新 `tdd/arch/cfx-coverage.tsv` 与 `tdd/arch/cfx-coverage.md`：Vast `cfx5 cache` 的 board 格 missing→implemented（证据含 `board_cfx_run.py` 新注册行/载体文件行号锚点），汇总改为 68 implemented / 2 missing / 2 n-a（现场统计），同步结论/遗留 G1 表述；全表 72 格证据 `文件:行号:锚点` 必须逐项命中现行树（证据脚本现场校验，不只抽样）。
4. 真板上板验证：用 `tdd/unit/host/board_cfx_run.py --case <新增 case>` 在真实 Kaiwu-Vast FPGA 上跑通（走既有 `board_common.Board` / `.dadao/board.lock` 串行；新 attempt 按 `Process-07 §5d`，不覆盖既有 attempt；`--max-reburn` ≤3）。记录 `PROGRAM OK`、`EXITBLOCK`、签名与 oracle 一致与真实退出码；如板不可达或需上下电/物理复位，保留现场并在「待裁定」/完成区如实记录，不得伪报 PASS。
5. 可达 FAIL 注入（独立 phase 目录；`cp`+md5 还原）：至少 2 路，如 ① selftest 翻转新 case 期望槽 ⇒ FAIL；② 板级载体/注册项注入一处语义错误或 oracle 槽错 ⇒ 上板或 `--sim-preflight`/selftest FAIL，还原后回绿。
6. 不改 spec/contracts/其它 cfx/`arch-cache-*` 期望/`tdd/arch.yaml`（除非确需登记既有 case，须说明并最小化）；不改 RTL/chipyard。

## 验收标准

1. 新增注册项/载体/覆盖矩阵改动仅限允许文件（+任务书）；`python3 tdd/unit/host/board_cfx_run.py --selftest` rc=0 且覆盖新 case 与翻转槽 FAIL；`--list` 含新 case。
2. 真板运行 rc=0：新 case PASS，签名与 `cache_oracle` 期望逐槽一致，`EXITBLOCK`/`PROGRAM OK`/bit md5 与当前交付 bit 绑定记录一致（如用既有 current bit，记录路径/来源/md5 并核对与主树证据一致；如需重烧/新 bit 记录构建来源与 md5，禁报旧 bit 为当前 RTL 证据）。
3. `cfx-coverage` tsv/md 一致：72 格、68/2/2，全部证据锚点现场命中，新增 missing 只余 cfx61 uart 两格；注入（改错某锚点/计数）可 FAIL 并还原回绿。
4. 一键证据脚本落运行期证据目录内的 `run.sh`：默认段与注入段 rc=0；主工作树执行拒绝 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD`（`BASE=$(git merge-base HEAD master)`）仅含声明文件。
5. 门控：`check-tests-index`、`check-inst-headers`（若动 inst 不涉及）、`check-arch-self-test`、`check-task-number-refs --check`、`check-milestone-residue --check`、`check-manifests-guard`、`check-dirs`、`check-knowledge-refs`（基线红按逐行 diff 归因）、`make check`（既有红逐行归因）。
6. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；不 commit/push。

## 约束

- 允许改：`tdd/unit/host/board_cfx_run.py`、`tdd/arch/cache/`（新增/最小扩展载体或 oracle 辅助，不改既有期望值）、`tdd/ee-vast/`（如新增板级载体必要）、`tdd/arch/cfx-coverage.{tsv,md}`、本任务书；不改 spec/contracts/RTL/chipyard/其它 cfx/宏/inst 向量。
- 板级按 `Process-07 §5d`：远程板机串行、最小载荷、`--max-reburn` ≤3；烧录/JTAG 重配置可远程自动，上下电/物理拔插/物理复位须用户在场确认；不得同时运行其他板上任务。
- 不 commit/push；注入还原禁 `git checkout/restore/stash`；临时目录与日志命名按 `AGENTS.md` §8；注释按 `AGENTS.md` §9。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**新发现/坑**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
