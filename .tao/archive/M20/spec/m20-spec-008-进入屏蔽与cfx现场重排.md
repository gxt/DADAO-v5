# m20-spec-008: 异常进入自动屏蔽 + cfx 现场寄存器重排（规范/契约/IDL）

**模块**：spec
**项目里程碑**：M20
**依赖**：`ADR-0065`（Accepted）、`m20-spec-006`（几何收敛已合入）
**可并行分片**：否（同改 DADAO-12/22/Kaiwu + 契约 + IDL，单写者）
**预估**：1–2 天
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 用户裁定（2026-12-02）

按 `ADR-0065` 执行 D1–D7：

1. **进入即屏蔽**：同步异常、`trap`、异步中断进入时，硬件把**进入后运行模式 monitor 的 `cg15 rc2`** 全置 1；入口记录保存**进入前运行模式 monitor 的 mask**；软件保存现场后再按策略开部分源；跨模式 continuation 由软件重写出口意图。
2. **所有 cfx `cg4`**：rc0 prev mode / rc1 prev cfx / **rc2 prev intr mask** / **rc3 excp cause ip** / rc4 cause id / rc5 cause info（rc2/rc3 互换；`prev ip` 显示名改 `excp cause ip`）。
3. **所有 cfx `cg5`**：rc0 escape mode / rc1 escape cfx / **rc2 escape intr mask** / **rc3 escape ip**（rc2/rc3 互换）。
4. **monitor（umon/jmon/smon/hmon）**：`async_intr_mask` 由 `cg15 rc3` 改为 **`cg15 rc2`**；`cg15 rc3` 保留读 0。
5. **`cfx_hart cg8`（全 RO）**：rc0 current run mode / rc1 current cfx code / **rc2 删除（保留读 0）** / rc3 hart id / rc4 cycle / rc5 insn。
6. **`cfx_hart cg15`**：rc0 prev mode / rc1 prev cfx / **rc2 prev intr mask** / **rc3 async cause ip** / rc4 src frame / rc5 src pending；rc14/15 不变；`async prev ip` 显示名改 `async cause ip`。
7. **版本**：`DADAO-12` 0.8.1 → **0.8.2**；`DADAO-22` 同步 **0.8.2**；`Kaiwu` 0.4.7 → **0.4.8-rc**；Kaiwu 用**寄存器名**而不是 `cgX rcY` 数字。

## 范围（只改规范/契约/IDL/版本，不改引擎/内核/测试）

### A. `spec/DADAO-12`

- `§3.5 cg4`：按新 rc 顺序改写表格、说明、IDL 伪代码中的字段引用；`rc2` 为 prev intr mask、`rc3` 为 excp cause ip；所有 `cg4 rc2/rc3` 的引用同步。
- `§3.6 cg5`：rc2/rc3 互换；所有 `cg5 rc2`（原 escape ip）改为 `cg5 rc3`；`cg5 rc3`（原 mask）改为 rc2。
- `§3.1–§3.4` 的 monitor `cg15 rc3`（async mask）全部改为 `cg15 rc2`；`cg15 rc3` 说明保留读 0。
- `§4.7 cfx_hart`：`cg8` 新布局（rc0/1/3/4/5，rc2 保留读 0）；`cg15` 新布局；所有引用改。
- `§5.2`：进入步骤增加“保存前模式 mask → 置进入后模式 `cg15 rc2` 全 1”；`trap` 同规则；伪代码同步。
- `§5.3`：`escape` 恢复目标模式 `cg15 rc2`；返回地址取 `cg5 rc3`。
- `§5.4`：异步进入同样“保存前模式 mask → 置进入后模式 `cg15 rc2` 全 1”；捕获组 rc2/rc3 互换；软件开源的时机与顺序写入说明。
- 变更记录新增 **0.8.2（2026-12-02）**，内容按本任务；不改历史条目。

### B. `spec/DADAO-22`（SBI）

- 版本 0.8.1 → **0.8.2**（与 SEE 一致）；变更记录加“随 SEE 0.8.2 同步版本号，内容无变化”；若文中有 `cg4/cg5/cg15` 数字引用，按新布局改**寄存器名**。

### C. `spec/Kaiwu`

- 版本 0.4.7 → **0.4.8-rc**（状态行 + 变更记录）。
- **把所有被本 ADR 改到的寄存器引用改成寄存器名**：`cfx_<monitor>_async_intr_mask`（cg15 rc2）、`cfx_<name>_excp_prev_intr_mask`、`cfx_<name>_excp_cause_ip`、`cfx_<name>_excp_escape_intr_mask`、`cfx_<name>_excp_escape_ip`、`cfx_hart_async_prev_intr_mask`、`cfx_hart_async_cause_ip`、`cfx_hart_hart_id`、`cfx_hart_cycle`、`cfx_hart_insn`、`cfx_hart_current_run_mode`、`cfx_hart_current_cfx_code`。数字只在“定义处”出现一次；引用处一律用名字。
- 至少覆盖 `cg5 rc2`（escape 返回地址）、`cg15 rc3`（monitor mask）、`cg8 rc0/2/3`（hart id/cycle/insn）这些已经失效的写法。

### D. 契约与生成物

- `.tao/contracts/contract-see.md`：cg4/cg5/cg15/cg8 事实、`escape` 返回 rc、mask 位置、`trap` 自动屏蔽。
- `.tao/contracts/contract-syscall.md`：`escape` 返回地址 `cg5 rc2` → **`cg5 rc3`**。
- `.tao/contracts/contract-cfx-aliases.md` + `contracts/cfx-aliases.txt`：用 `tools/spec/gen_cfx_aliases.py` 重生成（monitor mask rc、cg4/cg5/cg15 rc、cg8 新名）。
- `idl/tools/idl_exec.py`：monitor mask 别名/位置、cg4/cg5/cg15 字段引用同步（若 IDL 有寄存器模型）。
- `spec/.manifests.toml`：三册 sha256 重算。

### E. 范围外（本件不做）

- 不改 QEMU/gem5/chipyard/Linux/`tests/arch`/`tests/inst`/LLVM；这些另立任务（按用户“拆成多个任务”）。
- 不改 `cg6`、`cg16`、异步源 pending/ack 语义；不改 `cfx_hart cg15 rc14/rc15`。

## 验收

1. `grep` 证明 DADAO-12 正文（附录前）不再有旧布局：`cg4 rc2` 处不再叫 prev ip、`cg5 rc2` 不再叫 escape ip（除历史记录）、monitor `cg15 rc3` 不再作为 mask（历史记录除外）。
2. **规范自洽**：`§5.2`/`§5.3`/`§5.4` 的入口/出口/异步步骤与 D2/D3/D6 一致；`trap` 明确“也置全 1”。
3. `DADAO-22` 版本 = 0.8.2、与 SEE 互锁一致；`Kaiwu` 0.4.8-rc；`Kaiwu` 中被改寄存器的引用全部用名字（抽查 ≥5 处）。
4. 契约/别名重生成后，`check-cfx-aliases`、`check-contract-spec-facts`、`check-spec-drift`、`check-spec-numbering`、`check-spec-changelog`、`check-manifests-guard`、`check-knowledge-refs`、`check-dirs` rc=0。
5. 不改历史变更记录；不改引擎/内核/测试文件。

## 约束

- 独立 worktree（分支 `m20-spec-008`）；不提交 git；版本升级按用户裁定执行（0.8.2 / 0.8.2 / 0.4.8-rc）。
- 本任务只动规范/契约/IDL；引擎/内核/测试由后续任务承接，**不要**为了“跑通”去改实现。
- 证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。

## 完成区

**测试结果**：运行期证据目录 `run.sh` **PASS**（11 项检查 + 4 组注入/还原全部通过）；8 个指定门控均 rc=0；IDL 自检 **219/219**。
**修改文件**：`spec/DADAO-12-SEE-主管系统运行环境.md`、`spec/DADAO-22-SBI-主管系统二进制接口.md`、`spec/Kaiwu-测试机运行环境.md`、`spec/.manifests.toml`、`.tao/contracts/contract-see.md`、`contract-syscall.md`、`contract-cfx-aliases.md`、`contract-cache.md`、`contract-semihosting.md`、`contract-tlb.md`、`contracts/cfx-aliases.txt`、`idl/tools/idl_exec.py`、`README.md`。
**验收结果**：D12 正文旧布局命中 **0**（`cg4 rc2=prev ip` / `cg5 rc2=escape ip` / monitor `cg15 rc3` 作掩码）；contract-see/syscall/semihosting 与 IDL 旧布局命中 **0**；DADAO-22 正文 `cg5 rc*`/`prev_ip` 命中 **0**（L11/L309 改寄存器名）；别名表含 `cfx_hart_current_run_mode/current_cfx_code/hart_id/cycle/insn` 新名；版本 D12/D22=0.8.2、Kaiwu=0.4.8-rc；门控 numbering/drift/changelog/manifests/cfx-aliases/contract-spec-facts/knowledge-refs/dirs 全 rc=0；三册 sha256 与 `.manifests.toml` 一致。
**新发现/坑**：① 自审发现 IDL `cg4` 的 `if cg == 4` 在编辑中被并进注释行，导致 `cg4` 读取落到兜底 `CFXREG`；已修复并新增 `cg4_read_entry` 自检。② `check-spec-drift` 要求所有引用 SEE/SBI 版本的合约同步，故同笔升 `contract-cache`/`contract-semihosting` 版本、改 `contract-tlb` 来源版本行（内容未改）。③ Kaiwu 正文没有 `cg8 rc0/2/3` 数字引用，无法“覆盖”；已转换其实际存在的 mask（`cg15 rc3`）与返回地址（`cg5 rc2`）引用。④ `IDL-ISA`/`SimRISC-11`/`DADAO-23` 的旧布局落在互锁组内，改内容须用户批准整组升版，已按“延后”登记。⑤ 证据脚本 `check_contracts` 的 grep 未覆盖 `contract-semihosting` 的 `cg5 rc2` 旧写法（脚本在运行期证据目录、不入库，故不改脚本；各断言本身均有可达 FAIL、非凑绿）。
**遗留问题**：① 引擎/内核/测试迁移（QEMU/gem5/chipyard/Linux/`tests/arch`/`tests/inst`/LLVM）按用户裁定另立任务。② 跨册旧布局残留**本件不改**，待用户定版本后另立任务：`spec/IDL-ISA语义描述语言与语义库.md` 的 `cfx_escape_enter` 实跨 **310–313** + `354/355/356`（`cfx_escape_enter` 仍 rc2 IP、rc3 mask、`cg15 rc3` 掩码）；`spec/SimRISC-11-核芯功能扩展指令.md:86`（escape 跳 rc2、rc3 写 `cg15 rc3`）；`spec/DADAO-23-HBI-超管系统二进制接口.md:26/42/52/53`（`cg15 rc3` 掩码 + `trap` 抄 `cg5 rc3`、`cg5 rc2`、`rc2 = rb16`、monitor `cg15 rc3`）。③ `spec/IDL-ISA…:409` 的 `excp_cause_info（cg5 rc4）` 属 **0.8.1 时代遗留、非本件引入**，一并待用户定版本后另立任务。原因：SimRISC-11 属 SimRISC-00..12 互锁组、DADAO-23 属 HEE↔HBI 互锁组，改内容须整组升版并经用户批准；IDL-ISA 的 0.1.1-rc 版本亦待用户定。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| IDL `cg4` 访问分支被并进注释，`cg4` 读落到兜底 `CFXREG` | ✅已修 | `idl_exec.py` 恢复 `if cg == 4` 并新增 `cg4_read_entry` 自检 | `python3 idl/tools/idl_exec.py --self-test` 219/219 |
| `contract-see §6.3` 异步返回仍写 `rc2 = rb0` | ✅已修 | 改为 `rc3 = rb0` | grep 旧模式 0 命中；drift rc=0 |
| 别名表/运行期表未随 spec 重生成 | ✅已修 | 运行 `gen_cfx_aliases.py` + `gen_cfx_alias_table.py` | `check-cfx-aliases` rc=0；`check-cfx-alias-table` OK |
| 三册哈希未重算 | ✅已修 | 更新 `spec/.manifests.toml` 三个 sha256 | `check-manifests-guard` rc=0；sha256sum 对账一致 |
| 契约版本未同步（drift 要求合约版本==上游册） | ✅已修 | `contract-see`/`cache`/`semihosting` 升 0.8.2，`contract-tlb` 来源版本改 0.8.2 | `check-spec-drift` PASS（12 合约 0 错误） |

### 第 2 轮 reviewer 复核处置（Needs Revision → 返工）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| `contract-syscall.md:116` 返回 IP 仍取 `rc2` | ✅已修 | 出口意图改为 `rc1`/`rc0`/`rc3` | 旧模式 grep 0 命中 |
| `contract-syscall.md:119` cg4 字段序仍 ip 在 mask 前 | ✅已修 | 改为 `prev_mode/cfx/prev_intr_mask/excp_cause_ip` | 旧序 grep 0 命中 |
| `contract-semihosting.md:71` 仍 `cg5 rc2` | ✅已修 | 改为 `cg5 rc3` | `cg5 rc2` grep 0 命中 |
| `DADAO-22` L11/L309 仍数字/`prev_ip`；0.8.2 条目表述不实 | ✅已修 | L11/L309/L310 改寄存器名；变更条目改“同步版本与寄存器名引用，语义无变化” | D22 正文 `cg5 rc`/`prev_ip` 0 命中 |


### 第 1 轮 reviewer 验收

**重跑记录（本人执行，均在本任务 worktree 内、相对路径）**
- 8 门控逐条 `make <target>`：`check-spec-numbering`/`check-spec-drift`/`check-spec-changelog`/`check-manifests-guard`/`check-cfx-aliases`/`check-contract-spec-facts`/`check-knowledge-refs`/`check-dirs` **全部 rc=0**（各自末行 `…: PASS`；日志在运行期证据目录的 `run.sh` 产出内）。
- 运行期证据目录内 `run.sh` 重跑：`RESULT: PASS`，**exit=0**（11 项检查 + 4 组「注入→FAIL→还原→回绿」全通过）。
- **独立注入**（非 engineer 自检）：`cp` 备份 DADAO-12（md5 `65a7de2a…`）后把 §5.2 步 5 的「进入后模式 monitor 的 `cg15 rc2`」改为 `cg15 rc3` → 重跑**同一** `run.sh` → **`RESULT: FAIL (3 checks failed)`、exit=1**（`FAIL D12 正文无旧布局`、`FAIL gate check-manifests-guard rc=2`）；`cp` 还原、md5 相等 → 重跑 `run.sh` → **`RESULT: PASS`、exit=0**。
- `python3 idl/tools/idl_exec.py --self-test` → `self-test: 219/219 checks passed`，exit=0。

**约束核验（逐条读，非只 grep）**
- **布局**：§3.1–§3.4（monitor `cg15 rc2` = mask、`rc3` 保留读 0）、§3.5/§3.6（`cg4`/`cg5` rc2/rc3 互换 + `excp cause ip`/`async cause ip` 改名）、§4.7（`cg8` 全 RO 新序 rc0/1/保留/3/4/5 且无 current intr mask；`cg15` rc2=mask 快照、rc3=cause ip）、§5.2 步 4/5、§5.3 步 2/3、§5.4（一）/（三）/（五）/（七）均与 D1–D6 一致。
- **进入语义**：同步、`trap`、异步三处均为「存**进入前**模式 `cg15 rc2` → 置**进入后**模式 `cg15 rc2` 全 1」（§5.2 步 4 只读快照、步 5 置全 1；§5.4 同序），未见「置前模式」或「置目标 cfx」；`escape` 按目标模式 `cg15 rc2` 整字恢复、返回地址取 `rc3`；跨模式 continuation 由软件重写出口意图（§3.6/§5.3/§5.4）。
- **版本**：D12=0.8.2、D22=0.8.2、Kaiwu=0.4.8-rc、README 同步；`contract-cache`/`contract-semihosting`/`contract-tlb` 的 diff 仅版本行 + 来源版本行 + 追加变更条目，正文内容未改。
- **Kaiwu 寄存器名**：抽查 8 处（L168/L227/L229/L231/L244/L257/L406/L558）已改名，正文无 `cg5 rc2`、无 `cg15 rc3` 作 mask（仅 0.4.8-rc 变更条目以「原 `cg15 rc3`」叙述）。
- **别名/IDL**：`contract-cfx-aliases.md`/`cfx-aliases.txt` monitor mask rc=2（4 行）、cg4/cg5/cg15 rc 交换、`cfx_hart` cg8 新名 5 条、无 current intr mask；`idl_exec.py` `if cg == 4` 读入口在位、`CG15_ASYNC_INTR_MASK=2`。
- **范围**：`git status --porcelain -uall` 14 文件，与完成区「修改文件」逐行对账一致；无引擎/内核/`tests/arch`/`tests/inst`/LLVM 改动；变更记录 hunk 经 `git diff -U0` 核为**纯新增**，历史条目未改。

**失败项（阻断）**
1. `.tao/contracts/contract-syscall.md:116`：「返回的 cfx / 运行模式 / `IP` 取自当前 cfx 的出口意图（`cg5 rc1`/`rc0`/`rc2`）」——新布局 `IP` 应为 `rc3`，`rc2` 已是 escape intr mask。**语义错**。
2. `.tao/contracts/contract-syscall.md:119`：`cg4 rc0`–`rc3` 字段序仍写 `…/excp_cause_ip/excp_prev_intr_mask`（旧序），应为 `…/excp_prev_intr_mask/excp_cause_ip`。**语义错**。
3. `.tao/contracts/contract-semihosting.md:71`：「后者先把 `cg5 rc2` 写为 `excp_cause_ip + 4`」应为 `cg5 rc3`。**语义错**。
   —— 三处均属验收 4「契约与新布局一致」/任务 D 的违反；8 门控在我重跑下仍 rc=0，说明该模式未被门控覆盖，不能据此放行。
4. **范围项未完成**：任务 B 要求 DADAO-22 的 `cg4/cg5/cg15` 数字引用改**寄存器名**，实测 L11 仍为 `cg5 rc3`/`rc3` 数字、L309 仍写 `prev_ip`（显示名已改 `cause_ip`）；其 0.8.2 变更条目同时写「内容无变化」与「返回地址引用已同步」，自相矛盾。

**非阻断 finding（交 architect 定夺）**：① 本件改版后 `spec/IDL-ISA…`（L312/L354/L355/L356）、`spec/SimRISC-11`（L86）、`spec/DADAO-23`（L53）仍为旧布局（`cg5 rc2` 返回地址、monitor `cg15 rc3` 掩码）——任务书 E 未点名、ADR-0065 规范落点亦未含，是否补件由 architect 决定；② 证据脚本 `check_contracts` 的 grep 未含 contract-semihosting 的 `cg5 rc2` 模式（脚本各断言本身均有可达 FAIL，4 组注入/还原真实通过）。

**判决：Needs Revision**（失败项 1–3 为契约语义不一致；4 为任务书范围项未完成）。

### 第 2 轮 reviewer 验收

**重跑（本人执行）**：8 门控逐条 `make <t>`（numbering/drift/changelog/manifests-guard/cfx-aliases/contract-spec-facts/knowledge-refs/dirs）**全 rc=0**；运行期证据目录内 `run.sh` → `RESULT: PASS`、**exit=0**（11 检查 + 4 组注入/还原）；`python3 idl/tools/idl_exec.py --self-test` → **219/219**、exit=0。

**四条阻断复查（逐条读原文，非只 grep）**：① `contract-syscall.md:116` 出口意图已改 `（`cg5 rc1`/`rc0`/`rc3`）` ✅；② `contract-syscall.md:119` 字段序已改 `…prev_intr_mask/excp_cause_ip` ✅；③ `contract-semihosting.md:71` 已改 `cg5 rc3` ✅；④ DADAO-22 L11 改 `cfx_⟨cfxname⟩_excp_escape_ip`/`excp_cause_ip`、L309/L310 改寄存器名、0.8.2 条目改「同步版本与寄存器名引用，语义无变化」（不再自相矛盾）✅。

**旧模式 grep（in-scope 文档正文）**：作返回地址的 `cg5 rc2`、`prev_ip`、monitor `cg15 rc3` 作掩码 **0 命中**；仅历史变更条目（DADAO-22 L735 等）命中，属豁免。**抽查新布局一致**：D12 §5.3 步2 `inner_inst_pointer ← cg5 rc3`、DADAO-22 §1 `cfx_⟨cfxname⟩_excp_escape_ip`、contract-see §4/§6.2 `cg5 rc3`、contract-syscall §2 `cg5 rc3` —— 返回地址全链一致。

**延后清单核对**：IDL-ISA L312/354/355/356、SimRISC-11 L86、DADAO-23 L42/52/53 行号属实且三册 `git diff` 为空（本件未改）；「遗留」写明「待用户定版本后另立任务」，**未**写成已同步 ✅。

**范围/版本**：14 文件与完成区逐行一致，无引擎/内核/`tests/arch`/`tests/inst`/LLVM 改动；三册变更记录删除行全在附录起始行之前（旧 D12=1178/D22=725/Kaiwu=634，删除行最大 1152/309/406）⇒ 历史条目未改；版本 0.8.2 / 0.8.2 / 0.4.8-rc ✅。

**非阻断 finding（交 architect 收尾改）**：① 延后清单漏 `spec/DADAO-23:26`（`cg15 rc3` 掩码 + `trap` 抄 `cg5 rc3` + `escape` 按 `rc3` 恢复；同册 42/52/53 已列、26 未列）；IDL-ISA 的 `cfx_escape_enter` 实跨 L310–313，清单只写 312（语义已覆盖、行号不全）。② `IDL-ISA:409` 的 `excp_cause_info（cg5 rc4）` 属 0.8.1 时代遗留、非本件引入。③ 证据脚本 `check_contracts` 的 grep 仍未覆盖 contract-semihosting 的 `cg5 rc2` 模式（脚本各断言均有可达 FAIL，非凑绿）。

**判决：Accepted**（四条阻断已修且我重跑全绿；上列 3 条为非阻断 finding，按文档级处理）。
