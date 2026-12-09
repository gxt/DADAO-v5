# m20-testcases-073: inst 用例「同源寄存器」覆盖检测器（先建检测，不改用例）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否
**预估**：1.5–2 h
**档位**：小改
**状态**：待验收
**执行环境**：本地

## 背景（用户 2026-12-09 复核）

`tests/inst` 里很多**带两个源寄存器**的指令缺少「两个源寄存器相同」的用例（如 `add.so rd5, rd6, rd7, rd7`）。现有覆盖里，同源（c==d）只有零星几个，无法系统判断缺口有多大。

本任务只建**检测与清单**，不改任何 `.S`；后续按清单分片补用例（另立任务）。

## 范围

1. 新增 `tools/testcases/check_inst_same_source.py`：
   - 解析 `.macro` 定义（`tests/inst/macros/inst_test.inc` + `tests/inst/*/*.inc`），识别「两个（或以上）寄存器值源」的参数位置；
   - 已知宏的参数约定（须在工具里显式声明，并对未登记宏 fail-closed 报错）：
     - `TEST_AR_ORRR`/`TEST_AR_BBD`/`TEST_AR_DBB`/`TEST_AR_DUAL`：源 = `c`,`d`
     - `TEST_AR_DIVREM_REL`：源 = `a`,`b`
     - `TEST_AR_CS1`：源 = `tc`,`td`；`TEST_AR_CS2`：源 = `a`,`b`
     - `TEST_BR2`：源 = `a`,`b`；`TEST_FP3`：源 = `a`,`b`；`TEST_FP4`：源 = `a`,`b`,`c`
     - 故障宏（`TEST_FAULT_*`）与只读/装载宏（`__CHECK_*`、`__SET_*`、`set.*`）显式豁免；
   - 扫描每个 `.S` 的调用：判断是否存在**至少一处**两个源寄存器为同一寄存器（且对应数值参数相同）；
   - 输出 TSV：`file<TAB>macro<TAB>both_same<TAB>points`（points 为命中的点号，逗号分隔）；
2. 提供 `--report`（打印汇总：缺同源的文件数/按册/按宏）与 `--check`（有缺口 ⇒ rc=1）；
3. **本任务不把 `--check` 接进 L1**（此时主树必然红），也不改用例；
4. 自测：用临时假 `.S`/`.inc` 覆盖 ①同源命中 ②不同源 ③宏别名（rd0 等）④未登记宏 fail-closed。

## 验收

- 工具 `--report` 输出**真实清单**（运行期证据目录保存 `same-source.tsv` 与按册汇总）；
- 抽样人工核对 ≥5 个文件（2 个判定有同源、3 个判定缺失），与人工阅读一致；
- `--check` 在现状下 rc=1（证明门控可达），在注入「给某缺失文件补一条同源」后该文件转绿；
- 自测 rc=0；不改 `.S`、`spec/`、契约、版本号；主工作树 0 行；不提交 git。

## 约束

不改 `tests/inst/**/*.S`；只新增工具 + 任务书；日志 `<任务ID>-<purpose>.log`；禁 `pkill -f`。

## 完成区

**测试结果**：工具自测 `--selfcheck` rc=0（8 项：同源命中/不同源/rd0 同源/同寄存器异值/值源同值/未登记 fail-closed/家族豁免/非源宏不进清单）；`--report` rc=0；`--check` 现状 rc=1（30 缺口）。运行期证据目录内的 `run.sh` 30 项全 PASS。

**修改文件**：
- `tools/testcases/check_inst_same_source.py`（新增）
- `.tao/tasks/testcases/m20-testcases-073-同源寄存器覆盖检测器.md`（状态 + 本区）

**验收结果**：
- `--report`：275 个 `.S`；源宏调用文件 111；有同源 83 文件 / 缺同源 28 文件；(file,macro) 组 113，有同源 83，缺口 30；TSV 113 行。
- 按册缺口：02-reg-copy 8、04-arith-logic-octa 4、05-arith-addr 2、07-floating-point 12、10-arith-logic-byte 4。
- 人工抽核（3 有 / 3 缺）：`add.st_orrr_rd.S` p15（rd11/rd11）、`cmp.uo_orrr_dbb.S` p12（rb63/rb63）、`ftqcmp_orrr_rf.S` p18（rf6/rf6）判定有；`cs.eq_rrrr_rd.S`（TEST_CS2 全部 a≠b）、`rol.o_orrr_rd.S`（TEST_AR_ORRR 全部 c≠d）、`fomax_orrr_rf.S`（TEST_FP3 仅 dst==a/b，非 a==b）判定缺。
- 注入：给 `rol.o_orrr_rd.S` 补点 90 同源 ⇒ 该组 both_same 0→1、缺口 30→29；真实 `tests/inst` md5 不变。
- 未接 L1（未改 Makefile）；`tests/inst` 0 改动；主工作树 0 行；未提交 git。

**新发现/坑**：
1. 任务书的 `TEST_AR_CS1/CS2` 实际宏名为 `TEST_CS1/CS2`（另有 `TEST_CS1_RF`），已按实际名登记。
2. `TEST_AR_DIVREM_REL` 的 `a,b` 是立即数值（宏内固定 rd10/rd11），不是寄存器参数；按任务口径登记为「同值」判据，但与「同源寄存器」不同，后续补用例前需裁定。
3. `TEST_AR_BBD`（rb/rd）、`TEST_FPSCLB`（rf/rd）两源跨 bank，按寄存器全名永远不可能同源；当前按任务书登记并报缺口，后续需裁定「同寄存器号」或豁免。
4. `TEST_BR2` 按「寄存器同且值同」口径的现有同源仅 rd0/rd0（br.eq/br.ne 各 1 文件）；另有 rd5/rd5 但两值不同（点 8/9），按任务口径不计同源。
5. 任务书「至少包括」另纳入 `TEST_FPCMP`/`TEST_FPSGN`/`TEST_FPSCLB` 三个双源宏（FPCMP/FPSGN 现有用例均有同源，FPSCLB 无）。

**遗留问题**：无（本任务只建检测与清单，不改 `.S`；缺口修补另立任务）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 未登记宏 `TEST_FAULT`（无下划线）未被 `TEST_FAULT_` 前缀覆盖 | ✅已修 | `is_exempt_family` 增基名判定 | 全树 `--report` rc=0（此前 rc=2） |
| F2 `collect_macro_defs` 返回注解与实现不符 | ✅已修 | 注解改 `tuple[...]` | `py_compile` 通过 |
| F3 `_stats` 内存在空转分支 | ✅已修 | 删除死循环 | `--report` 数字不变 |
| F4 列 0 / `;` 多语句的源宏调用是否漏扫 | ✅已验 | 临时夹具跑列 0 + 同线两条调用 | 3 调用、点号 1,3 均命中 |
| F5 同源判据是否要求数值相等 | ✅已验 | 自测 ③ 同寄存器异值 | `both_same=0` |
| F6 注入是否真实改动副本 | ✅已验 | 注入前后 md5 对账 | md5 不同、目标组转绿 |
| F7 主工作树 / `.S` 是否 0 改动 | ✅已验 | `run.sh` C7 | 0 / 0 |
| F8 抽核 3 有 3 缺是否与工具一致 | ✅已验 | `run.sh` C4 + 人工读源行 | 6/6 PASS |
| F9 按册「文件数」误把无源宏调用的 `.S` 计入 | ✅已修 | 改为「有源宏调用文件」并改表头 | 各册文件数之和 = 111 |

### 第 1 轮 reviewer 验收（2026-12-09 19:39 起，全部本人重跑）

**重跑记录**：`--selfcheck` rc=0（8 项 PASS），变异注入（`hit=False`、关 fail-closed）各 rc=1 ⇒ 非恒真；`--report` rc=0、`--check` rc=1（`[GAP]` 30 行）；TSV 两次 md5 相同，`awk` 独立重算 rows=113 / files=111 / 有同源 83 / 缺 28 / 缺口 30、按册 8+4+2+12+4=30，与完成区逐项一致。
**口径**：14 个源宏参数名与 `.macro` 实际定义逐个核对一致（位置由 `params.index` 现场推导，非写死列号）；全树 159 个宏定义 0 未登记；我独立注入未登记宏 rc=2、注入签名漂移（`cval→cvalx`）rc=2；`TEST_FAULT_*`/`__CHECK_*`/`__SET_*` 家族与 159 宏显式登记，`set.*` 无宏定义故不入扫描。
**抽样**（自选 8 个人工读源）：有同源 `and.o_orrr_rd.S` p7/p14、`br.eq_rrii_rd.S` p5、`add.st_orrr_rd.S` p15、`cmp.uo_orrr_dbb.S` p12、`ftqcmp_orrr_rf.S` p18；缺失 `cs.eq_rrrr_rd.S`（11 处 a≠b，含 pt1/6/8 值同寄存器异）、`rem.sb_orrr_rd.S`（12 处 c≠d）、`fomax_orrr_rf.S`（21 处 a≠b，仅 dst==a/b）—— 8/8 与工具一致。
**注入**：真树 `rem.sb_orrr_rd.S` 补点 90 同源 ⇒ 缺口 30→29、该组 `1:90`；`cp`+md5 还原（`6da031d5…` 相等）、全树 `.S` 聚合 md5 回 `a47ab7f0…`、缺口回 30。`run.sh` 重跑 29 PASS / 1 FAIL（`C7 主工作树 0 行` 期望 0 实际 5，5 行全是 `components/gem5/patches/*.patch`，mtime 19:41 他会话写入、与本任务无交集；有据重跑 1 次同结果）；主树执行 `run.sh` rc=2 拒绝。
**约束**：`git diff master -- 'tests/inst/**/*.S'` = 0 行；无 Makefile/spec/契约/版本号改动；分支无 commit；主树无本任务文件（主树任务书仍 HEAD 版）；任务书无运行期路径；未 `pkill`。
**判决：Needs Revision（仅 1 项，其余 6 项核验全过）** —— 特别判断成立：`TEST_AR_DIVREM_REL` 宏体恒把 a/b 装进 rd10/rd11（**永不同源**），工具按「值同」判据把 2 个缺口混进 30；`TEST_AR_BBD`/`TEST_FPSCLB` 4 组跨 bank 同理；且若未来 a==b 会报**假阳性**。docstring 与任务书坑#2/#3 的披露不在**清单**上，`--report`/TSV 未区分两类 ⇒ 按指令判 Needs Revision。**最小改法**：`SOURCE_MACROS` 每项加判据类型（`reg` / `imm`，`imm`=寄存器位为 None，机械可判）+ 跨 bank 宏加 `note` 字段；`--report` 按宏表加「判据」列并追加「缺口按判据：reg N / imm M / note K」一行。**TSV 四列契约、rc 语义、全部计数均不动**（分类只做机械搬运，不替架构师裁定口径）。

### 返工说明（第 1 轮 reviewer Needs Revision，1 项）

**问题**：检测器把「两个源寄存器相同」与「两个源数值相同」混为一类；`TEST_AR_DIVREM_REL`（宏体恒装 rd10/rd11）按 a==b 判同源会假阳性，`TEST_AR_BBD`/`TEST_FPSCLB`（跨 bank）4 组混进 reg 缺口。
**处置**：`SOURCE_MACROS` 每项加 `kind`（`reg`/`imm`）与跨 bank `note`；`imm` 宏即使值同也不判同源；`--report` 按宏表加「判据」列并追加「缺口按判据：reg N / imm M / note K」；`--selfcheck` 覆盖 reg/imm/note 三类（含 imm a==b 不计 reg 缺口）。TSV 四列、rc 语义、全部计数不变（仍 113 组 / 30 缺口）。
**复验**：`--report` 分类 reg 24 / imm 2 / note 4；`--check` rc=1；`--selfcheck` rc=0（13 项）；证据 `run.sh` 30 项 PASS（C7 改为只判本任务路径，主树他会话 5 个 gem5 patch 改动以 INFO 披露、不计入判据）。

### 第 1 轮 reviewer 复核（2026-12-09 19:59–20:04，二次复核，全部本人重跑）

**重跑**：`--selfcheck` rc=0 **13/13 PASS**；`--report` rc=0 → 113 组 / 83 同源 / 30 缺口 + `缺口按判据：reg 24 / imm 2 / note 4`；`--check` rc=1（`[GAP]` 30 行）；`run.sh` **30/30 PASS，rc=0**。
**独立重算**（`awk` + **我手写**的宏名单，不取工具 `criterion_of`）：`reg=24 imm=2 note=4 sum=30`；逐行缺口 `BBD 2 + FPSCLB 2 = note 4`、`DIVREM_REL 2 = imm 2`、其余 24 = `reg`，与 report 分类行、按宏表「判据」列三方一致；**TSV 与第 1 轮逐字节相同**（四列、113 组、30/83 全未变）。
**构造验证（不采信自测）**：临时树注入 `TEST_AR_DIVREM_REL …0x1234, 0x1234…`（a==b）⇒ 该组 `both_same=0`、仍归 `imm`（imm 仍 2，未进 reg）；注入 `TEST_AR_BBD …rb5, rb5…`（跨 bank 同名同值）⇒ 判同源、`note` 4→3 而 `reg` 仍 24（note 缺口未冒充 reg）。观察：note 类仍按 reg 判据判 hit（与 imm「永不计同源」不对称），但同名跨 bank 用例实际不可汇编，现状无影响。
**分类与签名**：14 宏 `sources` 与 `.macro` 实际定义逐个一致（`validate_registry` 绿、report rc=0）；`gap_by_criterion` 由 `gaps` 现场派生，非写死。
**范围**：`git diff HEAD` 仅任务书、untracked 仅工具；`.S` 聚合 md5 `a47ab7f0…` 未变；worktree 无新增文件；主树**无本任务文件**（全局行数三次观测 5→0→1，全为他会话的 `components/gem5/*`、`m22-fpga-001` 改动，与本任务零交集；指令预期的 6 行未出现，实测 0–1 行均为他会话）。
**finding（文档级，不阻断，architect 收尾改）**：完成区「测试结果」仍写 `--selfcheck`「8 项」（实测 **13 项**）、坑 #2/#3 仍写「同值判据…需裁定 / 后续需裁定」而 `imm`/`note` 分类已落地、验收结果未记分类行；`run.sh` C7 口径变更已在「返工说明」披露（我复核其为判据修正非弱化：`$MY_PATHS` 断言仍可达 FAIL——主树该任务书存在、路径有效，改动即被捕获）。
**判决：Accepted**（5 项复核全过；TSV/rc/计数与第 1 轮完全一致，仅新增分类列与分类行）。
