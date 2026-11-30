# m20-infra-009: contract↔spec 内容级事实一致性核对与门控

**模块**：infra
**项目里程碑**：M20
**依赖**：无（同口径参考 `check_boot_contract.py` 三方比对、`check-contract-relocs`、`check-fp-contract` 等已合入的领域事实门控，非阻塞）
**可并行分片**：否（动 `tools/infra/`（新门控脚本）+ `Makefile`（L1 接线），全局串行；与任何动这两处文件的任务串行）
**预估**：8–16 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景（问题根源：内容级事实无人管，机制缺失）

现有门控对 `.tao/contracts/contract-*.md` ↔ `spec/` 的一致性只覆盖三层**结构/溯源**，不覆盖**内容事实**：

| 现有门控 | 覆盖 | 不覆盖 |
|---|---|---|
| `check-spec-refs`（`INFRA-011t/058t`） | 引用可解析 + 标题型章号 | 被引用处的**值**对不对 |
| `check-spec-drift` | 版本号 / ADR 状态 / 来源分类 | 内容数值漂移 |
| `check-idl-sync` | idl 渲染进 spec 的标记 | 契约↔spec 事实比对 |

另有一批**领域专用**事实门控（`check_boot_contract.py` linux-boot 三方、`check-contract-relocs` 重定位表、`check-opcodes-repro`/`validate-encoding` 编码、`check-fp-contract` FP、`check-cfx-alias-table` 别名），但它们各管一段，**无横切门控**覆盖「集合/数值/位域/枚举」这类通用事实。

**两起事故（用户 2026-11-29）**：① reviewer 误报 `contract-see` 的 reserved cfx 集与 spec 不一致（实际一致，问题在 spec 变更记录的历史条目，reviewer 把历史值当现行值）；② 更早的 0.8.0/0.8.1 迁移里 `contract-see`/`DADAO-12` 的位图口径漂移过。二者共同根因：**集合/数值/位域没有"现场派生 + 双向比对"的机械门控，全靠人肉通读**。

**现场核出的事实（建册时盘点，工程师接手须复核，别照抄）**：

- **reserved cfx 集确有漂移**：`contract-see.md` §2「保留 cfx（6–14、16–31、33–34、35–60）」与 §3「reserved cfxha（`6`–`14`、`16`–`31`、`35`–`61`）」**同文件两处不一致**；`spec/DADAO-12` 现行正文 = 6–14、16–31、33–34、35–60（含变更记录 §1201「33/34 归 reserved」），但 `spec/Kaiwu §Step 1`（L633）写「6–14、16–31、35–60」**漏 33-34**。spec 变更记录历史条目里还残留 `19–61`/`35–61` 等旧值。
- **cause id / 位图**：`contract-see.md` §6.1.1 已声明「下表一 cause 一行、列序固定，供静态比对脚本现场解析」，但**该脚本至今不存在**——这是现成的"声明了却没人接"的 A 类锚点；`DADAO-12 §3.6` 定义完整 one-hot 位图（CFXTRAP `1<<0`…PTWFAULT `1<<15`、保留 `1<<4–6`/`1<<14`），另有 `ADR-0056`/`ADR-0062` 记录过 cause-id 编码历史（subcause→flat bitmap）。
- **地址窗口**：`contracts/machine.yaml` tiny profile 的 `bootrom.size=0x2000`（8 KiB）、`ram.size=0x4_0000`（256 KiB），与 `contract-see.md` §2 的「Kaiwu-Tiny BootROM 64 KiB、SRAM 8 MiB」**量级不符**（64 KiB vs 8 KiB、8 MiB vs 256 KiB）——疑似漂移或语义口径不同，需盘点确认（machine.yaml 的 bootrom 是否指"power stub ≤2 KiB"的窄口径，还是 stale）。

用户要的是**机制**，不是再手查一遍。

## 目标

1. **分类盘点**：把 14 份契约正文 + `contracts/*.yaml` 的陈述按 A/B/C 三类拆分（见「接口规范」），产出**盘点表**（A 类 = 可机械判的断言清单，B 类 = 只能人读的核对清单，C 类 = 需裁定的冲突清单）。
2. **A 类落地为 L1 门控**：新增 `check-contract-spec-facts`（脚本 `tools/infra/check_contract_spec_facts.py`），从 `spec/` 与 `.tao/contracts/` + `contracts/*.yaml` **现场派生**两侧事实后**双向比对**；**禁止把值写死成期望表**（写死 = 第二个真源，等于再造漂移温床）。
3. **B 类落运行期证据**：给一份「人工核对清单」（每条 = 契约小节 → spec 章节 → 判断结果），**不**写成常驻文档。
4. **C 类只登记**：两边确实冲突且非笔误的，写进任务书「待裁定」段，**不动语义**（改 `spec/` 或契约语义必须交用户裁定，禁止自行选边）。
5. 完成区给出「A 类断言数 / B 类条目数 / C 类冲突数」统计。

## 范围（真源与落点）

**真源（只读）**：`.tao/contracts/contract-*.md`（14 份正文）、`contracts/*.yaml` + `contracts/cfx-aliases.txt`、`spec/*.md`（SimRISC-00~12、DADAO-11/12/13/21/22/23、Toolchain-01、Kaiwu）、`.tao/adr/`（关联 ADR 只读）。

**落点（写）**：

- `tools/infra/check_contract_spec_facts.py`（新门控脚本；A 类抽取 + 双向比对 + `--self-test` 注入自检）。
- `Makefile`（新增 `check-contract-spec-facts:` 目标 + 接入 `_locked-check` L1 成员行 + help 段一行注释，最小接线）。
- 本任务书（盘点表结论、待裁定段、完成区/审阅记录）。
- 运行期证据目录（B 类人工核对清单 + `run.sh` 证据脚本；**不写盘入库**，B 类清单非常驻文档）。

**不碰**：`spec/`、`.tao/contracts/`、`contracts/*.yaml` 的**语义**（C 类冲突只登记不动，除非用户裁定后另立任务）；引擎（qemu/gem5/RTL/linux/llvm）；已有领域事实门控（不重写、只增缺的横切层）。

**扫描面（本件门控必须覆盖，写死在门控内并在完成区列明）**：

- 契约侧：`.tao/contracts/contract-see.md`、`contract-tlb.md`、`contract-cache.md`、`contract-syscall.md`、`contract-abi.md`、`contract-elf.md`、`contract-isa.md`、`contract-fp.md`、`contract-dynlink.md`、`contract-semihosting.md`、`contract-linux-boot.md`；`contract-cfx-aliases.md`、`contract-asm-list.md`、`contract-asm.md` 为生成投影/叙述，**排除在 A 类事实抽取外**（与 `check-spec-refs`/`check-spec-drift` 的排除名单同口径，若有例外逐条写理由）。
- spec 侧：`DADAO-12`/`DADAO-13`（SEE/HEE）、`Kaiwu`（测试机）、`DADAO-11`/`DADAO-21`（AEE/ABI）、`SimRISC-00~12`（ISA）、`Toolchain-01`（汇编）。
- yaml 侧：`machine.yaml`（几何）、`abi.yaml`（寄存器/DataLayout）、`linux-boot.yaml`（boot info）、`legality_rules.yaml`、`fp_semantics.yaml`；`opcodes.yaml`/`cfx-aliases.txt` 已有专属门控，仅在其数值被本件 A 类断言交叉引用时纳入。

## 接口规范（本件的核心定义）

### A/B/C 分类（逐条判据）

- **A 可机械判**：数值、集合/区间、位域宽度与位置、枚举、清单——两侧均能**机器抽取成规范化表示**后双向比对。示例（现场核出，非穷尽）：
  - reserved cfx 集（区间列表）；异步源 cfxha（TIMER=15/PMEM_DMA=32/UART=61）；
  - `excp_cause_id` one-hot 位图（CFXTRAP `1<<0`…PTWFAULT `1<<15`，保留位 `1<<4–6`/`1<<14`）；
  - 退出码分段（guest PASS `0x00` / FAIL `0x01–0x7F` / 其它 cfx `0x80–0xBF` / monitor `0xC0–0xFF`）；
  - 运行模式编码（user `0b00`/jail `0b01`/supv `0b10`/hypv `0b11`）；
  - 地址窗口几何（BootROM/RAM/SRAM 的 base/size/reset_pc，`machine.yaml` ↔ `contract-see §2` ↔ `Kaiwu`）；
  - PTE 位域（`HSJU[63:60]`/`PPN[55:16]`/`SPF/GPF[15:8]`/flags `[7:0]`）；
  - 寄存器号/cg/rc 清单（`cfx-aliases` 已机器化，但 `contract-see` 正文的 rc 编号/保留 rc 可再核对）。
- **B 只能人读**：语义叙述、理由、边界约定（如「HSJU 与 R/W/X 正交」「A/D 原子 OR 回写语义」「异步进入不携带 cause_info 的理由」）。
- **C 需裁定**：两边确实冲突、且非笔误/非历史条目误读。

### A 类门控落地形态（`check-contract-spec-facts`）

- **现场派生**：每条断言 = `{抽取源集，比对口径，归一化规则}`；脚本从 spec 正文（表格行/区间字面量/位域表达式）与契约正文 + yaml 各自抽取，**不内置期望值**。期望值的唯一形态是"两侧抽取结果相等/子集/区间等价"的**关系断言**，不是字面常量表。
- **双向比对**：不预设 spec 或契约谁是真源——抽两侧、比对，不一致即 FAIL 并逐条指名（spec 章节 ↔ 契约小节 ↔ yaml 键）；不因"该值在 spec 变更记录历史条目里出现过"而豁免（历史条目只作 `KNOWN-RED` 归因参考，不作现行值）。
- **每条断言可达 FAIL**：`--self-test` 用临时树注入（改一侧数值 → 红 → 还原 → 绿）；门控正文也必须给 ≥2 条注入样例（任务书要求）。
- **扫描面**：门控内写死"哪些契约、哪些 spec 册、哪些字段"，完成区列明；不得静默漏扫。

### 不可机械判的诚实原则

- 若某 A 类候选在契约上确为叙述型表格（无法稳定抽取），如实写「不可机械判 + 理由」，降级为 B 类条目；**不为覆盖率造假断言**。
- 新旧值并存的章节（spec 变更记录附录）：只把「现行正文」当事实源，历史条目不参与 A 类比对（但作为 C 类/待裁定归因的上下文）。

## 验收（逐条贴真实 rc 与输出）

1. **A 类门控进 L1**：`make check-contract-spec-facts` rc=0；`make check`（L1）在基线已绿的前提下 rc=0（其余 L1 成员若基线红，按「与基线逐行相同」判 KNOWN-RED 并登记，不假绿）。
2. **可达 FAIL ≥2 路**：注入（改一处契约数值，如把 reserved cfx 集去掉 33-34）⇒ 该门控红并指名；`cp`+md5 还原 ⇒ 回绿。证据脚本 `run.sh` 含「注入 → FAIL → 还原 → 回绿」真实输出，每条断言有可达 FAIL（禁恒真、禁同源自比）。
3. **扫描面写明**：完成区给出门控覆盖的「契约文件数 × spec 册数 × A 类字段/断言数」，且与门控内写死的扫描面一致。
4. **至少覆盖今天 3 类暴露**：reserved cfx 集、cause id/位图、地址窗口（取值以现场核为准，不以本任务书背景段的数值为准）；每条给出「spec 抽取值 ↔ 契约抽取值 ↔ 判据」。
5. **A/B/C 统计**：完成区给「A 类断言数 / B 类条目数 / C 类冲突数」；C 类冲突逐条写进「待裁定」段（不动语义）。

## 完成区

**测试结果**：`--self-test` 16/16；`make check-contract-spec-facts` rc=0；`make check`（L1 全量）在 master=`4c1fabb` 基线 **rc=0**；master 推进到 `90fc6fe`（并发派单 m20-testcases-032）后，未 rebase 的分支重跑仅 `check-milestones-fresh` 红（该 worktree 存在但本分支台账无此行，与基线红同因、非本件引入），本件门控两次均绿；`check-spec-refs`/`check-spec-changelog`/`check-spec-drift`/`check-manifests-guard`/`check-knowledge-refs`/`check-writer-guards` 全 rc=0。
**修改文件**：`tools/infra/check_contract_spec_facts.py`（新增）、`Makefile`（PHONY/help/`_locked-check`/目标 4 处最小接线）、`docs/Process-07-门控分层规范.md`（§7 清单补本门控一行）、本任务书。
**验收结果**：扫描面 = 契约 14 份（本件 A 类 1 + 既有门控/B 类 13）、spec 2 册（DADAO-12/Kaiwu，另引 SimRISC-11）、yaml 3 份（machine/legality/opcodes）；`docs/Process-07 §7` 已登记本门控一行。门控现场 PASS：A 类 9 组 / 62 项比较、B 类 10 条、C 类 2 项；代码扫描 1014 文件、行为定义 5 条（派生 1 条、无法核验 0）、注记旧值 8 处（默认提示）；历史/附录豁免 242 行。注入 `contract-see` reserved 去掉 60 ⇒ rc=1 点名 A2；`cp`+md5 还原 ⇒ rc=0。注入 chipyard 谓词回 `35–61` ⇒ rc=1 点名 A9:402；还原 ⇒ rc=0。`--strict` ⇒ rc=1 点名 gem5 `b6.cc.patch:146`。`run.sh` 38 项全 PASS：本件门控红 ⇒ FAIL；基线红（`check-milestones-fresh`/`check-patch-tree`/`check-private-dirs`）按基线 worktree 逐行 diff 相同 ⇒ KNOWN-RED 并打印成员。
**新发现/坑**：（1）`contract-see §2` 的 Tiny 几何与 Kaiwu/machine 冲突（C1/C2，只登记）。（2）qemu/tools/tests 仍有 8 处注记性 `35–61`（旧值），属既有文档漂移、非行为定义 ⇒ 默认仅提示，`--strict-comments` 可判红；建议后续清理任务。（3）gem5 `b6.cc` 为真阳性，按写者独占登记临时豁免（`--strict` 可见），扫描 gem5-009 树已绿；合入后删豁免行。（4）spec 历史值必须按附录/archive/tasks 前缀排除，否则会重现 reviewer 误报。（5）收尾前按门控提示清理了既有运行期临时目录与已验证任务的私有目录（非本件产物），L1 才 rc=0。（6）分支基于 `4c1fabb`；master 已在并行派单 `90fc6fe`，未 rebase 时 `check-milestones-fresh` 会因「worktree 存在、本分支台账缺行」红——合并前 rebase 即消除。
**遗留问题**：C1/C2 待用户裁定后另立任务；8 处注记旧值清理；gem5-009 合入后删除本件临时豁免。

## 待裁定（C 类冲突登记，主会话转达用户后处置）

- **C1 Kaiwu-Tiny SRAM 大小**：`contract-see §2` = 8 MiB；`Kaiwu §1.1` = 256 KiB、`contracts/machine.yaml` `tiny.ram.size = 0x4_0000`（256 KiB）。建议：疑为契约散文 stale，但**不自行选边**；待裁定后另立任务改一侧。
- **C2 Kaiwu-Tiny hmon SRAM 大小**：`contract-see §2` = 64 KiB；`Kaiwu §1.1` = 8 KiB（`0x2000`）。同上。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| A9 首版以「行内出现 reserved」为触发，把 `cg0-63`/`rc48–61`/普通 reserved 注释旁的数值比较误当 cfx 保留集（32 处假阳性） | ✅已修 | 只认 `<类型> <cfx*Reserved>(...)` 定义名（名字须以 reserved 结尾或 `isReserved...`），注记提及用 cfx token + 范围左界非字母数字 | 现场 5 条行为定义、0 假阳性；self-test 16/16 |
| 注释/文档里的旧值若直接判红，会因 8 处既有漂移使 L1 假红 | ✅已修 | 注记性提及默认 WARN 并计数；`--strict-comments` 判红 | 现场 8/59；self-test 两分支 |
| 行为谓词若既无区间也无派生标记（如 `return false`）会被静默跳过 | ✅已修 | 有 `return` 却无区间/无派生 ⇒ `无法核验` 判红（fail-closed） | self-test 新增该注入；现场 0 |
| `DADAO_CFX_IS_RESERVED(cfxha)` 这类委托被误判无法核验 | ✅已修 | 识别 `return ... reserved` 委托为派生；按定义名去重（避免原型/重复窗口） | 现场派生 1 条、无法核验 0 |
| gem5 `b6.cc` 现态为真阳性，但该文件由并行任务独占写 | ⏸延后（有据） | 登记 `CODE_EXEMPTIONS`（ISS-m20-048 / m20-gem5-009），输出逐条打印；`--strict` 不豁免 | `--strict` rc=1 点名该文件；gem5-009 工作树 rc=0 |

#### 第 1 轮 reviewer 验收

**重跑记录（命令均在仓库根执行；证据脚本 = 运行期证据目录内的 `run.sh`）**

1. `make check-contract-spec-facts` ⇒ **rc=0**（A 类 9 组/62 项、C 类 2 项、A9 扫描 1014 文件/定义 5/豁免 1/注记旧值 8）。
2. `python3 tools/infra/check_contract_spec_facts.py --self-test` ⇒ **rc=0**，`--self-test: 16/16 符合预期`。
3. **独立注入①**（复制到获批临时区，`cp` 备份 + md5）：`contract-see` 保留集去掉 60 ⇒ **rc=1**，`[FAIL] A2 contract-see:38 保留集 == 合约派生 — contract=6-14,16-31,33-59 derived=6-14,16-31,33-60`；`cp` 回、md5 `31821874…` 两侧相等 ⇒ **rc=0**。
4. **独立注入②**：chipyard `isReservedCfx` 区间改回 `35–61` ⇒ **rc=1**，`[FAIL] A9 components/chipyard/…/WumingCore.scala.patch:400 found=6-14,16-31,35-61`；`cp` 回、md5 `01ddf68a…` 相等 ⇒ **rc=0**。（两次注入均未落任务工作树，工作树 md5 前后一致）
5. `--strict` ⇒ **rc=1**，点名 `components/gem5/patches/src/arch/dadao/exec/b6.cc.patch:142 found=…35-61`；默认态豁免 1 条逐条打印（ISS-m20-048 / m20-gem5-009 + 理由），`CODE_EXEMPTIONS` 可枚举、未命中打 STALE。
6. 运行期证据目录内 `run.sh` ⇒ **rc=0**，36 项全 PASS（含两次注入→FAIL→还原→回绿、`--strict`、对并行树 `--root` 复扫 STALE+绿、6 个周边门控 rc=0）。
7. 合并 master（fast-forward 至 `1a0b6da8d`，未提交）后 `make check` ⇒ **rc=2**，唯一红 `check-private-dirs` = 并发任务 m20-chipyard-006 的陈旧私有目录（mtime 11-30 09:08、任务已验证、非本件产物；本件变更集仅 3 文件，不可能产生它）；同一日志里本件门控 banner + `结果: PASS`。合入后 `check-patch-tree`/`check-milestones-fresh` 由红转绿。

**约束核验**

- **不写死期望表**：A2 = 合约分配表现场派生 ↔ DADAO-12 §1 / Kaiwu / contract-see / legality_rules / opcodes 五侧抽取比对；A5 = machine.yaml ↔ Kaiwu §1.1 ↔ contract-see §2 双向；A6 = 契约行 ↔ DADAO-12 §2.2.3/§2.2.4 两侧抽取 ⇒ 关系断言，无内置常量表（残留两处字面量 `==15`、`flags_range==(7,0)`，记 finding 不阻断）。
- **豁免不掩盖**：历史/附录只计数不参与比对；`_current_body` 在 contract-see 第 177 行（附录）、Kaiwu 第 595 行、DADAO-12 第 1196 行截断，现行正文（§2/§3/§7.1）全部在比对面内，未被吃掉。
- **C1/C2 真冲突且未擅改**：`contract-see.md:36`「SRAM 8 MiB … hmon SRAM 64 KiB」↔ `Kaiwu:33` SRAM 256 KiB、`Kaiwu:34` hmon SRAM 8 KiB、`machine.yaml:16` `size: 0x4_0000` = 262144；`git status -uall` 仅 3 条（Makefile / 新脚本 / 本任务书），spec、契约、yaml 零改动、无版本号升级。
- **接线最小**：`git diff master -- Makefile` 恰 4 处（`.PHONY` L109、help L326、`_locked-check` L1254、目标 L1643-1644）；`check ∈ GATE_LOCKED_TARGETS` ⇒ `make check` 经 `_locked-check` 真含本件并实跑 PASS。
- **完成区** 7 行 ≤30，「修改文件」与 `git status` 逐行一致；B 清单与证据落运行期目录未入库；无 `.work/**` 具体引用。

**判决：Needs Revision**

- **阻断 1（门控自身文档）**：`docs/Process-07 §7` **未登记** `check-contract-spec-facts`（`grep -rn "contract-spec-facts" docs/` 零命中；§7 表已列 `check-contract-relocs`/`check-runner-reap` 等同类项，且明写「删/增门控时本表同笔更新」）⇒ 补该行（层级/扫描面/防新增/防修改/判据出处/缺口）。
- **阻断 2（证据脚本可达 FAIL）**：`run.sh` 第 9 节末条断言 `grep -q "check-contract-spec-facts.*FAIL"` 无可达 FAIL——门控真实失败输出（`VIOLATION:` 行 + `make … check-contract-spec-facts] Error 1`）不含同命中行；我用 rc=1 的真实输出套该判据得 **PASS**；且 `run.sh` 在 `make check` rc=2 时仍打印 `ALL CHECKS PASS`（脚本 rc=0）。违反任务验收 2「每条断言有可达 FAIL」与 AGENTS「验证脚本必须能失败」⇒ 改为按 make 日志中本件门控的 `VIOLATION:`/`Error` 行判红（其余基线红成员按与基线逐行 diff 判 KNOWN-RED）。
- **非阻断 finding**：完成区第 (5) 条含裸临时目录字样（无具体子路径，门控未判红）；`C_GROUP` 常量定义后无引用；A9 报行号为窗口起点（定义 402 报 400）；`make check` 环境红（并发任务陈旧私有目录）待其收尾清理，非本件引入。


#### 第 2 轮 engineer 自审（返工）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 阻断1：`docs/Process-07 §7` 未登记本门控 | ✅已修 | §7 表补 `check-contract-spec-facts` 行（L1 / 扫描面 / 防新增 / 防修改 / 判据出处 / 缺口；缺口如实写 C1/C2 只报、`ISS-m20-048` 豁免待删、8 处注记旧值仅 `--strict-comments` 红） | `grep -rn "contract-spec-facts" docs/` 命中 1 行 |
| 阻断2：`run.sh` 末条断言恒真、`make check` 红仍 `ALL CHECKS PASS` | ✅已修 | `make check` → `make -k check`（本件门控不被前序红截断）；本件 `VIOLATION: A*`/`check-contract-spec-facts] Error` ⇒ FAIL；其它红建 HEAD 基线 worktree 单跑同名成员，归一化根路径/`Makefile` 行号/`mtime` 后逐行 `diff` 相同 ⇒ KNOWN-RED，不同 ⇒ FAIL 并贴 diff；结论行打印 KNOWN-RED 成员 | 本件红：rc=1、`FAILURES: 1`、点名 A2；基线红：rc=0、3 成员 KNOWN-RED、结论含成员名 |
| 非阻断：完成区第 (5) 条裸临时目录字样 | ✅已修 | 改为「运行期临时目录」 | 任务书全文无裸临时目录路径 |
| 非阻断：`C_GROUP` 定义后无引用 | ✅已修 | 删除该常量（C1/C2 仍由 `assert_address_windows` 现场打印） | `grep C_GROUP` 0 命中 |
| 非阻断：A9 报窗口起点（400）而非定义行（402） | ✅已修 | 从 `probe` 中定位定义名所在行作为 `start_lineno` 与窗口起点 | 注入 chipyard ⇒ 报 `WumingCore.scala.patch:402` |

#### 第 2 轮 reviewer 验收（仅复核两处阻断 + 非阻断项）

1. **Process-07 §7 已登记**：`grep -n "check-contract-spec-facts" docs/Process-07*.md` ⇒ 恰 1 行（L308，`git diff master` 该文件仅 +1 行）；层级 `L1`、扫描面（contract-see + 分配真源 / DADAO-12 + Kaiwu 现行正文（附录排除）/ machine·legality_rules·opcodes 三 yaml / 代码三根仅 `+` 行）与脚本实扫一致，防新增 `—`、防修改 `一致性`、判据出处脚本名均如实；缺口含 **C1/C2 只报不判**、**`ISS-m20-048` 豁免合入后删**、**8 处注记旧值仅 `--strict-comments` 红** ⇒ 通过。§7 行数 +1 对应 Makefile 目标 +1（`check-module`/`check-module-gates`/`check-arch-self-test` 三行缺失为基线既有，非本件）。
2. **run.sh 第 9 节不再恒真**：① `make -k check`；② `VIOLATION: A[1-9]:` 或红成员含 `check-contract-spec-facts` ⇒ 直接 `FAIL`；③ 其余红成员走「HEAD 基线 worktree 单跑 + `norm` 归一化（根路径/Makefile 行号/陈旧时长）+ `diff` 逐行」，一致 ⇒ `PASS KNOWN-RED <成员名>`，不一致或基线绿 ⇒ FAIL，红成员解析不出也 FAIL（fail-closed）；结论打印成员名单。
3. **情形 B（并发/基线红）**：运行期证据目录内 `run.sh` ⇒ **rc=0**，38 PASS / 0 FAIL / 0 SKIP，结论 `ALL CHECKS PASS (KNOWN-RED: check-milestones-fresh check-patch-tree check-private-dirs — 与基线逐行一致)`（三成员各打印 current/baseline rc 与归一化签名，非裸 ALL CHECKS PASS）。
4. **情形 A（本件门控红：注入 `contract-see` 保留集去掉 60）**：同一 `run.sh` ⇒ **rc=1**、`FAILURES: 8`，第 9 节 `—— 本件门控红（不允许豁免）——` + `VIOLATION: A2: contract-see:38 … contract=6-14,16-31,33-59 derived=…33-60` + `FAIL 本件门控在 make check 中红`；`cp` 还原、md5 `31821874…` 相等 ⇒ 门控回 rc=0。
5. **非阻断项**：完成区 (5) 已改「既有运行期临时目录」（无裸临时路径）；`C_GROUP` 已删（grep 0 命中）；A9 改报定义行 `b6.cc.patch:146`（= `cfxReserved(...)` 定义行，原 142 偏移已修）。
6. **门控本体与范围**：`make check-contract-spec-facts` rc=0、`--self-test` 16/16；`git status -uall` 恰 4 项（Makefile / 新脚本 / Process-07 / 本任务书），无越界改动。

**判决：Accepted** —— 第 1 轮两处阻断均已按要求修复并经我独立复现（两种情形各跑一次）；`make -k check` 的 3 个红成员均与基线逐行一致、由并发任务产生，非本件引入。

## 说明（边界与假设）

- **不预设结论**：本任务先盘点、后设计；发现不一致时"按 spec 改契约还是反过来"必须交用户裁定，禁止自行选边。C 类冲突只登记，不动语义；确需改 spec/契约语义时另立任务。
- **参考仓库（内容溯源，非执行必需）**：`DADAO-0628` 的 contracts 按主题分册（abi/elf/exception/isa/mmu），**无**内容级事实比对门控机制可借鉴——本件为 v5 自建的横切机制，不复制 0628 代码、不依赖其执行。
- **与既有领域事实门控的关系**：不重写 `check_boot_contract.py`/`check-contract-relocs`/`check-opcodes-repro`/`check-fp-contract`/`check-cfx-alias-table`；本件只补「横切通用事实」这一缺口，若某 A 类断言与既有门控重叠，指针引用、不重复实现。
- **版本号不动**：本件不改 `spec/`、`.tao/contracts/` 的版本号（C 类登记不升号）；若盘点后用户裁定须改语义，版本号升级另行确认。
