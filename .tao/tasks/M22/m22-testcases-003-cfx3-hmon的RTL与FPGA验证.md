# m22-testcases-003: cfx3 hmon 的 RTL/FPGA 验证（第二个 cfx）

**模块**：testcases
**项目里程碑**：M22
**依赖**：`m22-testcases-002`（`board_cfx_run.py` 通用入口已验证；cfx63 闭环）、`m22-fpga-001`（Vast 平台）
**可并行分片**：否（板级单板 + 用例单写者）
**预估**：8–16 h
**档位**：大改（板级注册表扩展 + 用例，复核 ≤60 min）
**状态**：已验证
**派发条件**：无

## 背景

按 M22「逐个 cfx、每个在 FPGA 上验证后再下一个」，cfx63 已闭环（`m22-testcases-002`），下一个是 **cfx3 hmon**。

现状与缺口：
- Vast cfx3 hmon 的 RTL 已实现（Gewu 寄存器面 + 64 KiB hmon SRAM + 同步向量/保存-跳转 + 4 个同步 mask + 模式行）。
- `tests/arch` 没有 `arch-hmon-*` 专属用例（盘点 G4：只有进入路径的间接覆盖）；Tiny 的 hmon 载体在 `tests/unit/gem5/tiny_hmon`（不适用 Vast）。
- `board_cfx_run.py` 目前 `ALL_CASES`/`GEN`/`LDS`/`expected_signature` 都绑定 power 五例（reviewer F4）——跨 cfx 必须改成注册表分派，不能硬编码。

## 目标

1. **cfx3 对账**：按 `DADAO-12 §4.4`（cfx_hmon）与 `Kaiwu §1.1`（Vast hmon 64 KiB SRAM 布局、`+0x2000` 入口、`0xC00` 槽、`+0xC18` 保存-跳转）核对 RTL 寄存器面、向量、保存/跳转、4 个同步 mask、`cg3 rc12`；缺口按 spec 修（不扩大语义）。
2. **RTL 用例**：新增 `arch-hmon-001`（寄存器面/向量/保存-跳转/mask，hmon 模式）与必要的 `arch-hmon-002`（拒绝面），登记 `tests/arch.yaml` 与 `rtl-coverage.yaml`；`run_arch --cfx 3 --platforms qemu,chipyard` 逐槽一致。
3. **板级注册表**：把 `board_cfx_run.py` 的用例来源从 power 硬编码改为**注册表分派**（每个 cfx 提供 case 列表/生成器/lds/期望签名），保持 power 五例回归；新增 hmon case 的装载/放核/签名回传。
4. **板上验证**：`board_cfx_run.py --case arch-hmon-001`（新 attempt）在 `fire` 上真实烧录/装载/回传，签名与仿真逐字节一致；注入（如 mask 位/向量错）可观测失败。
5. **F2/F3 改进（reviewer 对 cfx63 的 finding）**：halt 类用例补「核确实停住」的独立证据；板上原始 `EXITBLOCK` 回传行落盘。

## 验收（逐条贴真实 rc/输出）

1. RTL：`run_arch --cfx 3 --platforms qemu,chipyard` rc=0；`arch-hmon-*` 逐槽 PASS 且两平台签名一致；登记项可在 `--list` 看到。
2. 板上：`board_cfx_run.py --case arch-hmon-001`（或含 002）rc=0；贴 `PROGRAM OK`、`EXITBLOCK` 原文、SIGNATURE 与期望逐字节一致。
3. `board_cfx_run.py` 注册表：power 五例回归 PASS；hmon case 不靠硬编码；`--list`/`--selftest` 覆盖两 cfx。
4. **可达 FAIL ≥2 路**：① 仿真里把 hmon 保存-跳转槽/向量改错 ⇒ 对应槽红；② 板上/仿真 mask 位错 ⇒ 红；均 `cp`+md5 还原后回绿。
5. 门控：`check-arch-self-test`、`check-tests-index`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0；`check-patch-tree` 的 gem5 段基线红按主树 master 对照说明（不得把分支落后当成本任务红）。
6. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-testcases-003`；补丁只 `make_patch` 导出。
- 板级按 `Process-07 §5d`：`fire:~/fpga/m22-testcases-003-<n>-<日期>/`、最小载荷、`--max-reburn` ≤3；用户已授权无需在场。
- 不改 cfx5/D-cache、不改 spec/ADR；不依赖 PA RAM/DDR。
- 完成区不写具体运行期路径。

## 待裁定

- cfx3 的板级用例是否包含「从 hmon 返回 power/跳应用」路径（可能需要 power 放核状态）；默认只测 hmon 寄存器/向量/保存-跳转，返回路径写待裁定。
- 保存-跳转槽 `0xC18` 的板上可写性（Vast hmon SRAM）若与 VERSION/MAILBOX 冲突，先写待裁定。

## 完成区

**测试结果**：RTL 2/2（`run_arch --cfx 3 --platforms qemu,chipyard` rc=0，逐槽一致：`arch-hmon-001` 27 槽 216 B、`arch-hmon-002` 12 槽 96 B，两平台签名 md5 相同）；板上 4/4 签名用例 PASS（hmon-001/002 + power-001/002 回归）、3/3 停核用例 HALTED（link=alive、marker=`0x48414C544D41524B`）、重烧恢复 1/1 PASS；注入 I1（hmon cfxtrap 初值 `0x7FFF…F7`→`…F6`）槽 21 红、I2（向量写保留低 2 位）槽 13 红，`cp`+md5 还原后各回绿；证据脚本默认段/注入段末行均 ALL PASS。
**修改文件**：新增 `tests/arch/hmon/{hmon_oracle.py,hmon.body.S,hmon_reject.body.S,check_hmon.py,check_hmon_rtl.py,hmon_rtl.S,hmon_rtl.lds,expected.yaml,rtl-coverage.yaml,README.md}`；改 `tests/arch.yaml`、`tests/arch/modes.yaml`、`tests/arch/README.md`、`tests/arch/PLAN.md`（历史 Tiny 条目注记）、`tests/arch/run_arch.py`（自检文案）、`tests/arch/power/gen_power_rtl.py`（停核 marker）、`tests/unit/host/board_cfx_run.py`（注册表 + F2/F3）、`tests/unit/host/board_vast_smoke.py`（raw EXITBLOCK）；本任务书。未改 spec/契约/组件补丁/其它 runner。
**验收结果**：① `arch-hmon-001/002` 两平台逐槽 PASS 且签名逐字节相同；关键槽 cfx_id=3、SRAM size=0x10000、向量读回 `0x0fff_0000_2000`、保存-跳转 cause=CFXREG(4)/prev_mode=3/cause_info=`0x7a0c3106`、mask 初值 `0x7FFF…F7`；② 板上每例两处 `PROGRAM OK`，原始 `EXITBLOCK 0000000000020026…` 行落盘且 hmon 签名与 QEMU 逐字节相同；③ `--list` 列出 power+hmon 7 例、`--selftest` 覆盖两 cfx（含 marker 反例）、`--sim-preflight` 4/4；④ 门控 6 项 rc=0，`check-patch-tree` 按「主树基线 + 分支落后组件」判 KNOWN-RED（本任务 0 组件改动）。
**新发现/坑**：① hmon hypv 向量交付值随启动链不同（QEMU step5 写到 `hmon+0x2000`、RTL Tiny 用 `hmon+0`）⇒ 向量初值不能做跨平台固定槽，改判「落在 SRAM 窗口内 + 写忽略低 2 位 + 写回原值」；② `cg3 rc0..3` 的读走 `sourceMask_<cfx>_<行>`（`mask_1_0_*` 是另一处镜像），注入改错位置会假绿；③ 私树注入必须同时跳过 Chisel 精化与 firtool（firtool 会 `rm -rf gen-collateral` 重生成 `.sv` 覆盖注入）：`make -o <fir/anno/chisel.log>` + 把 grouped 目标 touch 到 `.fir` 之后，并加「注入存活」断言；④ 「超时无 EXIT_BLOCK」不足以判停核，payload 须在停核写前落 marker、宿主回读 + link=alive 才判 HALTED；⑤ 保存-跳转槽 `hmon+0xC18` 在板上可写且被 Tiny 处理器采用（hmon 板上例走完即证据），与 VERSION/MAILBOX 不冲突。
**遗留问题**：① hmon→power/应用返回路径未覆盖（任务「待裁定」默认：只测 hmon 寄存器/向量/保存-跳转）；② 非 hypv 访问 hmon 寄存器 ⇒ CFXREG（`DADAO-12 §4.4`）未纳入两平台：RTL 无 S/U 交付链、QEMU 侧需 supv 故障处理程序，登记后续；③ D-cache/cfx5/spec 未触碰。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-10）

**逐行审查**：hmon 探针（`hmon_oracle.py` / 两份 body / `hmon_rtl.S` / 两个驱动）与板级注册表的构建-判定-重烧分段逐行核对；重点核「跨平台槽只取规范量」「每个受控故障前必设返回点」「注入可达 FAIL 且不误绿」。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 向量初值随交付链不同（QEMU `+0x2000` / RTL `+0`），原槽会跨平台不一致 | ✅已修 | 槽 7 改「向量落在 hmon SRAM 窗口内」，槽 14 改「写回原值后读回差=0」 | 两平台 27 槽逐字节相同 |
| mask 初值没有观测槽（注入初值错会假绿） | ✅已修 | 新增槽 21 读 `cg3 rc0` 初值 | 注入 I1 槽 21 红、还原回绿 |
| `check_hmon --selfcheck` 的 mutation 判红极性写反 | ✅已修 | `oracle_compare` 语义改为「True=一致」，控制/反例两支互换 | selfcheck 27+12 条 mutation 全红、control 绿 |
| 私树注入被 firtool 重新生成 `.sv` 覆盖（首两轮假绿/假红） | ✅已修 | `make -o <fir/anno/chisel.log>` 跳过精化与 firtool + grouped 目标 touch + 「注入存活」断言 | I1/I2 `survived-firtool` PASS、red rc=1 |
| 注入目标寄存器选错（`mask_1_0_*` 非 `cg3` 读路径） | ✅已修 | 改 `sourceMask_0_0`（`_GEN_56[rc]` 的 `cg3 rc0` 源） | 槽 21 由 `7fff…f7` 变 `7fff…f6` |
| 停核用例「超时无 EXIT_BLOCK」无法区分「没执行」 | ✅已修 | action payload 停核写前落 marker；`run_halt_case` 回读 marker 才判 HALTED | 板上 marker=`0x48414C544D41524B`；selftest 无 marker 判 FAIL |
| 板上原始 `EXITBLOCK` 行未落盘（reviewer F3） | ✅已修 | `run_case` 返回 `raw_exitblock`；`board_cfx_run` 写 `board_raw/<case>.txt` 并打印 | 板上日志与落盘文件均有原始行 |
| `arch.yaml` 槽数注释错（25/11）、误改 pmem 注释 | ✅已修 | 改为 27/12，并还原 pmem 行 | `check-tests-index` rc=0 |
| `_hmon_defsyms` 重复调 `facts()`、`HALT_MARK_OFF` 未用 | ✅已修 | 缓存 facts、删未用常量 | `py_compile` + 构建通过 |

**判决**：finding 全部已修，标「待验收」。

### 第 1 轮 reviewer 验收（2026-12-10）

**重跑记录**（reviewer 亲跑，rc/输出为实测）
1. 证据脚本审核 + 重跑：全量 `run.sh`（RTL+载荷+板上+门控）⇒ `SUMMARY: default ALL PASS`、`rc=0`；`run.sh --inject` ⇒ `SUMMARY: inject ALL PASS`、`rc=0`；在主树执行同脚本 ⇒ `run.sh: refusing to run in the main worktree`、`rc=2`（ISS-left-019 拒跑成立，且拒绝发生在任何写盘之前）。
2. 注入红/绿（reviewer 重跑）：`inj-I1-red rc=1`＝「槽 21 期望 0x7ffffffffffffff7 实际 0x7ffffffffffffff6」、`inj-I2-red rc=1`＝「槽 13 期望 0x00000fff00002000 实际 0x00000fff00002003」，各仅一槽红；`inject-applied md5 80df11dd→04ee1198 / →07ee84f3`（注入非空）、`inject-I{1,2}-survived-firtool PASS`、`inj-I{1,2}-green rc=0`、`inject-restore-source md5=80df11dd…`（注入段目录独立于默认段，符合 ISS-m20-161）。
3. **独立注入**（reviewer 自做，非自检替代）：把 RTL 载体槽 11 的 `HMON_SCRATCH_A` 改为 `HMON_SCRATCH_B`，`cp -p` 备份 md5 `77128d66…` → 注入后 `08509eb3…`；`SKIP_BOARD=1 run.sh` ⇒ **rc=1 / SUMMARY: default FAILED**：`FAIL rtl-arch rc=1`、`FAIL rtl-signature-identical arch-hmon-001`、`FAIL board-sim-preflight rc=1`，RTL 承载运行日志＝「槽 11 期望 0xa5c35a3cc3a53c5a 实际 0x5a3cc3a53c5aa5c3」（qemu 腿无 FAIL ⇒ 跨平台不一致被抓）；`cp` 还原后 md5 回 `77128d66…`，再跑全量 `run.sh` ⇒ `SUMMARY: default ALL PASS`、`rc=0`（回绿）。
4. 独立解析 run.json（不看转述）：4 行 verdict 全 PASS、`cross_platform.signature_equal=true`；两平台 `signature.bin` md5 相同（001 `129e70e3…` 216 B/27 槽、002 `34783b41…` 96 B/12 槽）；逐字节解槽：slot0 cfx_id=3、slot3=0x10000、slot7 向量在窗=1、slot13=0xfff00002000、slot15 cause=4(CFXREG)、slot16=3、slot18=0x7a0c3106、slot21=0x7ffffffffffffff7。
5. 板上（`fire` 新 attempt 10/11/12，均 `board_cfx_run.py`）：签名 4/4 PASS 且 `board==oracle`、hmon 两例 `board==qemu` 双 True；停核 3/3 `HALTED link=alive marker=0x48414c544d41524b`；恢复 `arch-power-001` PASS（重烧恢复 1/1，全部 attempts=1、`--max-reburn`=3）；四个签名用例的板上原始 `EXITBLOCK 00000000000200260000000000000000` 行均落盘（F3）；`fire` 上 8 个 `program-*.log` 的 `grep -c "PROGRAM OK"` 均为 2（完成区「两处」属实；F2 反例见 `--selftest` 的 `halt without marker FAIL`）。
6. 门控亲跑：`check-arch-self-test`/`check-tests-index`(517)/`check-dirs`/`check-no-residue`/`check-tasks`/`check-knowledge-refs` 均 rc=0（`check-knowledge-refs` 于本记录写入后重跑）；`make check-patch-tree` 本分支 rc=2、主树 master rc=0（各亲跑一次），`extra={buildroot,chipyard}`、两组件在 master 上确有前进、`comp_changed=0`、`HEAD` 为 master 祖先（`rev-list master..HEAD`=0，master 领先 6）⇒ **KNOWN-RED = 分支落后**，非本任务红、未放宽判据。

**约束核验**：`rev-list master..HEAD`=0（未提交）；`git status -uall` 19 项与完成区「修改文件」集合逐项相等（双向差集为空）；改动仅 `tests/` + 本任务书，未碰 spec/契约/组件补丁/其它 runner；任务书无运行期路径；完成区 7 行 ≤30；注入前后工作树 `git status` 与 19 文件 md5 快照逐行一致（已还原）。

**判决：Accepted** —— 验收命令块在我自己的重跑下全部通过，硬约束无违反；`check-patch-tree` 的 KNOWN-RED 有据成立。**非阻断 finding（交 architect 收尾）**：F1 `expected_signature()` 按 cfx 名分支（`if cfx=="power"`/`elif=="hmon"`）而非注册表键，新增 cfx 须改该函数；F2 `selftest` 的 “halt cases come last” 为恒真断言（`ALL_CASES` 即按此定义），真门控在 `main()`（实测 `--case poweroff,arch-power-001` ⇒ rc=2）；F3 `_halt_marker`/`run_halt_case` 硬取 `_power_gen().BOARD_HALT_OFF/MARK`，未来非 power 的 halt 用例会静默复用 power 偏移；F4 `selftest` 写死 3 个用例、不随 `ALL_CASES` 自动扩展；F5 证据脚本槽断言未覆盖 slot7（向量在窗）与 slot16（prev_mode），reviewer 已独立核得 slot7=1、slot16=3。
