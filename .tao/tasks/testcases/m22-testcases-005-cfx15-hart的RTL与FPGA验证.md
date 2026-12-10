# m22-testcases-005: cfx15 hart 的 RTL/FPGA 验证（第四个 cfx）

**模块**：testcases
**项目里程碑**：M22
**依赖**：`m22-testcases-004`（board_cfx_run 注册表支持 power/hmon/time；cfx62 已闭环）、`m22-fpga-001`（Vast 平台）
**可并行分片**：否（板级单板 + 用例单写者）
**预估**：8–16 h
**档位**：大改（板上异步中断 + 注册表扩展，复核 ≤60 min）
**状态**：已验证
**派发条件**：无

## 背景

按 M22「逐个 cfx、每个在 FPGA 上验证后再下一个」，cfx62 已闭环，下一个是 **cfx15 hart**。

现状：
- RTL 已实现（`cfx_hart` = 15）：`cg8` 管理寄存器、`cg15` 七槽捕获缓冲（`prev_run_mode`/`prev_cfx_code`/`cause_ip`/`src_frame`/`src_pending`/`excp_vector`/`switch_run_mode`）、`cg5 rc0–3` 出口意图、`cg16` 源侧 timer 接口、monitor `cg15 rc3` 掩码、运行模式上限、`jump` 目标不重放等（`ADR-0060`/`ADR-0061`）。
- `tests/arch/hart/` 已有 `arch-hart-001..004`（`cfx15.S`/`cfx15_xcut.S`/`cfx15_lrsc.S`）与 `check_hart_rtl.py`；RTL/QEMU/gem5 三方已跑过。
- 板级未验证；`board_cfx_run.py` 注册表已支持 power/hmon/time，需加 hart。

## 目标

1. **cfx15 对账**：按 `DADAO-12 §4.7` 与 `Kaiwu §1.1`（Vast 8 KiB hart SRAM）核对 RTL 寄存器面、七槽、`cg16` timer 源、monitor 掩码、运行模式上限、`escape` 返回、jump 目标精确点；缺口按 spec 修（不扩大语义）。
2. **RTL 验证**：`run_arch --cfx 15 --platforms qemu,chipyard` 逐槽一致（含 `arch-hart-001..004`）；重点覆盖定时器到期 → 异步进入 `cfx_hart` → ack → `escape` 返回、mask/上限、捕获缓冲覆盖、`lr`/`sc` 跨切面。
3. **板级验证**：`board_cfx_run.py` 注册表加 hart case；探针在板上配置 timer、等待异步进入、记录 `cg15`/`cg16`、ack、`escape` 返回，签名与仿真逐字节一致；`fire` 真实烧录/装载/回传。
4. **可达 FAIL ≥2 路**：① 仿真里把异步进入目标/捕获槽改错 ⇒ 红；② timer pending/ack 语义改错 ⇒ 红；`cp`+md5 还原后绿。
5. **注册表**：power/hmon/time 回归 PASS；`--list`/`--selftest` 覆盖四 cfx。

## 验收（逐条贴真实 rc/输出）

1. RTL：`run_arch --cfx 15 --platforms qemu,chipyard` rc=0；`arch-hart-001..004` 两平台签名逐字节一致；关键槽（进入目标、`prev_*`、`src_frame`、`src_pending`、mask/上限、`escape` 返回点）贴值。
2. 板上：`board_cfx_run.py --case arch-hart-001`（新 attempt）rc=0；贴 `PROGRAM OK`、原始 `EXITBLOCK`、签名与期望逐字节；异步进入/返回的原始 trace。
3. 注册表：power/hmon/time 回归 PASS；`--list`/`--selftest` 四 cfx。
4. 可达 FAIL ≥2 路（见目标 4）；注入/还原 `cp`+md5。
5. 门控：`check-arch-self-test`、`check-tests-index`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0；`check-patch-tree` 分支落后/基线红按主树 master 对照说明。
6. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-testcases-005`；补丁只 `make_patch` 导出。
- 板级按 `Process-07 §5d`：`fire:~/fpga/m22-testcases-005-<n>-<日期>/`、最小载荷、`--max-reburn` ≤3；用户已授权无需在场。
- 不改 cfx5/D-cache、不改 spec/ADR；不依赖 PA RAM/DDR。
- 完成区不写具体运行期路径。

## 待裁定

- 板上 timer 到期时间与 `swym`/忙等的配合（避免宿主超时）；默认用短到期 + 宿主管道等待。
- `arch-hart-004` 的 `lr`/`sc` 跨切面在板上是否可达（需要 `lr` 标记 + timer 进入）；若不可达，写待裁定，不硬造。

## 完成区

**测试结果**：RTL 全绿：`run_arch --cfx 15 --platforms qemu,chipyard` 三模式 rc=0，4 case 归一化签名逐字节相同（001 124 槽、002 38、003 32、004 25；001 md5 `11515a88…`、004 `64423044…`）；板级 2/2 PASS（001+004，新 attempt，attempts=1，板归一化签名 == QEMU == chipyard，raw `EXITBLOCK 00000000000200260000000000000000`）；注入 2/2 红 → `cp`+md5 还原后 2/2 绿；门控 6 项 + 注册表 4 cfx rc=0。
**修改文件**：`tests/unit/host/board_cfx_run.py`；`tests/arch/hart/cfx15.S`、`cfx15_lrsc.S`、`README.md`；本任务书。未改 spec/ADR/契约/组件补丁/cfx5/D-cache。
**验收结果**：① 对账 `DADAO-12 §4.7`/`Kaiwu §1.1`：七槽（rc0–rc5 捕获 + rc14/rc15 配置）、`cg16` timer 源、monitor 掩码（`cfx0–3 cg15 rc2`；`rc3` 保留、访问 ⇒ `CFXREG`）、rc14 模式上限、`escape` 返回、jump 精确点均由 oracle 现场断言，无 RTL 缺口需修。② RTL 关键槽（001/hmon raw）：sync prev_cfx=0x3f（DIV-17，RTL/板均 cfx_power 交付）、async prev_mode=0x3/prev_cfx=0x3、cause_ip=wait_begin、src_frame=src_pending=0x8000、rc14=0x3、覆盖（prev_mode=0x2、cause_ip=rearm、async_num=2）、escape cg5 rc2=0x0123…CDEF、escape_num=1、masked pending=0x8000、ack pending=0、rc14=0 不进入/rc14=2 进入、jump cause_ip=jump_target；004/umon：entry user/umon、cause_ip=sc、src_frame/pending=0x8000、sc rdHB=1、数据单元保持、async/escape 各 1。③ 板 001 trace：`prev_mode=0x3 prev_cfx=0x3 cause_ip=0xfff…26c0 src_frame=0x8000 pending=0x8000 rc14=0x3 ack=0 escape=1 jump=0xfff…2ab0`（raw 槽 1/7=63）；004 trace：`entry user/umon cause_ip=sc src_frame/pending=0x8000 cg16 rc17 ack=0 rdHB=1 data=INIT async=1 escape=1`；两 case 各 2 处 `PROGRAM OK`，载荷 md5 `a3bcd108…`/`5627a221…`。④ 注入：I1 捕获槽 `src_frame` 写 0 ⇒ 槽 69 红；I2 屏蔽期 pending 不置位 ⇒ 槽 63 红（随后 `DEAD0003`）；还原后仅 DIV-17 两槽（白名单）⇒ rc=0。⑤ `check-patch-tree` 本分支 rc=2，主树 master rc=0：master 已合入 m21-chipyard-029/m23-integ-001，本分支仅落后（改写组件 0 文件），按 KNOWN-RED branch-lag 记。
**新发现/坑**：① 板级交付与 RTL 相同（固定 BootROM 以 cfx_power 交付，raw `prev_cfx_code`=63），QEMU/gem5 是 cfx_hmon（3）⇒ 板级必须复用 DIV-17 登记，否则 001 两槽假红；② hart 签名含动态 `cycle`/`insn`，不能与固定字节比，须先过 oracle 再比归一化流；③ 注入 `asyncCauseIp=0` 会把精确点搜索退化成近 8M cycle 长跑，改用 `src_frame` 槽保持有界；④ 共享 sim 已与 canonical 固件对齐（guard md5 `39754eee…`）；注入只在任务临时目录的仿真器副本上改生成 `GewuFile.sv`，共享源树 md5 前后 `80df11dd…` 未变。
**遗留问题**：① `cfx-coverage.tsv` 的 board 列仍是历史快照（m22-002..004 起即如此，非本任务）；② 未改 `tests/arch/expected-divergences.yaml` 的 DIV-17（本任务未修 RTL 交付环境）；③ 无「待裁定」项（板上异步进入与 004 的 `lr`→`sc` 跨切面均实测可达，未硬造）。


## 审阅记录

### 第 1 轮 engineer 自审（2026-12-10）

**逐行审查**：`board_cfx_run.py`（hart 注册表分派 / `_hart_expected` 的 DIV-17 复用 / `judge_hart_on_board` 的 raw→归一化 / selftest 两向反例）、`cfx15.S` 与 `cfx15_lrsc.S`（`TBOARD` 只替换 footer，槽体不变）、`verify_hart.py`（按 oracle 槽名取值 + ELF 符号断言）、`run.sh`（逐项 rc、注入红/绿、`cp`+md5 还原、主工作树拒跑）。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| hart 签名含动态 `cycle`/`insn`，固定字节比会假红 | ✅已修 | board 侧 raw 先过 `check_cfx15*.expected/check`，再写归一化流 | 板 001/004 归一化 == QEMU == chipyard 逐字节 |
| 板级交付同 RTL（cfx_power，raw slot1/7=63），不套 DIV-17 会红 001 两槽 | ✅已修 | `_hart_expected` 套 registered divergence（仅 63 通过，3 仍红） | 板 raw 1/7=63；sim-preflight 001 PASS |
| 注入 `asyncCauseIp=0` 使精确点搜索 4096×delta（近 8M cycle） | ✅已修 | I1 改注入 `src_frame=0`（不动 cause_ip） | I1 red rc=1 且槽 69 命中，运行有界 |
| 初版 I2 用 `~timerMask` 无效（测试屏蔽在 monitor 行，`cg16 rc16` 仍 0） | ✅已修 | 改 `timerEvent & ~asyncMaskByMode[15]` | I2 red 槽 63 `masked pending=0` + `DEAD0003` |
| `verify_hart.py board` 取 JSON 首条（004 误取 001） | ✅已修 | 按 `case` 字段选记录 | 004 board key-slot PASS |
| selftest 的 `mkdtemp` 落系统临时目录，违反临时目录规则 | ✅已修 | 指定任务临时目录为 `dir` | `--selftest` PASS、`check-temp-dirs` 无本任务新增项 |

**判决**：finding 全部已修（无延后/不修），标「待验收」。

### 第 1 轮 reviewer 验收（2026-12-10）

**重跑**：仓库根运行期证据目录内 `run.sh`（默认段 + `--inject` 段，我方执行，不采信完成区转述）；同一脚本在主工作树执行 ⇒ `refusing to run in the main worktree` **rc=2**（ISS-left-019 拒跑实测）。

1. **RTL**：默认段 `SUMMARY: default ALL PASS`（`grep -c '^FAIL'`=0）。`rtl-hmon/smon/umon` 三模式 **rc=0**；cross 4 case×3 模式 `equal=True`（001 **124**、002 **38**、003 **32**、004 **25** 槽）；001 两平台 md5 `11515a88bb605897c7114556e2c3ddac`、004 `64423044a69b9476737698b95eaa9a90`（各自 qemu==chipyard）；`DIVERGED arch-hart-001 2 槽按登记差异判（DIV-17）`。
2. **关键槽（我方直读 driver run json + oracle 槽名，不走 verify_hart）**：001 slot69/70 `src_frame/src_pending=0x8000`、slot63 masked pending `0x8000`、slot87 ack `0`、slot34 rc14 上限读 `3`、slot101 rc14=0 pending 保留 `0x8000`、slot103/104 rc14=2 进入、slot95 jump cause_ip `0xfff00002ab0`==`jump_target`、slot3 cause_ip `0xfff000026c0`==`wait_begin`；004 slot9 cause_ip==slot17 escape ip `0xfff00002230`（sc 边界）、slot20 sc rdHB `1`、slot21 数据保持 `0x0123…CDEF`、slot23 escape_num `1`。
3. **板上（我方新 attempt，fire）**：`arch-hart-001/004` 均 `attempts=1 PASS`；板归一化签名 992 B/200 B **== qemu == chipyard**；raw `EXITBLOCK 00000000000200260000000000000000`；DIV-17 raw 槽 1/7=**63/63**；两个 program log `grep -c 'PROGRAM OK'`=**2/2**；载荷 md5 `a3bcd108…`/`5627a221…`（fire 实测）；板 trace 001 `prev_mode=3 prev_cfx=3 cause_ip=0xfff000026c0 src_frame/pending=0x8000 rc14=3 ack=0 escape=1 jump=0xfff00002ab0`、004 `entry user/umon cause_ip=sc src_frame/pending=0x8000 rc17 ack=0 rdHB=1 data=0x0123… async=1 escape=1`。
4. **注入**：`SUMMARY: inject ALL PASS`。I1（`asyncSrcFrame<=64'h0`）⇒ **rc=1**，run.log `slot 69 async src_frame … expected 0x8000 actual 0x0`（连带 77/82/86/92/99/102）；I2（`timerPending <= (timerEvent & ~asyncMaskByMode[15]) |…`）⇒ **rc=1**，`slot 63 … actual 0x0` + `slot 65 … actual 0xdead0003`；还原 `md5=80df11dd07b83bc43ce0219575fd2d07` 前后一致、`shared-tree-untouched` PASS，I1/I2 green 段 **rc=0**；白名单只覆盖 `DIV-17@槽1,7`（日志「登记 2 槽未覆盖载体失败」），未掩盖注入红。
5. **门控（我方重跑）**：`check-arch-self-test/tests-index/dirs/no-residue/knowledge-refs/tasks` 六项 **rc=0**；`board_cfx_run.py --list` **rc=0**（power/hmon/time/hart 四 cfx）、`--selftest` **rc=0**（含 hart 双向：raw PASS + 翻位 FAIL）、`--sim-preflight` 5 case **rc=0**（power/hmon/time 回归未受影响）；`make check-patch-tree` 本分支 **rc=2**（仅 `chipyard: assertion`）、主树 master **rc=0**；`merge-base --is-ancestor HEAD master`=真、`merge-base..master -- components/chipyard` 含 `m21-chipyard-029`、本分支 `components|.manifests` 改动 **0** 文件 ⇒ 确为 branch-lag，非本任务。
6. **纪律**：`git rev-list master..HEAD`=**0**；验收前后 `git status -uall` 快照逐行相同（4 改 + 任务书未跟踪），4 文件 md5 前后一致；改动仅 `tests/` + 任务书，spec/ADR/契约/组件/cfx5 改动 0；完成区 5 项与真实改动逐项对账；完成区无运行期路径。
7. **DIV-17**：`tests/arch/expected-divergences.yaml` 与 master **无差异**（未被放宽）；板/RTL `prev_cfx=0x3f` vs QEMU/gem5 `3` 为已登记差异，本任务按登记复用，**不计本任务失败**。

**非阻断 finding（交 architect 收尾）**：F1 `tests/arch/hart/README.md` 把注入 I1 写成「`cause_ip` 写 0」，实际（与完成区 ④、自审表一致）是 `src_frame` 写 0；F2 DIV-17 `scope: [chipyard]` 未含 board，board 腿按 `spec/Kaiwu` 复用该登记（代码注释与 README 已声明），是否扩 scope 措辞由 architect 定；F3 board `hart_trace` 打印 `escape_num = 1=0x1` 形如重复（可读性）；F4 归一化签名跨腿比较不携带 raw 值，raw 由各腿同一 oracle 现场判（`expected.yaml` 头注释既有口径，非本任务引入）。

**判决：Accepted**（阻断项 0；验收 1–7 全部由我方重跑通过，证据见上述 rc/输出）
