# m25-testcases-002: cfx5 cache 板级验证与覆盖格补齐

**模块**：testcases
**项目里程碑**：M25
**依赖**：无
**可并行分片**：否（板级单板 + board runner/覆盖矩阵）
**预估**：3–6 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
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

**测试结果**：通过 36/36（运行期证据目录内 `run.sh` 默认段 16/16 + 注入段 20/20，rc=0；主工作树执行拒绝 rc=2）。
**修改文件**：`tdd/unit/host/board_cfx_run.py`、`tdd/arch/cache/cache_rtl.S`、`tdd/arch/cache/cache_rtl.lds`、`tdd/arch/cfx-coverage.tsv`、`tdd/arch/cfx-coverage.md`、本任务书。
**验收结果**：
- 注册/载体：`board_cfx_run.py` 新增 `cache` 注册项（`arch-cache-001/002/003`，`arch-cache-004` 因 `cache-model=off` 无板级开关不纳入）；`cache_rtl.S` 增 `TBOARD` 收尾并在运行期用 `cfx_pmem` DMA 建页表（板级无 `+loadmem`）；`cache_rtl.lds` 改为 hmon 窗口单段布局。
- `board_cfx_run.py --selftest` rc=0（新 case 正常 PASS、翻转槽 FAIL；既有 9 项回归不破）；`--list` 列出 3 条 cache；`check_cache_rtl.py --selfcheck` 与 `--only arch-cache-001/002/003 --mode hmon` 均 rc=0；`--sim-preflight` 3/3 PASS。
- 真板：`fire` 新 attempt 目录 3/3 PASS（attempts=1、exit=0、`EXITBLOCK 00000000000200260000000000000000`、签名与 `cache_oracle.expected()` 逐字节一致 21/12/16 槽）；三条 `PROGRAM OK`；bit 绑定当前 RTL Wuming Vast 50MHz（md5 `b7f3d3ea2b86d5282a0fd3f82d613a7a`、8951988 B、payload `e965304216b8`、`current-rtl`），本机与板端 md5 一致；`--max-reburn 3`，未做上下电/物理复位。
- 覆盖矩阵：72 格现场统计 68 implemented / 2 missing / 2 n-a；全表 72 行 261 个证据锚点/absent 现场命中；md↔tsv 逐行一致；仅余 cfx61 uart 两格 missing；注入坏锚点/坏计数均 FAIL 后 `cp`+md5 还原回绿。
- 注入：4 路（selftest 翻转槽失效、载体 `SIGUPD` 语义错、覆盖锚点错、覆盖计数错）独立 phase 目录，均 red→还原→green；默认证据未被改写。
- 门控：`check-tests-index`、`check-inst-headers`、`check-arch-self-test`（`run_arch.py --self-test`）、`check-task-number-refs --check`、`check-milestone-residue --check`、`check-manifests-guard`、`check-dirs` 全 rc=0。`make check` / `make -k check` rc=2：仅 `check-knowledge-refs` 基线红（`discussing.md:15 contract-uart.md`，与 BASE 逐行 diff 相同）与 `check-run-artifacts` 2 条他任务（m25-testcases-001）非法日志名；其余全 PASS。
**新发现/坑**：
- 首版 `cache_rtl.lds` 以低 VMA 段承载页表，`board_cfx_run` 的 `llvm-objcopy -O binary` 报内存分配失败 rc=2；改运行期 `cfx_pmem` DMA 建页表与单段 lds 后 1 次重试通过。
- 原覆盖矩阵多数证据行号已漂移（86 个锚点未命中现行树）；已按现场锚点刷新 tsv/md 全部 72 行。
- 注入脚本首轮覆盖锚点模式带尾换行使 mutate 0 命中；改为不含换行后注入段 1 次重试 rc=0。
- `board_cfx_run.py` 旧默认 bit 路径不存在；本次显式传当前 RTL 交付 bit 并绑定 md5/来源，未报旧 bit 为当前 RTL 证据。
**遗留问题**：无未完成验收项；`arch-cache-004` 无板级 `cache-model=off` 开关、cfx61 uart 两格 missing 均在任务范围外保持原状；`check-run-artifacts` 红属并行任务 m25-testcases-001 日志，待其收尾清理。

## 审阅记录

### 第 1 轮 engineer 自审

审查范围：`board_cfx_run.py`、`cache_rtl.S`、`cache_rtl.lds`、`cfx-coverage.{tsv,md}`、本任务书；逐行核对槽体/期望同源、Process-07 §5d、还原纪律与注释规则。
- 逻辑：`cache_rtl.S` 页表运行期 DMA 与 `cache_oracle.rtl_include` 同源（`PTE_L1/DATA/CODE`），board/sim 同槽体；`_cache_defsyms` 映射 001/002/003→CCASE 1/2/3、TMODE=3、TBOARD；`build()` 的 `-I work` 仅在 `oracle_inc` 时生成 include；selftest 新增缓存镜像构建/期望槽数断言。sim-preflight 3/3、`check_cache_rtl` hmon 3/3 实测 PASS，板 3/3 实测 PASS，期望未改动。
- 设计/注释：只改必要载体与注册项；新注释为契约/硬件事实（无 task 号/日期/辩解句）；lds 单段布局消除 `+loadmem` 路径差异。
- 防造假：证据脚本断言均现场执行；注入均独立 phase、md5 前后对账、cp 还原；板级签名由 `cache_oracle.expected()` 现场重算逐字节比对；bit 绑定 md5/来源/远端 README 与 PROGRAM OK 实核。
| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 首版 lds 低 VMA 页表使 board sim-preflight objcopy 失败 | ✅已修 | 页表改为运行期 `cfx_pmem` DMA，lds 改单段 hmon 布局 | sim-preflight 3/3 + check_cache_rtl hmon 3/3 PASS |
| F2 72 格证据行号漂移 86 个锚点 | ✅已修 | 按现行树刷新 tsv/md 全部锚点与汇总 68/2/2 | check.py coverage 261 anchors/0 fails；md 72 行一致 |
| F3 覆盖注入模式带尾换行 mutate 未命中 | ✅已修 | 锚点替换串去尾换行 | run.sh --inject rc=0（20/20 PASS） |
| F4 旧默认 bit 路径不存在/他任务日志导致 make check 红 | ✅已处理 | 板测显式绑定当前 RTL bit；门控按 BASE 逐行归因他任务红 | 板 3/3 PASS + bit md5 绑定；check-knowledge-refs diff=0 |
判决：finding 全修/已归因，无未修项；`**状态**` 置 `待验收`。

### 第 1 轮 architect 提交与文件集审核

- 档位：`WIP:`（engineer 完成置「待验收」，reviewer 未验收）。
- 文件集对账：`git status -uall` 6 项（本任务书 + `board_cfx_run.py` + `cache_rtl.S` + `cache_rtl.lds` + `cfx-coverage.{tsv,md}`）与本件完成区「修改文件」逐项一致；`check.py changeset`（`uncommitted ∪ BASE..HEAD`，`BASE=git merge-base HEAD master`）extras=[]，无漏提/多提/越界；未改 spec/contracts/RTL/chipyard/其它 cfx/`arch-cache-*` 期望/`tdd/arch.yaml`。
- 语义核对①：板级页表由 `+loadmem` 改运行期 `cfx_pmem` DMA，内容同源（`PTE_L1/PTE_DATA/PTE_CODE`、`PAGE_L1E=0x8000`、`PAGE_L2=0x10000` 均来自 `cache_oracle.rtl_build_include`），L2[4]=PTE_DATA / L2[8]=PTE_CODE 与旧 `.pt_l1/.pt_l2` 逐项相同；`TBOARD` 默认 0，仿真槽语义未改。独立重跑：`--sim-preflight` 3/3 PASS（rc=0 slots=21/12/16）、`check_cache_rtl --selfcheck` PASS、`--selftest` PASS（新 case 正常 PASS + 翻转槽 FAIL + 既有 9 项回归）、`--list` 列 3 条 cache。
- 语义核对②：板级签名由 `cache_oracle.expected()` 现场重算，`check.py board` 逐字节比对 21/12/16 槽全 PASS。
- 覆盖矩阵：`check.py coverage` 72 行 68/2/2、261 锚点现场全命中、md↔tsv 逐行一致、missing 仅余 cfx61 uart 两格；cache board missing→implemented。
- 板级证据：bit md5 `b7f3d3ea2b86d5282a0fd3f82d613a7a`（8951988 B、payload `e965304216b8`、`current-rtl`，`bit-bindings.txt` 绑定）；3 case `PROGRAM OK`、`EXITBLOCK 00000000000200260000000000000000`、attempts=1、exit=0、`--max-reburn 3`、无上下电/物理复位；`board.rc`=0。
- 门控：`check-manifests-guard` PASS、`check-task-number-refs --check` PASS、`check-knowledge-refs` 仅基线红（`discussing.md:15 contract-uart.md`，非本件改动，逐行与 BASE 相同）。
- 提交：WIP（本件，含本记录；提交号回报主会话）。

### 第 1 轮 reviewer 验收

- 快检查（reviewer 实跑、退出码实测）：`python3 tdd/unit/host/board_cfx_run.py --selftest` rc=0（cache 001/002/003 正常 PASS + 翻转槽 10/3/1 FAIL + 既有 9 项回归 + `board_cfx_run: selftest PASS`）；`--list` rc=0 含 3 条 cache；`check_cache_rtl.py --selfcheck` rc=0；`--sim-preflight` 自选抽样 `arch-cache-002` rc=0 slots=12。
- 证据脚本审核：`run.sh` 由 cwd `git rev-parse --show-toplevel` 比 `git worktree list` 首项、相等即拒；断言/计数现场派生、变更集=未提交∪`BASE..HEAD`、注入用独立 phase 目录且 `cp`+md5 还原。重跑默认段 16/16 rc=0、`--inject` 20/20 rc=0（4 路红→还原→绿，`board.json` md5 前后同为 d23718afe6427633d7720e346857ff2e）；主工作树执行实测 `refusing to run in the main worktree` rc=2。
- 独立注入（自选第 5 路，非脚本内 4 路）：改 `board_cfx_run.py` 的 `_cache_defsyms` `arch-cache-002: 2→1` ⇒ `--selftest` rc=1，`[FAIL] cache defsyms case map (002=2, 003=3): actual=(CCASE=0x1,…)`；`cp` 还原后 md5 `0a8f555b50bf8bc9a04f16cb07f17016` 与注入前相等、`--selftest` rc=0、`git status --porcelain -uall` 空。
- 覆盖矩阵（`check.py coverage` 实跑）：261 锚点 0 fail、72 格 68/2/2、md↔tsv 0 mismatch、md 汇总 72/68/2/2 现场一致、missing 仅 cfx61 uart 两格、`cfx5 cache board=implemented`。
- 板级证据只读核对（未上板、未动板锁）：bit 现场 `md5sum`=b7f3d3ea2b86d5282a0fd3f82d613a7a、8951988 B，与 `binding.txt` 及绑定源 `current-rtl` 行一致；3 case attempts=1、`EXITBLOCK 00000000000200260000000000000000`、签名由 `cache_oracle.expected()` 现场重算逐字节一致（21/12/16 槽）；3 份 program 日志各 1 行真实 `PROGRAM OK` 且无 `PROGRAM ERROR`；`board.rc=0`；attempt 记录无上下电/物理复位痕迹、`--max-reburn 3`。
- 变更集：`BASE=git merge-base HEAD master`=1e85aa074，未提交 ∪ `BASE..HEAD` = 6 文件，与完成区「修改文件」逐项一致；无 spec/contracts/RTL/chipyard/`tdd/arch.yaml`/其它 cfx 越界；任务书完成区 15 行、全文无运行期与宿主绝对路径。
- 门控实跑：`check-tests-index`、`check-inst-headers`、`check-arch-self-test`（`run_arch.py --self-test`）、`check-task-number-refs --check`、`check-milestone-residue --check`、`check-manifests-guard`、`check-dirs` 全 rc=0。`make -k check` rc=2，3 红逐条归因：① `check-knowledge-refs` 悬空 1 条（`discussing.md:15 contract-uart.md`；该文件 BASE 即不存在、`discussing.md` 未进变更集 ⇒ 基线红）；② `check-run-artifacts` 2 条为他任务 m25-testcases-001 日志名；③ `check-patch-tree` 8 problem 全在 qemu/gem5——共享源树 07:15:55 被并行会话按 master 补丁集重放，而本分支 BASE 落后 master（`BASE..master` 恰含这 4 个 `sim/*/patches/**` 变更），与本任务变更集无关；chipyard 段 `--source-state` E1 OK、0 problem，重试 2 次同错。
- finding（文档级，不阻断，收尾改）：`board_cfx_run.py` selftest 注释称板级镜像用 `cache_board.lds`，实际 `build()` 板/仿真均用 `tdd/arch/cache/cache_rtl.lds`（仓库无该文件），仅 `TBOARD` 不同。
- 快照对账：验收前后 `git status --porcelain -uall` 均空；5 个改动代码/数据文件 md5 前后逐一相等（`board_cfx_run.py` 0a8f555b…、`cache_rtl.S` 0c5ec5c9…、`cache_rtl.lds` d2ae03b1…、`cfx-coverage.tsv` f0bc89f1…、`cfx-coverage.md` a5677cea…）；任务书 md5 因本记录写入而变化属预期。
- 判决：**Accepted** —— 快检查全量重跑通过；板级长跑证据按「输入绑定（chipyard E1 + bit md5 绑定）+ 自选抽样 + 独立注入」核过；3 个门控红均非本任务引入。

### 第 1 轮 architect 交叉复核

独立复核 reviewer 验收与任务书验收标准（抽核关键命令，不重跑全量）：

- 覆盖矩阵：`cfx-coverage.tsv` 现场统计 status 列 = 68 implemented / 2 missing / 2 n-a、数据行 72；`cfx-coverage.md` 汇总「共 72 格：implemented 68 / missing 2 / n-a 2」与 tsv 一致；2 个 missing 为 `cfx61 uart` 的 tests-arch/board 两格；`cfx5 cache board` 行已 implemented（`board_cfx_run.py:246:cache` 等锚点）。与验收标准第 3 条一致。
- 签名同源：`expected_signature()` 对 cache 走 `cache_oracle.expected(case_id, REPO)`（`board_cfx_run.py:321-323`），板/仿真同源；`_cache_defsyms` 仅 `CCASE/TMODE/TBOARD` 三开关，`TBOARD` 板=1/仿真=0，槽序/期望未新增语义。与验收标准第 2 条一致。
- 快检查复跑：`--selftest` rc=0（cache 001/002/003 正常 PASS + 翻转槽 FAIL + 既有 9 项回归 + `cache defsyms CCASE/TMODE/TBOARD` + `cache defsyms case map` + `board_cfx_run: selftest PASS`）；`--list` rc=0 含 3 条 cache（001/002/003）。与验收标准第 1 条一致。
- 变更集：`BASE=1e85aa074`，`BASE..HEAD` = 6 文件（本任务书 + `board_cfx_run.py` + `cache_rtl.S` + `cache_rtl.lds` + `cfx-coverage.tsv` + `cfx-coverage.md`），与完成区「修改文件」逐项一致；无 spec/contracts/RTL/chipyard/其它 cfx/`tdd/arch.yaml` 越界。
- finding 处置：reviewer 文档级 finding 属实——`REGISTRY["cache"]["lds"]` = `tdd/arch/cache/cache_rtl.lds`，`build()` 无条件用 `entry["lds"]`（`board_cfx_run.py:484`），仓库无 `cache_board.lds`；已将 selftest 注释（原「板级镜像用 `cache_board.lds`」）修正为「板/仿真镜像均用 `cache_rtl.lds`，仅 `TBOARD` 不同（板=1）」，重跑 `--selftest` rc=0。
- 判决：**确认 Accepted**（无补充发现，文档级 finding 已收尾修正）；提交号回报主会话。
