# m22-testcases-004: cfx62 time 的 RTL/FPGA 验证（第三个 cfx）

**模块**：testcases
**项目里程碑**：M22
**依赖**：`m22-testcases-003`（`board_cfx_run.py` 注册表化已验证）、`m22-fpga-001`（Vast 平台）
**可并行分片**：否（板级单板 + 用例单写者）
**预估**：6–10 h
**档位**：中改（用例 + 注册表扩展 + 编号订正，复核 ≤40 min）
**状态**：已验证
**派发条件**：无

## 背景

按 M22「逐个 cfx、每个在 FPGA 上验证后再下一个」，cfx3 已闭环，下一个是 **cfx62 time**。

现状：
- RTL 已实现（`cfx_time` = cfxha **62**：`cg10 rc0 time_freq`、`rc1 time_value`，RO、无中断；`WumingCore` 注入全局 cycles 计数器）。
- `tests/arch/time/` 已有 `arch-time-001/002`（`time_oracle.py` 为唯一期望来源），但部分文档/自检常量仍写 **cfxha 34**（盘点 G7；功能路径已是 62：`run_arch.py DIR_CFX`、`time_oracle.py` 现场派生、`check_time.py --cfx-access 62`）。
- 板级未验证；`board_cfx_run.py` 注册表已支持 power/hmon，需加 time。

## 目标

1. **cfx62 对账**：按 `DADAO-12 §4.9` 与 `Kaiwu §1.1`（Vast 8 KiB time SRAM）核对 RTL 寄存器面、RO 语义、`time_freq`/`time_value`、保留 rc；缺口按 spec 修（不扩大语义）。
2. **编号订正（G7）**：清掉 `tests/arch/time/` 及文档/自检里仍写 cfxha 34 的残留（README/expected/modes/`check_time*` 注释），统一为 62；不改功能路径（已是 62）。
3. **RTL 验证**：`run_arch --cfx 62 --platforms qemu,chipyard` 逐槽一致；覆盖 `time_freq`/RO 再读、`time_value` 单调/严格递增/增量有界/epoch、与 `cfx_hart cycle` 同基准、保留 rc/RO 写 ⇒ `CFXREG`。
4. **板级验证**：在 `board_cfx_run.py` 注册表加 time case；探针读 `time_freq`、两次 `time_value`（间隔已知指令数）与 `cfx_hart cycle`，判「单调/严格递增/增量有界/同基准」，签名按**关系**而非绝对时间值；`fire` 真实烧录/装载/回传。
5. **可达 FAIL**：① 仿真里把 `time_value` 改成不递增 ⇒ 红；② `time_freq`/RO 写被接受 ⇒ 红；`cp`+md5 还原后绿。
6. **注册表**：time case 走 `REGISTRY`，power/hmon 回归 PASS；`--list`/`--selftest` 覆盖三 cfx。

## 验收（逐条贴真实 rc/输出）

1. RTL：`run_arch --cfx 62 --platforms qemu,chipyard` rc=0；两平台签名逐字节一致；关键槽 `time_freq`、RO、保留 rc、同基准。
2. 板上：`board_cfx_run.py --case arch-time-001`（新 attempt）rc=0；贴 `PROGRAM OK`、原始 `EXITBLOCK`、签名与关系判据（两次读数、cycle 对照）。
3. 编号订正：`grep -rn "cfxha 34\|cfx34" tests/arch/time tests/arch/README.md tests/arch/PLAN.md` 非历史命中 0（历史任务书/归档除外）；`check_time*` 自检能抓 62。
4. 可达 FAIL ≥2 路（见目标 5）；注入/还原用 `cp`+md5。
5. 门控：`check-arch-self-test`、`check-tests-index`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0；`check-patch-tree` 分支落后红按主树 master 对照说明。
6. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-testcases-004`；补丁只 `make_patch` 导出。
- 板级按 `Process-07 §5d`：`fire:~/fpga/m22-testcases-004-<n>-<日期>/`、最小载荷、`--max-reburn` ≤3；用户已授权无需在场。
- 不改 cfx5/D-cache、不改 spec/ADR；不依赖 PA RAM/DDR。
- 完成区不写具体运行期路径。

## 待裁定

- 板级 time 签名的「关系判据」具体槽集（两次读数/cycle 差/增量上界）；默认沿用 `time_oracle.py` 的判据，板级只放宽「绝对时间值」。
- `time_freq` 在 FPGA 配置下的取值（50 MHz 核时钟 vs 1 GHz 名义）若与仿真不同，按板级实测记录，不改 spec。

## 完成区

**测试结果**：RTL 全绿（3 模式 × qemu+chipyard，combined rc=0，guard OK `39754eee…`；`signature_equal=true` 4 组：001 7 槽 56 B md5 `6b5b04fd…`、002 6 槽 48 B md5 `d89fab3b…`）；板上 3/3 PASS（`arch-time-001/002` + `arch-power-001` 回归，attempts=1，板签名 == oracle == QEMU == RTL 逐字节）；注入 2/2 红、还原重建后 2/2 绿；门控 6 项 + 2 自检 + 编号探针 rc=0。
**修改文件**：`tests/arch/time/{README.md,expected.yaml,check_time.py,check_time_rtl.py,time_oracle.py,time.body.S,time_rtl.S}`；`tests/arch/{README.md,PLAN.md,modes.yaml,run_arch.py,common/platform.py,cache/README.md,expected-divergences.yaml,cfx-coverage.md,cfx-coverage.tsv}`；`tests/arch.yaml`；`tests/unit/host/board_cfx_run.py`；本任务书。未改 spec/契约/组件补丁/cfx5。
**验收结果**：① RTL 关键槽 freq=1e9 两次、关系谓词 2–6 全 1、拒绝面 4×`CFXREG`(0x4)+freq_after=1e9；RTL trace 原始读数落日志（`time t0=… t1=… delta=0x151e cycle=…`）。② 板级 raw：`t0=0x8e968c9 t1=0x8e97de7 t2=0x8e97def cycle=0x8e97df2 delta=0x151e`（与仿真同值 ⇒ 已知指令间隔），`EXITBLOCK 00000000000200260000000000000000`，program log 两处 `PROGRAM OK`、载荷 md5 `ea08e893…`。③ 编号订正 33 处，`grep` 非历史命中 0；两自检打印 `cfxha=62`；别名表 62→34 的探针判红。④ I1（`time_value` 常 0）槽 3 红「未严格递增」、I2（cfx_time 写放行）槽 3/4 红。
**新发现/坑**：① 共享 Vast sim 落后于 canonical 固件（并行任务重建 bootrom 后未 elab）⇒ 按约束在私有 chipyard 树重建（elab+firtool+Verilator，guard 转 OK）；私有构建的 `GewuFile.sv` 与共享树逐字节相同（注入基线 md5 `80df11dd…`），差异只在 `SparseTLROM`；② `check_time_rtl --self-test` 在基线即红（合成 trace 写 `ha=34` 且把 `cfx_hart cg8 rc2` 当 cycle）⇒ 顺手订正；③ `time_freq` 是 RTL 名义常量 1 GHz，FPGA 50 MHz 下 `time_value` 仍按周期计数（与 cycle 同基准），真实 ns 与名义值不同 ⇒ 判据只做关系；④ 证据脚本若从自身路径推仓库根会落到主树（`.work` 软链），探针须由调用方传 ROOT；⑤ `check-private-dirs` 在主树/本分支同为 5 项陈旧私有目录（其它任务遗留，非本任务），属基线红待收尾清理。
**遗留问题**：① 共享 `sims/verilator` 需按新 canonical 刷新（影响所有用共享 sim 的 chipyard 腿；本任务未写共享树，用私有树）；② `time_freq` 名义值 vs FPGA 实际计数率建议 spec 侧裁定（本任务按「待裁定」默认不改）；③ hmon 本轮未上板重跑（003 已验；本轮 registry 回归走 `--list`/`--selftest`/`--sim-preflight`）；④ cfx5/D-cache/spec 未触碰。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-10）

**逐行审查**：`time_rtl.S`（TBOARD 收尾 + RAWDUMP 落点与槽流偏移）、`time_oracle.facts()`（spec↔别名表交叉校验）、两个自检（62 钉死与合成 trace）、`board_cfx_run.py`（注册表 defsyms/raw_cases 分派、关系复核路径、selftest 两向反例）、证据脚本（检查项可达 FAIL、注入还原用 `cp`+md5、私有 sim 推导）。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| `check_time_rtl --self-test` 在基线即红（合成 trace `ha=34`、把 `cfx_hart cg8 rc=2` 当 cycle ⇒ 取不到 cycle） | ✅已修 | 合成 trace 改 `ha=62` / `cfx_hart rc=4`，`trace_facts(tmp,62,15)` | `--self-test` PASS；`check-arch-self-test` rc=0 |
| 「cfxha=62」无机械判据，34↔62 漂移可再次发生 | ✅已修 | `facts()` 加 spec §1 ↔ `contract-cfx-aliases` 同号校验；两自检显式钉 62 | 别名表改 34 ⇒ `OracleError`（探针 rc=0 抓到），残留命中 0 |
| `expected_signature()` 按 cfx 名分支（reviewer F1），加 cfx 必须改函数 | ✅已修 | 改注册表驱动：有 `oracle` 键走 `oracle.expected()`，power 走 generator | selftest 三 cfx（power/hmon/time）signature PASS |
| 新增 002 后，主循环会对没有原始读数的 case 也读 `SIG+0x400` ⇒ 假红 | ✅已修 | 注册表 `raw_cases=("arch-time-001",)` 门控回读 | 板上 002 PASS 且无 raw 读取；selftest 覆盖 |
| 板上「关系判据」若只信探针谓词槽，等于自证 | ✅已修 | `time_rtl.S` RAWDUMP + 宿主用 `check_time_value` 独立复核 | 板上 `ok=True`；selftest「non-increasing / cycle-before / 短读」三路必红 |
| 共享 Vast sim 落后 canonical 固件（并行任务重建 bootrom 后未 elab）⇒ combined 命令红 | ✅已修（按约束） | 私有 chipyard 树重建 sim；run.sh 优先私有 sim | guard OK `39754eee…`；combined 三模式 rc=0 |
| 证据脚本从自身路径推仓库根会落到主树（`.work` 软链），drift 探针假绿 | ✅已修 | 探针由调用方传 `ROOT`（cwd 推） | 探针改前「NOT caught」、改后 rc=0 抓到 34 |
| 在证据脚本运行中编辑它（bash 逐段重读）⇒ run2 末段语法错误 | ✅已修 | 冻结脚本后重跑；脚本写完先 `bash -n` | run3 `SUMMARY: default ALL PASS`（EXIT=0） |
| README 把 `cfx_hart` 的 cycle 写成 `cg8 rc2`；`platform.py` 陈旧「cfx0/2/15/32 仍缺」 | ✅已修 | 改 `cg8 rc4`、改 `cfx0/2` | `check-arch-self-test` rc=0、`check-knowledge-refs` rc=0 |

**判决**：finding 全部已修（无延后/不修项），标「待验收」。

### 第 1 轮 reviewer 验收（2026-12-10）

**判决：Accepted**（下列各条均为 reviewer 本人重跑的真实 rc/输出，命令在仓库根执行，证据落运行期证据目录的默认段/注入段）

1. `bash 运行期证据目录内的 run.sh`（含板级）⇒ `SUMMARY: default ALL PASS`、`EXIT=0`、268 s；同脚本 `--inject` ⇒ `SUMMARY: inject ALL PASS`、`EXIT=0`、949 s；在主工作树执行同一脚本 ⇒ 打印 `refusing to run in the main worktree`、`rc=2`（拒跑判据在位）。
2. RTL 三模式 `run_arch --cfx 62 --platforms qemu,chipyard` rc=0；本人独立解析三份 `run.json` ⇒ `cross_platform.signature_equal=true` 共 4 组、`failures=[]`；独立算 md5：001 `6b5b04fd5c50ca5647bc3909fa8d571c`（56 B，qemu 腿 / combined-chipyard / RTL direct 三处同）、002 `d89fab3be86d3b5383297bcae4fb82bc`（48 B）。
3. 槽位独立解析：001 `[1e9,1e9,1,1,1,1,1]`（slot2–6 关系谓词全 1）、002 `[1e9,4,4,4,4,1e9]`；RTL direct trace 由我 grep 出 `t0=0x4429 t1=0x5947 t2=0x594f cycle=0x5952`（delta=0x151e），`time_oracle.check_time_value` 返回 `[]`；002 trace 的保留 rc 读与 RO 写全 `ok=0`、freq 读 `0x3b9aca00` 再读不变。
4. `check_time_rtl.py --self-test` rc=0（打印 `PASS cfxha=62`）、`check_time.py --selfcheck` rc=0（同打印 62）；基线红复现：把 HEAD 版合成 trace（`ha=34`、`cg8 rc2`）喂现 `trace_facts` ⇒ `cycles=[]`、断言必红 ⇒ 完成区「基线曾红已订正」属实。
5. 板级（本人新 attempt=8，取号由脚本自动）：3/3 PASS、`attempts=1`；md5 001 `6b5b04fd…`、002 `d89fab3b…`、power `4f91aee3…`，`board==oracle/qemu/chipyard` 全 True；原始读数 `t0=0x73a188f t1=0x73a2dad t2=0x73a2db5 cycle=0x73a2db8 delta=0x151e`，`check_time_value` 返回 `[]`（我另喂「cycle 早于 t2」「t1=t0」两条反例均判红）；`EXITBLOCK 00000000000200260000000000000000` 原文落盘于三 case 的 raw 记录；fire 上 3 个 program log 各 2 处 `PROGRAM OK`，载荷 md5 与本地一致 `ea08e893…`。
6. 编号：`grep -rn "cfxha 34\|cfx34" tests/arch/time tests/arch/README.md tests/arch/PLAN.md` 命中 0；别名探针 ⇒ `drift caught: spec §1 = 62，contract-cfx-aliases = 34` rc=0，反向 control（别名不改）⇒ `facts ok, time = 62` ⇒ 62 断言非恒真。
7. 注入 I1/I2（本人重跑）：I1 槽3=0 红「未严格递增 / 增量不合理」、I2 槽3+槽4=0 红，均 `rc=1 (want 1)`；两次还原 `GewuFile.sv` md5 回 `80df11dd…`、重建后 `rc=0`，两绿段 sim md5 同 `09567d09…`。
8. 我的独立注入（改 `tests/arch/time/time.body.S` 槽3 谓词恒 0，注入前 `cp` + md5 `1d1069c1…`）：`SKIP_BOARD=1` 跑同一脚本 ⇒ `EXIT=1`、34 行 FAIL（qemu 三模式 / 签名逐字节一致 / 关键槽 / combined 全红）；`cp` 还原后 md5 与注入前相同，重跑 ⇒ `EXIT=0`、`ALL PASS`、FAIL 0 行。
9. 门控：6 项（`check-arch-self-test`/`check-tests-index`/`check-dirs`/`check-no-residue`/`check-knowledge-refs`/`check-tasks`）在本人 run 中全 rc=0；亲跑 `check-private-dirs` ⇒ FAIL(5 项)，5 项全为其它任务已验证遗留目录，主树同命令同 5 项 ⇒ 基线红、非本任务新增；`check-patch-tree` 本分支 rc=0（13 patch set、511 patches OK）。

**约束核验**：`git rev-list master..HEAD`=0（HEAD 为 master 祖先，未提交）；`git status -uall` 19 项与完成区「修改文件」逐项对账、注入前后 md5 全等；改动仅 `tests/` 18 文件 + 本任务书，`spec/`/契约/组件/manifests 命中 0；注入用独立注入段目录；本记录无运行期路径。

**非阻断 finding**：① `cfx-coverage` 的 `board` 列对 time/power/hmon 仍写 `missing`（002/003 起即如此，快照口径另有 m23-testcases-004 在册）；② 任务书约束段有一处家目录下的板级 attempt 目录模板（架构师原文，门控未判）；③ 共享 Vast sim 落后 canonical 固件（完成区已披露，遗留 ①）。
