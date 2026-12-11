# m21-testcases-012: 随机差分——trap-mode（异常定向触发）

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-009`、`010`
**可并行分片**：是（与 011/013 文件不交，但同目录需注意）
**预估**：8–12 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

主线随机流不触发异常（调研 §4.3：UNDI/IALIGN/RASOF/RASUF 是孤儿）。trap-mode 用**定向构造**覆盖 ILLI/MALIGN/IALIGN/UNDI/RASOF/RASUF，并验证“异常后继续执行”与 E2 归并口径。

## 范围

1. `tests/fuzz/gen.py` 增 trap-mode：每类异常按调研 §4.3 的触发条件构造（SBZ 非零、错位地址、`pc+2` 跳转、保留编码、RAS 过深/过浅）。
2. 异常后继续：handler 返回后继续执行后续随机流（保证现场可恢复）。
3. E2 归并：异常对象（`cause/info/ip/regs`）按 `trace-format.md` 投影，IDL↔QEMU 逐字段比。

## 验收

1. 六类异常各 ≥10 例，IDL↔QEMU 异常对象逐字段一致；异常后继续的后续指令 trace 一致。
2. 注入：关掉某一类触发（如 IALIGN 的 `pc+2`）⇒ 覆盖断言 FAIL；`cp`+md5 还原回绿。
3. 覆盖报表给出每类实际触发数（现场派生）。
4. 只改 `tests/fuzz/`；不改 `spec/`/`contracts/`；不提交/不 push；完成区 ≤30、无运行期路径。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 全绿（42/42 检查）。trap 差分 72/72 例通过（每类 12 例；ILLI/MALIGN/IALIGN/UNDI/RASOF/RASUF 的 IDL↔QEMU 现场触发数均 12）；既有 fuzz 单测 5 个脚本全绿；主线正常随机流冒烟 10/10。
**修改文件**：
- `tests/fuzz/gen.py`：trap 六类触发序列 + `cause`→类别映射 + IALIGN 偏移常量。
- `tests/fuzz/manifest.py`：trap 清单/随机安全填充/`verify_trap`。
- `tests/fuzz/trap.py`（新增）：trap 批跑、IDL↔QEMU 逐字段差分、覆盖报表驱动。
- `tests/fuzz/test_trap.py`（新增）：生成/格式自检 11 项。
- `tests/fuzz/layout.py`：公开 `imm64`/`store` 别名（复用同一编码路径）。
- `tests/fuzz/legs/qemu.py`：E2 取指异常折叠 `fold_fetch`（缺省关闭，正常路径不变）。
- `tests/fuzz/legs/idl.py`：UNDI 异常记录的 `id`/`mn` 允许为 null（仅限该形态）。
- 本任务书（状态/完成区/自审）。
**验收结果**：
- 异常对象 `cfx/cause/ip/info` 与异常记录 `dst/val`、异常后全部 trace、退出码、签名长度逐条一致；known-diff 仅既有窄口径 `semihost-syswrite-rd8`（每例 1 处，未新增登记）。
- 覆盖：按 trace 现场派生，每类 IDL=QEMU=12（≥10）；E2 折叠数==IALIGN 触发数。
- 注入：`IALIGN_OFFSET` 2→4（`pc+4` 对齐不触发）⇒ rc=1、IALIGN 覆盖=0、其余类别仍 12、12 例焦点异常缺失；`cp`+md5 还原 ⇒ rc=0、md5 相同、六类覆盖与注入前全等。
**新发现/坑**：
- 本机 QEMU（`one-insn-per-tb -d cpu`）在 IALIGN 的非法 IP（`pc%4!=0`）上会多打一条记录（`insn` 不可解析），与 `trace-format §3` E2「QEMU 不出记录」不符；trap 腿按「pc 非 4B 对齐」精确折叠并计数（`ffetch`），不登记新 known-diff。
- UNDI 保留字没有 operation id：trace 的 `id`/`mn` 只能为 null；格式校验需放行「有指令字 + UNDI 异常（`spec/DADAO-12 §3.6` UNDI=1<<9）」的 null，未改字段语义。
- hmon 固件只在数据页 `+0x18` 取返回点；每触发前写「触发槽的下一槽」即可实现异常后继续，无需改固件/布局。
**遗留问题**：无

## 审阅记录

#### 第 1 轮 engineer 自审

审查范围：`gen.py`/`manifest.py`/`trap.py`/`layout.py`/`legs/{idl,qemu}.py` 全量 diff 逐行。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 随机填充写 `ra0`（`rd2ra`）会破坏 RASOF/RASUF 前提 | ✅已修 | 填充池排除 `rd2ra_orri_ra`；两类触发前显式 `rd2ra` 置 ra0 | 72/72 例焦点异常恰一次 |
| IALIGN 偏移注入到 4 时被静态校验拦成 rc=2，掩盖覆盖断言 | ✅已修 | `verify_trap` 只核对「偏移==`IALIGN_OFFSET`」，运行期覆盖断言负责 FAIL | 注入段 rc=1、IALIGN=0、其余 12 |
| UNDI 记录 `id`/`mn` 为 null 被 `check_trace` 判格式错 | ✅已修 | 仅对「有 insn + UNDI 异常」放行 null（`UNDI=1<<9`） | `test_10` + 72/72 |
| QEMU 在 IALIGN 非法 IP 多打记录，与执行器 E2 归并不一致 | ✅已修 | `legs/qemu.fold_fetch_faults` 按 `pc%4!=0` 折叠并计数 | `ffetch==IALIGN 触发数`；全 trace 一致 |
| `check_trace` 对畸形 `cause` 直接 `int(...,16)` 会抛错 | ✅已修 | 解析失败归 0（按非 UNDI 处理，仍报格式错） | 单测 + 全量 run.sh |
| 触发临时寄存器可能被随机填充覆盖 | ✅已修 | 装载序列紧贴触发指令，填充不插到中间 | 72/72 两 seed（21012、7）通过 |

判决：全部 finding 已修，无未修项；状态置「待验收」。

#### 第 1 轮 reviewer 验收

**重跑记录**（本人执行；退出码一律 `cmd; echo $?`，不看完成区转述）
- 仓库根执行**运行期证据目录内的 `run.sh`** ⇒ rc=0，`PASS=42 / FAIL=0`，尾行 `run.sh: ALL CHECKS PASSED`；含 `coverage ILLI/MALIGN/IALIGN/UNDI/RASOF/RASUF = 12/12/12/12/12/12`、`E2 折叠数==IALIGN 触发数 12`、`injection rc=1`、`restore md5 相同`、`restore coverage == default`。
- 同一脚本在**主工作树**执行 ⇒ rc=2、`refusing to run in the main worktree`（`git rev-parse --show-toplevel` 与 `git worktree list` 首项比对判据有效）。
- `python3 tests/fuzz/test_trap.py -v` ⇒ `Ran 11 tests ... OK`，rc=0。
- 报告现场派生：`count=72`、`coverage idl==qemu` 各 12、`ffetch_folded=12`（**仅** IALIGN 12 例各 1，其余 60 例为 0）、`known_diffs=72`（每例恰 1 处，全为 `semihost-syswrite-rd8`，seq=335、`dst/val` 只涉 rd8）、`failures=0`、签名 24 B、退出码与清单一致。
- 72 例 × IDL/QEMU 两腿共 144 条 trace 逐条复算（**问题 0**）：exc 恰 1 且 cause one-hot 落对应类；ILLI `immu18[17:12]≠0`、MALIGN 错位=4、IALIGN `ip=pc+2` 且 `ip%4≠0`、UNDI `insn=0` 且 `id=null`、RASOF `info=pc+4`、RASUF `info=0`；**异常后 209 条记录**回到触发点之后并跑到收尾、无二次异常 ⇒ 「异常后继续」真实成立，非异常即停。
- `fold_fetch_faults` 只折 `pc%4≠0`（4B 对齐记录全保留），且仅 trap 腿 `fold_fetch=True` 生效、正常腿缺省关闭（`normal-smoke 10/10` 不变）；UNDI 的 `id/mn=null` 放行**仅限**「有 insn + cause 含 1<<9」——ILLI、无异常、cause 非 hex、insn=null 四种构造均被 `check_trace` 拒绝。
- **独立注入**（非脚本内置的 IALIGN 项）：`tests/fuzz/gen.py` RASOF 深度常量 `63<<48 → 62<<48` ⇒ 同一 `run.sh` rc=1、`8 CHECK(S) FAILED`，含 `default coverage RASOF expected>=10 actual=0`、`default-trap rc 0→1`、`异常总数 72→60`、`unit-test_trap rc 0→1`；`cp` 还原后 md5 与注入前相同，重跑 ⇒ rc=0、`42 PASS / 0 FAIL`。

**约束核验**
- 变更集 = 本任务书 + `tests/fuzz/{gen,manifest,layout,trap,test_trap,legs/idl,legs/qemu}`，与完成区「修改文件」逐项对账**差集为空**；`spec/`、`contracts/`、`manifests/` 改动 **0**。
- **未提交**（`b0f923cd9..HEAD` 为空）、无远程分支（未 push）；完成区 22 行 ≤30；任务书无 `.work`/宿主绝对路径，证据以「运行期证据目录内的 `run.sh`」指代；注入阶段用独立 phase 目录且脚本内断言默认段注入后仍 intact。
- `make check-knowledge-refs` ⇒ 结果 `PASS`（0 具体运行期路径引用、0 悬空互指），rc=0。
- **采信未重跑**：`legs/qemu.KNOWN_DIFFS` 的登记理由与 `contract-semihosting §3` 引用（取自已合入的 011）；其余断言均本人重跑或独立复算。

**判决：Accepted** —— 42 项证据检查、72 例 IDL↔QEMU 差分、六类覆盖 12×6、`ffetch=12`、独立注入 FAIL→还原→回绿，全部由本人重跑证实；未发现凑绿、弱化断言、越界改动或输出转写。
