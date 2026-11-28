# m20-spec-002: cfx 规格正文与契约迁移（0.8.1）

**模块**：spec
**项目里程碑**：M20
**依赖**：`m20-spec-001` 已决口径；M16/M17 收口后派发
**可并行分片**：否（spec/contracts 单写者）
**预估**：4–8 h
**档位**：大改（规格/契约）
**状态**：已验证

## 背景

执行 `m20-spec-001` 的 2026-11-26 已决口径：cg4/5/6/7 重排、scratch 2..16、PTWFAULT/PTWACCERR、cfx 编号、UART、中断删除、每 cfx 五种原因、0.8.1 定版（不立 ADR）。本任务只做 **spec 正文 + contracts + cfx 别名/合法性 + 版本锁**，不改引擎/IDL/LLVM。

## 范围

- `spec/DADAO-12`/`DADAO-13`/`DADAO-23`/`Kaiwu` 等涉及 cfx 的正文；
- `.tao/contracts/` 与 `contracts/` 的 cfx/异常/PTW/UART/时间相关表与别名；
- cfx 别名表/合法性表/opcodes 中受影响条目；版本锁/清单；0.8.1 定版。

## 验收

1. 正文/契约逐条实现 `m20-spec-001` 的已决口径；无旧 cg/编号/名称残留（按现场 grep 清单）。
2. `check-spec-*`、`check-contracts-*`、`check-cfx-aliases`、`check-cfx-alias-table`、`check-isa-coverage`、`check-manifests-guard` 真 rc。
3. 版本：`DADAO-12` 等 0.8.1-rc → 0.8.1；相关锁/README 同步；不立 ADR。
4. 与 `m20-idl-001`/`m20-llvm-004` 的边界：本任务不改 IDL/LLVM 实现；生成物/别名表可由本任务更新但要列明。
5. 证据落运行期证据目录内 `run.sh`；不写具体构建/临时路径。

## 约束

独立 worktree（分支 = `m20-spec-002`）；不提交 git；不改 `components/**`、引擎、内核；术语 bank = 寄存器组。

## 待裁定

1. **`cfx_ptw cg8 rc4` 的符号名与写/清/嵌套/多 hart 语义**：总纲只定字段布局与“软件处理 0/多位”，未定 regname 与写入/清除行为。本批按 `cg8 rc4` 直接访问、`regname = —`（不进别名表），`访问 = HW`（硬件写、软件只读）最小落地；待 m20-idl-001/m20-llvm-004 前确认符号名与清除语义。
2. **scratch 的别名暴露**：新布局从 `rc63` 向下分配，现有别名生成器只能表达升序连续/stride，无法表达降序窗口。本批规范给 `cg7` + `rc` 三操作数访问、不给 `scratch_regs[n]` 别名；是否新增别名语法（或改生成器）待用户定。
3. **`cfx_uart cg16` 寄存器符号名**：总纲只定 bit32/33 与 mask/pending/ack 语义，未定 regname；本批暂名 `cfx_uart_irq_mask/pending/ack`。
4. **`tools/spec/generate_opcodes.py` / `check_legality_invariants.py`**：两处硬编码保留 cfx 编号表达式（生成器/门控的唯一真源数据），必须随 spec 改，否则 `check-opcodes-repro`/`check-legality-invariants` 会编码旧编号。已按“官方脚本”最小改动，越界披露待用户确认。
5. **reviewer R1 五处残留已修**：`contract-syscall:106/116`、`SimRISC-11:62`、`DADAO-23:52`、`IDL-ISA:316` 已按 R1 改正；`SimRISC-00:420` 记录所称“正文已订正”随 `SimRISC-11:62` 修复而成立；另订正 `generate_opcodes.py` 两处注释与 3 个 lit 向量注释元组（不动编码/期望）。

## 完成区

**测试结果**：19 个门控 + `check-idl-sync` + `check-patch-tree` 真 rc=0（spec drift/codeblocks/numbering/changelog/purity/cite-targets/refs、legality drift/invariants、rule-refs、opcodes-repro、validate-encoding、cfx aliases/alias-table/vectors、contracts-dir、knowledge-refs、manifests-guard、isa-coverage）；证据脚本 `EVIDENCE: PASS`（31 项，`SCRIPT_RC=0`），4 路注入→FAIL→`cp`+md5 还原→回绿。
**修改文件**：`spec/` DADAO-12/13/22/23、Kaiwu、SimRISC-00/11、IDL-ISA、Toolchain-01、`.manifests.toml`；`.tao/contracts/` see/tlb/cache/semihosting/syscall/isa/asm/README + 生成 `contract-cfx-aliases.md`；`contracts/` opcodes/legality_rules/cfx-aliases.txt；根 `README.md`；`tests/unit/llvm/lit/MC/DADAO/cfx2-{escape-frame,space-stride,trap-escape}.s`；`tools/spec/{generate_opcodes,check_legality_invariants}.py`（披露见待裁定 4）。
**验收结果**：生成物用官方脚本重生成（`gen_cfx_aliases.py`、`gen_cfx_alias_table.py`、`generate_opcodes.py`）；版本 0.8.1（SEE/SBI 定版，HEE/HBI 仍 0.1.4-rc）；别名 11 标量 / 1218 寄存器；注入/还原 md5：alias `ecd33efd…`、legality `4629e4cb…`、purity `702b66aa…`、opcodes `8d2c5ce8…`（还原后全等）。
**新发现/坑**：① `check-interface` 基线红（`LLVM lit ↔ opcodes.yaml`，295≠312；master 同项 295≠312），本批保持同签名；② `spec/SimRISC-11` 的 IDL 渲染块内仍注 `cg5 rc8–rc11`（源在 `idl/`，归 m20-idl-001，`check-idl-sync` 绿）；③ LLVM 安装根别名表未更新（`check-cfx-alias-install` 未跑），L2 lit 归 m20-llvm-004；④ 历史变更段保留旧 cg/位图口径（只作历史）。
**遗留问题**：待裁定 1–4；`cfx_uart` 两实例的 cg16 事件接入 Linux 驱动属 m20-linux-001；scratch 别名属 m20-llvm-004。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行审查 spec/contracts 与生成物，finding 与处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| R1 §3.6 误写“旧 rc6/rc7 与 rc0–rc3 作废”（应 rc8–rc11） | ✅已修 | `cg5` 段作废范围 | `check-spec-numbering`/refs rc=0 |
| R2 `cfx_ptw cg8 rc4` 无 regname 会被别名生成器当实体 | ✅已修 | 表行 `regname = —` 并注明按 cg/rc 访问 | `gen_cfx_aliases` 46 模板、`check-cfx-aliases` rc=0 |
| R3 全局替换误伤历史变更段（cg/rc 编号、35–61） | ✅已修 | 从 HEAD 取回附录历史段，仅替换 0.8.1 段 | `git diff` 历史段对照；`check-spec-changelog` rc=0 |
| R4 `cg5 rc0–rc5`（入口）与 `cg5 rc0–rc3`（出口）混用 | ✅已修 | §5.2/§5.3 入口统一 `cg4` | §5.2 步骤 4 与伪代码；refs rc=0 |
| R5 契约 §6.2 把入口记录留在 `cg5` | ✅已修 | 改为 `cg4` 入口 / `cg5` 出口 | `contract-see` 139–143 行；refs rc=0 |
| R6 删除 `cfx_llc` 后 SBI 章号断档 | ✅已修 | 9→8 … 14→13 顺延 | `check-spec-numbering` rc=0 |
| R7 `check-legality-invariants` 硬编码旧保留集 | ✅已修 | 生成器/门控表达式与描述 token | `check-legality-invariants` rc=0、注入可 FAIL |
| R8 cfx 向量仍用旧 cg/编号 | ✅已修 | 3 个 lit 向量期望值与 scratch 行 | `check-cfx-vectors` 36/36 rc=0 |

判决：finding 全部已修；状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**口径落地（逐条对照 spec-001，grep 现场核）**：`DADAO-12 §3.5–§3.8` 的 cg4=`rc0`–`rc5` 入口+原因、cg5=`rc0`–`rc3` 出口（`rc4+` 保留）、cg6=旧 cg7 内部空间描述、cg7=旧 cg4 `rc0`–`rc6`+scratch（N=2..16、`rc63` 向下、未分配槽/`rc7..47` ⇒ `CFXREG`）均正确；`PTWFAULT=1<<15` 唯一 cause、`PTWACCERR` 只作 `cfx_ptw cg8 rc4` bit15（bit0–7 MISS*、bit8–14 NUPERM…NXPERM）；cfx 表 61/62/63、33–34 reserved、无 `cfx_llc`；UART 仅 2 实例（`cg32/33`、`cg16` bit32/33、cfxha 61）；§4.1/4.5–4.11 各异常原因表 5 行齐全含 `1<<7 CFXPERM`（§4.2–4.4 引 §4.1）；`cfx_hart` 无 `1<<8 IPI`、`cfx_power` 无后三项；版本头 SEE/SBI=0.8.1、HEE/HBI=0.1.4-rc。残留扫描（`ADWBFAIL`/`PTWFAIL`/`cfx_llc`/`UART0`/`UART1`/`cg5 rc8`）命中项全部落在变更记录历史段与「原 ADWBFAIL」沿革注记（合规）。

**重跑（仓库根，真实 rc）**：19 个门控 `make <t>` 全 rc=0（spec drift/codeblocks/numbering/changelog/purity/cite-targets/refs、legality drift/invariants、rule-refs、opcodes-repro、validate-encoding、cfx aliases/alias-table/vectors、contracts-dir、knowledge-refs、manifests-guard、isa-coverage）；`check-idl-sync` rc=0、`check-patch-tree` rc=0（12 patch set / 464 patches OK）。`check-interface` rc=2，唯一 FAIL = `LLVM lit ↔ opcodes.yaml → N (295) != independent count (312)`；与 `git archive` 干净 HEAD 树同项**逐行相同**（diff 仅多 1 行 make 尾注），属基线红。证据脚本（仓库根执行运行期证据目录内的 `run.sh`）重跑 `SCRIPT_RC=0`、`EVIDENCE: PASS=31 FAIL=0`，与完成区一致；脚本 4 路注入各有可达 FAIL 路径、`cp -p`+md5 对账还原、无恒真。

**独立注入（reviewer 自做 2 路）**：① `DADAO-12` §4.5 `bit15 PTWACCERR`→`bit14` ⇒ `check-manifests-guard` rc=2（sha256 不符）；`cp` 还原 md5 `9ed9bc56…`、mtime 复原、回 rc=0。② `contracts/cfx-aliases.txt` 追加 1 行 ⇒ `check-cfx-alias-table` rc=2；还原 md5 `b689506d…`、回 rc=0。注入前后 `git status -uall` 快照逐行相同。

**生成物**：重跑 `gen_cfx_aliases.py` / `gen_cfx_alias_table.py` / `generate_opcodes.py` 后 4 件 md5 不变（`ecd33efd…`/`b689506d…`/`8d2c5ce8…`/`4629e4cb…`），无手改生成区。

**越界核**：两处 tools 只改 `CFX_RESERVED_EXPR` 与 description token（35-61 → 33-34/35-60），无断言删除、无 `|| true`/`except` 放宽，`check-legality-invariants` 仍报 5 条 cfxha 记录全引用；3 个 lit 向量 OBJ/ASM/@enc/RUN 计数**逐项不变**（escape-frame 14/14/15/7、space-stride 6/6/7/16、trap-escape 16/11/17/6，HEAD→现值全等）、无 XFAIL/REQUIRES 弱化，仅编号/别名同步。**判定可随本件**：它们是本任务必产生成物的直接下游（不同步则本件 `check-cfx-vectors` 必红），LLVM 实现与安装根别名表未动、L2 lit 归 `m20-llvm-004`（已披露）。

**版本锁/范围**：`.manifests.toml` 23 册 sha256 现场 0 不符；`spec/` 内 `0.8.1-rc` 仅存于变更记录历史条目，无漏升级版本头；未提交（暂存区空、`master..HEAD` 无新提交）；29 个改动文件与完成区「修改文件」逐一对齐，无 `.work/**`/`.dadao`/证据入库；完成区 9 行、无运行期路径。

**Needs Revision —— 5 处旧口径残留落在正文/契约（阻断面「语义（spec/合约）」，违反验收 1「无旧 cg/编号/名称残留」）**：
1. `.tao/contracts/contract-syscall.md:106` 决策表：`（cg5 rc0`–`rc11` 出口意图）` → 应 `rc0`–`rc3`（本批只把 rc8 改成 rc0、漏 rc11）。
2. `.tao/contracts/contract-syscall.md:116` §8 正文：`（cg5 rc1`/`rc8`/`rc2）` → 应 `rc1`/`rc0`/`rc2`（本批漏改 rc8）。
3. `spec/SimRISC-11-核芯功能扩展指令.md:62` §3 正文：仍「出口意图 `rc8`–`rc11`、返回地址精确取 `rc10`」→ 应 `rc0`–`rc3`/`rc2`；与同节 54 行自相矛盾，且 `SimRISC-00:420` 变更记录声称「正文已订正」不实。
4. `spec/DADAO-23-HBI-超管系统二进制接口.md:52` §3 正文：「（`rc10 = rb16`）」→ 应 `rc2`（同段 42 行已改 rc2，本批漏改）。
5. `spec/IDL-ISA语义描述语言与语义库.md:316` §4.6 说明：「（`rc11` 是进入时…策略快照）」→ 应 `rc3`（同段 307–312 已改 rc0/rc1/rc2/rc3，本批漏改）。

**非阻断 finding**：`tools/spec/generate_opcodes.py:595/609` 注释仍写旧保留集 `35-61`；`cfx2-space-stride.s` 注释元组仍写 `(0, 7, …)`/「cg7 stride」而编码已 cg6（非 FileCheck 指令）；README 在研列 Toolchain/Machine 与册头版本不一致（基线既有）。

**判决：Needs Revision**（仅上述 5 处残留待修；门控、生成物、版本锁、证据、范围、越界核全部通过）。

#### 第 2 轮 reviewer 验收

**① 五处残留改净（逐行现场读，不采信转述）**：`contract-syscall:106` = `（cg5 rc0`–`rc3` 出口意图）`、`:116` = `（cg5 rc1`/`rc0`/`rc2）`；`SimRISC-11:62` = `出口意图 rc0`–`rc3`、`返回地址精确取 rc2`，与同节 54 行 `cg5 rc0`–`rc3` 自洽；`DADAO-23:52` = `（rc2 = rb16）`；`IDL-ISA:316` = `（rc3 是进入时…策略快照）`。

**全仓残留复扫**（`rc8`–`rc11`/`ADWBFAIL`/`PTWFAIL`/`cfx_llc`/`UART0`/`UART1`/`1<<8 IPI`/`cg5 rc8`，范围 `spec/`+`.tao/contracts/`+`contracts/`+根 `README`）：23 条命中**全部**属变更记录历史段、「原 ADWBFAIL / 删除 cfx_llc」沿革注记、`DADAO-12:429`「旧的 rc6/rc7 与 rc8–rc11 随重排作废」正向表述，及 `SimRISC-11:85`（IDL 渲染块，源在 `idl/`，归 `m20-idl-001`，已披露）——**无正文/契约漏网、无新增**；`SimRISC-00:420`「正文已订正」声明现已属实。

**② 两处注释订正**：`generate_opcodes.py` 现无 `35-61`，该文件 vs HEAD 改动 = 2 行注释 + 轮1 的 `CFX_RESERVED_EXPR`（常量本身未再动）；`cfx2-space-stride.s` 的 `--- cg6 stride ---`、4 处元组 `(0, 6, …)`、`cg6 §3.7` 均为无 `PREFIX:` 的注释行（该文件前缀仅 OBJ/ASM/V1-OBJ/V2-OBJ），**OBJ/ASM/@enc/RUN 计数 6/6/7/16 与轮1全等** ⇒ 编码/期望/RUN 未变。

**③ 门控重跑（真实 rc）**：19 门控 + `check-idl-sync` 全 `rc=0`；`check-patch-tree rc=0`（12 patch set / 464 patches OK）；`check-interface rc=2`，唯一 FAIL `LLVM lit ↔ opcodes.yaml → N (295) != independent count (312)`，与 `git archive` 干净 HEAD 树**逐行相同**（diff 仅 1 行 make 尾注）。

**④ 版本锁**：`spec/.manifests.toml` 23 册 sha256 现场重算 **0 不符**、`check-manifests-guard rc=0`（DADAO-23/SimRISC-11/IDL-ISA 三册 sha 随本轮改动已重锁）。

**⑤ 证据**：仓库根执行运行期证据目录内的 `run.sh` → `SCRIPT_RC=0`、`EVIDENCE: PASS=31 FAIL=0`。reviewer 独立注入（改**刚修的** `DADAO-23:52` `rc2`→`rc10`）⇒ `check-manifests-guard rc=2`（sha256 不符），`cp -p` 还原 md5 `4b90541d…`、mtime 复原、回 `rc=0`；对照注入（`contract-syscall:106` `rc3`→`rc11`）⇒ `check-spec-drift`/`refs`/`knowledge-refs`/`contracts-dir`/`cite-targets` 仍 `rc=0`，说明契约语义无机械门控覆盖（沿用轮1结论），以第①路为反例证据。

**⑥ 范围/改动面**：`git status -uall` 29 文件与轮1**逐行相同**、自复核起零新增；暂存区空、`master..HEAD` 0 提交；无工作区目录、`.dadao`、证据文件入库。**md5 回推证明无夹带**：把 5 处修正在内存中回退到轮1措辞，得到的 md5 与轮1记录逐一相等（contract-syscall `62919510…`、SimRISC-11 `049e7b4b…`、IDL-ISA `08ca97bd…`、DADAO-23 `5a271a12…`）⇒ 本轮只动这 5 行 + 2 处注释 + manifests 重锁；生成物重跑 3 个官方脚本 rc=0、4 件 md5 不变。

**非阻断 finding（沿用轮1，不阻断）**：根 `README` 在研列 Toolchain/Machine 与册头版本不一致（基线既有，非本批引入）。

**判决：Accepted**
