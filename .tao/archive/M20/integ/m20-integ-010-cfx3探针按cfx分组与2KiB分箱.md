# m20-integ-010: cfx3 探针按 cfx 分组 + 2 KiB 签名分箱（ISS-m20-052）

**模块**：integ
**项目里程碑**：M20
**依赖**：无（改 `tools/integ/cfx3/`）
**可并行分片**：否（同一组生成器/驱动器）
**预估**：1–2 天
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景（用户 2026-12-01 裁定）

`ISS-m20-052`：Vast mode SRAM 的 `SIGNATURE` 固定 2 KiB（256 槽），而 cfx3 三方探针按现有分组最大一组 `g5`（cfx32+61 合并）要 **1272 槽 = 10 KiB**，现实现把签名写到 `+0xC000`（spec 的 STACK 区）——与规范冲突。

用户裁定：
1. **cfx 本来就该分组测**（不应把 cfx32 与 cfx61 合成一组）；
2. **SIGNATURE 不动，保持 2 KiB**（不改 spec、不扩代码窗口）。

## 目标

1. **分组改为「每个 cfx 一组」**（`reserved` 采样单独一组），不再合并多个 cfxha。
2. **2 KiB 分箱**：每组若超出 256 槽（= 2 KiB ÷ 8 B），按**确定性顺序**（`row` 升序、点序）切成多个子批，每子批槽数 ≤ **240**（留 16 槽余量）；子批命名 `<组名>a/<组名>b/...`，`plan.json` 记录 `parent_group`/`slot_base`/`slots`。
3. **签名落点回到 `SIGNATURE`（`base+0x1000`）**：`vast-rtl` 的 `SIG_BUF` 改为 `0x0FFF_0000_1000`；`SIG_SLOTS` 每子批 ≤240；**不得再使用 `+0xC000` 栈区**。
4. **宿主/驱动器**：`run_probe.py` 按子批逐个 build/run/读回并**拼接为整组**结果的字节流（与现在按组对拍一致）；`plan.json`/报告记录「组 → 子批 → 槽区间」映射；失败/超时定位到子批。
5. **确定性**：同一 `matrix` 两次生成的子批划分与槽序完全一致（`--check` 可比）。

## 验收

1. 生成器：`python3 tools/integ/cfx3/gen_probe.py --check`（或等价）rc=0；打印每组/子批的槽数与「最大子批 ≤240」。
2. 探针：至少 `vast-rtl` + `vast-qemu` + `tiny` 各跑一组（含一个被拆成 ≥2 子批的 cfx），结果与拆分前**逐字节一致**（同组同槽序）；签名地址实测为 `base+0x1000`，`+0xC000` 无写入（可用注入：把 SIG_BUF 改回 `0xC000` ⇒ 断言红）。
3. **不复制规范**：`spec/`、`contracts/` 零改动；`SIGNATURE` 仍 2 KiB。
4. 报告：组/子批表（cfxha、rows、points、slots、子批数），以及「最大槽数 ≤240」的现场统计。
5. 证据 `run.sh`；`check-tests-index`、`check-knowledge-refs` rc=0；不改 `components/**`。

## 约束

独立 worktree（分支 = `m20-integ-010`）；不提交 git；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue 用 `ISS-m20-190`–`199`；跑批按 3/4 并发规则；清理只按自己的 PID/进程组。

## 用户追加裁定（2026-12-01，已并入本件）

1. **reserved 寄存器不占签名槽**（`class=reserved`）：探针逐行读/写各一次并要求 cause == `CFXREG`；不符 ⇒ console 打印 `RESERVED FAIL row=… cause=…` 并以专用退出码 `0xE1 | 行号低位` 结束；全过 ⇒ 打印 `RESERVED OK n=<行数>`。宿主判据 = 退出码 + 该计数与 plan 行数对账，**不参与字节对拍**；报告分「真实寄存器逐槽比对 / reserved 组级 pass-fail + 覆盖行数」两栏。
2. **槽位按 action 派生**：`read`→2 槽、`write`→2 槽、`readback`→2 槽，不做的访问不占槽。
3. **三腿签名统一回 spec `SIGNATURE`**（`base+0x1000`，2 KiB）：`vast-qemu`/`vast-rtl` → `0x0FFF_0000_1000`，`tiny` → `0xFFFF_FF00_1000`；`exit`/`land`/`scratch`/`msgbuf` spec 未规定，保留运行期约定并写明。
4. **路径迁移**：`tools/integ/cfx3` → `tools/testcases/integ/cfx3`；`tools/integ/check_cfx_coverage.py` → `tools/testcases/integ/`；删除 `tools/integ/`（对齐 `docs/Process-09 §4` / `tests/README §0`）。
5. **mask 位图测法**：已判定**不折叠**（见下「已判定」节）。

## 已判定（原「待裁定」项）：`sync-mask` **不折叠**（2026-12-01 reviewer 验收复核确认）

**判定：不折叠正确，本件不改 `sync-mask` 的 176 行。**（用户 2026-12-01 要求先自查「`cg*` 展开后是否有位图语义」；自查 + reviewer 独立复核结论如下。）

- `spec/DADAO-12 §3.1–§3.4`：`cg0`–`cg3` × `rc0`–`rc3` 是 **16 个独立寄存器**
  （`<mode>_cfxtrap`/`_cfxmem`/`_cfxreg`/`_cfxexe`），每个是 **64 位 mask、位索引 = 源 cfxha**；
  不是「同一个寄存器的 16 位」。矩阵 `class=sync-mask` 的 176 行与这 16 个寄存器名 1:1 对应（11 cfx × 16）。
- 按「每 cfx 2 行 × 2 点」折叠 ⇒ 每 cfx 丢 14/16 个寄存器（共 154 个）的覆盖，
  与「覆盖率按位计、16 位全覆盖」口径矛盾。
- 2 KiB 目标在保留 176 行的前提下已达成（现场最大子批 238 槽、每组 ≤2 子批）。
- 建议若确需位图测法，作为**新增**用例（16 个寄存器上做全 0 / 全 1 / `0xAAAA…` / `0x5555…` 模式写读）
  而不是替换现有行；请确认是否另立任务。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| ① reserved 消息用 `SYS_WRITE(handle 1)` 在本机 QEMU Vast 静默不出字（签名流实际靠逐字节回落） | ✅已修 | 消息先在 `MSGBUF` 物化，`PUTBUF` 先试 `SYS_WRITE` 再回落 `SYS_WRITEC` | 注入前 reserved 183/183、注入后 console `RESERVED FAIL row=R0663 cause=CFXREG` |
| ② `SYS_WRITEC` 直接引用镜像地址（`0x101db1`）会挂（引擎地址空间差异） | ✅已修 | 不从镜像读串，全部用 `st.w` 半字写 `MSGBUF` | Vast/Tiny RTL + qemu/gem5 reserved 均出 `RESERVED OK n=` |
| ③ `set.rd` 只能装 48 位地址空间内常量，8 字节目志整字装入报错 | ✅已修 | 改用 2 字节半字 + `st.w` | 汇编/链接 rc=0、三腿跑批全绿 |
| ④ 宏参数 `\ln` 与 `.format()` 与 asm 花括号冲突（`{rd7, rd9}`） | ✅已修 | 模板改字符串拼接/替换，宏参数只留一层反斜杠 | `--plan-only` 与三腿构建全过 |
| ⑤ 签名流 dump 在重构中一度漏拼（`ASM_DUMP` 未回填） | ✅已修 | `emit_group` 追加 `ASM_DUMP` | `parse_slots` 长度校验通过、逐槽断言 diffs=0 |
| ⑥ 槽位按 action 派生后 `check_point`/`record_fields` 仍按 6 槽定长解包 | ✅已修 | 按 `row["slot_fields"]` 索引取字段 | 全量跑批 diffs=0（含 RW/RO/WO/HW 各类） |
| ⑦ `--check` 对 reserved 无槽子批误报「子批空」 | ✅已修 | 按 `kind` 区分占槽/不占槽 | `--check` rc=0、reserved 子批标「不占槽」 |
| ⑧ reserved 行只采首点（422 点 → 183 点），采样深度下降 | ⏸延后 | 按用户口径「每条 reserved 行读/写各一次」执行；覆盖账本按行计 | 报告「reserved 覆盖 183 行」与 plan 行数对账 |
| ⑨ 整段签名字节跨引擎比对只对「全断言槽」的组成立（cfx0/15/32 含动态值） | ✅已修 | 证据脚本改用 `cfx63` 做逐字节比对，并在注里写明理由 | Vast/Tiny 的 cfx63 qemu=gem5=chipyard md5 |

**判决**：所有 finding 已处置（1 项按用户口径延后并披露），任务可转 `待验收`。

### 第 1 轮 reviewer 验收（2026-12-01 10:22–10:38；大改 ≤60 min）

**重跑记录（全部是我自己的命令与输出，不采信完成区）**

1. `gen_probe.py --check` → **rc=0**：13 组 / 27 子批 / 758 行 / 1057 点、`total_slots=3308`、`max_subgroup_slots=238`、`deterministic=yes`、`reserved_slots=0`；238×8=1904 B < 2048 B。
2. **槽数独立复算**（只读 TSV、按 access→read/write/readback 自己推，不调 `gen_probe`）：真行 3288 + `unimpl-cfx` 20 = **3308**，其中 readback **768**（384 点×2）；与 plan.json 逐行 `slots_per_point` 差异 **0**；无 readback 的 207 行恒 **4** 槽/点、有 readback 的 368 行恒 **6** 槽/点、`class=reserved` 183 行恒 **0** ⇒「readback 计入、不做不占」属实。
3. **reserved 注入（我自己做）**：`cp -p`+md5（98eb8214…）→ 首处 `set.rd rd9, CFXREG`→`CFXPERM`（9a1e01ea…）→ `--engines qemu --machines vast --groups reserved` **rc=1**、**退出码 225**、console `RESERVED FAIL row=R0005/R0221/R0442/R0663 cause=CFXREG`（4 子批各定位到行）→ `cp` 还原 md5 一致 → 同命令 **rc=0**、`reserved=183/183`。生成 asm：每行恰 1×`PREAD`+1×`PWRITE`（`grep` 49/49，含宏定义各 1）+ 48 个 `resf_` 冷路径。
4. `run_probe.py --check-layout` → **rc=0**：从 spec 正文解析 `SIGNATURE base+0x1000 / 2048 B`、`STACK 0xC000`、`ENTRY 0x2000`、Tiny `SIGNATURE +0x1000`；三腿 `sig == spec SIGNATURE` 3 条全 PASS（`0x0fff_0000_1000`、`0x0fff_0000_1000`、`0xffff_ff00_1000`），容量 1904≤2048、不进代码窗口、不在 STACK。
5. **签名注入（我自己做）**：`vast-qemu.sig`→`0x3FF80000` ⇒ `[FAIL] vast-qemu sig == spec SIGNATURE`、**rc=1**；`cp` 还原（md5 8394e934 一致）⇒ **rc=0**。
6. **跨腿逐字节（我自己重算 md5）**：Vast `cfx63a=8f792dd0…`、`cfx63b=2166a4ae…`；Tiny `cfx63a=8c1aa4a2…`、`cfx63b=c16acbdde…`，各自 qemu=gem5=chipyard 相同；1904+288=2192 B = 274 槽×8 ✓。
7. **路径迁移**：`tools/integ` 不存在；`tools/testcases/integ/{cfx3,check_cfx_coverage.py}` 在；全仓 `grep tools/integ` 只剩历史（`docs/Process-09`、`tests/README`、`components/*/changelog`、`adr-0004`）+ 本件 README 注记；`check-dirs` **rc=0**。
8. **门控（我自己跑）**：`check-tests-index` rc=0（**509** 条）、`check-knowledge-refs` rc=0、`check-no-residue` rc=0、`check_cfx_coverage` rc=0（PASS all checks）、`compileall tools` rc=0；`git status -uall` 无 `spec/`、`contracts/`、`components/` 改动（矩阵亦未改）。
9. **证据脚本**：在主工作树执行被拒 → `run.sh: refusing to run in the main worktree`、**rc=2**；我在任务 worktree 全量重跑 → `EVIDENCE: PASS=37 FAIL=0`、`RUNSH_RC=0`；脚本自带「注入→FAIL→还原→回绿」并对账 md5。
10. **`SYS_WRITE(handle 1)` 属实（我自己做对照实验）**：去掉 `PUTBUF` 逐字节回落后跑同一探针 —— QEMU Vast console **0 B**、gem5 **0 B**、chipyard RTL **18 B**（`RESERVED OK n=48`）⇒ QEMU/gem5 侧 `SYS_WRITE` 不落 chardev、`SYS_WRITEC` 正常、RTL 正常。**建议登记 `ISS-m20-190`**【semihosting】`qemu-system-dadao`/gem5 的 `SYS_WRITE(handle 1)` 无输出（`SYS_WRITEC` 正常），探针改走逐字节回落（本件 `PUTBUF`）。

**未实施项判定（原「待裁定」）**：**不折叠正确**。spec `DADAO-12 §3.1–§3.4` 的 `cg0–cg3 × rc0–rc3` 是 **16 个独立 64 位 mask 寄存器**（`<mode>_cfxtrap/_cfxmem/_cfxreg/_cfxexe`，「位索引=源 cfx」），矩阵 176 行 = 11 cfx × 16 且 regname 逐条对应（16 组合各 11 个、reset 按 cfx 独立、hmon 自有 `0x7FFF…F7`）；折成 2 行/cfx 丢 **154** 个寄存器覆盖，而 2 KiB 目标在保留 176 行下已达成（238 槽）。

**约束核验**：独立 worktree/分支 ✓、未提交 git ✓、`components/**` 未改 ✓、`spec/`+`contracts/` 零改动 ✓、还原 `cp`+md5 ✓（我自己的注入同样还原并 md5 对账）、完成区 15 行且无运行期路径 ✓、未占用 `ISS-m20-19x` ✓。
**判决**：**Accepted** —— 验收命令块在我自己的重跑下全部通过、两次独立注入均红→还原→回绿、约束无违反。唯一文档级遗留：`tests/data/cfx/three-way-report.md` 计数仍是旧口径快照（已加注记），由 architect 收尾时随一次全量三方跑批重生成，不阻断本判决。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` → `EVIDENCE: PASS=37 FAIL=0`、`RUNSH_RC=0`（连跑两次同结论）。两次注入均「红→还原→回绿」：reserved 期望改错（`CFXREG`→`CFXPERM`）⇒ 退出码 225 且 console `RESERVED FAIL row=R0663 cause=CFXREG`；`vast-qemu` 签名改回旧 RAM 地址 ⇒ `[FAIL] vast-qemu sig == spec SIGNATURE`、`check-layout` rc≠0；两次还原后 md5 一致、跑批回绿。
**修改文件**：`tools/testcases/integ/cfx3/{gen_probe.py,run_probe.py,README.md}`（`git mv` 自 `tools/integ/cfx3/`）、`tools/testcases/integ/check_cfx_coverage.py`（自 `tools/integ/`，`ROOT` 深度 +1）、`tests/data/cfx/README.md`（路径）、`tests/data/cfx/three-way-report.md`（路径 + 口径注记）、本任务书；`tools/integ/` 目录删除。`spec/`、`contracts/`、`components/` 零改动。
**验收结果**：
- 生成器：`--check` rc=0 → 13 组 / 27 子批 / 758 行 / 1057 点，**总槽 3308**、**最大子批 238 槽**（1904 B ≤ 2 KiB）、reserved 183 行 **0 槽**、同一矩阵两次生成划分逐字节相同。
- 三腿签名：`--check-layout` 逐腿 `sig == spec SIGNATURE(base+0x1000)`（`vast-qemu`/`vast-rtl` = `0x0fff_0000_1000`、`tiny` = `0xffff_ff00_1000`），容量 `238×8 ≤ 2048`；`exit`/`land`/`scratch`/`msgbuf` spec 未规定，已写明沿用运行期约定。
- 跑批：qemu+gem5 × vast,tiny 全 13 组 `diffs=0 fatal=0`、reserved **732/732**（183×2 机型×2 引擎）；chipyard Vast `cfx63+reserved`、chipyard Tiny `cfx63+reserved` 均 rc=0、reserved 183/183。
- 逐字节：`cfx63` 两子批拼接后 qemu=gem5=chipyard（Vast、Tiny 各一致）⇒ SRAM `+0x1000` 写入三腿可见；含动态值的组（cfx0/15/32 等）原始字节跨引擎本就不同，判据为逐槽断言 `diffs=0`。
- 静态：子批按序拼接的（行,点,槽数）序列 == 单组展开、行 `slot_base` == 前缀和、子批槽数合计 == 父组（`seq_bad=slot_bad=slot_base_bad=0`）。
- 门控：`check-tests-index` 509 条 rc=0、`check-knowledge-refs` rc=0、`check-dirs` rc=0、`check_cfx_coverage` PASS、`compileall tools` rc=0。

**路径迁移**：`tools/integ/cfx3` → `tools/testcases/integ/cfx3`（对齐 Process-09 §4）。
**新发现/坑**：① QEMU/gem5 的 semihosting `SYS_WRITE(handle 1)` 不落 chardev（`SYS_WRITEC` 正常），消息须先物化到 RAM/SRAM 再 `SYS_WRITEC`（已登记 `ISS-m20-190`）；② `set.rd` 只能装 48 位地址空间内常量，文本用 `st.w` 半字写入；③ 用户估算 2540 槽 = 仅 read+write（4/点）；按裁定「readback→2 槽」还需 +384 点×2 = 768 ⇒ 现场 3308；④ 因此每组都需 2 子批（274–358 槽），不止 cfx15/cfx32；⑤ 含动态值的组不能用整段签名字节做跨引擎比对。
**遗留问题**：① mask 位图折叠：**不折叠**（16 个独立 64 位 mask 寄存器，`DADAO-12 §3.1–§3.4`；折叠丢 154 个寄存器覆盖；2 KiB 目标已达成）；② `tests/data/cfx/three-way-report.md` 计数为旧口径快照（已加注记），随下一次全量三方跑批重生成。
