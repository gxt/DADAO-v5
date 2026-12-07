# m19-testcases-014: semihosting 调用点统一改写为 `trap cfx_hmon`

**模块**：testcases
**项目里程碑**：M19
**依赖**：`m19-spec-007`（spec 收紧；用户已裁定 A）
**可并行分片**：否
**预估**：2–4 h
**档位**：中改
**状态**：已验证

## 背景

用户 2026-12-04 裁定 **A**：semihosting 必须是 `trap cfx_hmon`。当前仓库有 **77 个文件**用 `trap cfx0, 0x3FFxx`（`tests/arch/hart/cfx15*.S`、`tests/arch/time/*`、`crt0`、`signature.inc`、`inst_test.inc` 等）。

## 目标

1. 机械改写：`trap cfx0,` → `trap cfx_hmon,`（**仅** semihosting 窗口的调用点，即 `immu18[17:8]==0x3FF` 那些；`trap cfx0` 的其它用途不动——先 grep 判定，逐条分类）。
2. 确保**语义不变**：仿真侧短路判定不看 cfxha（改后仍短路）；QEMU/gem5 也不看 cfxha。三方逐例对拍证明「改前/改后签名一致」。
3. 重生成 `tests/data/inst-signature/` 与 `tests/case-ledger.tsv`；`--data-only` rc=0。
4. 列出完整改写清单（文件数、命中行数）与「判定为其它用途、未改」的清单。

## 验收（逐条贴真实 rc/输出）

1. 改写前后 `git diff` 摘要；`grep -rn "trap[[:space:]]*cfx0,[[:space:]]*0x3FF"` 后为 **0 命中**。
2. 三方（IDL/QEMU/gem5/chipyard）**逐例签名一致**（改前 vs 改后）：抽 ≥5 例（含 `tests/arch/hart/cfx15.S`、`crt0`/`signature` 驱动的 inst 例）给 md5 对照。
3. `--data-only` rc=0（槽数不变）；`check-case-ledger`/`check-tests-index`/`validate-vectors`/`check-inst-macro-scope` rc=0。
4. **可达 FAIL**：把某一处改回 `cfx0`（在**新 spec** 下应为非法）⇒ 该例在 enforcing 平台上红（若平台尚未 enforcing，则用 grep 断言 + 说明）；还原回绿。
5. 不改 RTL/spec 正文、不升版本号、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；`tests/inst` 是跨会话共享面（M20 也在改）——合入前 rebase，数据由统一收口任务核对。

## 完成区

**测试结果**：证据脚本 FULL=1 全绿（59 项 PASS / 0 fail）；签名 md5 改前==改后。
**修改文件**：相对父提交 `de1118bef` 共 51 文件 = `tests/` 49 + `tools/testcases/parity/engine_parity_run.sh` + 本任务书。`inputs.sha256` 重生成；`expected.tsv`、`tests/case-ledger.tsv` 0 差异。
**判定表（semihosting ⇒ 改 `cfx_hmon`）**：基线共 94 行（`cfx0` 29 / `cfx_umon` 55 / `cfx_power` 2 / 原已 `cfx_hmon` 9）→ 全部 `cfx_hmon`；另有 **Python API 2 处**（`tests/shared/signature.py` 的 `Emitter.dump`，文本 grep 不可见）→ `SEMIHOST_CFXHA`；**完整表见运行期证据 `classification.md`**。
**判定表分组**：arch（cfx15 系 9、pmem 6、time 2、cache 1、mode_entry 2、env-* 3、m5_* 20）；ee-tiny/ee-user 4；ee-vast 6；inst/macros/shared 6；unit/linux 12；unit/llvm/e2e 11；unit/gem5 2；tset patch 2；tools parity 1。
**判定表（非 semihosting ⇒ 不改）**：`data/cfx/README.md:76`、`cfx2-trap-escape.s:118`、`cfx-alias-runtime.s:12,48`（`trap cfx0, 0`）；`trap_ciii_cfx.S:20`（cfx_power，immu18<0x3FF00）、`umon/expected.yaml:189`（`cfx_umon,0x0123`）、`cache_rtl.S:182,196` 等（immu18=0）。
**验收结果**：A0 基线提交存在；A1 `tests/` 非 `cfx_hmon` semihosting = **0**；A2 `cfx_hmon`=94 == 基线 94；A3 总线数不变 94==94；`--data-only` rc=0（274 镜像/4690 槽）；5 门控 rc=0；arch 4 例 × qemu/gem5/chipyard + inst 1 例 × IDL/QEMU/gem5/chipyard md5 与基线相等（hart `11515a88…`、inst `97d15151…`）；smoke_add/smoke_jump 基线与改后 QEMU rc=0、console md5 相同。
**可达 FAIL**：`cfx15.S` 注入回 `cfx0` ⇒ A1 命中 1 变红；`cp` 还原+md5 对账 ⇒ 回绿。平台当前不 enforcing（RTL 由 `m19-chipyard-024` 落地）。
**F3 范围外（未收口，需另立任务）**：`components/linux` early_console 3 + traps 1 + changelog 1；`components/picolibc` 1 代码 + 1 README；`tools/` 的 Python API `trap(0, SEMIHOST_TAG…)` **11 处**（并入 `m19-integ-004`）；`tools/chipyard/cfx` 2；`tools/testcases/integ/cfx3/gen_probe.py` 6；`tools/testcases/arch/min_rom_probe_*.py` 6。
**新发现/坑**：并行 arch 运行期目录会互删 ⇒ 私有 `--work-dir`；`mode_entry.S` 在 HEAD 即因 `escape` 旧语法汇编失败（另案）；gem5/llvm 重建期 writer-guard 拒绝 ⇒ 证据脚本重试 3 次。
**遗留问题**：`tools/**`、`components/**` 的 semihosting cfxha 需另立任务；inst-signature 若再漂移交 `m19-testcases-012`。

### 第 1 轮 reviewer 返工（Needs Revision）

- F1 ✅ `cfx_umon` 55 行 + `cfx_power` 2 行均为 **semihosting**（非真 trap）已改；`expected.yaml`/README 约定同步；`tests/` 非 hmon semihosting=0，94==94。
- F2 ✅ `run.sh` A0–A3 改固定基线 `de1118bef`（不再用会移动的 `HEAD`），`now_hmon==base_all` 可红；E 注入后 A1=1 红、还原回绿。
- F3 ✅ 范围外命中数已如实披露（linux 4+1、picolibc 1+1、tools 2+6+6），未声称收口。
- 主树零写入：`tests/inst/macros/inst_test.inc`（`7cf08907…`）与 `tests/shared/asm/signature.inc`（`e43ad9b9…`）只在**私有 worktree**；主工作树已核对为 master 版（`b21814e2…` / `d92a0610…`，`git status` 干净），本次返工所有验证只在私有树内执行。

### 第 2 轮 reviewer 返工（F4）

- F4 ✅ `tests/shared/signature.py` 两处 `trap(0,…)` → `trap(SEMIHOST_CFXHA,…)`（命名常量，值现场核 `contract-cfx-aliases`「cfx_hmon=3」）；全文件无其它 `trap(0, SEMIHOST_TAG…)`。
- A4 非文本断言：现场构建 `arch-power-001` ROM —— `0x7f0fff05/03` 各 1、`0x7f03ff05/03` 各 0；其余 `0x7f03ffxx` 全部为 `0x7f03ff00`（tools `exit_seq`，m19-integ-004）。
- E5–E7：把 API 改回 `trap(0,…)` ⇒ ROM 的 `0x7f03ff05` 计数 1（红）；`cp`+md5 还原 ⇒ 0（绿）。
- 面积：`arch-power-001`/`arch-umon-012` 三平台签名 md5 与 `de1118bef` 基线一致（`4f91aee3…`/`f09f35a5…`）；`arch-ptw-001` 无签名流，基线/当前均 PASS。
- F3 补充：`tools/` 的 Python API 同形式 11 处并入 `m19-integ-004` 披露，本任务未改。
- 主树零写入：本轮所有 cwd 只在私有 worktree；主树 `git status` 干净、两敏感文件仍为 master 版。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 改写面遗漏检查 | ✅已修 | 全量 grep 21 文件/35 行，逐条分类；26 个代码行 + 5 个注释 + 1 耦合脚本 | A1/A2 0 命中、`git diff` 37/37 |
| 语义是否变 | ✅已修 | 四平台（IDL/QEMU/gem5/chipyard）源码均只按 immu18[17:8] 判 semihosting，不看 cfxha | 16 条 md5 改前==改后 |
| 数据漂移 | ✅已修 | 重生成 `inputs.sha256`（4 条）；`expected.tsv` 不变 | `--data-only` rc=0 |
| 可达 FAIL | ✅已修 | 证据脚本 E 段注入/还原（cp+md5，不用 git 还原） | E1–E4 全 PASS |

### 第 1 轮 reviewer 验收（2026-12-04）

**重跑记录（以下均本 reviewer 自跑，命令在任务 worktree 仓库根执行）**

1. `grep -rn "trap[[:space:]]*cfx0,[[:space:]]*0x3FF" tests/` ⇒ 无输出（0 命中）；`cfx0 … SEMIHOST_TAG` 同 0；`tests/` 现存 `trap cfx0` 仅 4 处（`data/cfx/README.md`、2 个 lit 用例，均 immu18=0，属非 semihosting、未动 ✓）。
2. 运行期证据目录内的 `run.sh`（FULL=1）：**第 1 次 rc=1 / 5 FAIL** —— `D:inst four-way rc=75`，脚本 3 次重试仍遇并发 writer-guard（环境干扰，如实记录、未凑绿）；**第 2 次 rc=0 / 0 fail**，16 条签名 md5 与改前基线（07:40 生成，早于 07:41 改写）逐条相等：hart `11515a88…`、time `6b5b04fd…`、pmem `cb299a59…`、cache `f8939ddf…`、inst `97d15151…`（arch 4 例 × qemu/gem5/chipyard + inst 1 例 × idl/qemu/gem5/chipyard）。同一脚本在主工作树执行 ⇒ **rc=2**（拒绝）。
3. `python3 tools/testcases/inst/check_inst_sig.py --data-only` ⇒ **rc=0**（274 镜像 / 4690 槽）；`make check-case-ledger` / `check-tests-index` / `validate-vectors` / `check-inst-macro-scope` / `check-knowledge-refs` ⇒ 逐条 **rc=0**。
4. `git diff --exit-code de1118bef..HEAD -- tests/data/inst-signature/expected.tsv tests/case-ledger.tsv` ⇒ rc=0（0 差异）；`sha256sum -c tests/data/inst-signature/inputs.sha256` ⇒ 286/286 OK。
5. **独立注入**：把 `tests/arch/time/time_rtl.S` 一处改回 `trap cfx0, 0x3FF18`（md5 `c8005ca3…`→`c9514553…`、grep 命中 1）⇒ 同一脚本 **rc=1、A1 FAIL（expect=0 actual=1）**、E4 亦红（我的注入未被脚本还原，E2 actual=2）；`cp`+md5 还原相等、grep 回 0 命中 ⇒ **rc=0 / 0 fail 回绿**。副证：注入态（源码 == 改前）下 `arch-time-001` qemu/gem5 签名仍 `6b5b04fd…` == 改前基线 ⇒「改前/改后签名一致」由本 reviewer 独立复现。
6. 快照对账：改动 20 文件 md5 前后 `diff` 为空；任务树 `git status --porcelain -uall` 为空；主工作树状态与开审时逐行相同（其 2 个未提交文件系开审前既有，非本次产生）。

**约束核验**：21 文件 = `tests/` 19（18 源码/注释 + `inputs.sha256`）+ 耦合脚本 + 本任务书，与完成区声明一致；未碰 spec/RTL、未升版本号。耦合断言必要且正确（`engine_parity_run.sh` B2 的 `grep -c` 实测 1，改前为 0 ⇒ 不改必红）。`ssp_runtime.s` 属同类 semihosting（`rd16=0x18` + `0x3FF00`），llvm-mc 可汇编（`cfx_hmon`→`7f 0f ff 00`、`cfx0`→`7f 03 ff 00`，编码确不同）。四平台判定只看 immu18（QEMU `immu18>=0x3FF00`、gem5 `(immu18&0x3FF00)==0x3FF00`、chipyard `imm18(17,8)===0x3FF.U`、IDL `(immu18>>8)&0x3FF==0x3FF`）⇒ 语义不变成立。`mode_entry.S` 旧 `escape …, [..]` 汇编失败在父提交即存在（本 reviewer 试汇编复现），与本任务无关。

**阻断 findings**

- **F1 改写面不完整（目标 4「完整改写清单 / 未改清单」未达成）**：`tests/` 内仍 **57 行** semihosting 调用点非 `cfx_hmon`（`cfx_umon` 55 + `cfx_power` 2，26 文件：`arch/umon/m5_semi_*.S`、`arch/common/env-*/env.S`、`ee-vast/*`、`unit/linux/semihost_*_probe.S`、`unit/llvm/e2e/smoke_*.s`、`tset/embench/…/boardsupport.c.patch`、`unit/gem5/tiny_hmon/tiny_hmon.S`，及 `arch/umon/expected.yaml` 约定行）。按 `contract-semihosting §1` / `Kaiwu §5.1`（`cfxha==3` 才是 semihosting），在收紧 cfxha 的 enforcing 平台（`m19-chipyard-024`）会退化为一般 trap / ILLI；完成区判定表与遗留清单均未披露。
- **F2 `run.sh` A3 提交后恒真**：基线取 `HEAD`，而 `ed6b93154` 已含改写 ⇒ 实跑 `expect=>=0 actual=38`，无可达 FAIL；应改用改写前固定参照（父提交 `de1118bef`）。
- **F3 范围披露偏窄（非阻断，需另立任务）**：命中数 —— `tools/chipyard/cfx` 2、`tools/testcases/integ/cfx3` 6、`components/linux` 4+1（`traps.c`/`early_console` 真代码）、`components/picolibc` 1（`cfx_umon` 真代码，未披露）、`tools/testcases/arch/min_rom_probe_*` 6（`cfxha=0` 探针，未披露）、`.tao/archive` 5；背景「77 个文件」与现场派生不符（`cfx0` 拼写 27 文件/49 行；任意拼写 83 文件/154 行）。⇒ components/tools 侧建议另立任务收口。

**判决：Needs Revision** —— ① F1：补齐 `tests/` 内 57 行同类调用点，或在完成区把它们列入「未改清单 + 另立任务号」（范围由架构师裁定）；② F2：修 A3 基线派生后重跑脚本贴真实 rc。其余验收项在本 reviewer 自己的重跑下全部通过。

### 第 2 轮 reviewer 验收（2026-12-04）

**重跑记录**（本 reviewer 自跑；证据一律「运行期证据目录内的 `run.sh`」）
1. `run.sh` FULL=1：第 1 次 **rc=1 / 2 FAIL**（根因：并发会话重建 `gem5.opt` 致「不可执行」——环境干扰，如实记录、不凑绿）；第 2 次与复跑均 **rc=0 / 0 fail（39 PASS）**；同脚本在主工作树执行 ⇒ **rc=2** 拒绝。
2. **独立注入（非脚本自检）**：`tests/arch/time/time_rtl.S` 一处改回 `trap cfx0, 0x3FF18`（md5 `c8005ca3…`→`c9514553…`、非 hmon 命中 1）⇒ **A1 FAIL actual=1**、A2 FAIL `93≠94`、rc=1；`cp`+md5 还原相等、命中回 0、任务树 `git status` 空 ⇒ 回绿。
3. **F1 ✅**：`grep -rniE "trap\s+cfx[a-z0-9_]+,\s*(0x3FF|\(SEMIHOST_TAG)" tests/` ⇒ 总 **94**、非 `cfx_hmon` **0**（上轮 57 行清零）；抽样 `tiny_hmon.S:582`、`m5_perm_*`（semihosting 行已 hmon，`trap cfx7,0`/`cfx_smon,0` 未动）、`ee-vast/hmon_vast.S:171`（`cfx_smon,0x30001` 未动）均对；`expected.yaml:39/189`、`tiny_hmon/README.md §5`、`boardsupport.c.patch` 注释+代码同步必要且正确。
4. **F2 ✅**：`run.sh` 固定 `BASE_COMMIT=de1118bef`，A2 `now_hmon==base_all`、A3 `now_all==base_all`（不再取 `HEAD`）；可达 FAIL 见第 2 条。
5. **F3 ✅**：实测 `components/linux` 5（early_console 3 + traps.c 1 + changelog 1）、`picolibc` 1+1、`tools` 2+6+6，与完成区一致，未声称收口。
6. **回归 ✅**：`--data-only` rc=0（274 镜像/4690 槽）；5 门控独立重跑全 rc=0；`expected.tsv`/`case-ledger.tsv` 对 `de1118bef` diff rc=0；独立重跑 `arch-time-001/qemu`=`6b5b04fd…`、`arch-cache-003/chipyard`=`f8939ddf…` 均 == 基线；变更 50 文件（`tests/` 48 + parity 脚本 + 任务书），未碰 spec/RTL/版本号；主树开审/收审 `git status` 均空、两宏 md5 `b21814e2…`/`d92a0610…` 不变。

**阻断 finding（新）**
- **F4 改写面仍缺 2 处（F1 同类）**：`tests/shared/signature.py:327,339` 的 `self.asm.trap(0, SEMIHOST_TAG + …)` 实发 `trap cfx0, 0x3FF05/0x3FF03`（本 reviewer 实测字 `0x7f03ff05`/`0x7f03ff03`，ha=0）；**可达**：`arch-power-001` 的 ROM 内两字各命中 1、`cfx_hmon` 版各 0（该例 PASS）。本任务两提交对该文件 0 行改动、判定表/完成区均未列 ⇒ 违 `contract-semihosting §1`（`cfxha==3`），且 A1 文本 grep 看不见 ⇒「`tests/` 非 hmon = 0」实质不成立。**改法**：改 `trap(3, …)`（或命名常量）+ A1 补非文本形态断言（可达 FAIL）+ 重跑 `run.sh` FULL=1 并复验 ptw/power/umon 签名；`tools/` 同形式 11 处并入 F3 另立任务清单。

**判决：Needs Revision** —— 仅 F4；上轮 F1/F2/F3 与全部回归项在本 reviewer 自己的重跑下通过。

### 第 3 轮 reviewer 验收（2026-12-04）

**重跑记录**（均本 reviewer 自跑；证据 = 仓库根执行运行期证据目录内的 `run.sh`）
1. **F4-1 ✅**：`tests/shared/signature.py` 两处 `trap(SEMIHOST_CFXHA,…)`（331/343 行）、`SEMIHOST_CFXHA=3`，`tests/` 下 `trap(0` 0 残留；运行期断言在 `run.sh` rom_info——现场解析 `contracts/cfx-aliases.txt` 的 `scalar cfx_hmon`=3 与常量比对（本 reviewer 以错值实测抛 `AssertionError`，非裸 3），另核 `contract-cfx-aliases.md` 亦=3。
2. **F4-2 ✅ 字节级独立复算**（自写解码，不采信其数）：`arch-power-001` ROM `0x7f0fff05`=1、`0x7f0fff03`=1、`0x7f03ff05`=0、`0x7f03ff03`=0；`0x7f03ffxx` 残留 3 字全为 `0x7f03ff00`；monkeypatch 实测 `exit_seq` 调用 3 次、尾字 `0x7f03ff00` ⇒ 源自 tools `node_probe_prelude.exit_seq`（`m19-integ-004` 范围）。
3. **F4-3 ✅ 独立注入**：一处改回 `trap(0,…)`（md5 `1d14267c…`→`28b57c36…`）⇒ `run.sh` FULL=0 **rc=1 / 4 FAIL**（A4a/A4c/A4e/E7，36 PASS）；`cp`+md5 还原相等、任务树 `git status` 空 ⇒ 回绿。
4. **回归 ✅**：`run.sh` FULL=1 **rc=0 / 59 PASS / 0 fail**（无并发干扰）；power-001 三平台 `4f91aee3…`、umon-012 三平台 `f09f35a5…` == `de1118bef` 基线，ptw 三腿 rc=0，inst 四方 rc=0 且 4 md5 `97d15151…`。
5. 自抽独立重跑 `arch-power-001` qemu：rc=0、`signature.bin` md5 `4f91aee3…` == 基线；`--data-only` rc=0（274 镜像/4690 槽）；`check-case-ledger`/`check-tests-index`/`validate-vectors`/`check-inst-macro-scope`/`check-knowledge-refs` 逐条 rc=0。
6. **约束 ✅**：变更 51 文件（`tests/` 49 + parity 脚本 + 本任务书）== 完成区声明，无 spec/RTL/版本号；`expected.tsv`/`case-ledger.tsv` 对 `de1118bef` diff rc=0；基线文件早于首个改写提交；任务书无运行期路径。主树本任务足迹 0：开审 `git status` 空、收审仅多他会话并行写入的 m20 任务书 1 行（mtime+diff 归属，非本 reviewer），两宏 md5 `b21814e2…`/`d92a0610…` 不变。
**非阻断 finding**：`m19-integ-004` 命中表未逐条列 tools Python API 3 文件（`node_probe_prelude`/`build_test_binary`/`inst_sweep`），请 architect 收尾补登。
**判决：Accepted**
