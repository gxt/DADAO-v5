# m20-testcases-022: PTW 超页/小页缺失路径补齐（cg8 rc4 bit1–3/5–7）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无（spec/契约 0.8.1 已定版；`m16-testcases-010` 的 14 条 arch-ptw 载体已就绪）
**可并行分片**：否（同改 `tests/arch/ptw/expected.yaml`、`rtl-coverage.yaml`、`ptw_carrier_tlb.py`、
`ptw_sig.S` 与 `tests/arch.yaml`；与 `m20-testcases-023` 共享写者，串行）
**预估**：4–6 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

`cfx_ptw cg8 rc4` 是 16 位 one-hot 故障细节位图（`contract-see §6.1.1` = `spec/DADAO-12 §4.5`）。
现有 14 条 arch-ptw 只覆盖普通页（64 KiB）路径的 `MISSDGP/MISSIGP`（010）与权限位（011 的
`NUPERM/NSPERM/NHPERM/NRPERM/NWPERM/NXPERM`）。**超页（512 MiB）与「小页缺失」路径整条未测**，
对应 6 个细节位空缺。用户 2026-11-29 重点「PTW 能测尽测」。

## 逐位盘点（判据派生自 spec，禁按 RTL 实测反推）

| 位 | 名称 | 触发条件 | 现状 |
|---|---|---|---|
| bit0 | MISSIGP | 取指 L1/L2 P=0（普通页缺失） | 010 已测 |
| bit1 | MISSISP | 取指 L1 P=0 且 SP=1（超页缺失） | **缺** |
| bit2 | MISSIGPF | 取指 L2 P=1 且 GPF 位=0 | **缺** |
| bit3 | MISSISPF | 取指 L1 P=1 SP=1 且 SPF 位=0 | **缺** |
| bit4 | MISSDGP | 数据 L1/L2 P=0 | 010 已测 |
| bit5 | MISSDSP | 数据 L1 P=0 且 SP=1 | **缺** |
| bit6 | MISSDGPF | 数据 L2 P=1 且 GPF 位=0 | **缺** |
| bit7 | MISSDSPF | 数据 L1 P=1 SP=1 且 SPF 位=0 | **缺** |
| bit8–14 | NU/NS/NH/NR/NW/NXPERM | 权限（J 不测，用户裁定） | 011 已测 |
| bit15 | PTWACCERR | PTE 访问/回写失败 | DIV-04 不做用例（moot） |

判据来源：`spec/DADAO-12 §2.2.1（超页）/§2.2.2（普通页）/§2.2.6（优先级）/§4.5（位表）`、
`contract-see §6.1.1`、`contract-tlb §11 ⑨b`。页大小 = 64 KiB 普通页 / 512 MiB 超页（**不是 4 KiB**，
反套用清单）；超页内 64 MiB 小页、普通页内 8 KiB 小页。

## 目标

新增 6 个数据/取指 check（对应 bit1–3/5–7），每个 check 断言 `excp_cause_id == PTWFAULT(1<<15)` +
`cg8 rc4` 恰好该位 one-hot、`cause_info == 访问 VA`、`CFXMEM/CFXPERM == 0`：

- 数据：超页缺失（`MISSDSP`）、超页小页缺失（`MISSDSPF`，`VA[28:26]` 选 SPF 位）、普通页小页缺失（`MISSDGPF`，`VA[15:13]` 选 GPF 位）。
- 取指：同三类的 `I` 前缀位（`MISSISP`/`MISSISPF`/`MISSIGPF`），从相应缺失页取指。

几何（超页表）在 `tests/arch/ptw/gen_ptw_*_tables.py` 增补，按 `spec §2.2.3/§2.2.4` PTE 位域派生；
新增 case 登记到 `expected.yaml`（`subcause` = 位符号名、`source` 引用）、`rtl-coverage.yaml`
（`signature` 或 `guest`，与 `ptw_sig.S --defsym PTW_CASE` 对齐）、`tests/arch.yaml`（`arch-ptw-*`）。
取指侧若 RTL 无等价观测面，登记 `gap` + `reason`/`close_when`，不得冒充通过。

## 约束

独立 worktree（分支 = `m20-testcases-022`）；不提交 git；不改 `spec/`/`.tao/contracts/`/引擎源码；
不改 `tests/arch.yaml` 之外的门控/Makefile；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、
无运行期路径；还原一律 `cp`+md5；术语 bank = 寄存器组。

## 验收

1. 新增 case 的期望值**现场派生**（从 spec/契约解析位号与 PTE 几何，不写魔数），并可由
   `--selfcheck`/`--self-test` 双向核对；每条断言有可达 FAIL。
2. `run.sh`：三平台（QEMU/gem5 逐槽 + RTL 承载）跑新增 case 全绿；注入反例（把某 check 的
   `subcause` 改错位）⇒ FAIL，`cp`+md5 还原回绿。
3. `check-ptw-rtl`（`--selfcheck`）与 `tests/arch.yaml` 的 14+新条双向核对 rc=0；`check-tests-index` rc=0。
4. 完成区给「新增 6 位 → 对应 case id / 每平台 rc / 位表总覆盖状态」。

## 完成区

**测试结果**：QEMU hmon 全件 33/33 checks（20 case，含新增 6 条）PASS；新增 6 条逐条 `run_arch --platforms qemu,gem5,chipyard` 各 3/3 PASS；RTL 侧 `PTW_CASE=16..21` 逐条 PASS（`guest` 断言）。smon/umon 未计入通过：该跑法在**基线**即红（`arch-ptw-001` 在 master 同样 TIMEOUT，见遗留）。
**修改文件**：`tests/arch/ptw/ptw_geometry.py`（新）、`ptw_carrier_tlb.py`、`expected.yaml`、`gen_ptw_sig_tables.py`、`ptw_sig.S`、`ptw_sig.lds`、`check_ptw_rtl.py`、`README.md`、`rtl-coverage.yaml`、`tests/arch.yaml`、`tests/arch/modes.yaml`
**验收结果**（运行期证据目录 `run.sh`：30 项全 PASS，rc=0）：
- 位 → case：bit1 `MISSISP`=019、bit2 `MISSIGPF`=021、bit3 `MISSISPF`=020、bit5 `MISSDSP`=016、bit6 `MISSDGPF`=018、bit7 `MISSDSPF`=017；bit0/4=010，bit8–14=011，bit9/15 moot。`§2.2.6` 缺失类 **8/8** 覆盖（计数现场从 spec 派生）。
- 门控 rc：`ptw_geometry --selfcheck` 0；`ptw_carrier --selfcheck` 0（8/8）；`check_ptw_rtl --selfcheck` 0（20 条 = gap1/guest15/signature4）；`check-tests-index` 0（509 条）；`run_arch --self-test` 0；`check-knowledge-refs` 0；`make check-arch-smoke` 0（carrier 段 33/33）。
- 注入：`super_frag/data` 期望位改 `page_frag` ⇒ 017 rc=1；`super_miss/fetch` 改 `page_miss` ⇒ 019 rc=1；`expected.yaml` 的 `subcause` 改错 ⇒ selfcheck rc=1。三次 `cp`+md5 还原后均回绿（md5 逐次对账）。
**新发现/坑**：
- `gen_ptw_sig_tables.emit_inc` 仍发射 0.8.1 已删的 `DGPTRAP/IGPTRAP/NONPTW` ⇒ cfx4 的 chipyard 腿在**基线**即 rc=2；`ptw_sig.S` 的 010/011 期望也是旧位图。本件按 `PTWFAULT` + `cg8 rc4` 重写并实测转绿。
- `ptw_sig.lds` 的 `e_entry=0xffffff002000` 与当前 loader 的固定应用入口 `0xffffff010100` 不符 ⇒ 任何 RTL 用例 rc=1。同上：其余 `tests/arch` RTL 载体的 `.lds` 仍是旧值（`arch-cache-001` chipyard 实测同一错误）。
- 超页用例取 L1[1] 与片段号 1（SPF/GPF bit9）：片段 0 会让「按 VA 选位」退化成常量位。
**遗留问题**：① `tests/arch/ptw` smon/umon 全件挂死（基线红，与 `arch-umon-012/013` 同类）；② 除 ptw 外的 `tests/arch/*.lds` 未迁 `0xffffff010100`（arch chipyard 腿整体基线红）；③ `tests/arch/vast-arch-inventory.md` 的 cfx4 段仍是 0.8.0 高位位图/15 条口径（本件前已漂移，不在本件文件范围）。①②③ 均建议由主会话登记 issue。

## 审阅记录

### 第 1 轮 engineer 自审

逐行审查载体/生成器/汇编/清单与证据脚本；判决：所有 finding 已处置，可交验收。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `gen_ptw_sig_tables.emit_inc` 发 `CAUSE_DGPTRAP` 等已删名 ⇒ `KeyError`，cfx4 chipyard 腿 rc=2 | ✅已修 | 改发 `PTW_<细节名>` + `CAUSE_PTWFAULT`，旧名不发射 | `check_ptw_rtl --only arch-ptw-010` PASS（rc=0） |
| `ptw_sig.S` 010/011 期望仍是旧位图（cause=位图位） | ✅已修 | cause 断言 `PTWFAULT`，新增 `READ_DETAIL` 读 `cg8 rc4` 并断言 one-hot | 010/011 RTL PASS；QEMU 33/33 |
| `ptw_sig.lds` `e_entry` 与 loader 固定应用入口不符 ⇒ 全 RTL rc=1 | ✅已修 | `. = 0xffffff002000` → `0xffffff010100` | `--only arch-ptw-010` PASS（前为 `[WumingLoadMem] ERROR`） |
| `gen --selfcheck` 把别的 scope 的差异计入 ⇒ 误红 | ✅已修 | 只统计 `arch-ptw-*` 的逐槽登记 | `gen --selfcheck` PASS |
| `EDIT_L1` 用的 `SS_L1` 未随表发射 ⇒ 汇编失败 | ✅已修 | 生成器补 `.equ SS_L1` | 016/017/019/020 RTL PASS |
| 载体 selfcheck 写死「14 case」 | ✅已修 | 改为与 `expected.yaml` 登记数对齐（现场计数） | `--selfcheck` PASS（20 case × 3 模式） |
| 几何解析器自身 4 处域混淆/off-by-one（PTE 字段 vs VA 选择子、排序、2^width vs 片段数） | ✅已修 | 逐处改正并加自洽断言（选择子基准=字段低位、L1 宽=项数、片段数=字段宽） | `ptw_geometry --selfcheck` PASS |
| smon/umon 全件挂死是否本件引入 | ❌不修（非本件） | 未改 env/模式路径 | master 工作树同命令 `arch-ptw-001` 同样 TIMEOUT |
| 其余 scope RTL 载体 `.lds` 仍旧 `e_entry` | ⏸延后 | 仅改本目录 `ptw_sig.lds`（任务边界） | `arch-cache-001` chipyard 实测同一 loader 错误 |

### 第 1 轮 reviewer 验收（2026-11-29 18:29）

**重跑记录**（全部取自我自己的终端输出；退出码用 `; echo $?` 取被检命令本身，不取管道码）：

- 仓库根执行运行期证据目录内的 `run.sh` ⇒ 30 项全 `PASS`，末行 `m20-testcases-022 evidence: PASS（0 项失败）`，退出码 0；与完成区逐行一致（含 6×`threeway … 3/3`、3×注入 `rc=1`→还原→`rc=0`）。
- `python3 tools/testcases/check_tests_index.py` ⇒ `结果: PASS（509 条；ID 唯一 / file 存在 / 字段·平台·level 合法 / scope 合法）`，rc=0（与完成区 509 一致）。
- `python3 tests/arch/run_arch.py --self-test` ⇒ `self-test: PASS`，rc=0；明细 `tests/arch/ptw/expected.yaml（20 case，签名槽 11）`。
- `make check-knowledge-refs` ⇒ 判定 `结果: PASS`，rc=0（明细：悬空 0）；`make check-arch-smoke` ⇒ rc=0，末段 `33/33 checks passed`。
- `python3 tests/arch/ptw/check_ptw_rtl.py --selfcheck` ⇒ `覆盖清单: 20 条 = gap=1, guest=15, signature=4`，rc=0；直跑 `--only arch-ptw-018 --mode hmon` ⇒ `PASS rtl arch-ptw-018 rc=0 slots=None`，rc=0。
- **独立注入**（选 `run.sh` 未覆盖的 018）：载体期望位 `page_frag/data` → `page_miss/data` ⇒ `FAIL arch-ptw-018/data_page_frag_miss  rc=assertion 3: cfx_ptw cg8 rc4 == MISSDGP alone`、rc=1；`cp` 还原后 md5 `622c423f75e4ca6923cc9f6f391a7e96` 与注入前相等 ⇒ `PASS … 1/1 checks passed`、rc=0。
- **遗留②抽查**：`run_arch.py --cfx 5 --case arch-cache-001 --platforms chipyard` ⇒ rc=1，驱动日志 `[WumingLoadMem] ERROR: ELF e_entry 0xffffff002000 is not the fixed Tiny entry 0xffffff010100`；该 `.lds` 本件未改（前后快照均无 cache 段）⇒ 非本件引入，engineer 结论成立。

**期望值派生**（不采信 engineer 推导，我读 spec 原文重推）：`§2.2.6` 第 5 级 +「取指用 `I`、数据用 `D` 前缀」⇒ 数据位 = `MISSDGPF`、取指位 = `MISSIGPF`；`§4.5` 与契约 `§6.1.1` 逐位一致 ⇒ **bit6 / bit2**；`§2.2.4` `bit = 8 + VA[15:13]`，取 VA=0x2000 ⇒ 选 **bit9**、`GPF=0xFD`、L2 index=0、`P=1`/`SP=0`。用例 018/021 的期望与我推的完全一致（`cause=PTWFAULT=1<<15`、`cg8 rc4=1<<6` / `1<<2`、`cause_info=0x2000`；数据侧 fault 计数=1，取指侧不落故障即 `the fetch must fault`）。`ptw_geometry.py` 是正则解析 spec 正文、解析不到即 `SystemExit`（fail-closed），非写死常量。

**两处顺带修的核验**：① `emit_inc` 改发 `CAUSE_PTWFAULT`+`PTW_*` 后，010 的 `MISSDGP/MISSIGP` + `cause_info=访存 VA`、011 的 `NWPERM/NRPERM/NXPERM/NHPERM` 与 `§4.5`/`§2.2.5` 逐位一致；旧 `DGPTRAP/IGPTRAP/NONPTW` 已是 0.8.1 死名（不改则汇编即失败），不存在「改错造成假绿」。② `ptw_sig.lds` 入口 `0xffffff010100` = `WumingVastAddressMap.appEntry` = `WumingVastConfig.loadMemEntry`，与 `+loadmem` 的 `e_entry` 强校验一致；`ptw_sig.S` 无 `ENTRY` 绝对引用，页表段仍按 `p_paddr` 预置 ⇒ 迁移与装载方式一致。

**约束核验**：独立 worktree、未提交 git ✓；未动 `spec/`、`.tao/contracts/`、引擎源码、RTL 补丁、`Makefile` 与门控 ✓；还原全程 `cp`+md5，验收前后 `git status -uall` 逐行相同、24 个目标文件 md5 全部 `OK` ✓；完成区 14 行、无运行期路径 ✓。范围比派单清单多 `tests/arch/modes.yaml` —— `check_ptw_rtl`/`run_arch` 对它 fail-closed 双向校验，是新增 case 的必需配套，已列完成区「修改文件」。

**发现（均为文档级，不阻断，交 architect 收尾一并改）**：① 数字笔误 —— `README.md` 首段「15 条 + 6 条 = 20 条」自相矛盾（实为 14+6=20），`rtl-coverage.yaml`/`check_ptw_rtl.py` 头注释把原有「14 条」改成了「15 条」；② `ptw_sig.S` 的 010/011 块头注释仍是旧口径（`DGPTRAP`/「CFXPERM 子原因」），README 表行仍写 `--defsym PTW_CASE=1..13`；③ `run.sh` 的 `inject-*-applied` 用「对已脏文件 `git diff` 非空」判注入生效，该断言恒真 —— 不构成假绿（空注入仍会被 `inject-*-red` 判红，我已用独立注入佐证），建议改成锚点唯一性断言；④ `check-arch-smoke` 的 echo 硬编码「15 cases」（本件前即如此，且任务书禁改 Makefile）。

**判决：Accepted** —— 上述全部命令在**我自己的重跑**下通过；两条抽查用例的期望值经我独立从 spec 重推一致；注入→红→`cp`+md5→回绿真实；约束无违反。发现①–④按文档级记一条 finding 交 architect 收尾，不另开一轮。

### architect 收尾（2026-11-29）

按 reviewer finding ①② 只改注释/文档（不动判据/期望字段/用例代码）：

- **①「15 条」→「14 条」**：`README.md` 首段、`rtl-coverage.yaml`、`check_ptw_rtl.py` 头注释；另修 `ptw_sig.S` 头注释同类笔误（原「14 条」被误改成「15 条」）。`m16-testcases-010` 的 14 条 + `m20-testcases-022` 的 6 条 = 20 条（总计不变）。
- **②旧口径 → `PTWFAULT` + `cg8 rc4`**：`ptw_sig.S` 010/011 块头注释（`DGPTRAP/IGPTRAP`→`MISSDGP/MISSIGP`、「CFXPERM 子原因」→`NWPERM/NRPERM/NXPERM/NHPERM`）；`README.md` 表行 `PTW_CASE=1..13`→`1..13 与 16..21`。另修 `rtl-coverage.yaml` 010 note 同口径（`DGPTRAP/IGPTRAP`→`PTWFAULT + MISSDGP/MISSIGP`），避免与已改文件不一致。

文件集对账：12 文件 = 完成区「修改文件」11 文件 + 任务书本身，无漏提/多提/越界。
档位：reviewer Accepted ⇒ 正常提交（无 WIP 前缀），提交号见 `git log`。

