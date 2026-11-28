# m20-testcases-014: Vast 固件 cfx 槽迁移（hmon/smon/perm_hypv 现场 cg4/cg5）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-spec-002`（已合入：`spec/DADAO-12` §3.5–§3.6、`.tao/contracts/contract-cfx-aliases.md` §2.1 新口径）、`m20-idl-001`（已合入：IDL cfx 语义迁移）、`m20-testcases-013`（已验证：Tiny 固件已迁，本件是它的 Vast 镜像）
**可并行分片**：否（单一固件源文件集 + 单构建路径；与 `m20-testcases-006` 分工不重叠文件，见背景）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
