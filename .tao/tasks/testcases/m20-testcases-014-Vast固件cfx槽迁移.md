# m20-testcases-014: Vast 固件 cfx 槽迁移（hmon/smon/perm_hypv 现场 cg4/cg5）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-spec-002`（已合入：`spec/DADAO-12` §3.5–§3.6、`.tao/contracts/contract-cfx-aliases.md` §2.1 新口径）、`m20-idl-001`（已合入：IDL cfx 语义迁移）、`m20-testcases-013`（已验证：Tiny 固件已迁，本件是它的 Vast 镜像）
**可并行分片**：否（单一固件源文件集 + 单构建路径；与 `m20-testcases-006` 分工不重叠文件，见背景）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证

## 背景

`m20-testcases-013` 只迁了 Tiny 的 `tests/ee-tiny/cfx_hmon_tiny.S`，**Vast 的固件没迁**，仍用旧槽。`qemu-002` 复核发现：当前 master 上任何 Vast 裸机探针（含 `tests/arch` 的 Vast 腿）会在 hmon 入口命中保留槽而 `CFXREG` 死循环。

新口径（`m20-spec-002` 已决，`.tao/contracts/contract-cfx-aliases.md` §2.1 模板展开）：入口记录与原因字段在 **cg4**（`rc0`–`rc5`，`rc6+` 保留），出口意图在 **cg5**（`rc0`–`rc3`，`rc4+` 保留）。即：

| 语义 | 别名 | 新口径 |
| --- | --- | --- |
| cause id | `cfx_*_excp_cause_id` | `cg4 rc4` |
| cause ip（prev ip） | `cfx_*_excp_cause_ip` | `cg4 rc2` |
| cause info | `cfx_*_excp_cause_info` | `cg4 rc5` |
| escape ip | `cfx_*_excp_escape_ip` | `cg5 rc2` |

**关键易漏点（审阅须核对语义，不能只靠 grep）**：`cg5 rc2` 在旧口径下是「prev ip（cause ip）」，在新口径下是「escape ip」。故旧 `cg5 rc2`（读 prev ip）**必须迁到 `cg4 rc2`**，而旧 `cg5 rc10`（escape ip）迁到 `cg5 rc2`。若只按「旧槽 grep `cg5 rc4|rc5|rc8|rc9|rc10|rc11`」过滤，`cg5 rc2` 不会被命中——必须逐条核对下表语义映射。

同目录 `hmon_k0_vast.S`、`smon_k0_vast.S`、`power_vast.S` 已经迁好（无 `cg5 rc4/rc5/rc8…rc11` 旧槽，`smon_k0_vast.S:308` 已是 `cg5 rc2` escape ip），**不在本件范围**，只作为新口径参考。

与 `m20-testcases-006` 分工：本件（014）只做 `tests/ee-vast/**` + `tests/shared/asm/perm_hypv.inc` 的槽位与相应注释；006 做 `tests/inst/11-cfx`、`tests/arch` 的向量与签名。`perm_hypv.inc` 是 006 的 `tests/arch` 探针所 `#include` 的共享头，本件只迁它的槽位，不碰 `tests/arch/**` 本体。

## 范围

四个文件里的所有旧槽访问与相应注释（逐文件逐行，见下）；`probe_kernel_k0_vast.S` 只有注释、无 `cfx2rd/cfx2rc` 指令 ⇒ 只改注释。**不改** `spec/`、契约、引擎、`Makefile`、`tests/inst/**`、`tests/arch/**`。

**旧→新映射（逐文件逐行）**：

| 文件 | 行 | 旧 | 新 | 语义 |
| --- | --- | --- | --- | --- |
| `tests/ee-vast/hmon_vast.S` | 51 | `cfx2rd cfx_hmon, cg5, rc4` | `cg4 rc4` | cause_id |
| `tests/ee-vast/hmon_vast.S` | 55 | `cfx2rd cfx_hmon, cg5, rc5` | `cg4 rc5` | cause_info |
| `tests/ee-vast/hmon_vast.S` | 116 | `cfx2rd cfx_hmon, cg5, rc2` | `cg4 rc2` | cause_ip（prev ip） |
| `tests/ee-vast/hmon_vast.S` | 122 | `cfx2rc cfx_hmon, cg5, rc10` | `cg5 rc2` | escape_ip |
| `tests/ee-vast/smon_vast.S` | 43 | `cfx2rd cfx_smon, cg5, rc4` | `cg4 rc4` | cause_id |
| `tests/ee-vast/smon_vast.S` | 47 | `cfx2rd cfx_smon, cg5, rc5` | `cg4 rc5` | cause_info |
| `tests/shared/asm/perm_hypv.inc` | 78 | `cfx2rd cfx_hmon, cg5, rc10` | `cg5 rc2` | escape_ip（读返回点） |
| `tests/shared/asm/perm_hypv.inc` | 80 | `cfx2rc cfx_hmon, cg5, rc10` | `cg5 rc2` | escape_ip（写返回点） |

**相应注释（同迁）**：

- `hmon_vast.S` L22（`cg5 rc4 = cause id, cg5 rc5 = boot magic`）、L30/L104/L120（`cg5 rc10` 返回点）、L123（`返回点 = rc10`）、L51/L55/L116 行尾 `（新布局 rc4/rc5/rc2）` 标注——后三处的「新布局」标注与 `cg5` 前缀矛盾（新布局是 `cg4`），须一并改为 `cg4`/`cg5 rc2` 口径。
- `smon_vast.S` L43/L47 行尾 `（R3: rc4/rc5）` 标注。
- `probe_kernel_k0_vast.S` L5（`smon's escape cfx_smon（cg5 rc10 = kernel_base）`）——仅注释，`cg5 rc10` → `cg5 rc2`。
- `perm_hypv.inc` L75（`返回点取 cg5 rc10`）。

> 注：`hmon_vast.S` 由 `make build-bootrom` 产出 `hmon.elf` / `hmon_inst.elf`（`HMON_FAULT_POLICY=0/1` 两个变体）与 `bootrom_vast.bin`；`smon_vast.S` 产出 `smon.elf`。`perm_hypv.inc` 不参与 `build-bootrom`，它由 `tests/arch` 探针装配时 `#include`（其消费侧归 006，本件只保证 `.inc` 自身槽位迁移 + 可装配）。

## 验收

1. `tests/ee-vast/**` + `tests/shared/asm/perm_hypv.inc` 内旧槽 grep = 0（`cg5 rc4|rc5|rc8|rc9|rc10|rc11`）；且语义逐条对上表：`cg4 rc4/rc2/rc5` 各就位，`cg5 rc2` 只出现在 escape_ip（hmon_vast L122、perm_hypv L78/L80），不再出现旧 `cg5 rc2` 读 prev ip。
2. `make build-bootrom` rc=0（真实退出码，非 `tee` 吞码；需先 `install-host`）；`bootrom_vast.bin` 随改动重生成，哈希与改动前不同。
3. 用 Vast 探针（`check-arch-smoke` 的 Vast 腿，或单例 Vast 镜像）验证不再 CFXREG 死循环；明确披露修前该探针确实挂死（给出命令/超时证据），修后转绿。
4. 证据脚本落运行期证据目录内 `run.sh`，含「注入旧槽（如 `cg4 rc4` 改回 `cg5 rc4`，或 `cg5 rc2` 改回 `cg5 rc10`）⇒ FAIL → `cp`+md5 还原 → 回绿」至少 1 路可达 FAIL。
5. 不改 `spec/`、契约、引擎、`Makefile`、`tests/inst/**`、`tests/arch/**`；`git status` 变更集 == 本件 4 个文件 + 任务书。

## 约束

独立 worktree（分支 = `m20-testcases-014`）；不提交 git；术语 bank = 寄存器组；BootROM 生成物用官方 `make build-bootrom` 重生成，禁手改二进制/hex；只动任务书列出的 4 个文件（越界披露）。

## 完成区

**测试结果**：证据脚本 `run.sh` rc=0，22/22 CHK PASS：旧槽 grep=0；语义 3 处 `cg5 rc2` 全为 escape_ip；`make build-bootrom` rc=0；修后 Vast 单例 `m5_semi_exit` PASS（exit=19）；修前反向注入私建 BootROM 1 s 超时且 12258 个 PC 样本钉在 hmon 入口；两路注入（A 旧槽 grep 红、B 旧 prev ip `cg5 rc2` 语义红、grep 抓不到）均检出并 `cp`+md5 还原回绿。
**修改文件**：`tests/ee-vast/hmon_vast.S`（3 条槽 + 5 处注释 + 3 处行尾标注）、`tests/ee-vast/smon_vast.S`（2 条槽 + 行尾标注）、`tests/ee-vast/probe_kernel_k0_vast.S`（L5 注释）、`tests/shared/asm/perm_hypv.inc`（L78/L80 + L75 注释）；另任务书归档。BootROM 由官方 `make build-bootrom` 重生成，未手改。
**验收结果**：
- 旧槽 grep（`cg5 rc4/rc5/rc8…rc11`，`tests/ee-vast/**` + `perm_hypv.inc`）=0；`cg5 rc2` 仅 hmon L122（写 escape ip）、perm L78/L80（读/写 escape ip）；prev ip= hmon L116 的 `cg4 rc2`。
- `bootrom_step5.bin` md5 `93408bba…`→`0423d3a2…`；`bootrom_vast.bin` `555f952e…`→`2306d52e…`（其 smon 段同源）。反汇编：hmon 四槽 = `excp_cause_id/cause_info/cause_ip/escape_ip`，smon 两槽 = `excp_cause_id/cause_info`；`perm_hypv.inc` smoke 装配 escape 槽 = `cfx_hmon_excp_escape_ip` ×2。
- 修前挂死：反向注入 4 槽私建 BootROM md5 恰为旧 `93408bba…`；`-M kaiwu-vast` QEMU `timeout 1` rc=124，`-d cpu` 12258 个样本 `PC: 00000fff00000000`（hmon 入口，CFXREG 自陷循环）。修后同一探针 rc=0、PASS/exit=19。
- 全量 `run_m5_e2e`（非门控，补充）：6/10 PASS；4 红全在 `tests/arch`（`cfx_llc` 已删别名、`m5_trap_escape` 仍用旧 `cg5 rc4/rc10`、旧 cfxperm 期望），归 `m20-testcases-006`，非本件。
- 注入 A `cg4 rc4`→`cg5 rc4`：源 md5 `ddd43701…`→`c37c9a79…`，grep 检出后 `cp`+md5 还原 `ddd43701…`；注入 B `cg4 rc2`→`cg5 rc2`：→`fa402e2d…`，grep 仍 0、语义检出，还原 `ddd43701…`；重建 BootROM md5 复原 `0423d3a2…`。
- 变更集 = 4 个源文件 + 任务书；`spec/`、契约、引擎、`Makefile`、`tests/inst/**`、`tests/arch/**` 改动 0。
**新发现/坑**：① 旧 `cg5 rc2`（prev ip）在新口径是 escape ip，旧槽 grep 对该漏迁完全失明，必须语义核对；证据脚本 7B 专门注入此路径。② `bootrom_vast.bin` 也引用 `smon_vast.elf`，故 smon 迁移会一并改其哈希（并非只改 Tiny hmon）。③ CFXREG 自陷循环在 QEMU `-d int` 无输出，需 `-d cpu` 看 PC 钉在 hmon 入口。④ `tests/arch` 旧槽/旧别名未迁前，全量 m5 腿仍有 4 红。
**遗留问题**：全量 `run_m5_e2e` 的 4 红（`m5_perm_mask_cfxperm`/`m5_perm_unimpl_cfxreg`/`m5_perm_badcombo_cfxreg`/`m5_trap_escape`）待 `m20-testcases-006` 迁 `tests/arch` 后复跑；`check-arch-smoke` 未跑（同一 baseline 红 + 长门控），验收 3 已按「单例 Vast 镜像」口径完成。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 旧 `cg5 rc2` 是 prev ip，新口径是 escape ip，grep 抓不到 hmon L116 | ✅已修 | L116 `cg5 rc2`→`cg4 rc2`；L122 `cg5 rc10`→`cg5 rc2` | 语义检查 3 处全为 escape_ip；注入 B（`cg4 rc2`→`cg5 rc2`）grep=0 但语义必红 |
| 注释仍有旧槽/旧返回点说法 | ✅已修 | hmon L22/L30/L104/L120/L123 与三处行尾、smon 两处行尾、probe L5、perm L75 | `rc10` 仅剩 perm L49 的 `cg3 rc15`（原 rc10，无关）；旧槽 grep=0 |
| `perm_hypv.inc` 只改槽位是否仍可装配 | ✅已核 | 未改结构，仅两条指令 + 注释 | 宏 smoke 装配 rc=0，反汇编 `excp_escape_ip` ×2 |
| BootROM 可复现且确为旧槽 | ✅已核 | 官方 `make build-bootrom` | 改造前 md5 `93408bba…`；反向注入私建 md5 与之逐字节相同 |
| 修前探针是否真挂死 | ✅已核 | 无需改代码 | 私建旧 BootROM：rc=124、12258 样本钉 hmon 入口；修后 rc=0/exit=19 |
| 全量 m5 腿 4 红是否本件引入 | ✅已归因 | 不改 `tests/arch`（越界） | 红因：`cfx_llc` 已删别名、源内旧 `cg5 rc4/rc10`、旧期望；均属 006 |
| 是否越界/夹带运行期路径 | ✅已核 | 无 | `git status` 仅 4 源文件 + 任务书；完成区未写运行期路径 |

**判决**：槽位、注释、BootROM、Vast 单例与两路注入均过；剩余 4 红为 `tests/arch` 待 006，已披露，状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑记录（全部本人执行，仓库根；无失败重试）**
- 证据脚本：仓库根执行运行期证据目录内的 `run.sh` → `EXIT=0`，`^CHK .* PASS$` 计 22、非 PASS 行 0（22/22）；注入后复跑 `EXIT=1`；还原后再复跑 `EXIT=0`、22/22。
- 旧槽 grep：`grep -rnE 'cg5, *rc(4|5|8|9|10|11)|cg5 rc(4|5|8|9|10|11)' tests/ee-vast/ tests/shared/asm/perm_hypv.inc` 无命中（rc=1）。`cg5 rc2` 指令全范围仅 3 处且均为 escape_ip：hmon L122 写、perm L78 读 / L80 写；prev ip = hmon L116 `cg4 rc2`；cause_id/cause_info = hmon L51/L55、smon L43/L47 `cg4 rc4/rc5`；probe L5 注释已迁。逐条对 `spec/DADAO-12` §3.5（cg4 rc2=prev ip、rc4=cause id、rc5=cause info）/§3.6（cg5 rc2=escape ip，rc4+ 保留）一致。
- 反汇编（最终产物）：hmon.elf `excp_cause_id/cause_info/cause_ip/escape_ip` 各 1；smon.elf `cause_id/cause_info` 各 1；perm 宏 smoke 装配 `excp_escape_ip` ×2。
- 构建：`make build-bootrom` rc=0（脚本 `build-bootrom expected_rc=0 actual_rc=0`）；`bootrom_step5.bin` `93408bba…`→`0423d3a2…`；`bootrom_vast.bin` 现 `2306d52e…`（含迁移后 smon 段）。
- 修前挂死：反向注入私建 BootROM md5 = `93408bba…`（与改动前实测逐字节同），QEMU `timeout 1` rc=124、`PC: 00000fff00000000` 样本 12560（判据 ≥1000）；修后同探针 `m5_semi_exit` PASS exit=19。
- 独立注入（本人做，非脚本自带）：smon `cg4 rc4`→`cg5 rc4` + hmon `cg4 rc2`→`cg5 rc2` ⇒ `run.sh` `EXIT=1`，`old-slot-grep` 与 `semantic-slot-map` 均 `expected_rc=0 actual_rc=1 FAIL`（旧 prev ip 那路 grep 抓不到、由语义检查判红）；`cp -p` 还原后 4 文件 md5 与注入前快照 `diff` rc=0。
- 全量 `run_m5_e2e` 本人复跑：`Results: 6/10 passed, 4 failed`，红名单与完成区一致。

**约束核验**：`git status --porcelain -uall` 前后快照逐行相同 = 4 源文件 + 任务书；`spec/ contracts/ idl/ tools/ Makefile tests/inst tests/arch` 改动 0；无提交、无越界；完成区 14 行（≤30）、该轮审阅 ≤40 行；任务书无运行期路径，术语 bank=寄存器组 无违规。

**4 红归因（本人复核，均 006 范围，非本件漏改）**：`m5_perm_unimpl_cfxreg` 汇编错 `trap cfx_llc`（DADAO-12 已删该别名）；`m5_trap_escape` 源内仍 `cg5 rc10`/`cg5 rc4` 且 `-d cpu` 撑爆；`m5_perm_mask_cfxperm` 测试自读 `cg5 rc5`/`cg5 rc2`（旧 prev ip）；`m5_perm_badcombo_cfxreg` 不含旧槽、不 include perm_hypv.inc，同固件下 `m5_perm_reserved_illi` PASS（cause=ILLI 证明 fault-record 路径正常），红在 `cg6 rc63`→CFXREG 落点/期望，且改动前该探针即挂死（本件改动前基线同样为红）。

**finding（不阻断）**：① `tests/ee-vast/power_vast.S:97` 注释仍写 `cfx_hmon cg5 rc2 (prev ip)`，与 §3.5 矛盾——该文件任务书明列范围外且指令侧无旧槽，建议 architect 交 006/顺手件改注释。② 完成区 `bootrom_vast.bin` 改前 `555f952e…` 无法从 HEAD 基线源复现（本人用基线 smon + 当前 tiny hmon 复现得 `8c2b60b7…`；同配方当前源得 `2306d52e…` 与产物逐字节同），疑为改动前遗留旧构建产物哈希，「哈希与改动前不同」判据成立、非门控值。③ PC 样本完成区 12258 vs 本人 12560（运行期抖动，判据 ≥1000）。④ `m5_perm_badcombo_cfxreg` 红因完成区写作「旧 cfxperm 期望」不甚准确，归 006 的结论不变。

**判决：Accepted** —— 验收 1–5 在本人重跑下全部通过（22/22、rc=0、注入必红、还原回绿），约束无违反。
