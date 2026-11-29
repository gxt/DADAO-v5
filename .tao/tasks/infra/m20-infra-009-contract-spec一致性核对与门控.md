# m20-infra-009: contract↔spec 内容级事实一致性核对与门控

**模块**：infra
**项目里程碑**：M20
**依赖**：无（同口径参考 `check_boot_contract.py` 三方比对、`check-contract-relocs`、`check-fp-contract` 等已合入的领域事实门控，非阻塞）
**可并行分片**：否（动 `tools/infra/`（新门控脚本）+ `Makefile`（L1 接线），全局串行；与任何动这两处文件的任务串行）
**预估**：8–16 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 待裁定（C 类冲突登记，主会话转达用户后处置）

（工程师盘点后填写：每条 = 冲突点 → spec 侧取值 → 契约侧取值 → 建议（不动语义，仅登记）；**禁止自行选边改 spec 或契约**）

## 审阅记录

#### 第 1 轮 engineer 自审

#### 第 1 轮 reviewer 验收

## 说明（边界与假设）

- **不预设结论**：本任务先盘点、后设计；发现不一致时"按 spec 改契约还是反过来"必须交用户裁定，禁止自行选边。C 类冲突只登记，不动语义；确需改 spec/契约语义时另立任务。
- **参考仓库（内容溯源，非执行必需）**：`DADAO-0628` 的 contracts 按主题分册（abi/elf/exception/isa/mmu），**无**内容级事实比对门控机制可借鉴——本件为 v5 自建的横切机制，不复制 0628 代码、不依赖其执行。
- **与既有领域事实门控的关系**：不重写 `check_boot_contract.py`/`check-contract-relocs`/`check-opcodes-repro`/`check-fp-contract`/`check-cfx-alias-table`；本件只补「横切通用事实」这一缺口，若某 A 类断言与既有门控重叠，指针引用、不重复实现。
- **版本号不动**：本件不改 `spec/`、`.tao/contracts/` 的版本号（C 类登记不升号）；若盘点后用户裁定须改语义，版本号升级另行确认。
