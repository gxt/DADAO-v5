# m20-spec-008: 异常进入自动屏蔽 + cfx 现场寄存器重排（规范/契约/IDL）

**模块**：spec
**项目里程碑**：M20
**依赖**：`ADR-0065`（Accepted）、`m20-spec-006`（几何收敛已合入）
**可并行分片**：否（同改 DADAO-12/22/Kaiwu + 契约 + IDL，单写者）
**预估**：1–2 天
**档位**：大改（复核 ≤60 min）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待填）
