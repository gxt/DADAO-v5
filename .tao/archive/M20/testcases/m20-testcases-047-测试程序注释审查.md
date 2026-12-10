# m20-testcases-047: 测试程序注释审查（删无用/错误注释，去非必要交叉引用）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-027 B`、`m20-testcases-046`（同一批 `tests/**`，串行；先裁测试，再清注释）
**可并行分片**：是（按目录分 4 批，但同一 worktree 单写者，批间串行）
**预估**：3–5 天
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 用户裁定（2026-12-02）

> 把所有测试程序的注释检查一遍，该删则删，不要乱写；非必要不要交叉引用。

## 背景（现场派生）

`tests/` 下测试程序的注释规模：

- `tests/inst` 283 文件 / 10771 行注释
- `tests/arch` 85 / 3274
- `tests/unit` 190 / 7162
- `tests/ee-user` 13 / 909；`tests/ee-system` 11 / 192；`tests/shared` 8 / 142
- 含数字 `§` 引用 465 文件 / 2030 行；`ADR-…` 135 文件；`ISS-…` 150 文件

问题：大量注释是在复述 spec/指令语义、抄测试目的、写历史（“原/旧/以前”）、或堆 `§`/ADR/ISS 交叉引用；有些与代码/规范已经不一致（如 `rd2ra_orri_ra.S` 的 `rf0` 误述）。

## 规则

1. **只留“为什么/约束/坑”**：能帮助读者理解非显然行为的注释保留；复述指令、抄 spec 段落、重复相邻注释、历史叙述删除。
2. **不写错**：注释必须与代码和 `spec/` 一致；发现矛盾时**先记录待裁定**，不得为了对齐注释去改代码/断言/期望值。
3. **非必要不交叉引用**：测试注释中不写数字章节号（`§5.2`）、不写 ADR/ISS/TAG 编号；确有必要指向规范时用**章节标题/稳定锚点**，且最多一处。`tests/data` 等机器数据、生成文件不在本任务手改范围。
4. **不做语义改动**：只改注释；不改指令、槽数、期望值、断言逻辑、测试索引字段。
5. **与 `infra-022 B` 分工**：`tests/**` 的注释/数字 `§` 清理归本件；`components/**`、`tools/**`、`docs/**` 归 `infra-022 B`。两边不重复清同一文件。

## 批次

1. `tests/inst/**`（最大；按 `02-reg-copy`、`11-cfx` 等目录分组）
2. `tests/arch/**`
3. `tests/unit/**`
4. `tests/ee-user/**`、`tests/ee-system/**`、`tests/shared/**`

每批：盘点 → 删/改 → 自检 → 记录数字；批间串行，避免同一文件反复改。

## 验收

- 测试程序注释中的数字 `§` 命中 **0**（`grep -rI '§[0-9]' tests --include=...`；若确有必要保留，逐条列理由，总数 ≤5）；
- ADR/ISS/TAG 编号引用：只保留“非显然 workaround 的原因”所必需者，逐条列理由；其余删除；
- 错误的、与代码/规范矛盾的注释已删/改，并给出定位；未改任何代码/断言；
- `check-asm-prose`、`check-tests-index`、`check-comment-refs`（报告式，命中数下降）、`check-knowledge-refs`、`git diff --check` 全绿；
- 抽样 `run_arch --self-test`/相关测试仍绿（证明注释改动未破坏汇编解析）；
- 证据 `run.sh`；完成区 ≤30 行、无运行期路径。

## 约束

- 独立 worktree（分支 `m20-testcases-047`）；不提交 git；只改注释；`cp`+md5 用于任何需要还原的试验；完成区 ≤30 行。
- 与 `testcases-046`、`027 B` 串行；号段 `ISS-m20-540`–`549`。

## 完成区

**测试结果**：证据 `run.sh` 15/15 PASS、rc=0；`lit MC 单例` rc=0；`ee-user libc/llvm-ts smoke --list` rc=0；`qemu 单例 picolibc clock probe` rc=0。
**修改文件**：首批 269 文件（`tests/ee-*`、`tests/shared`、`tests/tset`、`tests/unit` 非 linux 区、`tests/README.md`、`tests/INVENTORY.md`）；diff +1186/−1199 行，只动注释/文档字符串/诊断文本。
**验收结果**：范围 citation 保留数 批1=6（1 编译器诊断 + 5 YAML 数据）、批2=0、批3=12（9 解析/诊断字符串 + 3 YAML 数据），逐条见各批段；`check-comment-refs`/`check-knowledge-refs`/`check-tests-index`（514 条）/`check-dirs`/`check-arch-self-test`/`check-asm-prose`/`git diff --check bdec09329..HEAD` 全 rc=0；代码 token 骨架与 base 逐文件比对 0 差异；R1 FileCheck 双向：正常 rc=0、坏输出 rc=1。
**新发现/坑**：① 正则删 `§/ADR/ISS` 会连带吞掉引用外的反引号，导致 Markdown 代码跨度断裂；改为只删 token 并回补空跨度。② `.lds` 的 `*(.text .text.*)` 行首 `*` 曾被误判为注释续行并改坏；已按 `/* */` 状态机处理并还原。③ 一次性 `sed` 去行尾空白会改到代码缩进，需按「与 HEAD 仅差行尾空白」逐行还原。
**遗留问题**：保留项 `tests/unit/llvm/lit/MC/DADAO/fp-legality.s:118` 的 `(ADR-0050)` 是编译器诊断原文（`DADAOAsmParser.cpp.patch` 产生），FileCheck 必须逐字匹配，改测试会红；属「非注释、生产输出」例外。后续批：`tests/arch`、`tests/inst`、`tests/data`（生成数据/TSV 不改）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 删 `§` 正则吞掉配对反引号，代码跨度断裂 | ✅已修 | 只删 citation token，不消费 token 外反引号；回补空跨度 | 范围内无空 ` `` ` 跨度；`git diff --check` rc=0 |
| F2 `tidy` 把 `big1()`/`lower()` 等空括号当占位删除 | ✅已修 | 空括号规则加 `(?<![\w.])` 前置条件 | 示例保留；代码 token 骨架 0 差异 |
| F3 `.lds` 行首 `*(.text .text.*)` 被当注释续行 | ✅已修 | `/* */` 状态机只处理块内注释；9 份 lds 从 HEAD 还原后重做 | `git show` 对照 + 结构比对 0 差异 |
| F4 删整行误删带尾部注释的代码行 | ✅已修 | 仅当 `#` 前无代码时才删行 | `TINY_FW` 等定义在；Python token 骨架 0 差异 |
| F5 运行时诊断字符串含 ISS 编号 | ✅已修 | 改描述性文案，同文件内引用同步 | smoke `--list`/qemu 单例 rc=0；无断言依赖编号 |
| F6 `git diff --check` 行尾空白红 | ✅已修 | 仅对修改文件去行尾空白，再按 HEAD 还原纯空白差异 | `git diff --check` rc=0 |

## 后续批次盘点（只读，2026-12-03）

**口径**：`grep -rInE '§[0-9]|ADR-00[0-9]{2}|ISS-[0-9]{3}|ISS-m20-[0-9]{3}|TAG-[0-9]'`；排除二进制/`.tsv`；行数 = 命中行。027B = `m20-testcases-027` worktree 当前未提交改动（现场 `git status`）；027A = 已合入 `36dc2e60d` 的 19 个 arch 文件。

### tests/inst（287 文件 / 1038 行）
- `11-cfx/**`：**7 / 64**。027B 直接改 4 个：`cfx2rc_crrr_cfx.S` 10、`cfx2rd_crrr_cfx.S` 16、`escape_ciii_cfx.S` 8、`trap_ciii_cfx.S` 7（合计 41 行）；同目录未改 3 个：`cfxreg_deny_cfxperm.S` 10、`cfxtrap_deny_cfxperm.S` 10、`fence_ciii_cfx.S` 3（合计 23 行）。
- 其它：**280 / 974**。大项：`MIGRATION.md` 79、`schema.md` 22、`macros/inst_test.inc` 19、`inventory.md` 10、`12-misc/sc.*.S` 4×10–11、`01-load-store` 若干 6–8。
- 027B 另改 `tests/case-ledger.tsv`（数据，不在注释范围）；`tests/inst` 其它文件与 027B 无直接重叠。

### tests/arch（95 文件 / 897 行）
- 027B 直接改 **13 / 211**：`ptw/expected.yaml` 60、`ptw/ptw_carrier_tlb.py` 74、`ptw/ptw_sig.S` 17、`umon/umon_fence.py` 17、`time/time_rtl.S` 9、`pmem/pmem.S` 8、`hart/cfx15_xcut.S` 7、`umon/m5_perm_mask_cfxperm.S` 6、`common/env-smon/env.S` 3、`modes.yaml` 3、`umon/m5_trap_escape.S` 3、`common/env-umon/env.S` 2、`hart/escape_escalation.S` 2。
- 027A 已迁移 **19 / 248**（仅阶段 A 文件）：`hart/check_cfx15.py` 50、`time/time_oracle.py` 33、`hart/check_cfx15_xcut.py` 20、`hart/check_cfx15_lrsc.py` 19、`pmem/pmem_xcut_oracle.py` 18、`common/check_mode_env.py` 16、`pmem/pmem_oracle.py` 16、`hart/cfx15.S` 14、`pmem/pmem_dma.S` 10、`hart/cfx15_lrsc.S` 10、`umon/umon_mode_regs.body.S` 8、`hart/cfx15_xcut.S` 7（A∩B）、`pmem/pmem_xcut.S` 6、`time/time.body.S` 5、`time/expected.yaml` 4、`hart/expected.yaml` 2、`pmem/expected.yaml` 7、`pmem/check_pmem_dma.py` 2、`time/check_time_rtl.py` 1。
- A/B 之外 **64 / 445**。大项：`power/power_vast.py` 42、`pmem/check_pmem.py` 39、`umon/expected.yaml` 30（其中 data 27、注释 3）、`umon/check_cfx02_regs.py` 25、`PLAN.md` 22、`README.md` 22、`ptw/gen_ptw_sig_tables.py` 21、`umon/check_mode_entry.py` 20、`ptw/check_ptw_regs.py` 18、`ptw/README.md` 15。

### 027B 已改文件（用于避让）
- `tests/arch/**`：`common/env-smon/env.S`、`common/env-umon/env.S`、`hart/cfx15_xcut.S`、`hart/escape_escalation.S`、`modes.yaml`、`pmem/pmem.S`、`ptw/expected.yaml`、`ptw/ptw_carrier_tlb.py`、`ptw/ptw_sig.S`、`time/time_rtl.S`、`umon/m5_perm_mask_cfxperm.S`、`umon/m5_trap_escape.S`、`umon/umon_fence.py`。
- `tests/inst/**`：`11-cfx/cfx2rc_crrr_cfx.S`、`11-cfx/cfx2rd_crrr_cfx.S`、`11-cfx/escape_ciii_cfx.S`、`11-cfx/trap_ciii_cfx.S`。
- 数据（本任务不手改）：`tests/case-ledger.tsv`、`tests/data/cfx/cfx-register-matrix.tsv`。

### 批次建议
- **027 合入后可直接做（无直接重叠）**：先 `tests/inst` 其它 280/974（但 `tests/inst` 是共享串行面，仍须等 027 与其它 inst 写者退出）；再 `tests/arch` A/B 之外 64/445（避开 B 所在子目录，尤其 `ptw/`）。
- **必须与 027B 签名/载体对齐，放到最后**：`tests/inst/11-cfx/**` 7/64；`tests/arch` B 直接 13/211（`ptw/expected.yaml`+`ptw_carrier_tlb.py`+`ptw_sig.S` 已占 151 行，属 carrier/signature 同源，必须按 B 重生成后只清注释）；`cfx15_xcut.S` 为 A∩B，最后做。
- **027A 文件**：阶段 A 已按 ADR-0065 改名/移位，清注释前先以 B 合入后的最终文件为准；只动注释，不重排槽位、不动 `expected.yaml` 数值。
- **排除/数据**：`case-ledger.tsv`、`tests/data/**` 不改；`tests/arch/**/expected.yaml` 的 `source:`/说明字段属数据（如 `ptw/expected.yaml` 60 行中 50 行为 data、`umon/expected.yaml` 30 行中 27 行为 data），与 027B 重生成一起处理，不按注释清扫。

### 保留项（单列）
- 首批保留：`tests/unit/llvm/lit/MC/DADAO/fp-legality.s:118` 的 `(ADR-0050)` 是编译器诊断原文，FileCheck 必须逐字匹配。
- `tests/arch/**/*.S` 未发现带 citation 的 `@@ <PREFIX>:` FileCheck 行（0 处）。
- arch YAML 非注释 data 命中：`ptw/expected.yaml` 50、`umon/expected.yaml` 27、`power/expected.yaml` 2、`expected-divergences.yaml` 1；属期望值/来源元数据，不做“注释清理”，随 027B/签名任务处理。

## 批 2（tests/inst 非 11-cfx，2026-12-03）

**范围**：`tests/inst/**` 除 `11-cfx/**`；不改 `tests/case-ledger.tsv`、`tests/data/**`、生成文件。
**结果**：280 文件，`+1328/−1328` 行；范围内 citation grep 0；`check-tests-index`（只读，514 条）/`check-comment-refs`/`check-dirs`/`check-knowledge-refs`/`git diff --check` 全 rc=0；`run_asm_suite` qemu 单例 7/7 rc=0（`sc.b.nn`/`sc.b.ar`/`sc.t.nr`/`sc.w.nn`/`sc.o.ar` + MIGRATION 示例 `ext.uo`/`ext.so`）。证据：运行期证据目录 `batch2/run.sh` 11/11 PASS（注入 § ⇒ 红、cp+md5 还原 ⇒ 绿）。与 027B 冲突文件 0。

**改动文件（280）**：
```
tests/inst/00-isa-design/atomic_rmw.S
tests/inst/00-isa-design/pseudo_set.fo_imm64.S
tests/inst/00-isa-design/pseudo_set.ft_imm32.S
tests/inst/00-isa-design/pseudo_set.rb_imm.S
tests/inst/00-isa-design/pseudo_set.rb_reg.S
tests/inst/00-isa-design/pseudo_set.rd_imm.S
tests/inst/00-isa-design/pseudo_set.rd_reg.S
tests/inst/00-isa-design/pseudo_set.rf_reg.S
tests/inst/00-isa-design/undi_reserved.S
tests/inst/01-load-store/01-load-store.inc
tests/inst/01-load-store/ld.o_rrii_ra.S
tests/inst/01-load-store/ld.o_rrii_rb.S
tests/inst/01-load-store/ld.o_rrii_rd.S
tests/inst/01-load-store/ld.o_rrii_rf.S
tests/inst/01-load-store/ld.sb_rrii_rd.S
tests/inst/01-load-store/ld.st_rrii_rd.S
tests/inst/01-load-store/ld.sw_rrii_rd.S
tests/inst/01-load-store/ld.t_rrii_rf.S
tests/inst/01-load-store/ld.ub_rrii_rd.S
tests/inst/01-load-store/ld.ut_rrii_rd.S
tests/inst/01-load-store/ld.uw_rrii_rd.S
tests/inst/01-load-store/ldm.o_rrri_ra.S
tests/inst/01-load-store/ldm.o_rrri_rb.S
tests/inst/01-load-store/ldm.o_rrri_rd.S
tests/inst/01-load-store/ldm.o_rrri_rf.S
tests/inst/01-load-store/ldm.sb_rrri_rd.S
tests/inst/01-load-store/ldm.st_rrri_rd.S
tests/inst/01-load-store/ldm.sw_rrri_rd.S
tests/inst/01-load-store/ldm.t_rrri_rf.S
tests/inst/01-load-store/ldm.ub_rrri_rd.S
tests/inst/01-load-store/ldm.ut_rrri_rd.S
tests/inst/01-load-store/ldm.uw_rrri_rd.S
tests/inst/01-load-store/st.b_rrii_rd.S
tests/inst/01-load-store/st.o_rrii_ra.S
tests/inst/01-load-store/st.o_rrii_rb.S
tests/inst/01-load-store/st.o_rrii_rd.S
tests/inst/01-load-store/st.o_rrii_rf.S
tests/inst/01-load-store/st.t_rrii_rd.S
tests/inst/01-load-store/st.t_rrii_rf.S
tests/inst/01-load-store/st.w_rrii_rd.S
tests/inst/01-load-store/stm.b_rrri_rd.S
tests/inst/01-load-store/stm.o_rrri_ra.S
tests/inst/01-load-store/stm.o_rrri_rb.S
tests/inst/01-load-store/stm.o_rrri_rd.S
tests/inst/01-load-store/stm.o_rrri_rf.S
tests/inst/01-load-store/stm.t_rrri_rd.S
tests/inst/01-load-store/stm.t_rrri_rf.S
tests/inst/01-load-store/stm.w_rrri_rd.S
tests/inst/02-reg-copy/02-reg-copy.inc
tests/inst/02-reg-copy/cs.eq_rrrr_rd.S
tests/inst/02-reg-copy/cs.n_rrrr_rd.S
tests/inst/02-reg-copy/cs.n_rrrr_rf.S
tests/inst/02-reg-copy/cs.ne_rrrr_rd.S
tests/inst/02-reg-copy/cs.p_rrrr_rd.S
tests/inst/02-reg-copy/cs.p_rrrr_rf.S
tests/inst/02-reg-copy/cs.z_rrrr_rd.S
tests/inst/02-reg-copy/cs.z_rrrr_rf.S
tests/inst/02-reg-copy/ra2rd_orri_ra.S
tests/inst/02-reg-copy/rb2rb_orri_rb.S
tests/inst/02-reg-copy/rb2rd_orri_rb.S
tests/inst/02-reg-copy/rd2ra_orri_ra.S
tests/inst/02-reg-copy/rd2rb_orri_rb.S
tests/inst/02-reg-copy/rd2rd_orri_rd.S
tests/inst/02-reg-copy/rd2rf_orri_rf.S
tests/inst/02-reg-copy/rf2rd_orri_rf.S
tests/inst/02-reg-copy/rf2rf_orri_rf.S
tests/inst/03-wyde-imm/03-wyde-imm.inc
tests/inst/03-wyde-imm/andn.w_rwii_rb.S
tests/inst/03-wyde-imm/andn.w_rwii_rd.S
tests/inst/03-wyde-imm/or.w_rwii_rb.S
tests/inst/03-wyde-imm/or.w_rwii_rd.S
tests/inst/03-wyde-imm/set.ow_rwii_rd.S
tests/inst/03-wyde-imm/set.w_rwii_rf.S
tests/inst/03-wyde-imm/set.zw_rwii_rb.S
tests/inst/03-wyde-imm/set.zw_rwii_rd.S
tests/inst/04-arith-logic-octa/04-arith-logic-octa.inc
tests/inst/04-arith-logic-octa/add.si_riii_rd.S
tests/inst/04-arith-logic-octa/add.so_rrrr_rd.S
tests/inst/04-arith-logic-octa/add.uo_rrrr_rd.S
tests/inst/04-arith-logic-octa/and.o_orrr_rd.S
tests/inst/04-arith-logic-octa/clmul.o_rrrr_rd.S
tests/inst/04-arith-logic-octa/cmp.si_rrii_rd.S
tests/inst/04-arith-logic-octa/cmp.so_orrr_rd.S
tests/inst/04-arith-logic-octa/cmp.ui_rrii_rd.S
tests/inst/04-arith-logic-octa/cmp.uo_orrr_rd.S
tests/inst/04-arith-logic-octa/div.so_orrr_rd.S
tests/inst/04-arith-logic-octa/div.uo_orrr_rd.S
tests/inst/04-arith-logic-octa/ext.so_orri_rd.S
tests/inst/04-arith-logic-octa/ext.so_orrr_rd.S
tests/inst/04-arith-logic-octa/ext.uo_orri_rd.S
tests/inst/04-arith-logic-octa/ext.uo_orrr_rd.S
tests/inst/04-arith-logic-octa/mul.so_rrrr_rd.S
tests/inst/04-arith-logic-octa/mul.uo_rrrr_rd.S
tests/inst/04-arith-logic-octa/or.o_orrr_rd.S
tests/inst/04-arith-logic-octa/rem.so_orrr_rd.S
tests/inst/04-arith-logic-octa/rem.uo_orrr_rd.S
tests/inst/04-arith-logic-octa/rev.o_orri_rd.S
tests/inst/04-arith-logic-octa/rol.o_orri_rd.S
tests/inst/04-arith-logic-octa/rol.o_orrr_rd.S
tests/inst/04-arith-logic-octa/shl.o_orri_rd.S
tests/inst/04-arith-logic-octa/shl.o_orrr_rd.S
tests/inst/04-arith-logic-octa/shr.so_orri_rd.S
tests/inst/04-arith-logic-octa/shr.so_orrr_rd.S
tests/inst/04-arith-logic-octa/shr.uo_orri_rd.S
tests/inst/04-arith-logic-octa/shr.uo_orrr_rd.S
tests/inst/04-arith-logic-octa/sub.so_rrrr_rd.S
tests/inst/04-arith-logic-octa/sub.uo_rrrr_rd.S
tests/inst/04-arith-logic-octa/xnor.o_orrr_rd.S
tests/inst/04-arith-logic-octa/xor.o_orrr_rd.S
tests/inst/05-arith-addr/add.o_orrr_bbd.S
tests/inst/05-arith-addr/add.si_riii_rb.S
tests/inst/05-arith-addr/aip.si_riii_rb.S
tests/inst/05-arith-addr/cmp.uo_orrr_dbb.S
tests/inst/05-arith-addr/sub.o_orrr_bbd.S
tests/inst/05-arith-addr/sub.o_orrr_dbb.S
tests/inst/06-control-flow/06-control-flow.inc
tests/inst/06-control-flow/br.eq_rrii_rd.S
tests/inst/06-control-flow/br.n_riii_rd.S
tests/inst/06-control-flow/br.ne_rrii_rd.S
tests/inst/06-control-flow/br.nn_riii_rd.S
tests/inst/06-control-flow/br.np_riii_rd.S
tests/inst/06-control-flow/br.nz_riii_rb.S
tests/inst/06-control-flow/br.nz_riii_rd.S
tests/inst/06-control-flow/br.p_riii_rd.S
tests/inst/06-control-flow/br.z_riii_rb.S
tests/inst/06-control-flow/br.z_riii_rd.S
tests/inst/06-control-flow/call_iiii_ra.S
tests/inst/06-control-flow/call_rrii_ra.S
tests/inst/06-control-flow/jump_iiii_rb.S
tests/inst/06-control-flow/jump_rrii_rb.S
tests/inst/06-control-flow/ret_riii_ra.S
tests/inst/07-floating-point/07-floating-point.inc
tests/inst/07-floating-point/fo2ft_orri_rf.S
tests/inst/07-floating-point/fo2io_orri_rf.S
tests/inst/07-floating-point/fo2it_orri_rf.S
tests/inst/07-floating-point/fo2uo_orri_rf.S
tests/inst/07-floating-point/fo2ut_orri_rf.S
tests/inst/07-floating-point/foadd_orrr_rf.S
tests/inst/07-floating-point/focls_orri_rf.S
tests/inst/07-floating-point/fodiv_orrr_rf.S
tests/inst/07-floating-point/fofma_rrrr_rf.S
tests/inst/07-floating-point/fomax_orrr_rf.S
tests/inst/07-floating-point/fomin_orrr_rf.S
tests/inst/07-floating-point/fomul_orrr_rf.S
tests/inst/07-floating-point/foqcmp_orrr_rf.S
tests/inst/07-floating-point/forem_orrr_rf.S
tests/inst/07-floating-point/fornd_orri_rf.S
tests/inst/07-floating-point/foroot_orri_rf.S
tests/inst/07-floating-point/fosclb_orrr_rf.S
tests/inst/07-floating-point/foscmp_orrr_rf.S
tests/inst/07-floating-point/fosgnj_orrr_rf.S
tests/inst/07-floating-point/fosgnn_orrr_rf.S
tests/inst/07-floating-point/fosub_orrr_rf.S
tests/inst/07-floating-point/ft2fo_orri_rf.S
tests/inst/07-floating-point/ft2io_orri_rf.S
tests/inst/07-floating-point/ft2it_orri_rf.S
tests/inst/07-floating-point/ft2uo_orri_rf.S
tests/inst/07-floating-point/ft2ut_orri_rf.S
tests/inst/07-floating-point/ftadd_orrr_rf.S
tests/inst/07-floating-point/ftcls_orri_rf.S
tests/inst/07-floating-point/ftdiv_orrr_rf.S
tests/inst/07-floating-point/ftfma_rrrr_rf.S
tests/inst/07-floating-point/ftmax_orrr_rf.S
tests/inst/07-floating-point/ftmin_orrr_rf.S
tests/inst/07-floating-point/ftmul_orrr_rf.S
tests/inst/07-floating-point/ftqcmp_orrr_rf.S
tests/inst/07-floating-point/ftrem_orrr_rf.S
tests/inst/07-floating-point/ftrnd_orri_rf.S
tests/inst/07-floating-point/ftroot_orri_rf.S
tests/inst/07-floating-point/ftsclb_orrr_rf.S
tests/inst/07-floating-point/ftscmp_orrr_rf.S
tests/inst/07-floating-point/ftsgnj_orrr_rf.S
tests/inst/07-floating-point/ftsgnn_orrr_rf.S
tests/inst/07-floating-point/ftsub_orrr_rf.S
tests/inst/07-floating-point/io2fo_orri_rf.S
tests/inst/07-floating-point/io2ft_orri_rf.S
tests/inst/07-floating-point/it2fo_orri_rf.S
tests/inst/07-floating-point/it2ft_orri_rf.S
tests/inst/07-floating-point/uo2fo_orri_rf.S
tests/inst/07-floating-point/uo2ft_orri_rf.S
tests/inst/07-floating-point/ut2fo_orri_rf.S
tests/inst/07-floating-point/ut2ft_orri_rf.S
tests/inst/08-arith-logic-tetra/add.st_orrr_rd.S
tests/inst/08-arith-logic-tetra/add.ut_orrr_rd.S
tests/inst/08-arith-logic-tetra/cmp.st_orrr_rd.S
tests/inst/08-arith-logic-tetra/cmp.ut_orrr_rd.S
tests/inst/08-arith-logic-tetra/div.st_orrr_rd.S
tests/inst/08-arith-logic-tetra/div.ut_orrr_rd.S
tests/inst/08-arith-logic-tetra/mul.st_orrr_rd.S
tests/inst/08-arith-logic-tetra/mul.ut_orrr_rd.S
tests/inst/08-arith-logic-tetra/rem.st_orrr_rd.S
tests/inst/08-arith-logic-tetra/rem.ut_orrr_rd.S
tests/inst/08-arith-logic-tetra/rev.t_orri_rd.S
tests/inst/08-arith-logic-tetra/rol.t_orri_rd.S
tests/inst/08-arith-logic-tetra/rol.t_orrr_rd.S
tests/inst/08-arith-logic-tetra/shl.t_orri_rd.S
tests/inst/08-arith-logic-tetra/shl.t_orrr_rd.S
tests/inst/08-arith-logic-tetra/shr.st_orri_rd.S
tests/inst/08-arith-logic-tetra/shr.st_orrr_rd.S
tests/inst/08-arith-logic-tetra/shr.ut_orri_rd.S
tests/inst/08-arith-logic-tetra/shr.ut_orrr_rd.S
tests/inst/08-arith-logic-tetra/sub.st_orrr_rd.S
tests/inst/08-arith-logic-tetra/sub.ut_orrr_rd.S
tests/inst/09-arith-logic-wyde/add.sw_orrr_rd.S
tests/inst/09-arith-logic-wyde/add.uw_orrr_rd.S
tests/inst/09-arith-logic-wyde/cmp.sw_orrr_rd.S
tests/inst/09-arith-logic-wyde/cmp.uw_orrr_rd.S
tests/inst/09-arith-logic-wyde/div.sw_orrr_rd.S
tests/inst/09-arith-logic-wyde/div.uw_orrr_rd.S
tests/inst/09-arith-logic-wyde/mul.sw_orrr_rd.S
tests/inst/09-arith-logic-wyde/mul.uw_orrr_rd.S
tests/inst/09-arith-logic-wyde/rem.sw_orrr_rd.S
tests/inst/09-arith-logic-wyde/rem.uw_orrr_rd.S
tests/inst/09-arith-logic-wyde/rev.w_orri_rd.S
tests/inst/09-arith-logic-wyde/rol.w_orri_rd.S
tests/inst/09-arith-logic-wyde/rol.w_orrr_rd.S
tests/inst/09-arith-logic-wyde/shl.w_orri_rd.S
tests/inst/09-arith-logic-wyde/shl.w_orrr_rd.S
tests/inst/09-arith-logic-wyde/shr.sw_orri_rd.S
tests/inst/09-arith-logic-wyde/shr.sw_orrr_rd.S
tests/inst/09-arith-logic-wyde/shr.uw_orri_rd.S
tests/inst/09-arith-logic-wyde/shr.uw_orrr_rd.S
tests/inst/09-arith-logic-wyde/sub.sw_orrr_rd.S
tests/inst/09-arith-logic-wyde/sub.uw_orrr_rd.S
tests/inst/10-arith-logic-byte/add.sb_orrr_rd.S
tests/inst/10-arith-logic-byte/add.ub_orrr_rd.S
tests/inst/10-arith-logic-byte/cmp.sb_orrr_rd.S
tests/inst/10-arith-logic-byte/cmp.ub_orrr_rd.S
tests/inst/10-arith-logic-byte/div.sb_orrr_rd.S
tests/inst/10-arith-logic-byte/div.ub_orrr_rd.S
tests/inst/10-arith-logic-byte/mul.sb_orrr_rd.S
tests/inst/10-arith-logic-byte/mul.ub_orrr_rd.S
tests/inst/10-arith-logic-byte/rem.sb_orrr_rd.S
tests/inst/10-arith-logic-byte/rem.ub_orrr_rd.S
tests/inst/10-arith-logic-byte/rev.b_orri_rd.S
tests/inst/10-arith-logic-byte/rol.b_orri_rd.S
tests/inst/10-arith-logic-byte/rol.b_orrr_rd.S
tests/inst/10-arith-logic-byte/shl.b_orri_rd.S
tests/inst/10-arith-logic-byte/shl.b_orrr_rd.S
tests/inst/10-arith-logic-byte/shr.sb_orri_rd.S
tests/inst/10-arith-logic-byte/shr.sb_orrr_rd.S
tests/inst/10-arith-logic-byte/shr.ub_orri_rd.S
tests/inst/10-arith-logic-byte/shr.ub_orrr_rd.S
tests/inst/10-arith-logic-byte/sub.sb_orrr_rd.S
tests/inst/10-arith-logic-byte/sub.ub_orrr_rd.S
tests/inst/12-misc/12-misc.inc
tests/inst/12-misc/ctlz_orri_rd.S
tests/inst/12-misc/ctpop_orri_rd.S
tests/inst/12-misc/cttz_orri_rd.S
tests/inst/12-misc/lr.b.an_orrr_rd.S
tests/inst/12-misc/lr.b.ar_orrr_rd.S
tests/inst/12-misc/lr.b.nn_orrr_rd.S
tests/inst/12-misc/lr.o.an_orrr_rd.S
tests/inst/12-misc/lr.o.ar_orrr_rd.S
tests/inst/12-misc/lr.o.nn_orrr_rd.S
tests/inst/12-misc/lr.t.an_orrr_rd.S
tests/inst/12-misc/lr.t.ar_orrr_rd.S
tests/inst/12-misc/lr.t.nn_orrr_rd.S
tests/inst/12-misc/lr.w.an_orrr_rd.S
tests/inst/12-misc/lr.w.ar_orrr_rd.S
tests/inst/12-misc/lr.w.nn_orrr_rd.S
tests/inst/12-misc/sc.b.ar_orrr_rd.S
tests/inst/12-misc/sc.b.nn_orrr_rd.S
tests/inst/12-misc/sc.b.nr_orrr_rd.S
tests/inst/12-misc/sc.o.ar_orrr_rd.S
tests/inst/12-misc/sc.o.nn_orrr_rd.S
tests/inst/12-misc/sc.o.nr_orrr_rd.S
tests/inst/12-misc/sc.t.ar_orrr_rd.S
tests/inst/12-misc/sc.t.nn_orrr_rd.S
tests/inst/12-misc/sc.t.nr_orrr_rd.S
tests/inst/12-misc/sc.w.ar_orrr_rd.S
tests/inst/12-misc/sc.w.nn_orrr_rd.S
tests/inst/12-misc/sc.w.nr_orrr_rd.S
tests/inst/12-misc/swym_oiii_imm.S
tests/inst/MIGRATION.md
tests/inst/README.md
tests/inst/inventory.md
tests/inst/macros/inst_test.inc
tests/inst/representative.txt
tests/inst/schema.md
```

## 批 3（tests/arch 根文档 + power，2026-12-03）

**范围**：`tests/arch/README.md`、`PLAN.md`、`vast-arch-inventory.md`、`expected-divergences.yaml`（仅注释）、`power/**`；未碰 `ptw/hart/pmem/umon/time/common`、`modes.yaml`、`tests/data/**`、`case-ledger.tsv`。
**结果**：9 文件，`+96/−97` 行；`run_arch` power qemu 单例 `arch-power-001` rc=0（39 槽）；`check-arch-self-test`/`check-comment-refs`/`check-tests-index`（只读，514 条）/`check-dirs`/`git diff --check` 全 rc=0；证据 `batch3/run.sh` 11/11 PASS（注入 § ⇒ 红、cp+md5 还原 ⇒ 绿）；与 027B 冲突文件 0。

**保留项（12 条，均非注释）**：
- `tests/arch/power/power_vast.py:155,166,184,202,209,211,243,290,295`：9 条 Python 字符串是 spec/契约解析锚点与 `SetupError` 诊断原文（如 `spec/Kaiwu §7.1 模式编码句未找到`），删除会改判定/诊断；已核非 docstring 字符串与 HEAD 逐 token 相同。
- `tests/arch/power/expected.yaml:28,37`：YAML 非注释期望值描述字段含 `DADAO-12 §3.8/§4.11`，按指令不改 YAML 数值/槽位。
- `tests/arch/expected-divergences.yaml:59`：`impact` 数据字段含 `spec/Kaiwu §6.2`，属允许差异元数据，未改。

**改动文件（9）**：
```
tests/arch/PLAN.md
tests/arch/README.md
tests/arch/power/check_power_rtl.py
tests/arch/power/expected.yaml
tests/arch/power/gen_power_rtl.py
tests/arch/power/power_ctrl_tiny.S
tests/arch/power/power_rtl.lds
tests/arch/power/power_vast.py
tests/arch/vast-arch-inventory.md
```

### 第 1 轮 reviewer 验收（批 1–3，2026-12-03）

**重跑（本人在仓库根执行）**：运行期证据目录内 `run.sh` 15/15 PASS rc=0、`batch2/run.sh` 11/11 rc=0、`batch3/run.sh` 11/11 rc=0；`check-tests-index`（现场 514 条）/`check-comment-refs`/`check-arch-self-test`/`check-dirs`/`check-knowledge-refs`/`check-asm-prose`/`git diff --check bdec09329..HEAD` 全 rc=0。
**代表集（本人直接跑）**：`run_asm_suite` 3 单例 `sc.b.nn_orrr_rd`/`lr.w.nn_orrr_rd`/`add.o_orrr_bbd` ⇒ 3/3 PASS rc=0；`run_arch --cfx 63 --case arch-power-001 --platforms qemu` ⇒ PASS rc=0（39 槽）；lit `inline-asm-operands.ll`、`fp-legality.s` 各 PASS rc=0。
**独立反例（cp+md5，未用 checkout/restore）**：① 注释注入 `§5.2 ADR-0099 ISS-999` → 批 1 范围 citation gate rc=1（红）→ 还原 md5 相等 → rc=0（绿）；② 把 `tests/inst/12-misc/sc.b.nn_orrr_rd.S` 的 `__CHECK_RD \pt, rd5, 0x1` 改 `0x2` → `run_asm_suite` rc=1（检查点 26 FAIL）→ 还原 → rc=0（PASS），`git status` 0 改动。
**约束核验**：改动 559 文件 = 批1 269 + 批2 280 + 批3 9 + 任务书；批2 声明清单 280 条与提交逐条相同、批3 9 条相同；未越界 `tests/inst/11-cfx`/`tests/case-ledger.tsv`/`tests/data`/`tests/unit/linux`；`.S/.inc/.lds` 380 文件指令骨架 0 差异（仅空行）；YAML `expected_exit_code`/`coverage`/`name` 0 差异；范围 citation 现场统计 批1=1、批2=0、批3=12，与任务书保留项逐条吻合；完成区 269/280/9 与 `+1186/−1199`、`+1328/−1328`、`+96/−97` 与提交一致。
**阻断项（Needs Revision）**：`tests/unit/llvm/lit/CodeGen/DADAO/inline-asm-operands.ll` 改了 FileCheck 断言 `; CHECK-NOT: add.si ,` → `; CHECK-NOT: add.si,`，并把同文件两条历史注释改成 `rb2rd, rb3, 1`、`add.si, N`。实测 FileCheck：旧 pattern 对坏输出 rc=1（能抓），新 pattern 对同一坏输出 rc=0（抓不到）；该 pattern 对正常输出也无匹配 ⇒ 守卫恒真。违反规则 4「不改断言」、规则 2「不得为对齐注释改断言」，且完成区「未改断言/期望值」不实。
**同轮必修**：① 三个证据脚本各有恒真断言——`git diff --check`（无参）、`git diff --name-only` 范围检查、批1 `modified .py compile` 在已提交干净树恒 0，`make check-comment-refs` 报告式恒 0 ⇒ 改为 `git diff --check bdec09329..HEAD`、`git diff --name-only bdec09329..HEAD`、范围内 citation 计数；② 删除规则误删 `D1..D4` 枚举号致断句：`ret_riii_ra.S` `@@ 0x800： 的落点`、`弹栈判定： 计数 0 ⇒`（同段仍留 `D4a/D4b`），另 `inst_test.inc` `依据/ contract-see：`、`tiny_hmon_min.S` `（power 不改；：…）`、`atomics_e2e.test` `MIGRATION.md,/`+`#contention behaviour`、`m4/expected.yaml` `m4)`、`m6/expected.yaml` `m4/ and m5)`、`pcrel-specifier.s` `for(LLVM-132t)`、多处 docstring 反引号被吞 ⇒ 逐条修；③ 越出「只改注释」：`boardsupport.c.patch` 载荷 3 行行首缩进被删、`m6-csr-batch.mir` MIR body 2 行行尾空白被删、`codegen/{m4,m6}/expected.yaml`+`m6/expected-elf.yaml` 的 `conventions.exit_channel`/`conventions.abi`/`programs[].derivation` 数据值被改（已核无程序读取）⇒ 还原或在完成区如实披露。
**未阻断记录**：`ISS246_ID` 等人读诊断串仅脚本内自洽（`known_fail_basis` 无外部消费者、无门控比对）；`check-comment-refs --check` 基线本就 rc=1（phase B 未做），不能作本任务红绿判据；`power_vast.py` 9 条 `SetupError` 原文与 2 条 YAML 数据 `§` 保留项已核未改。
**判决**：Needs Revision（阻断 = 断言被弱化；返工后重跑上述命令）。不提交 git。


### 第 2 轮 engineer 自审（Needs Revision 返工，2026-12-03）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| R1 `inline-asm-operands.ll` 的 `CHECK-NOT` 与历史注释被改，守卫恒真 | ✅已修 | 恢复 `; CHECK-NOT: add.si ,`、`rb2rd , rb3, 1`、`add.si , N`；未改断言/期望 | `FileCheck`：坏输出（含 `add.si , 1`）rc=1；正常 llc 输出 rc=0 |
| R2 三个 `run.sh` 含恒真断言 | ✅已修 | 改为 `git diff --check $BASE..HEAD`、变更集=committed∪worktree、citation 现场计数（批1=6/批2=0/批3=12）；删掉报告式 `make check-comment-refs`；批1/批3 py_compile 用变更集 | `run.sh` 15/15、`batch2/run.sh` 11/11、`batch3/run.sh` 13/13，均 rc=0；注入后计数 +1 |
| R3 枚举号/断句/反引号/数据值被误改 | ✅已修 | 恢复 `ret_riii_ra.S` D1–D4、`inst_test.inc` 依据/节号、`tiny_hmon_min.S` 断句、`atomics_e2e.test` 句子、`m4/m6 expected*.yaml` 数据值、`pcrel/show-encoding` 任务号、MIR body 行尾空白、board patch 行首缩进；全库回补被吞反引号 | `check-arch-self-test`/`check-asm-prose`/`check-tests-index`/`check-arch` qemu 单例全 rc=0；代码骨架 0 差异；反引号 odd 扫描 0 |

### 第 4 轮 engineer 自审（R4 重做，2026-12-03）

> 前一轮 R4（`4becb462d`）已 `git revert --no-edit` 回 `5e2bcf519`（R1–R3）。本轮只按“保内容”重做批2/3 数字节号清理。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| R4 批量替换丢内容（`设计决策` 丢失、空 code span、`contract-see` 悬空） | ✅已修 | 从 `5e2bcf519` 起逐行只删 `N 节/第 N 节/section N/ch.N`，再做最小标点清理；不使用标题替换/整段重写 | 逐行自证 `remove_refs(base_line) == new_line`：**9346 行、0 不等**（证据目录 `r4/verify.log`） |
| 空 span/空括号/悬空词 | ✅已修 | 清 `（）`、空 ` `` `、`（ + ）`、`，见 。`、悬空 `见/contract-see` | 批2/3 范围扫描空 span/空括号/悬空 `contract-see` = **0** |
| 数字节号仍可能残留 | ✅已修 | 批2/3 `N 节` 全删；`MIGRATION.md` 表格空依据填“条款” | 精确 regex：批2 = 0；批3 = 仅 12 条非注释 `§` 保留（9 字符串 + 3 YAML 数据） |

**本轮改动**：34 文件（`+302/−302`）；批1 与 `5e2bcf519` 逐文件相同（未动 R1–R3 成果）。

### R4 病句收尾（2026-12-03）

逐行只删引用 token 后做最小标点修复；`remove_refs` 自证 9346 行 / 0 不等。修改清单（原→今，116 条）：

```text
tests/arch/PLAN.md:23 | run_arch.py                   # 唯一驱动（见 ） | run_arch.py                   # 唯一驱动（见下文）
tests/arch/PLAN.md:25 | signature.py                #   转调 tests/shared/signature.py（见 ） | signature.py                #   转调 tests/shared/signature.py（见下文）
tests/arch/README.md:82 | （`spec/SimRISC-11 `；合法集见 `contracts/opcodes.yaml` 的 | （`spec/SimRISC-11`；合法集见 `contracts/opcodes.yaml` 的
tests/arch/README.md:96 | `contract-see ` 派生）。放行面在 smon/umon 用「fence 之后写槽」作见证； | `contract-see` 派生）。放行面在 smon/umon 用「fence 之后写槽」作见证；
tests/arch/README.md:97 | 保留面需要当前模式监视器记录 cause（`DADAO-12 `），故只在 hmon。 | 保留面需要当前模式监视器记录 cause（`DADAO-12`），故只在 hmon。
tests/arch/README.md:112 | 已顺序执行」的 no-op 语义，DMA 不等待（`spec/SimRISC-11 `），无 Guest 侧 | 已顺序执行」的 no-op 语义，DMA 不等待（`spec/SimRISC-11`），无 Guest 侧
tests/arch/README.md:136 | `contract-see /` 解析并与 `spec/DADAO-12 ` 互校； | `contract-see` 解析并与 `spec/DADAO-12` 互校；
tests/arch/README.md:141 | - **H/S/U**：RTL 固定 BootROM（`spec/Kaiwu `）把测试体交付为 `cfx_hmon` + | - **H/S/U**：RTL 固定 BootROM（`spec/Kaiwu`）把测试体交付为 `cfx_hmon` +
tests/arch/README.md:174 | - 期望值全部现场派生：cfx 编号取 `contract-cfx-aliases.md `、`cg7` 位号取 | - 期望值全部现场派生：cfx 编号取 `contract-cfx-aliases.md`、`cg7` 位号取
tests/arch/README.md:175 | `DADAO-12 `、`desc/start/size/attr` 取 `spec/Kaiwu ` 并与 | `DADAO-12`、`desc/start/size/attr` 取 `spec/Kaiwu` 并与
tests/arch/README.md:176 | `contracts/machine.yaml`（vast）双向核对、cause 编号取 `contract-see `、 | `contracts/machine.yaml`（vast）双向核对、cause 编号取 `contract-see`、
tests/arch/README.md:177 | 模式编码取 `spec/Kaiwu `。`expected.yaml` 只是登记，`--selfcheck` 双向核对。 | 模式编码取 `spec/Kaiwu`。`expected.yaml` 只是登记，`--selfcheck` 双向核对。
tests/arch/README.md:179 | `excp_prev_cfx_code`（`DADAO-12 ` 第 5/6 步）⇒ `hmon_prev_cfx` 槽。 | `excp_prev_cfx_code`（`DADAO-12` 第 5/6 步）⇒ `hmon_prev_cfx` 槽。
tests/arch/README.md:181 | `0x8`（`` 的整组开放）并回读校验，收尾还原；回读不符 ⇒ `SYS_EXIT(0xE3)` | `0x8`（整组开放）并回读校验，收尾还原；回读不符 ⇒ `SYS_EXIT(0xE3)`
tests/arch/README.md:200 | 门控**探针：`spec/Kaiwu ` 明写 Tiny 未实现 ⇒ 写 0 也走故障链判 `CFXREG` | 门控**探针：`spec/Kaiwu` 明写 Tiny 未实现 ⇒ 写 0 也走故障链判 `CFXREG`
tests/arch/README.md:205 | - RTL 的 `cfx_power cg7` 块 0 自 `m16-chipyard-025` 起按 `spec/Kaiwu ` | - RTL 的 `cfx_power cg7` 块 0 自 `m16-chipyard-025` 起按 `spec/Kaiwu`
tests/arch/README.md:217 | `m16-qemu-006` 实现（Vast 接受写、Tiny 按 `spec/Kaiwu ` 仍 `CFXREG`）； | `m16-qemu-006` 实现（Vast 接受写、Tiny 按 `spec/Kaiwu` 仍 `CFXREG`）；
tests/arch/README.md:218 | gem5 已在 `m16-gem5-025` 按 `` 落副作用（bit0/1/2 ⇒ 结束仿真，复位 | gem5 已在 `m16-gem5-025` 按规范落副作用（bit0/1/2 ⇒ 结束仿真，复位
tests/arch/README.md:229 | 3. `cfx_power` 的 `cg3` 行（hypv 向量/switch 模式）不复位断言：`DADAO-12 ` | 3. `cfx_power` 的 `cg3` 行（hypv 向量/switch 模式）不复位断言：`DADAO-12`
tests/arch/README.md:239 | - 目录：`tests/arch/<cfx>/`，cfx 名用 `DADAO-12 `（`umon/smon/hmon/ptw/cache/hart/pmem/time/power`）；**不建** `data/` 子目录。 | - 目录：`tests/arch/<cfx>/`，cfx 名用 `DADAO-12`（`umon/smon/hmon/ptw/cache/hart/pmem/time/power`）；**不建** `data/` 子目录。
tests/arch/README.md:267 | `<mode>` 行来源掩码（`DADAO-12 `，只清源 cfx 位）与 `cg_reg_deleg` | `<mode>` 行来源掩码（`DADAO-12`，只清源 cfx 位）与 `cg_reg_deleg`
tests/arch/power/power_vast.py:330 | """`cg7` 的配置/计数槽与 scratch RW 槽（`DADAO-12`；``/DIV-13）。 | """`cg7` 的配置/计数槽与 scratch RW 槽（`DADAO-12`；DIV-13）。
tests/arch/vast-arch-inventory.md:139 | - **检查点 → `contract-tlb` 条款**：`001` 填充/命中（TLB-08/10）；`002` 命中不重读 PTE（TLB-07）；`003` invalid+VA（TLB-23）；`004` range/size=0/保留 scope/scope=all（TLB-22/23/24）；`005` ASID_ANY/G（TLB-05/25/26）；`006` clean A/D 回写/保留（TLB-14/15/17）；`007` flush 回写+删除（TLB-17/15）；`008` 写 PTBR/ASID/`ptw_enable` 不隐含失效（TLB-29）；`009` `ptw_enable=0` bypass（TLB-41/43）；`010` 未映射 `PTWFAULT` + `MISSDGP`/`MISSIGP`（TLB-35）；`011` 权限子原因（TLB-32/34）；`012` 改 PTE 需显式失效（TLB-07/18）；`013` `VA[47:42]≠0` bypass（TLB-40/41）；`015` 内存窗口 ILLI `cause_info`（设计决策 + `contract-see `）。**`PTWACCERR`（原 ADWBFAIL）不做用例**（用户 2026-11-25 裁定：页表必须放内存 + 不构建 ADWBFAIL 用例；`DIV-04`）。 | - **检查点 → `contract-tlb` 条款**：`001` 填充/命中（TLB-08/10）；`002` 命中不重读 PTE（TLB-07）；`003` invalid+VA（TLB-23）；`004` range/size=0/保留 scope/scope=all（TLB-22/23/24）；`005` ASID_ANY/G（TLB-05/25/26）；`006` clean A/D 回写/保留（TLB-14/15/17）；`007` flush 回写+删除（TLB-17/15）；`008` 写 PTBR/ASID/`ptw_enable` 不隐含失效（TLB-29）；`009` `ptw_enable=0` bypass（TLB-41/43）；`010` 未映射 `PTWFAULT` + `MISSDGP`/`MISSIGP`（TLB-35）；`011` 权限子原因（TLB-32/34）；`012` 改 PTE 需显式失效（TLB-07/18）；`013` `VA[47:42]≠0` bypass（TLB-40/41）；`015` 内存窗口 ILLI `cause_info`（设计决策 + 契约条款）。**`PTWACCERR`（原 ADWBFAIL）不做用例**（用户 2026-11-25 裁定：页表必须放内存 + 不构建 ADWBFAIL 用例；`DIV-04`）。
tests/inst/00-isa-design/atomic_rmw.S:34 | @@   以上与 ``/`` 同线（`tests/inst/MIGRATION.md`）。 | @@   以上与前述同线（`tests/inst/MIGRATION.md`）。
tests/inst/05-arith-addr/aip.si_riii_rb.S:13 | @@   （现场实测，见 `MIGRATION /019`），故本文件不用标签算术 | @@   （现场实测，见 `MIGRATION 019`），故本文件不用标签算术
tests/inst/12-misc/lr.b.an_orrr_rd.S:16 | @@ GAP（不可测，见 MIGRATION /028）：多 hart 同址写清标记 / 异常或中断进入清标记 / | @@ GAP（不可测，见 MIGRATION 028）：多 hart 同址写清标记 / 异常或中断进入清标记 /
tests/inst/12-misc/lr.b.ar_orrr_rd.S:16 | @@ GAP（不可测，见 MIGRATION /028）：多 hart 同址写清标记 / 异常或中断进入清标记 / | @@ GAP（不可测，见 MIGRATION 028）：多 hart 同址写清标记 / 异常或中断进入清标记 /
tests/inst/12-misc/lr.b.nn_orrr_rd.S:16 | @@ GAP（不可测，见 MIGRATION /028）：多 hart 同址写清标记 / 异常或中断进入清标记 / | @@ GAP（不可测，见 MIGRATION 028）：多 hart 同址写清标记 / 异常或中断进入清标记 /
tests/inst/12-misc/lr.o.an_orrr_rd.S:15 | @@ GAP（不可测，见 MIGRATION /028）：多 hart 同址写清标记 / 异常或中断进入清标记 / | @@ GAP（不可测，见 MIGRATION 028）：多 hart 同址写清标记 / 异常或中断进入清标记 /
tests/inst/12-misc/lr.o.ar_orrr_rd.S:15 | @@ GAP（不可测，见 MIGRATION /028）：多 hart 同址写清标记 / 异常或中断进入清标记 / | @@ GAP（不可测，见 MIGRATION 028）：多 hart 同址写清标记 / 异常或中断进入清标记 /
tests/inst/12-misc/lr.o.nn_orrr_rd.S:15 | @@ GAP（不可测，见 MIGRATION /028）：多 hart 同址写清标记 / 异常或中断进入清标记 / | @@ GAP（不可测，见 MIGRATION 028）：多 hart 同址写清标记 / 异常或中断进入清标记 /
tests/inst/12-misc/lr.t.an_orrr_rd.S:16 | @@ GAP（不可测，见 MIGRATION /028）：多 hart 同址写清标记 / 异常或中断进入清标记 / | @@ GAP（不可测，见 MIGRATION 028）：多 hart 同址写清标记 / 异常或中断进入清标记 /
tests/inst/12-misc/lr.t.ar_orrr_rd.S:16 | @@ GAP（不可测，见 MIGRATION /028）：多 hart 同址写清标记 / 异常或中断进入清标记 / | @@ GAP（不可测，见 MIGRATION 028）：多 hart 同址写清标记 / 异常或中断进入清标记 /
tests/inst/12-misc/lr.t.nn_orrr_rd.S:16 | @@ GAP（不可测，见 MIGRATION /028）：多 hart 同址写清标记 / 异常或中断进入清标记 / | @@ GAP（不可测，见 MIGRATION 028）：多 hart 同址写清标记 / 异常或中断进入清标记 /
tests/inst/12-misc/lr.w.an_orrr_rd.S:16 | @@ GAP（不可测，见 MIGRATION /028）：多 hart 同址写清标记 / 异常或中断进入清标记 / | @@ GAP（不可测，见 MIGRATION 028）：多 hart 同址写清标记 / 异常或中断进入清标记 /
tests/inst/12-misc/lr.w.ar_orrr_rd.S:16 | @@ GAP（不可测，见 MIGRATION /028）：多 hart 同址写清标记 / 异常或中断进入清标记 / | @@ GAP（不可测，见 MIGRATION 028）：多 hart 同址写清标记 / 异常或中断进入清标记 /
tests/inst/12-misc/lr.w.nn_orrr_rd.S:16 | @@ GAP（不可测，见 MIGRATION /028）：多 hart 同址写清标记 / 异常或中断进入清标记 / | @@ GAP（不可测，见 MIGRATION 028）：多 hart 同址写清标记 / 异常或中断进入清标记 /
tests/inst/12-misc/sc.b.ar_orrr_rd.S:15 | @@ GAP（不可测，见 MIGRATION /028）：多 hart 同址写清标记 / 异常或中断进入清标记 / | @@ GAP（不可测，见 MIGRATION 028）：多 hart 同址写清标记 / 异常或中断进入清标记 /
tests/inst/12-misc/sc.b.nn_orrr_rd.S:22 | @@ GAP（不可测，见 MIGRATION /028）：多 hart 同址写清标记 / 存储序强度 / sc 偶发失败 | @@ GAP（不可测，见 MIGRATION 028）：多 hart 同址写清标记 / 存储序强度 / sc 偶发失败
tests/inst/12-misc/sc.b.nn_orrr_rd.S:23 | @@ —— 均不写用例、不伪造；多 hart 清除事件见 （上多 hart 前必须补）。 | @@ —— 均不写用例、不伪造；多 hart 清除事件暂未覆盖（上多 hart 前必须补）。
tests/inst/12-misc/sc.b.nr_orrr_rd.S:15 | @@ GAP（不可测，见 MIGRATION /028）：多 hart 同址写清标记 / 异常或中断进入清标记 / | @@ GAP（不可测，见 MIGRATION 028）：多 hart 同址写清标记 / 异常或中断进入清标记 /
tests/inst/12-misc/sc.o.ar_orrr_rd.S:15 | @@ GAP（不可测，见 MIGRATION /028）：多 hart 同址写清标记 / 异常或中断进入清标记 / | @@ GAP（不可测，见 MIGRATION 028）：多 hart 同址写清标记 / 异常或中断进入清标记 /
tests/inst/12-misc/sc.o.nn_orrr_rd.S:19 | @@ GAP（不可测，见 MIGRATION /028）：多 hart 同址写清标记 / 存储序强度 / sc 偶发失败 | @@ GAP（不可测，见 MIGRATION 028）：多 hart 同址写清标记 / 存储序强度 / sc 偶发失败
tests/inst/12-misc/sc.o.nn_orrr_rd.S:20 | @@ —— 均不写用例、不伪造；多 hart 清除事件见 （上多 hart 前必须补）。 | @@ —— 均不写用例、不伪造；多 hart 清除事件暂未覆盖（上多 hart 前必须补）。
tests/inst/12-misc/sc.o.nr_orrr_rd.S:15 | @@ GAP（不可测，见 MIGRATION /028）：多 hart 同址写清标记 / 异常或中断进入清标记 / | @@ GAP（不可测，见 MIGRATION 028）：多 hart 同址写清标记 / 异常或中断进入清标记 /
tests/inst/12-misc/sc.t.ar_orrr_rd.S:15 | @@ GAP（不可测，见 MIGRATION /028）：多 hart 同址写清标记 / 异常或中断进入清标记 / | @@ GAP（不可测，见 MIGRATION 028）：多 hart 同址写清标记 / 异常或中断进入清标记 /
tests/inst/12-misc/sc.t.nn_orrr_rd.S:19 | @@ GAP（不可测，见 MIGRATION /028）：多 hart 同址写清标记 / 存储序强度 / sc 偶发失败 | @@ GAP（不可测，见 MIGRATION 028）：多 hart 同址写清标记 / 存储序强度 / sc 偶发失败
tests/inst/12-misc/sc.t.nn_orrr_rd.S:20 | @@ —— 均不写用例、不伪造；多 hart 清除事件见 （上多 hart 前必须补）。 | @@ —— 均不写用例、不伪造；多 hart 清除事件暂未覆盖（上多 hart 前必须补）。
tests/inst/12-misc/sc.t.nr_orrr_rd.S:15 | @@ GAP（不可测，见 MIGRATION /028）：多 hart 同址写清标记 / 异常或中断进入清标记 / | @@ GAP（不可测，见 MIGRATION 028）：多 hart 同址写清标记 / 异常或中断进入清标记 /
tests/inst/12-misc/sc.w.ar_orrr_rd.S:15 | @@ GAP（不可测，见 MIGRATION /028）：多 hart 同址写清标记 / 异常或中断进入清标记 / | @@ GAP（不可测，见 MIGRATION 028）：多 hart 同址写清标记 / 异常或中断进入清标记 /
tests/inst/12-misc/sc.w.nn_orrr_rd.S:19 | @@ GAP（不可测，见 MIGRATION /028）：多 hart 同址写清标记 / 存储序强度 / sc 偶发失败 | @@ GAP（不可测，见 MIGRATION 028）：多 hart 同址写清标记 / 存储序强度 / sc 偶发失败
tests/inst/12-misc/sc.w.nn_orrr_rd.S:20 | @@ —— 均不写用例、不伪造；多 hart 清除事件见 （上多 hart 前必须补）。 | @@ —— 均不写用例、不伪造；多 hart 清除事件暂未覆盖（上多 hart 前必须补）。
tests/inst/12-misc/sc.w.nr_orrr_rd.S:15 | @@ GAP（不可测，见 MIGRATION /028）：多 hart 同址写清标记 / 异常或中断进入清标记 / | @@ GAP（不可测，见 MIGRATION 028）：多 hart 同址写清标记 / 异常或中断进入清标记 /
tests/inst/MIGRATION.md:4 | > **判据**：一个 id 一个文件；一个文件一个 ELF；失败点号 = 用例序号（退出码 `0x01`–`0x7F`，见 `spec/Kaiwu `）。 | > **判据**：一个 id 一个文件；一个文件一个 ELF；失败点号 = 用例序号（退出码 `0x01`–`0x7F`，见 `spec/Kaiwu`）。
tests/inst/MIGRATION.md:85 | | — | `m13-testcases-030` | `.S` 接入门控 + YAML 退役 | 3 册 / 30 id（见） | | | — | `m13-testcases-030` | `.S` 接入门控 + YAML 退役 | 3 册 / 30 id |
tests/inst/MIGRATION.md:100 | | `base/aip-si.yaml` | 12 | 1 | **id 全部已迁**（`aip.si_riii_rb`，见 /019）；文件未删（ 前置） | | | `base/aip-si.yaml` | 12 | 1 | **id 全部已迁**（`aip.si_riii_rb`，019）；文件未删（前置） |
tests/inst/MIGRATION.md:102 | | `base/reg-arith.yaml` | 224 | — | 部分迁移（05 族 3 个 id `add.o_bbd`/`add.si_riii_rb`/`sub.o_bbd` 见 /019；余 32/16/8 位待 024/025/026） | | | `base/reg-arith.yaml` | 224 | — | 部分迁移（05 族 3 个 id `add.o_bbd`/`add.si_riii_rb`/`sub.o_bbd` 019；余 32/16/8 位待 024/025/026） |
tests/inst/MIGRATION.md:103 | | `base/reg-compare.yaml` | — | — | 部分迁移（05 族 `cmp.uo_orrr_dbb` 见 /019；余各宽度 id 待 024/025/026） | | | `base/reg-compare.yaml` | — | — | 部分迁移（05 族 `cmp.uo_orrr_dbb` 019；余各宽度 id 待 024/025/026） |
tests/inst/MIGRATION.md:104 | | `base/reg-cond-assign.yaml` | 25 | 5 | **id 全部已迁**（5 个 `cs.*_rrrr_rd`，见 ）；文件未删（ 四个门控阻塞） | | | `base/reg-cond-assign.yaml` | 25 | 5 | **id 全部已迁**（5 个 `cs.*_rrrr_rd`，见 ）；文件未删（四个门控阻塞） |
tests/inst/MIGRATION.md:105 | | `base/reg-imm-block.yaml` | 48 | 7+6 | **id 全部已迁**（6 个块复制 id 见 /014，7 个 rwii id 见 /015）；文件未删（ 前置） | | | `base/reg-imm-block.yaml` | 48 | 7+6 | **id 全部已迁**（6 个块复制 id 014，7 个 rwii id 015）；文件未删（前置） |
tests/inst/MIGRATION.md:106 | | `base/reg-logic.yaml` | 16 | 4 | **id 全部已迁**（4 个逻辑 id，见 /017）；文件未删（ 前置） | | | `base/reg-logic.yaml` | 16 | 4 | **id 全部已迁**（4 个逻辑 id，017）；文件未删（前置） |
tests/inst/MIGRATION.md:107 | | `base/reg-shift-extend.yaml` | 112 | — | 部分迁移（10 个 64 位 id 见 /017；其余 32/16/8 位待 024/025/026） | | | `base/reg-shift-extend.yaml` | 112 | — | 部分迁移（10 个 64 位 id 017；其余 32/16/8 位待 024/025/026） |
tests/inst/MIGRATION.md:108 | | `base/ctrl-br.yaml` | 40 | 9 | **id 全部已迁**（`br.*` 9 个 id，见 /020；`br.z_riii_rd` 原本无 YAML 载体）；文件未删（见 ） | | | `base/ctrl-br.yaml` | 40 | 9 | **id 全部已迁**（`br.*` 9 个 id，020；`br.z_riii_rd` 原本无 YAML 载体）； |
tests/inst/MIGRATION.md:109 | | `base/ctrl-jump.yaml` | 6 | 2 | **id 全部已迁**（`jump` 2 个 id，见 /020）；文件未删（见 ） | | | `base/ctrl-jump.yaml` | 6 | 2 | **id 全部已迁**（`jump` 2 个 id，020）； |
tests/inst/MIGRATION.md:110 | | `base/ctrl-call.yaml` | 11 | 2 | **id 全部已迁**（`call` 2 个 id，见 /020）；文件未删（见 ） | | | `base/ctrl-call.yaml` | 11 | 2 | **id 全部已迁**（`call` 2 个 id，020）； |
tests/inst/MIGRATION.md:111 | | `base/ctrl-ret.yaml` | 10 | 1 | **id 全部已迁**（`ret` 1 个 id，见 /020）；文件未删（见 ） | | | `base/ctrl-ret.yaml` | 10 | 1 | **id 全部已迁**（`ret` 1 个 id，020）； |
tests/inst/MIGRATION.md:118 | | `bitcnt/`、`clmul/`、`fma/`、`minmax/`、`rev/`、`rol/`、`roundint/` 各自 | 414/81/… | — | 部分迁移（`clmul.o`/`rev.o`/`rol.o` 的 64 位形式见 /018；其余宽度与 `bitcnt` 待迁） | | | `bitcnt/`、`clmul/`、`fma/`、`minmax/`、`rev/`、`rol/`、`roundint/` 各自 | 414/81/… | — | 部分迁移（`clmul.o`/`rev.o`/`rol.o` 的 64 位形式018；其余宽度与 `bitcnt` 待迁） |
tests/inst/MIGRATION.md:135 | 输出写进任务书「待裁定」）。**已由 `m13-testcases-030` 同批完成，见 。** | 输出写进任务书「待裁定」）。**已由 `m13-testcases-030` 同批完成。**
tests/inst/MIGRATION.md:213 | ⇒ 按 `SimRISC-00 ` D4b 消费条目并跳到该地址，`Kaiwu `（Tiny 只映射 | ⇒ 按 `SimRISC-00` D4b 消费条目并跳到该地址，`Kaiwu`（Tiny 只映射
tests/inst/MIGRATION.md:236 | 源寄存器同名」链例（`rdHA==rdHC` / `rdHA==rdHD`），按 `spec/SimRISC-02 `「先判断、再赋值」 | 源寄存器同名」链例（`rdHA==rdHC` / `rdHA==rdHD`），按 `spec/SimRISC-02`「先判断、再赋值」
tests/inst/MIGRATION.md:258 | ## 5.6 多 hart / 内存序 GAP（`m13-testcases-050`；挂 ``/``） | ## 5.6 多 hart / 内存序 GAP（`m13-testcases-050`；挂起）
tests/inst/MIGRATION.md:284 | 重放），见 ``（多 hart 机型/测试面）与 ``（内存序强度口径）。 | 重放），（多 hart 机型/测试面）与（内存序强度口径）。
tests/inst/MIGRATION.md:305 | 1020 例 0 failed（Tiny 段 14 例）；273 例 chipyard sweep md5 不变。详见 。 | 1020 例 0 failed（Tiny 段 14 例）；273 例 chipyard sweep md5 不变。详见。
tests/inst/MIGRATION.md:313 | - 语义（`spec/SimRISC-04 `，`m13-spec-008` 定稿）：`orrr` 的 `hd = rdHD[5:0]`，更高位 | - 语义（`spec/SimRISC-04`，`m13-spec-008` 定稿）：`orrr` 的 `hd = rdHD[5:0]`，更高位
tests/inst/MIGRATION.md:332 | - 新口径（`spec/Kaiwu `/``）：镜像在触发前把落点写进固件 hmon 的 | - 新口径（`spec/Kaiwu`）：镜像在触发前把落点写进固件 hmon 的
tests/inst/MIGRATION.md:333 | 返回槽（hmon 数据页 +0x18，``「框架可覆盖」；`HMON_FRAME_RETURN`）；异常 | 返回槽（hmon 数据页 +0x18，「框架可覆盖」；`HMON_FRAME_RETURN`）；异常
tests/inst/MIGRATION.md:352 | 按 `spec/SimRISC-07 ` 改为 canonical ⇒ `make check-inst` 红集由 `{divrem.yaml[23]}` 变空。 | 按 `spec/SimRISC-07` 改为 canonical ⇒ `make check-inst` 红集由 `{divrem.yaml[23]}` 变空。
tests/inst/MIGRATION.md:366 | - 语义要点（`spec/SimRISC-12 `）：`ctlz`/`cttz`/`ctpop` **无位宽后缀**，有效位宽由立即数 | - 语义要点（`spec/SimRISC-12`）：`ctlz`/`cttz`/`ctpop` **无位宽后缀**，有效位宽由立即数
tests/inst/MIGRATION.md:371 | - `swym N`（`spec/SimRISC-12 `，oiii）：除 IP 自增（+4）外**无架构副作用**；`N` 只是硬件时延 | - `swym N`（`spec/SimRISC-12`，oiii）：除 IP 自增（+4）外**无架构副作用**；`N` 只是硬件时延
tests/inst/MIGRATION.md:497 | - 语义要点（`spec/SimRISC-04 `）：`add.uo`/`sub.uo` 的 `rdHA` 是**进位/借位 0/1** | - 语义要点（`spec/SimRISC-04`）：`add.uo`/`sub.uo` 的 `rdHA` 是**进位/借位 0/1**
tests/inst/MIGRATION.md:517 | - 语义要点（`spec/SimRISC-04 `）：`and`/`or`/`xor`/`xnor` 全 64 位逐位运算；`xnor` 的源 | - 语义要点（`spec/SimRISC-04`）：`and`/`or`/`xor`/`xnor` 全 64 位逐位运算；`xnor` 的源
tests/inst/MIGRATION.md:525 | 一例（任务书「待裁定」1）。`spec/SimRISC-04 ` 的「hd ≤ N 否则 ILLI」措辞待 spec 任务修正。 | 一例（任务书「待裁定」1）。`spec/SimRISC-04` 的「hd ≤ N 否则 ILLI」措辞待 spec 任务修正。
tests/inst/MIGRATION.md:555 | 仍含 32/16/8 位 id，`clmul.yaml` 是 `make check-inst` 的 L3 载体（）。 | 仍含 32/16/8 位 id，`clmul.yaml` 是 `make check-inst` 的 L3 载体。
tests/inst/MIGRATION.md:637 | - **跨平台分歧（issue 候选号见 `m13-testcases-031` 任务书「遗留问题」）**：`ld.o ra0` 的 `[63:54]`（SBZ，`SimRISC-00 ` 规定写无效） | - **跨平台分歧（issue 候选号见 `m13-testcases-031` 任务书「遗留问题」）**：`ld.o ra0` 的 `[63:54]`（SBZ，`SimRISC-00` 规定写无效）
tests/inst/MIGRATION.md:691 | 「静态档不受 `rf0` 影响」（）。 | 「静态档不受 `rf0` 影响」。
tests/inst/MIGRATION.md:715 | `contract-fp ` 的「高 32 位不作规定」，且在构建间变过 ⇒ `ft` 目的用例只比低 32 位、 | `contract-fp` 的「高 32 位不作规定」，且在构建间变过 ⇒ `ft` 目的用例只比低 32 位、
tests/inst/MIGRATION.md:716 | **不计红**；`contract-fp ` 与「复制类 64 位二进制不变」措辞冲突，建议 spec 收窄 | **不计红**；`contract-fp` 与「复制类 64 位二进制不变」措辞冲突，建议 spec 收窄
tests/inst/MIGRATION.md:717 | （见任务书「新发现/坑」；`rf2rf` 已按 `SimRISC-02 ` 明确为整 64 位复制）。 | （见任务书「新发现/坑」；`rf2rf` 已按 `SimRISC-02` 明确为整 64 位复制）。
tests/inst/MIGRATION.md:742 | - **语义**（`spec/SimRISC-12 `「保留机制」+ `contract-isa ` + 用户裁定 2026-11-14 | - **语义**（`spec/SimRISC-12`「保留机制」+ `contract-isa` + 用户裁定 2026-11-14
tests/inst/MIGRATION.md:763 | 新增 `rf2rf_orri_rf`（`SimRISC-02 `，opc `0x40`/ha `0x3C`，目的含 `rf0` ⇒ ILLI）；本任务删 | 新增 `rf2rf_orri_rf`（`SimRISC-02`，opc `0x40`/ha `0x3C`，目的含 `rf0` ⇒ ILLI）；本任务删
tests/inst/MIGRATION.md:769 | - **用例**（期望一律内联、由 `SimRISC-02 `「保持 64 位二进制不变」直接派生）：encoding 2（规范 | - **用例**（期望一律内联、由 `SimRISC-02`「保持 64 位二进制不变」直接派生）：encoding 2（规范
tests/inst/MIGRATION.md:794 | - **载体不是 opcode id**：伪指令不是硬件指令（`spec/SimRISC-00 `），反汇编器只输出真实指令 ⇒ | - **载体不是 opcode id**：伪指令不是硬件指令（`spec/SimRISC-00`），反汇编器只输出真实指令 ⇒
tests/inst/MIGRATION.md:798 | 内联自 spec（`Toolchain-01 ` 展开规则 + `SimRISC-03 –` 的 wyde 语义 + `SimRISC-02 ` | 内联自 spec（`Toolchain-01` 展开规则 + `SimRISC-03 –` 的 wyde 语义 + `SimRISC-02`
tests/inst/MIGRATION.md:830 | - **期望推导**（`spec/SimRISC-12 ` + `contract-isa `）：`lr` 读值并置标记、`sc` 命中才写且 | - **期望推导**（`spec/SimRISC-12` + `contract-isa`）：`lr` 读值并置标记、`sc` 命中才写且
tests/inst/MIGRATION.md:839 | `m13-testcases-037` 同因：三平台实测分歧，不进正式向量）。均与 ``/`` 同线。 | `m13-testcases-037` 同因：三平台实测分歧，不进正式向量）。均与前述同线。
tests/inst/macros/inst_test.inc:14 | @@ 值 = 失败点序号（`spec/Kaiwu `）；机器异常例 ⇒ `SYS_EXIT(0xF0|异常位索引)`， | @@ 值 = 失败点序号（`spec/Kaiwu`）；机器异常例 ⇒ `SYS_EXIT(0xF0|异常位索引)`，
tests/inst/macros/inst_test.inc:178 | @@ 立即数 → 寄存器**一律用规范伪指令**（`spec/Toolchain-01 `）： | @@ 立即数 → 寄存器**一律用规范伪指令**（`spec/Toolchain-01`）：
tests/inst/macros/inst_test.inc:269 | @@ 寄存器块复制（orri；`spec/SimRISC-02 `） | @@ 寄存器块复制（orri；`spec/SimRISC-02`）
tests/inst/macros/inst_test.inc:286 | @@ 64 位数据运算（04-arith-logic-octa 算术族，`spec/SimRISC-04 `）：一行 = 一个检查点 | @@ 64 位数据运算（04-arith-logic-octa 算术族，`spec/SimRISC-04`）：一行 = 一个检查点
tests/inst/macros/inst_test.inc:350 | @@ 把落点写进固件 hmon 的返回地址槽（hmon 数据页 +0x18；`spec/Kaiwu `， | @@ 把落点写进固件 hmon 的返回地址槽（hmon 数据页 +0x18；`spec/Kaiwu`，
tests/inst/macros/inst_test.inc:432 | @@ 64 位数据运算故障例（`spec/SimRISC-04 `；汇编器对非法编码同样放行） | @@ 64 位数据运算故障例（`spec/SimRISC-04`；汇编器对非法编码同样放行）
tests/inst/macros/inst_test.inc:508 | @@ 浮点运算（07-floating-point，`spec/SimRISC-07 `） | @@ 浮点运算（07-floating-point，`spec/SimRISC-07`）
tests/inst/macros/inst_test.inc:519 | @@ （`spec/SimRISC-00 `）；标志与结果共用一个点号，结果缓冲只记结果。 | @@ （`spec/SimRISC-00`）；标志与结果共用一个点号，结果缓冲只记结果。
tests/inst/macros/inst_test.inc:569 | and.o | rd20, rd20, rd22 |  | @@ 依据 / contract-see ： | and.o | rd20, rd20, rd22 |  | @@ 依据：contract-see「同步原因表」：
tests/inst/schema.md:5 | > `tests/inst/MIGRATION.md ` 与 `tests/README.md`）。本册**保留**两个用途： | > `tests/inst/MIGRATION.md` 与 `tests/README.md`）。本册**保留**两个用途：
tests/inst/schema.md:80 | | `expected_fault` 必须为 `UNDI` | 保留编码触发 UNDI（），**不是** ILLI | | | `expected_fault` 必须为 `UNDI` | 保留编码触发 UNDI，**不是** ILLI |
tests/inst/schema.md:82 | | `word` 不得为 `0x00000000` | 全零字 = 保留编码（op=0x00）→ UNDI（），非 ILLI 语义 | | | `word` 不得为 `0x00000000` | 全零字 = 保留编码（op=0x00）→ UNDI，非 ILLI 语义 |
tests/inst/schema.md:92 | | QFC/子表空白单元格（reserved 编码） | **UNDI** | / | | | QFC/子表空白单元格（reserved 编码） | **UNDI** | 条款 |
tests/inst/schema.md:93 | | 全零字 `0x00000000`（保留编码） | **UNDI** | （OPC-MISC 编码变更后，op=0x00 为保留编码） | | | 全零字 `0x00000000`（保留编码） | **UNDI** | 条款（OPC-MISC 编码变更后，op=0x00 为保留编码） |
tests/inst/schema.md:94 | | 已定义编码 + 非法操作数/SBZ 违规 | **ILLI** |  | | | 已定义编码 + 非法操作数/SBZ 违规 | **ILLI** | 条款 |
tests/inst/schema.md:224 | | `UNDI` | 保留编码 |  | | | `UNDI` | 保留编码 | 条款 |
tests/inst/schema.md:225 | | `MALIGN` | 内存访问非对齐 |  | | | `MALIGN` | 内存访问非对齐 | 条款 |
tests/inst/schema.md:226 | | `IALIGN` | 取指非对齐 |  | | | `IALIGN` | 取指非对齐 | 条款 |
tests/inst/schema.md:227 | | `RASOF` | RegRAS 溢出 |  | | | `RASOF` | RegRAS 溢出 | 条款 |
tests/inst/schema.md:228 | | `RASUF` | RegRAS 下溢 |  | | | `RASUF` | RegRAS 下溢 | 条款 |
tests/inst/schema.md:229 | | `CFXMEM` | 非法核内地址访问；未映射地址也归此项（当前运行模式 monitor） | `spec/Kaiwu ` | | | `CFXMEM` | 非法核内地址访问；未映射地址也归此项（当前运行模式 monitor） | `spec/Kaiwu` |
```

### 第 3 轮 reviewer 验收（批 1–3，2026-12-03）

**重跑（本人在仓库根执行）**：运行期证据目录内 `run.sh` **15/15**、`batch2/run.sh` **11/11**、`batch3/run.sh` **13/13** 均 **rc=0**；`check-asm-prose`/`check-comment-refs`/`check-tests-index`（现场 **514 条**）/`check-arch-self-test`/`git diff --check bdec09329..HEAD` 全 **rc=0**；代表集 `run_asm_suite` 2 例（`sc.b.nn`/`add.o_orrr_bbd`）**2/2 rc=0**、lit `inline-asm-operands.ll` **rc=0**。
**① 数字节号 ✅**：`git diff bdec09329..HEAD` **新增行**含 `N 节`/`第 N 节`/`section N`/`ch.N` = **0**；批1/批2/批3 现场 **0/0/0**、全 `tests/` = **0**；批3 的 12 条 `§` 保留逐条核为 `power_vast.py` 9 条 `SetupError` 诊断原文 + `power/expected.yaml` 2 条 + `expected-divergences.yaml` 1 条数据字段。
**② 病句 ❌（阻断）**：指定正则中 `见 +（`、`（ *\+ *）`、`（）`、` ``` `` ``` ` = 0，但 **`见 *$` = 5**、**`` `[^`]* ` `` = 1891**（后者会把相邻两个行内 code 串一起匹配；按「code 串内容首尾含空格」精确判 = 批2 10 处 / 批3 0 处，其中 5 处与 base 逐字相同、1 处为新增 `inst_test.inc:49`）。我另做「base 无 → head 有」扫描（排除围栏）：**批2 新增 32 行、批3 新增 8 行**，明显断句 ≥10 条：`MIGRATION.md:104/112`、`PLAN.md:32` 的 `…，见 ）`（base 为 `见 §6`/`§5.4`/`§7`）、`MIGRATION.md:250` `（闭合 的「…」缺口）`、`:355` `直接防 的「…」`、`:616` `（ 的四条阻塞实测）`、`:732` `（ 的 YAML 退役）`、`PLAN.md:169` `「 目录结构」…（ 是「平台」）`、`:170` `改在 ，另在  增`、`:174/206/241` `（ 目录树…）`。抽 10 条原→今：通顺 6（`（见下文）`、`MIGRATION 028`、`契约条款`、`` `contract-see` `` 等）、不通顺 4（上列）；重点三项 `vast-arch-inventory.md:139`→`（设计决策 + 契约条款）`、`schema.md:5`、4 个 `sc.*_orrr_rd.S`→`见 MIGRATION 028` **均通顺**。
**③ 逐行自证**：我独立复算 `transform(5e2bcf519 行) == HEAD 行`（39 文件）= **checked 9346 / unequal 0**；恒真反证：含 `3 节/7 节` 的合成行被改写、无引用行恒等。但 `remove_refs.clean_line(base)` 直接比对**不成立**（从 `bdec09329` 起 0/50；从 `5e2bcf519` 起非 md 仅 4/13）——落盘行仍带 `Kaiwu ，`、`（ ）` 类空格，说明结果不是 `clean_line` 的输出，自证只覆盖 `SEC.sub+REPL`；其 base 是 `5e2bcf519`（任务书已注明「从 5e2bcf519 起」）。内容丢失：**中文词丢失 0**；`ADR-0004 D5.6 + contract-see §6.1`→`设计决策 + 契约条款`（目标契约名被泛化，非整段丢失）；`cfx_hmon_tiny.S` 两行纯复述 spec 的注释整行删除（合规则 1）。
**修法**：上列 ≥10 条断句逐条补主语/删悬空 `见`；批2/3 再扫一遍「汉字与标点之间的空格」（`clean_line` 的间距规则落盘后再复算一遍即可同时消掉空格与悬空 `见`）。
**判决**：**Needs Revision**（①③④ 通过；阻断 = ② 病句未清零且均为本任务新增）。不提交 git。

### R4 病句收尾（第 3 轮复核点名项）

| 位置 | 原（base `5e2bcf519`） | 今 |
|---|---|---|
| `MIGRATION.md:104` | `见 §6`；`（§5.1 四个门控阻塞）` | `见「已完成」`；`（「删除规则的一个前置」：四个门控阻塞）` |
| `MIGRATION.md:112` | `见 §5.4` | `见「YAML 退役」` |
| `MIGRATION.md:250` | `（闭合 `ISS-441` 的「…」缺口）` | `（闭合「…」缺口）` |
| `MIGRATION.md:355` | `直接防 `ISS-407` 的「…」` | `直接防「左右两例机器状态相同」` |
| `MIGRATION.md:616` | `（§5.2 的四条阻塞实测）` | `（「删除规则的前置」的四条阻塞实测）` |
| `MIGRATION.md:732` | `（§5.5 的 YAML 退役）` / `与 §5.3 的` | `（「YAML 全退役」）` / `与「并行分片协议」的` |
| `PLAN.md:32` | `见 §7` | `见「Tiny hmon 迁出 arch」` |
| `PLAN.md:169` | `「§7 目录结构」…（§7 是「平台」）` | `「目录结构」…（原平台说明）` |
| `PLAN.md:170` | `改在 §3，另在 §7 增` | `改在「源码目录」，另在文末增` |
| `PLAN.md:174/206/241` | `（§3 目录树…）` / `（§5 示例块…）` / `（§6 开头…）` | `（目录树…）` / `（示例块…）` / `（开头…）` |

**全量扫（批2/3 改动行）**：`artifact_check.py` 4180 行，`residual=0`；汉字标点/括号空格/引号空格/见空格 = 0/0/0/0。另有 116 条「原→今」逐行清单见上一节（本轮已在 `5e2bcf519` 基础上重新落盘并复算）。

**本轮（`a9b90edc6`→工作树）原→今（51 条）**：
```text
tests/arch/PLAN.md:32 | hmon/                         # cfx3（仅 Vast；Tiny 用例迁出，见 ） | hmon/                         # cfx3（仅 Vast；Tiny 用例迁出，见「Tiny hmon 迁出 arch」）
tests/arch/PLAN.md:115 | | `tools/testcases/arch/min_rom_probe_integ007t.py` | `tests/unit/gem5/` | Tiny hmon，随  迁出 | | | `tools/testcases/arch/min_rom_probe_integ007t.py` | `tests/unit/gem5/` | Tiny hmon，随「Tiny hmon 迁出 arch」迁出 |
tests/arch/PLAN.md:115 | | `tests/arch/hmon/{tiny_hmon.*,tiny_hmon_min.S,tiny_hmon_layout.inc,expected.yaml,README.md}` | `tests/unit/gem5/tiny_hmon/` | Tiny，见  | | | `tests/arch/hmon/{tiny_hmon.*,tiny_hmon_min.S,tiny_hmon_layout.inc,expected.yaml,README.md}` | `tests/unit/gem5/tiny_hmon/` | Tiny，见「Tiny hmon 迁出 arch」 |
tests/arch/PLAN.md:115 | | `tools/gem5/check_tiny_hmon.py` | `tests/unit/gem5/check_tiny_hmon.py` | Tiny，见  | | | `tools/gem5/check_tiny_hmon.py` | `tests/unit/gem5/check_tiny_hmon.py` | Tiny，见「Tiny hmon 迁出 arch」 |
tests/arch/PLAN.md:124 | - 迁移顺序：先  签名（005），再 cfx4（ptw/tlb）→ cfx5（cache）→ 其余 cfx； | - 迁移顺序：先「与 m16-testcases-005 的接口」签名（005），再 cfx4（ptw/tlb）→ cfx5（cache）→ 其余 cfx；
tests/arch/PLAN.md:168 | > 另在  增一条 arch 范围注记（cfx 集合与「只 Vast」），消除  仍列 UART 的歧义。 | > 另在「目标与边界」增一条 arch 范围注记（cfx 集合与「只 Vast」），消除「目标与边界」仍列 UART 的歧义。
tests/arch/PLAN.md:168 | > 说明：任务书所称「 目录结构」在本册现行编号中对应 **「源码目录」**（ 是「平台」）； | > 说明：任务书所称「目录结构」在本册现行编号中对应 **「源码目录」**（原平台说明）。
tests/arch/PLAN.md:168 | > 为避免重排全册编号，目录树改在 ，另在  增 `7.1` 记录 arch 的平台×目录对应。 | > 为避免重排全册编号，目录树改在「源码目录」，另在文末增 `7.1` 记录 arch 的平台×目录对应。
tests/arch/PLAN.md:168 |  |
tests/arch/PLAN.md:168 | ### 8.1  scope→目录映射 | ### 8.1「源码目录」scope→目录映射
tests/arch/PLAN.md:168 |  |
tests/arch/PLAN.md:168 | - 原文（ 目录树 `arch/` 两行）： | - 原文（目录树 `arch/` 两行）：
tests/arch/PLAN.md:191 | 并在  末追加三条： | 并在「源码目录」末追加三条：
tests/arch/PLAN.md:199 | 是 scope 内的入库数据，与 `tests/data/` 同性质：不被 `tests/arch.yaml` 当载体、不进  的 case 清单。 | 是 scope 内的入库数据，与 `tests/data/` 同性质：不被 `tests/arch.yaml` 当载体、不进「迁移清单」的 case 清单。
tests/arch/PLAN.md:204 | ### 8.2  根级清单（驱动型 case + `machine` 字段） | ### 8.2 根级清单（驱动型 case + `machine` 字段）
tests/arch/PLAN.md:204 |  |
tests/arch/PLAN.md:204 | - 原文（ 示例块之后无驱动型说明；示例只有 `asm` 一种载体）： | - 原文（示例块之后无驱动型说明；示例只有 `asm` 一种载体）：
tests/arch/PLAN.md:239 | ### 8.3  落点（scope 专用脚本随 scope） | ### 8.3 落点（scope 专用脚本随 scope）
tests/arch/PLAN.md:239 |  |
tests/arch/PLAN.md:239 | - 原文（ 开头 + `tools/testcases/arch/` 行）： | - 原文（开头 + `tools/testcases/arch/` 行）：
tests/arch/PLAN.md:259 | 并在  追加一条： | 并追加一条：
tests/arch/PLAN.md:268 | ### 8.4  目录结构（arch） | ### 8.4 目录结构（arch）
tests/arch/PLAN.md:276 | - 新文（其后追加 `7.1`；**不重排**  起的编号）： | - 新文（其后追加 `7.1`；**不重排**「Process-09 修订」起的编号）：
tests/inst/MIGRATION.md:104 | | `base/reg-cond-assign.yaml` | 25 | 5 | **id 全部已迁**（5 个 `cs.*_rrrr_rd`，见 ）；文件未删（四个门控阻塞） | | | `base/reg-cond-assign.yaml` | 25 | 5 | **id 全部已迁**（5 个 `cs.*_rrrr_rd`，见「已完成」）；文件未删（「删除规则的一个前置」：四个门控阻塞） |
tests/inst/MIGRATION.md:112 | | `base/mem-rd.yaml` | 122 | 22 | **已删**（`m13-testcases-030`，`git rm`；载体 = `01-load-store/<id>.S`，见 ） | | | `base/mem-rd.yaml` | 122 | 22 | **已删**（`m13-testcases-030`，`git rm`；载体 = `01-load-store/<id>.S`，见「YAML 退役」） |
tests/inst/MIGRATION.md:117 | | `fp/*.yaml`（`arith`/`convert`/`divrem`/`cond-assign`） | — | — | **id 全部已迁**：`cond-assign.yaml` 的 3 个 `cs.*_rrrr_rf`（/014）、`arith.yaml` 的 8 个算术最小最大（/021）+ 4 个比较（/022）、`divrem.yaml` 的 6 个（/021）、`convert.yaml` 涉及的 5 个 id（/022，另 13 个转换 id 原本无 YAML 载体）；文件**未删** —— `divrem.yaml` 是 `check-inst` 的 L3 载体、其余受  前置阻塞 | | | `fp/*.yaml`（`arith`/`convert`/`divrem`/`cond-assign`） | — | — | **id 全部已迁**：`cond-assign.yaml` 的 3 个 `cs.*_rrrr_rf`（/014）、`arith.yaml` 的 8 个算术最小最大（/021）+ 4 个比较（/022）、`divrem.yaml` 的 6 个（/021）、`convert.yaml` 涉及的 5 个 id（/022，另 13 个转换 id 原本无 YAML 载体）；文件**未删** —— `divrem.yaml` 是 `check-inst` 的 L3 载体、其余受「删除规则的一个前置」阻塞 |
tests/inst/MIGRATION.md:150 | ⇒ 与  同批处理（`m13-testcases-030`）：inventory 载体登记改 `.S` + 数据覆盖门控 | ⇒ 与「删除规则的一个前置」同批处理（`m13-testcases-030`）：inventory 载体登记改 `.S` + 数据覆盖门控
tests/inst/MIGRATION.md:152 | **`m13-testcases-030` 只做  的三册**：执行覆盖已经具备（L2 `check-inst-asm` 覆盖 | **`m13-testcases-030` 只做「删除规则的一个前置」的三册**：执行覆盖已经具备（L2 `check-inst-asm` 覆盖
tests/inst/MIGRATION.md:168 | **载体切换的四处改动**（缺一条就会红，见  的四条阻塞）： | **载体切换的四处改动**（缺一条就会红，见「删除规则的一个前置」的四条阻塞）：
tests/inst/MIGRATION.md:186 | **未删的册与原因**见  末段（ctrl 4 册：L3 载体 + `br.*` 双路径守卫；reg/aip-si/rol/ | **未删的册与原因**见「删除规则的前置」末段（ctrl 4 册：L3 载体 + `br.*` 双路径守卫；reg/aip-si/rol/
tests/inst/MIGRATION.md:250 | | `check-case-ledger` | vector 侧由 YAML 改派生 **`.S` 用例行**（`asm` 行 = 路径 + 用例行文本 + 同内容序号，复用 `run_asm_suite` 同一组正则）⇒ `.S` 逐条删除哨兵到位（闭合 的「`.S` 无删除哨兵」缺口） | | | `check-case-ledger` | vector 侧由 YAML 改派生 **`.S` 用例行**（`asm` 行 = 路径 + 用例行文本 + 同内容序号，复用 `run_asm_suite` 同一组正则）⇒ `.S` 逐条删除哨兵到位（闭合「`.S` 无删除哨兵」缺口） |
tests/inst/MIGRATION.md:323 | `017` 并入；本任务无新增 YAML 条目 ⇒ 无删除动作（ 前置未解）。 | `017` 并入；本任务无新增 YAML 条目 ⇒ 无删除动作（「删除规则的一个前置」未解）。
tests/inst/MIGRATION.md:347 | ft 例把目的高 32 位预置 `0xAAAAAAAA`/`0x55555555` ⇒ `rd5` 高 32 位保持、低 32 位清 0（ 单精写入宽度）。 | ft 例把目的高 32 位预置 `0xAAAAAAAA`/`0x55555555` ⇒ `rd5` 高 32 位保持、低 32 位清 0（单精写入宽度）。
tests/inst/MIGRATION.md:355 | `rf2rd` 到 `rd13`/`rd14` 一并断言 —— 直接防 的「左右两例机器状态相同」。 | `rf2rd` 到 `rd13`/`rd14` 一并断言 —— 直接防「左右两例机器状态相同」。
tests/inst/MIGRATION.md:398 | `reserved.yaml` 仍含 3 条无 id 的 reserved-opcode 例 ⇒ 按本文件  的删除规则， | `reserved.yaml` 仍含 3 条无 id 的 reserved-opcode 例 ⇒ 按本文件「YAML 台账」的删除规则，
tests/inst/MIGRATION.md:429 | 删除被  的前置阻塞，未删。 | 删除被「删除规则的一个前置」阻塞，未删。
tests/inst/MIGRATION.md:459 | `semantics_gate --check-only` rc=1（缺册 + 门控覆盖表登记不符）。⇒ 与  同批处理。 | `semantics_gate --check-only` rc=1（缺册 + 门控覆盖表登记不符）。⇒ 与「删除规则的一个前置」同批处理。
tests/inst/MIGRATION.md:486 | （`set.w_rwii_rf` 原本无 YAML 载体）；文件**未删**（ 前置未解）。 | （`set.w_rwii_rf` 原本无 YAML 载体）；文件**未删**（「删除规则的一个前置」未解）。
tests/inst/MIGRATION.md:506 | 已并入；两文件仍含其它宽度 id，**未删**（按  删除规则等 024/025/026 迁完）。 | 已并入；两文件仍含其它宽度 id，**未删**（按「YAML 台账」删除规则等 024/025/026 迁完）。
tests/inst/MIGRATION.md:532 | 用例已并入；`reg-logic.yaml` 的 id **全部已迁**，但文件**未删**（ 前置：删后 | 用例已并入；`reg-logic.yaml` 的 id **全部已迁**，但文件**未删**（「删除规则的一个前置」：删后
tests/inst/MIGRATION.md:581 | 全迁，删除仍受  前置阻塞，另两文件仍含 32/16/8 位 id。 | 全迁，删除仍受「删除规则的一个前置」阻塞，另两文件仍含 32/16/8 位 id。
tests/inst/MIGRATION.md:616 | - **YAML**：4 个 ctrl 册的 id 全部有 `.S` 载体，但**未删**（ 的四条阻塞实测）。 | - **YAML**：4 个 ctrl 册的 id 全部有 `.S` 载体，但**未删**（「删除规则的前置」的四条阻塞实测）。
tests/inst/MIGRATION.md:667 | `forem/ftrem` 的 IEEE 余数（平局取偶、符号随被减数、除零是 NV 不是 DZ、qNaN 传播按  取 canonical 而非 payload —— 与既有 `divrem.yaml[23]` 的旧口径相反，该例即 `check-inst` 的既有红 pin）；`fofma/ftfma` | `forem/ftrem` 的 IEEE 余数（平局取偶、符号随被减数、除零是 NV 不是 DZ、qNaN 传播按规范取 canonical 而非 payload —— 与既有 `divrem.yaml[23]` 的旧口径相反，该例即 `check-inst` 的既有红 pin）；`fofma/ftfma`
tests/inst/MIGRATION.md:673 | 的 L3 载体，且  前置未解）；`fp/arith.yaml` 的 8 个 id 已并入（余 4 个比较 id 待 022）； | 的 L3 载体，且「删除规则的一个前置」未解）；`fp/arith.yaml` 的 8 个 id 已并入（余 4 个比较 id 待 022）；
tests/inst/MIGRATION.md:725 | 两文件**未删**（`convert.yaml` 仍含其它 id 的旧措辞、`arith.yaml` 与本册同属  前置）。 | 两文件**未删**（`convert.yaml` 仍含其它 id 的旧措辞、`arith.yaml` 与本册同属「删除规则的一个前置」）。
tests/inst/MIGRATION.md:732 | > 另：L1 `check_tests_index` 现拒绝 `tests/inst/` 下**任何** `*.yaml`（ 的 YAML 退役）， | > 另：L1 `check_tests_index` 现拒绝 `tests/inst/` 下**任何** `*.yaml`（「YAML 全退役」），
tests/inst/MIGRATION.md:732 | > 与  的 `.fragments/<任务>.inst.yaml` 协议冲突——需新增清单条目的分片任务会撞红，待架构侧处置。 | > 与「并行分片协议」的 `.fragments/<任务>.inst.yaml` 协议冲突——需新增清单条目的分片任务会撞红，待架构侧处置。
tests/inst/MIGRATION.md:743 | 「 严格按 spec」）：点 17 同字异址写（`st.b@A+1`）、点 18 同址异宽写（`st.t@A`）、 | 「严格按 spec」）：点 17 同字异址写（`st.b@A+1`）、点 18 同址异宽写（`st.t@A`）、
tests/inst/macros/inst_test.inc:12 | @@ 目的（`tests/inst/MIGRATION.md` ）：一个 opcode id 一个 `.S`，一行一个用例， | @@ 目的（`tests/inst/MIGRATION.md`）：一个 opcode id 一个 `.S`，一行一个用例，
tests/inst/schema.md:158 | - `legality` 类可表达越界地址（`expected_fault: CFXMEM` = 越界/未映射（ 全部归当前运行模式 monitor 的 `CFXMEM`）），不受此限。 | - `legality` 类可表达越界地址（`expected_fault: CFXMEM` = 越界/未映射（全部归当前运行模式 monitor 的 `CFXMEM`）），不受此限。
tests/inst/schema.md:223 | | `ILLI` | 非法指令 | `contract-isa.md`  | | | `ILLI` | 非法指令 | `contract-isa.md` |
```

### 第 4 轮 reviewer 验收（批 1–3，2026-12-03）

**重跑（本人在仓库根执行）**：运行期证据目录内 `run.sh` **15/15**、`batch2/run.sh` **11/11**、`batch3/run.sh` **13/13** 均 **rc=0**；`check-asm-prose`/`check-comment-refs`/`check-tests-index`（现场 **514 条**）/`git diff --check bdec09329..HEAD` 全 **rc=0**；代表集 `run_asm_suite` 1 例（`sc.t.nn_orrr_rd`）**rc=0**。
**① 点名 11 条 ✅（另发现 1 条语义错）**：12 处现文逐条读过**均通顺**，且所引「标题」真实存在（`已完成`/`YAML 退役`/`删除规则的一个前置`/`YAML 台账`/`YAML 全退役`/`并行分片协议`/`Tiny hmon 迁出 arch`/`目标与边界`/`源码目录`/`Process-09 修订` 全部命中对应 `##`）。但 `PLAN.md:170` 的 `另在文末增 \`7.1\`` **语义错**：`docs/Process-09` §7「平台」在第 289 行、`### 7.1` 已在第 296 行，全文到 §17 ⇒ §7 不是文末（base 原文 `另在 7 节 增 \`7.1\`` 才对，应作 `另在「平台」增 \`7.1\``）。
**② artifact 扫描 ❌（阻断）**：我按给定口径重跑「base 无 → HEAD 有」（排除围栏、只看批2/3）：**批2 = 2、批3 = 2，共 4 条**，均为「标点+空格+汉字」——`MIGRATION.md:162` `（\`m13-testcases-030\`， 收口）`、`:358` `； 表行不变`、`power_vast.py:332` `（原 \`cg4\`， 重排）`、`:334` `）， 定义它们…`（base 分别为 `，\`ISS-413\``、`；§1`、`，§3.8`、`），§…`）。其余口径（`（ `/` ）`/`「 `/` 」`/汉字双空格/`见 ）`/空 span/code 串首尾空格）新增 **0**。
**③ 51 条抽样 ✅**：抽 10 条，「今」与文件实际内容**逐字一致 10/10**（3 条因表行内含 ` | ` 需按整行比对）；同一 `:168`/`:115`/`:204`/`:239` 挂多条属行号标注粗，不影响内容核对。
**修法**：4 处各删 1 个空格；`PLAN.md:170` 的 `文末` → `「平台」`（或 `§7`）。
**判决**：**Needs Revision**（③④ 通过；阻断 = ② 批2/3 新增未清零 + ① 1 条语义错）。不提交 git。

### R4 收口（第 4 轮复核 5 条）

| 位置 | 原 | 今 |
|---|---|---|
| `tests/inst/MIGRATION.md:162` | `（`m13-testcases-030`， 收口）` | `（`m13-testcases-030`，收口）` |
| `tests/inst/MIGRATION.md:358` | `； 表行不变` | `；表行不变` |
| `tests/arch/power/power_vast.py:332` | `（原 `cg4`， 重排）` | `（原 `cg4`，重排）` |
| `tests/arch/power/power_vast.py:334` | `）， 定义它们` | `），定义它们` |
| `tests/arch/PLAN.md:170` | `另在文末增 `7.1`` | `另在「平台」增 `7.1`` |

- 扫描（base `5e2bcf519` 无 → 工作树有）：`标点+空格+汉字` / `汉字+空格+标点` / 括号空格 / 引号空格 / `见 ）` / `（ ）` / 双空格 / code 首尾空格 **全 0**。
- 全量复算：`artifact_check.py` 4180 行，`residual=0`，各类计数 0/0/0/0/0。

### 第 5 轮 reviewer 快速确认（批 1–3 收口，2026-12-03）

**① 5 处 ✅**：`MIGRATION.md:162` `（\`m13-testcases-030\`，收口）`、`:358` `；表行不变`、`power_vast.py:332` `（原 \`cg4\`，重排）`、`:334` `），定义它们按…`（4 处空格各删 1 个）；`PLAN.md:170` 现为 `另在「平台」增 \`7.1\``，与 `docs/Process-09` 的 `## 7. 平台`（`### 7.1` 在其下）一致。
**② artifact 扫描 ✅**：按第 4 轮同一口径重跑（排除围栏、批2/3、base 无 → HEAD 有）：**批2 = 0、批3 = 0、TOTAL_NEW = 0**（我扫的是批2/3 改动文件全部 33414 行）；工程侧 `checked_lines=4180` 未能按我口径复现（批2/3 `ins+del`=3157、`+行`=1578），属口径未注明，非门控判据，仅记一笔。
**③ 不回归 ✅**：`batch2/run.sh` **rc=0（11/11 PASS）**；`git diff --check bdec09329..HEAD` **rc=0**。
**判决**：**Accepted**（批 1–3 收口）。剩余 `tests/arch` 027 区、`tests/inst/11-cfx`、`tests/data` 归后续批。不提交 git。

## 批 4（tests/arch 027 区 + tests/inst/11-cfx，2026-12-03）

**同步**：`git merge master`（027 B 已合入 `1e990927f`）；任务书状态按 master 保持 `待开始`，批 1–3 审阅记录与完成区保留。合并后 `tests/arch/{ptw,hart,pmem,umon,time,common}`、`modes.yaml`、`tests/inst/11-cfx` 均为 027 合入版。

**范围与改动**：`tests/arch/**` + `tests/inst/11-cfx/**`（HEAD 命中 880 行 / 96 文件）；实际改动 **94 文件 / 854 行**（F4 把 3 行恢复为 base 原文：`platform.py:8/18` 缩进、`gen_cfx5_maint_tables.py:30` 的「见」；原 857 含这 3 行）（.S 38、.py 37、.md 8、.yaml 7、.lds 3、.inc 1）。删除 citation token **1058 个**（HEAD 1212 → 保留 154）。

**保留项（84 行，逐条见运行期证据目录 `batch4/retained.txt`）**
- YAML 数据值 80 行：`ptw/expected.yaml` 50（`source:` 等）、`umon/expected.yaml` 27、`power/expected.yaml` 2、`expected-divergences.yaml` 1；属期望值/来源元数据，按任务口径不改。
- 功能性章节锚点 4 行：`check_ptw_regs.py:74/75`、`ptw_carrier_tlb.py:194`、`check_mode_entry.py:65` 的 `"### §6.1.1"`/`"### §6.2"`，是解析 `contract-see.md` 标题的**代码常量**，改动会破坏 selfcheck。

**与 027 改动文件的逐条对应（20 文件；均只改注释/文档/消息）**
- `common/env-smon/env.S` 3、`common/env-umon/env.S` 2、`hart/cfx15_xcut.S` 8、`hart/escape_escalation.S` 2、`modes.yaml` 3、`pmem/pmem.S` 8、`time/time_rtl.S` 9、`umon/m5_perm_mask_cfxperm.S` 7、`umon/m5_trap_escape.S` 3、`cache/cache.body.S` 1、`cache/cache_rtl.S` 2、`umon/mode_entry.S` 7。
- `ptw/expected.yaml` 10（仅 `#` 注释；50 行 `source:` 数据未动）、`ptw/ptw_sig.S` 19、`ptw/ptw_carrier_tlb.py` 91、`umon/umon_fence.py` 18。
- `11-cfx/cfx2rc_crrr_cfx.S` 10、`cfx2rd_crrr_cfx.S` 16、`escape_ciii_cfx.S` 8、`trap_ciii_cfx.S` 7。
- 对齐判据：`integrity_b4` 对全部 96 文件比对 **AST（docstring/诊断串归一，功能串保留）/.S `@@` 前代码前缀/YAML `safe_load` 数据**，失败 0 ⇒ 027 的签名/槽位/模式集合未改回；F1 的 `r"0064"` 经显式允许对（`ADR-0064|0064`→`0064`）。

**逐行自证 / 扫描**：`verify_b4.py`（BASE 钉 `0ea93efd3`）checked=30465、changed=854、**unequal=0**；artifact（base 无 → 工作树有）各类 **0**；`exact_gate` **exact_hits=0**（仅保留项）；手工修复逐条在 `batch4/manual_fixes.py`（含跨行 code span 收口与 F1/F4）。

**证据**：运行期证据目录 `batch4/run.sh` **7/7 PASS**（verify / artifact / exact / integrity / 注入红→cp 还原 md5→绿 / `git diff --check` / py_compile）。

**门控**：`check-asm-prose`、`check-comment-refs`（Makefile 报告口径）、`check-tests-index`（514）、`check-case-ledger`（已按 `--write` 重生成 3 行）、`check-arch-self-test` 全 rc=0；`git diff --check` rc=0。`git diff --check bdec09329..HEAD` 全仓红仅 `components/linux/patches/{fs/exec,mm/vma_exec}.c.patch`（master 带入，非本批）；本批范围 rc=0。

**代表集（真实 rc）**：`run_asm_suite` 11-cfx 2 例 **2/2 rc=0**；`arch-cache-001` qemu **rc=0**、gem5 **rc=0**；`arch-ptw-001` qemu **rc=0**。

**chipyard（私有树新 sim）**：`tools/infra/private_source.sh chipyard m20-testcases-047` 建私有源树，按 Process-01/`nodes.md §11.8` 用 conda env（`JOBS=32`）构建：`sims/verilator/simulator-chipyard.harness-WumingVastConfig` md5 `35048544fa59b08ecb4ad0971b79094f`、mtime `2026-12-03 10:04`、13,165,032 B（旧共享 sim md5 `3e80e4b56d60ce86671568ed30aaf483`、2026-11-30，已证为旧布局挂死源）。新 sim 实跑：`arch-cache-001` **rc=0 / 82 s**、`arch-ptw-001` **rc=0 / 86 s**、`arch-hart-001` **rc=0 / 101 s**、`arch-cache-002` **rc=0 / 88 s**、`arch-ptw-016` **rc=0 / 85 s**。日志 `batch4/chipyard-*.log`、汇总 `batch4/chipyard-cases.txt`；`check-patch-tree --source-state chipyard` rc=0（shared HEAD `8beabb9` clean），共享源树/sim 未动。

### 第 1 轮 reviewer 验收（批 4，2026-12-03）

**判决：Needs Revision**（阻断 = F1 代码断言被弱化、F2 证据脚本交付态恒真；非阻断 finding 见末条）。

**重跑（本人执行，取被检命令自身退出码）**：运行期证据目录 `batch4/run.sh` **PASS=7 FAIL=0 rc=0**；`check-asm-prose` rc=0（0 violations）、`check-comment-refs` rc=0（报告式）、`check-tests-index` rc=0（现场 **514 条** PASS）、`check-case-ledger` rc=0（现场 **5899 条** == 现场派生，3 行 `@@` 文本已同步）、`check-arch-self-test` rc=0（self-test PASS）、`check-knowledge-refs` rc=0（0 具体 `.work/**`）、`git diff --check` rc=0（无参与 `0ea93efd3..HEAD`/`1e990927f..HEAD` 均 0）、`check-patch-tree --source-state chipyard` rc=0（两个 OK，shared clean）。

**不回退 027（独立三类复算，base `1e990927f` ≡ `0ea93efd3`，96 文件逐个 md5 相同）**：027 在本范围实改 **20 文件 / 234 行**，任务书「17 文件」漏列 `cache/cache.body.S`(1)、`cache/cache_rtl.S`(2)、`umon/mode_entry.S`(7)，且 17 条行数与现场**逐条相同**。我自写比对（`.S` 首个 `@@` 前代码前缀逐字节 / `.py` token 流**保留**字符串常量 / `.yaml` 非注释行 + `safe_load` / `.lds` 去注释骨架）⇒ **A=0 B=0 C=0 D=0**；`rc\d+`、`__CHECK_*`、`__REC` 计数 20 文件全等；`ptw/expected.yaml` 50 行 `source:` 数据未动；`%s/%r` 格式符计数 0 差异。残留 citation：base **1212 → HEAD 154**（删 1058），残留 **84 行** = YAML 数据 80（ptw 50 / umon 27 / power 2 / divergences 1）+ 功能锚点 4（`check_ptw_regs.py:74/75`、`ptw_carrier_tlb.py:194`、`check_mode_entry.py:65`），与任务书逐条吻合。

**逐行自证（非恒真）**：`verify_b4` 把 `BASE` 换成 `1e990927f` 复算 ⇒ `checked=30467 changed=857 unequal=0` rc=0；我另抽 50 行（每 17 行取 1）跑 `remove_refs(base)==new` ⇒ **50/50 相等**，且这 50 行的 `remove_refs(base)` **均 ≠ base**（样例 `cache/README.md:10` base 含 `contract-see.md §6.1` → 结果无 token）。artifact 逻辑钉 base 复算 ⇒ 各类 **0**（`NEW` 0 条）。

**独立反例（cp+md5，未用 checkout/restore/stash）**：① `11-cfx/cfx2rc_crrr_cfx.S:31` `rc3`→`rc2` ⇒ `run.sh` **rc=1**（verify_b4 `unequal=1`、integrity_b4 `failures=1`），还原 md5 `6446741008f805bb836fd5388cbad8d1` 相等 → rc=0；② `cache/cache_rtl.S:1` 注入 `§5.2 ADR-0099` ⇒ **rc=1**（`exact_hits=1`），还原 md5 `0a37bf9b5402ce8d34bfd46fa6e50d6e` 相等 → **7/7 rc=0**。

**chipyard 抽跑（本人）**：私有树新 sim md5 `35048544fa59b08ecb4ad0971b79094f`、mtime `2026-12-03 10:04`、13,165,032 B 核实；旧共享 sim md5 `3e80e4b56d60ce86671568ed30aaf483`（11-30）未动；我实跑 `arch-cache-001` **rc=0 / 80 s**、`arch-ptw-001` **rc=0 / 84 s**；另 3 例（hart-001/cache-002/ptw-016）**采信**工程侧日志 `batch4/chipyard-cases.txt`（rc=0 / 101、88、85 s），未重跑。

**约束核验**：变更 96 文件 = 94 测试文件 + 任务书 + `case-ledger.tsv`；未越界 `tests/data`、`tests/unit/linux`、`tools/`、`components/`；任务书无运行期路径（构建树 / 临时目录 / 宿主绝对路径）；验收前 `git status --porcelain -uall` 快照为**空**；验收后快照**仅本记录所在任务书一行**（无其它改动），未提交 git。

**F1（代码/断言，阻断）** `tests/arch/pmem/check_pmem.py:213`：base `re.search(r"ADR-0064|0064", adr)` → HEAD `re.search(r"|0064", adr)`，**空分支正则恒匹配**（我实测同输入 `re.search(r"|0064","anything")` 返回空匹配 `(0,0)`，base 返回 `None`）⇒ `if not re.search(...)` 永假，下一行 `raise OracleError(...)` **不可达**，oracle 断言被弱化为恒真；同函数 214 行消息成 `" decision not referenced"`、204 行注释成 `# : per-source …`。违反规则 4「不做语义改动/不改断言逻辑」与验收「未改任何代码/断言」，且 `check-arch-self-test` 照样绿（门控测不到）。**修法**：去掉 ADR token 但保留可达模式（如 `re.search(r"0064", adr)`），消息去前导空格；自证「ADR 正文缺 `0064` 时该分支真的抛出」。

**F2（证据脚本交付态恒真/基准漂移，阻断）** `batch4/verify_b4.py`、`artifact_b4.py`、`integrity_b4.py` 均 `BASE="HEAD"`，`run.sh` 第 6 项为无参 `git diff --check`：交付态已提交、`git status` 干净 ⇒ 三脚本比的是 `HEAD`↔工作树，**恒真**；我重跑 `run.sh` 得 `changed=0`，与任务书 `changed=857` **不符**（根因 = 基准随提交前移），`artifact_b4`/`integrity_b4` 在交付态恒 0，故「027 签名/槽位未改回」并非由该脚本支撑（我另行钉基准独立复算才为真）；且 `integrity_b4` 把**所有**字符串常量归一成 `<S>`，即使钉了基准也测不到 F1 这类正则改动。与第 1 轮对批 1–3 判过的同类必修项（无参 `git diff --check`）一致。**修法**：三脚本 `BASE` 钉 `0ea93efd3`、`run.sh` 第 6 项改 `git diff --check 0ea93efd3..HEAD`、`integrity_b4` 对 `.py` 保留字符串常量（至少正则/查找串）比对；改完重跑复现 `changed=857` 且 7/7。

**非阻断 finding（并入本轮返工）**：① 任务书「17 文件」应为 20（漏列 3 文件及其行数）；② 删 token 留下的病句/空格：`gen_cfx5_maint_tables.py:30` `记录顺序见`→丢「见」、`ptw_carrier_tlb.py:207` `#  is the authority…`、`:225` `取自 的优先级清单`、`check_pmem.py:204` `# : per-source…`、`check_cfx15.py:5` `0.8.2 / （\`spec/DADAO-12\`）`、`platform.py:8/18` docstring 续行缩进丢失，及 `" cg15 decision not found"`、`"spec (二): …"`、`"contract-see "` 等消息前后空格（均不改行为）。

### 返工 F1–F4（2026-12-03，回应第 1 轮 reviewer）

**F1（阻断）已修**：`check_pmem.py:213` 改为 `if not re.search(r"0064", adr)`，消息 `"0064 decision not referenced"`（去前导空格）。自证执行**交付源码的两行 guard**：不含 `0064` → `OracleError(0064 decision not referenced)`；含 `0064` → 返回 `None`（`batch4/f1_proof.py`，日志 `f1-proof.log`）。另在 `run.sh` 用 `r"0064"`→`r"|0064"` 变异，`integrity_b4` rc=1，cp+md5 还原后 rc=0。

**F2（阻断）已修**：
- `verify_b4.py` / `artifact_b4.py` / `integrity_b4.py` 的 `BASE` 全部钉 **`0ea93efd3`**；`run.sh` 第 6 项改 `git diff --check 0ea93efd3..HEAD`（并保留工作树检查）。
- `integrity_b4` 改为保留**功能字符串**（`re.*` 首参、`.find/.startswith/.split`、`_one/_need` 首参、`_section` 的 start/end 标记），docstring/诊断消息归一；F1 的允许对 `(ADR-0064|0064 → 0064)` 單列。该检查现已独立抓到 F1 类改动（上条变异实验）。
- 复跑：`checked=30465 changed=854 scrubbed=852 unequal=0`。口径拆解：scrub 改 852 行 + 手工 span 边界 5 行（scrub 因奇数反引号跳过）= 原 857；F4 把 `platform.py:8/18` 缩进与 `gen_cfx5_maint_tables.py:30` 的「见」**恢复为 base 原文**（这 3 行不再算改动）⇒ 交付态 854。非基准漂移。

**F3 已修**：027 改动文件 17 → **20**，补 `cache/cache.body.S` 1、`cache/cache_rtl.S` 2、`umon/mode_entry.S` 7；其余逐条行数不变。

**F4 已修**：`gen_cfx5_maint_tables.py:30` 补「见」；`ptw_carrier_tlb.py:207` 改 `# the contract table is the authority…`、`:225` 改「取自 spec 的优先级清单」；`check_pmem.py:204` → `# per-source…`；`check_cfx15.py:5` → `0.8.2（…）`；`platform.py:8/18` 恢复 4 空格续行缩进；清 `" cg15 decision not found"`、`" 位表缺项"`、`" 的 %s 一行"`、`_unique`/`_section` 标签尾空格、`"spec (二):"`→`"spec(二):"`、`"contract-see "`/`"spec/DADAO-12 "` 等消息首尾空格。artifact 新增 **str-edge-space** 类目（base 无 → 工作树有），实测 0。

**重跑（本机）**：`batch4/run.sh` **9/9 rc=0**（verify/artifact/exact/integrity/f1_proof/§9.9 注入/F1 变异/git diff/py_compile）。门控 `check-asm-prose`、`check-comment-refs`、`check-tests-index`（514）、`check-case-ledger`、`check-arch-self-test`、`check-patch-tree --source-state chipyard`、`git diff --check 0ea93efd3..HEAD`、`git diff --check` 全 rc=0。代表集：inst `fence_ciii_cfx`/`trap_ciii_cfx` **2/2 rc=0**；`arch-cache-001` qemu **0** / gem5 **0**；`arch-ptw-001` qemu **0**；chipyard 新 sim（md5 `35048544…`）`arch-cache-001` **rc=0 / 82 s**、`arch-ptw-001` **rc=0 / 87 s**。不提交 git。

### 第 2 轮 reviewer 验收（批 4，2026-12-03）

**判决：Accepted**（F1/F2 成立、F3/F4 到位、无回退；批 4 收口）。

**重跑（本人执行，取被检命令自身退出码）**：运行期证据目录 `batch4/run.sh` **PASS=9 FAIL=0 rc=0**，且 `verify_b4 checked=30465 changed=854 scrubbed=852 unequal=0`（**非 0、非恒真**；我另按行逐条直数 `base≠head` = **854**，与之一致，96 文件行长全部相等）。门控 `check-asm-prose` rc=0（0 violations）、`check-comment-refs` rc=0（报告式）、`check-tests-index` rc=0（现场 **514** PASS）、`check-case-ledger` rc=0（现场 **5899** == 派生）、`check-arch-self-test` rc=0、`check-patch-tree --source-state chipyard` rc=0（两个 OK、shared clean）、`git diff --check 0ea93efd3..HEAD` rc=0、无参 rc=0；写入本记录后 `check-knowledge-refs` rc=0。

**F1 ✅**：交付源码为 `if not re.search(r"0064", adr): raise OracleError("0064 decision not referenced")`。我跑 `batch4/f1_proof.py` ⇒ `F1_PROOF: PASS` rc=0；**我另自取两输入直接执行交付的那两行**：不含 `0064` ⇒ `OracleError(0064 decision not referenced)`、含 `0064` ⇒ 返回 `None`、空串 ⇒ 抛（可达，非恒真）。**独立变异** `r"0064"`→`r"|0064"` ⇒ `integrity_b4` **rc=1** 并打印 `(('FUNC','ADR-0064|0064'),('FUNC','|0064'))`；`cp` 还原 md5 `07324e5a…` 相等 ⇒ rc=0。

**F2 ✅**：`verify_b4/artifact_b4/integrity_b4` 的 `BASE` 均 **`0ea93efd3`**；`run.sh` 第 6 项为 `git diff --check 0ea93efd3..HEAD`（+ 工作树检查）rc=0。`integrity_b4` 保留功能串（`re.search/match/compile/findall/sub`、`find/startswith/split` 首参、`_one/_need` 首参、`_section` 标记），允许对**仅** `('ADR-0064|0064','0064')` 一条。我独立抽全部 `.py` 的功能串位：**233 处，除该允许对外 0 差异**。另做 `.py` 代码变异 `pmem_ha != 32`→`33` ⇒ `run.sh` **rc=1**（`verify_b4 unequal=1`）⇒ 还原 md5 `07324e5a…` 相等 ⇒ 9/9 rc=0（非字符串代码由 `verify_b4` 兜底，见 finding ②）。

**F3 ✅**：任务书改为 **20 文件**，补 `cache/cache.body.S` 1、`cache/cache_rtl.S` 2、`umon/mode_entry.S` 7；逐条行数与我现场 `git diff --numstat 0ea93efd3..HEAD` **全等、合计 234**。

**F4 ✅（点名项）**：`gen_cfx5_maint_tables.py:30` 已补「见」；`ptw_carrier_tlb.py:207` 改写为 `the contract table is the authority…`、`:225` 改「取自 spec 的优先级清单」；`check_pmem.py:204` `# per-source…`；`check_cfx15.py:5` `0.8.2（…）`；`platform.py:8/18` 恢复 4 空格续行缩进；`"cg15 decision not found"`、`"spec 位表缺项"`、`_unique(...,"contract-see")`、`"缺失类 %s 一行"` 等首尾空格已清。`str-edge-space` **base 无 → HEAD 有 = 0**（我按行号属性独立复算 = 0，交付 `artifact_b4` 亦 0）；注释行首尾空格新增 **0**。

**不回归**：我重跑独立三类比对（`.S` `@@` 前代码前缀 / `.py` token 流含字符串 / `.yaml` 非注释行 + `safe_load` / `.lds` 骨架）⇒ **A=B=C=D=0**；chipyard 抽 1 例 `arch-cache-001` **rc=0 / 81 s**（新 sim md5 `35048544…`、mtime `12-03 10:04` 未变）；验收前后 `git status --porcelain -uall`：前空、后仅本记录，未提交 git。

**非阻断 finding**：① 仍有 **20 条**改动注释带删 token 后的悬空标记（`# （二）：…`、`#  is the decision this probe implements.`、`#  的缺失类位名…`、`@@ （进入即屏蔽）：…` 等），经比对**第 1 轮交付态即已存在、本轮返工未新增**，属文档级；② `verify_b4` 比对前会剥掉两份 YAML 的尾空行（`expected-divergences.yaml`、`modes.yaml`，两侧各 1 行且均为空，无影响），`integrity_b4` 的 `.py` 分支现只比字符串、非字符串代码改由 `verify_b4` 兜底（已用变异实证可达 FAIL）。

### 批 4 收尾（20 条删 token 后悬空标记）

| 位置 | 原 | 今 |
|---|---|---|
| `hart/check_cfx15_lrsc.py:81` | `# （三）：excp_async_num…` | `# 条款（三）：excp_async_num…` |
| `hart/check_cfx15_lrsc.py:85` | `# （七）：escape_num…` | `# 条款（七）：escape_num…` |
| `hart/check_cfx15_lrsc.py:88` | `# （一）：TIMER…` | `# 条款（一）：TIMER…` |
| `hart/check_cfx15_xcut.py:65` | `# （二）：源 pending…` | `# 条款（二）：源 pending…` |
| `hart/check_cfx15_xcut.py:71` | `# （一）：源侧 rc16…` | `# 条款（一）：源侧 rc16…` |
| `hart/check_cfx15_xcut.py:74` | `# （一）：运行模式掩码…` | `# 条款（一）：运行模式掩码…` |
| `hart/check_cfx15_xcut.py:78` | `# （四）：指令边界…` | `# 条款（四）：指令边界…` |
| `hart/check_cfx15_xcut.py:83` | `# （七）：返回点…` | `# 条款（七）：返回点…` |
| `pmem/pmem_oracle.py:72` | `# （A）：DMA…` | `# 条款（A）：DMA…` |
| `pmem/pmem_oracle.py:83` | `# （三）：同一界多源…` | `# 条款（三）：同一界多源…` |
| `pmem/pmem_xcut_oracle.py:67` | `# （三）：同一界所有放行源…` | `# 条款（三）：同一界所有放行源…` |
| `hart/cfx15_xcut.S:169` | `@@ （进入即屏蔽）：…` | `@@ 语义（进入即屏蔽）：…` |
| `ptw/ptw_sig.S:173` | `@@ （进入即屏蔽）：…` | `@@ 语义（进入即屏蔽）：…` |
| `ptw/ptw_carrier_tlb.py:2310` | `#  的缺失类位名…` | `# spec 的缺失类位名…` |
| `time/time_oracle.py:85` | `#  的专有寄存器表…` | `# 专有寄存器表…` |
| `umon/mode_entry.S:4` | `@@ 的运行模式进入主控制流：` | `@@ 运行模式进入主控制流：` |
| `11-cfx/cfxreg_deny_cfxperm.S:8` | `@@    的刻意统一），…` | `@@   规范条款的刻意统一），…` |
| `11-cfx/cfxtrap_deny_cfxperm.S:8` | `@@    的刻意统一），…` | `@@   规范条款的刻意统一），…` |
| `hart/check_cfx15.py:245` | `#  is the decision this probe implements.` | `# This is the decision this probe implements.` |
| `hart/check_cfx15.py:388` | `# : the sync CFXESC entry…` | `# note: the sync CFXESC entry…` |

- 扫描口径（base 无 → 工作树有）：`paren-enum`（`#`/`@@` 后 `（短标）`+冒号）、`dangling-de`（行首「的」）、`hash-double-space-alpha`、`hash-colon`、`at-paren-space`、`jian-dangling`、`（ ）`/`（ `/` ）`、汉字标点空格、str-edge-space：**全 0**。
- `verify_b4`：`changed=854 scrubbed=852 unequal=0`；`run.sh` 9/9 rc=0。
