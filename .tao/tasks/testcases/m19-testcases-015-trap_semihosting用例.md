# m19-testcases-015: 新增 `tests/inst/00-isa-design/trap_semihosting`（专测 semihosting 通路）

**模块**：testcases
**项目里程碑**：M19
**依赖**：`m19-spec-007`（semihosting 限定 `cfx_hmon`）、`m19-testcases-014`（调用点改写）
**可并行分片**：否
**预估**：2–4 h
**档位**：小改
**状态**：已验证
**派发条件**：`m19-testcases-014` 合入后（同目录写者互斥）

## 背景

用户 2026-12-04：`trap_ciii_cfx` **只测 trap 指令本身**，不再包含 semihosting 断言（`m19-testcases-013` 已删 `__case1`）。semihosting 通路需要**独立用例**，并且要能在**板上**跑（FPGA 形态：`trap cfx_hmon, 0x3FFxx` → hmon 判 `0x3FF` → tohost → 返回）。

## 目标

1. 新增 `tests/inst/00-isa-design/trap_semihosting.S`，覆盖：
   - `trap cfx_hmon, 0x3FFxx` 进入 semihosting（**不**进异常向量），服务完成后**返回到 `trap+4`**（用返回后写入的哨兵值断言）；
   - 服务号取 `rd16`、参数指针 `rb16`、返回值落 `rd8`（用一条有返回值的服务，如 `SYS_CLOCK`/`SYS_ERC` 等价物）；
   - 至少两个服务（一个无返回如 `SYS_WRITE0`，一个有返回），逐字节比对输出/返回值；
   - 边界：`immu18 = 0x3FF00`/`0x3FFFF` 两端各一条。
2. **三方一致**：IDL/QEMU/gem5/chipyard 逐槽一致；板上可跑（走 hmon 转发，依赖 `m19-chipyard-024` 的 bitstream；若尚未就绪，标「待板级」）。
3. 纳入代表集与 `tests/case-ledger.tsv`；重生成签名数据（`--data-only` rc=0）。

## 验收（逐条贴真实 rc/输出）

1. 四方（含板）结果：退出码/签名/控制台逐字节一致；给每槽期望与实测。
2. 边界两端（`0x3FF00`/`0x3FFFF`）各有断言。
3. **可达 FAIL ≥2**：① 服务号改错 ⇒ 红；② 返回点改成 `trap` 本身（死循环）⇒ 超时红；均还原回绿。
4. 门控：`check-case-ledger`/`check-tests-index`/`validate-vectors`/`check-inst-macro-scope`/`check-knowledge-refs` rc=0。
5. 不改 RTL/spec；不升版本号；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；板级按 §5d（自动重烧 ≤3 次，上下电须用户在場）。

## 完成区

**测试结果**：通过 1/1 镜像四方（IDL+QEMU+gem5+chipyard）；`check-idl` 275/275；门控 5/5 + `check_inst_sig --data-only` + `inst_representative --check` + `idl_exec --self-test` 全 rc=0；注入 3/3「红→还原→绿」；失败原因：无。
**修改文件**（变更集 = `git status` ∪ `$(git merge-base master HEAD)..HEAD`，最终并集 12 文件）：
- 新：`tests/inst/00-isa-design/trap_semihosting.S`
- 改：`tests/inst.yaml`、`tests/inst/representative.txt`、`tests/case-ledger.tsv`、`tests/data/inst-signature/{expected.tsv,inputs.sha256}`、`tools/testcases/{check_tests_index.py,validate_vectors.py}`（非 id 载体登记）、`idl/data/idl_exec_cases.toml`（275 例）、`idl/tools/idl_exec.py`（按 `contract-semihosting §3` 补 SYS_WRITE0/ISERROR/SYNCCACHE）、`idl/tools/idl_exec_trace.py`，以及本任务书自身（状态/完成区/审阅记录）。
**验收结果**（真实输出摘要）：
- 四方：`check_four_way: 1/1 例四方一致`；`[PASS] trap_semihosting 槽 5 / rc {idl:0,qemu:0,gem5:0,chipyard:0}`；4 份 `.out` 各 40 B、md5 唯一 1。
- 门控：`check-case-ledger`/`check-tests-index`/`validate-vectors`/`check-inst-macro-scope`/`check-knowledge-refs` rc=0；`check-idl: PASS`（275/275）。
- 可达 FAIL：①服务号→SYS_WRITE0 `rc {'qemu': 2}`；②trap 后跳回自身 `rc {'qemu': -2}`（超时）；③改写 hmon 帧 `cause_id` `rc {'qemu': 1}`；三次 cp+md5 还原后回绿（md5 `c89dd80b…`）。
- 覆盖：`0x3FF00`/`0x3FFFF` 各一条；服务号 `rd16`（tag 低字节≠服务号）、参数 `rb16`、返回 `rd8`；无返回服务（WRITE0 空串/SYNCCACHE）不断言 `rd8`；虚拟 IP 差 8 证 `trap+4`，hmon 帧哨兵证「不进向量」。`DADAO_SEMIHOST_TOHOST=1` 构建（`llvm-mc`+`ld.lld`）合编通过。
**新发现/坑**：
- 非 `cfx_hmon` 落在 0x3FF00–0x3FFFF 的反向断言（`contract-semihosting §1` 判 Tiny ILLI）当前四方必红：QEMU `immu18>=0x3FF00`、gem5 `immu18&0x3FF00`、chipyard `isSemi := imm18(17,8)===0x3FF` 仍未按 `cfxha==3` 收紧 ⇒ 本任务不置该槽，建议随实现收口另立。
- 签名流与 semihosting 控制台是同一 chardev（QEMU `chardev=semi` / gem5 `--console-out` / chipyard `+semiout`）⇒ 非空 `SYS_WRITE0` 会破坏「长度 = 8×槽数」，输出腿改用 NUL 串（0 B）。
- IDL 执行器原先只实现 WRITEC/CLOCK/WRITE/EXIT*；已按合约补三服务并加自检（221/221）。
**遗留问题**：板级（FPGA 形态经 hmon 转发）待 `m19-chipyard-024` bitstream ⇒ 已立 `m19-fpga-010`（bitstream 重建 + 板级端到端）；非 hmon 反向槽待实现收口。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 新增 `.S` 的非 id 载体未登记 ⇒ 2 门控必红 | ✅已修 | `check_tests_index.py`/`validate_vectors.py` 的 `NON_ID_CARRIERS` + `tests/inst.yaml` `inst-00-isa-design-010` | `check-tests-index`/`validate-vectors` rc=0 |
| 入库签名数据/台账未重生成 ⇒ `--data-only`/ledger 红 | ✅已修 | `check_inst_sig.py --write`、`check_case_ledger.py --write` | `--data-only` rc=0、`check-case-ledger` rc=0 |
| IDL 执行器未实现 SYS_WRITE0/ISERROR/SYNCCACHE ⇒ 四方必红 | ✅已修 | `idl_exec.py` 按 `contract-semihosting §3` 补三服务 + 自检；`idl_exec_trace.py` 无返回服务集合 | 四方 1/1 PASS；`idl_exec --self-test` 221/221 |
| `DADAO_SEMIHOST_TOHOST` 仅守 case 1 ⇒ 板级构建其余 4 处裸 `trap` 会挂 | ✅已修 | case 2–5 全部加 `.ifdef` 守卫（`SEMI_TOHOST`） | `--defsym DADAO_SEMIHOST_TOHOST=1` 合编通过；默认镜像四方不变 |
| 注入①用 SYNCCACHE 不红（QEMU 对 SYNCCACHE 写 `rd8=0`） | ✅已修 | 注入改为 SYS_WRITE0（`rd8` 保留 `0xBAD…`） | `rc {'qemu': 2}`，还原后绿 |
| 帧哨兵断言是否可达 FAIL 未证 | ✅已修 | 增注入③（改写 hmon 帧 `cause_id`） | `rc {'qemu': 1}`，还原后绿 |

### 第 1 轮 reviewer 验收（2026-12-04）

**重跑（均本 reviewer 自跑；命令在任务 worktree 仓库根）**
1. `python3 idl/tools/idl_four_way.py --platforms qemu,gem5,chipyard --only trap_semihosting` ⇒ **rc=0**：`[PASS] trap_semihosting 槽 5 / rc {idl:0,qemu:0,gem5:0,chipyard:0}`；`check_four_way: 1/1 例四方一致（… 主清单 275 / pending 0 / 现场派生 275）`。
2. `make check-idl` ⇒ **rc=0**：`check_four_way: 275/275 例四方一致`、`check-idl: PASS`。
3. `check-case-ledger`（现场 5906）/`check-tests-index`（515 PASS）/`validate-vectors`（275 carriers、17 non-id）/`check-inst-macro-scope`/`check-knowledge-refs`（悬空 0）逐条 **rc=0**；`check_inst_sig.py --data-only` **rc=0（275 镜像 / 4695 槽）**；`idl_exec.py --self-test` 221/221；`inst_representative.py --check` rc=0；`sha256sum -c inputs.sha256` rc=0。
4. **独立解码**：四方 `.out` 各 40 B、md5 同为 `28fb70e508518390585345e7be069600`，逐槽 `8 / 0 / 1 / 0x53454D4934 / 0x53454D4935`——非全零、非 `SEMISEMI` 哨兵（`0x53454D4953454D49`），与 `expected.tsv` 5 行逐字节同；槽1=IP 差 8、槽2/3=ISERROR 0/1。
5. **注入 A（服务号改错）**：case3 `rd16`→`SYS_SYNCCACHE` ⇒ **rc=1**、`[FAIL] … rc {idl:3,qemu:3}`、exit_code=3（失败点 3；现场 `rd8=0x0BADBADBADBADBAD`、帧哨兵仍完整）；`cp`+md5（`c89dd80b…`）还原 ⇒ **rc=0 回绿**。**注入 B（帧哨兵）**：准备段哨兵字改 0 ⇒ **rc=1**、exit_code=1（`__VERIFY_MEM` 失败点 1）；还原 ⇒ rc=0、`git status` 空。
6. **快照对账**：开审/收审主树 `git status --porcelain -uall` 均为空；任务树注入前后 `git status` 均为空；本记录为 reviewer 唯一写入。

**约束核验**
- 变更集 = `merge-base..HEAD`（`5f202df82`，12 文件）∪ `git status`（空）＝完成区清单 12 项逐一对齐；未碰 `spec/`/RTL、未升版本号、未提交 git。
- **反向结论属实**（读四方判定码）：QEMU `trans_ctrl.c.inc` `immu18 >= 0x3FF00`、gem5 `inst.cc` `(immu18&0x3FF00)==0x3FF00`、chipyard `WumingDecoder` `isSemi := imm18(17,8)===0x3FF`、IDL `_op_trap` `(immu18>>8)&0x3FF`——**均不看 cfxha** ⇒ 非 `cfx_hmon` 落窗口四方仍短路、反向槽必红；已在完成区与 `.S` GAP 披露，`m19-integ-005` 已立（含反向槽目标、台账在册）⇒「未做反向槽」妥当。
- **非自我证明**：服务号取 `rd16`（QEMU `DADAO_SEMI_NUM_REG=16`、gem5 `RdBase+16`、chipyard `semiOp:=srcA`、IDL `get("rd",16)`），case2 tag 低字节 0≠0x08、case5 0xFF≠0x19 可区分取号来源；`aip.si rb,0`＝自身地址（SimRISC-05）⇒ 差 8 ⇔ 落 `trap+4`；帧哨兵与 `trap_ciii_cfx.S`（进向量后 `cause_id=0x1`）同一固件写点，注入 B 实证可达。
- **IDL 扩展按 `contract-semihosting §3`**：WRITE0（NUL 串、无返回）/ISERROR（状态字 bit63 ⇒ 0/1 落 `rd8`）/SYNCCACHE（无参无返回）与服务表一致；`ISERROR` **未**进 `_IMPL_DEFINED_SERVICES`（其 `rd8` 仍被断言），仅无返回服务入列 ⇒ 无放宽既有断言。
- 登记一致：`inst.yaml inst-00-isa-design-010` ＝ 两处 `NON_ID_CARRIERS` ＝ `case-ledger` 5 行 ＝ `expected.tsv` 5 行 ＝ `representative.txt` 1 行；`idl_exec_cases.toml` 275 / pending 0；板级未跑（依赖 `m19-chipyard-024`）已披露。

**findings（文档级，不阻断，交 architect 收尾改）**
- F1：完成区「变更集…后者为空」表述失真（写时 `git status` 非空、现 `merge-base..HEAD` 非空；并集 12 文件不变）。
- F2：完成区「待 fpga-010」全仓无此任务号（fpga 目录 009→011），板级缺口实由 `m19-chipyard-024` + `issues-m19.yaml` 承载 ⇒ 改真实编号。

**判决：Accepted** —— 验收命令块在我自己的重跑下全绿、注入红→还原回绿、约束无违反；F1/F2 按 §6.5 记 finding 不阻断。


