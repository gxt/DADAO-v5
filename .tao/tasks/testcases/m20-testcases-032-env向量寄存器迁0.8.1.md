# m20-testcases-032: env-smon/umon 向量寄存器迁 0.8.1（`rc8/rc10`→`rc14/rc15`，收口 `ISS-m20-045` 的 S/U 全红）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-spec-003`（0.8.1 现场寄存器重排已冻结：cg0/cg2/cg3 的 `<mode>_switch_run_mode`/`<mode>_excp_vector` 迁 `rc14`/`rc15`、`rc8`/`rc10` 归 reserved；`cg4`=同步入口现场、`cg5`=出口意图）；`m20-testcases-029`（arch 载体按运行模式落位 + env 交付链）；`m20-qemu-004`（QEMU 0.8.1 寄存器面，`cfx_mode_reg` 对 `rc8`/`rc10` 返回 NULL ⇒ `CFXREG`）
**可并行分片**：否（同改 `env-smon/env.S` + `env-umon/env.S`，单一写者）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（主控机；`arch-cache-001 --mode smon/umon` 派 qemu 本机）

## 背景 / 问题根源

`ISS-m20-045`（`m20-testcases-031` 复核逐行核实）：`tests/arch` 的 smon/umon 载体在 qemu 上 **S/U 全红（rc=183）**，hmon 腿绿。根因是 **0.8.1 现场寄存器重排**后，`common/env-{smon,umon}/env.S` 仍写**旧向量号**：

- `spec/DADAO-12 §3.4` L379/L381：`cg3 rc8`/`rc10` 已是 **reserved ⇒ `CFXREG`**；L387 写明 `rc14`/`rc15` 由原 `rc8`/`rc10` 迁入（迁移记在 0.8.0 条目 L1222）。
- QEMU `helper.c` 的 `cfx_mode_reg()` L2201–2211 对 `rc8`/`rc10` 返回 NULL ⇒ `CFXREG`（L2304 注释「A software write is CFXREG」）。
- `env-smon/env.S` **L55** `_start` 首个动作就是 `cfx2rd cfx_hmon, cg3, rc10`（`rc10` = reserved）⇒ 环境**尚未进入降模式**即 `CFXREG`，body 从未运行。
- `env-hmon/env.S` **不写向量**（无 `cfx2rd`/`cfx2rc` 的向量引用，只有经 `cfx_perm.inc` 的掩码/deleg）⇒ 只有 hmon 腿绿。

## 范围

- `tests/arch/common/env-smon/env.S`（主目标）
- `tests/arch/common/env-umon/env.S`（主目标）
- `tests/arch/common/env-MIGRATION.md`（若缺本次 0.8.1 迁移记录，同笔补一行）
- `tests/arch/common/env/cfx_perm.inc` **仅在逐条核对发现 0.8.1 命中时**（预计不涉及——它只碰 `rc0`–`rc3` 掩码 + `cg3 rc12` deleg，均未迁）

**不要动**：`env-hmon/env.S`（它不写向量）、`ISS-m20-043/044`（hart/pmem 红）、PTW 载体（031 已处理）、spec/契约/QEMU/RTL/引擎。

## 逐条对照（以 spec 为准，不以 QEMU 实现为准）

`common/env-{smon,umon}/env.S` 内**全部** `cfx2rd`/`cfx2rc` 引用逐条核对如下（「出处」= 新号在 `spec/DADAO-12` 的定义行；「旧号→新号」以 0.8.1 正文为准）。

### Class A —— `<mode>_switch_run_mode` / `<mode>_excp_vector`（`rc8`/`rc10`→`rc14`/`rc15`），**必改，14 处**

`rc14`/`rc15` 出处：cg0 L324/L325、cg2 L366/L367、cg3 L384/L385；`rc8`/`rc10` reserved 出处 cg0 L320/L322、cg2 L362/L364、cg3 L379/L381；说明行 cg0 L327 / cg3 L387；rc15 初值/写入口径 cg3 L389–392。

| # | 文件:行 | 旧引用 | 寄存器语义 | 新引用 |
|---|---|---|---|---|
| 1 | env-smon L55 | `cfx2rd cfx_hmon, cg3, rc10` | 存固件 `hypv_excp_vector` | `cg3, rc15` |
| 2 | env-smon L68 | `cfx2rc cfx_umon, cg2, rc10` | `supv_excp_vector`=env_supv_fault | `cg2, rc15` |
| 3 | env-smon L70 | `cfx2rc cfx_umon, cg2, rc8` | `supv_switch_run_mode`=3(hypv) | `cg2, rc14` |
| 4 | env-smon L75 | `cfx2rc cfx_hmon, cg2, rc10` | `supv_excp_vector`=env_hypv_return | `cg2, rc15` |
| 5 | env-smon L77 | `cfx2rc cfx_hmon, cg2, rc8` | `supv_switch_run_mode`=3 | `cg2, rc14` |
| 6 | env-smon L82 | `cfx2rc cfx_hmon, cg3, rc10` | `hypv_excp_vector`=env_supv_entry | `cg3, rc15` |
| 7 | env-smon L84 | `cfx2rc cfx_hmon, cg3, rc8` | `hypv_switch_run_mode`=2(supv) | `cg3, rc14` |
| 8 | env-smon L108 | `cfx2rc cfx_hmon, cg3, rc10` | 还原固件 `hypv_excp_vector` | `cg3, rc15` |
| 9 | env-umon L126 | `cfx2rc cfx_umon, cg0, rc10` | `user_excp_vector`=env_user_fault | `cg0, rc15` |
| 10 | env-umon L128 | `cfx2rc cfx_umon, cg0, rc8` | `user_switch_run_mode`=3 | `cg0, rc14` |
| 11 | env-umon L133 | `cfx2rc cfx_hmon, cg0, rc10` | `user_excp_vector`=env_hypv_return | `cg0, rc15` |
| 12 | env-umon L135 | `cfx2rc cfx_hmon, cg0, rc8` | `user_switch_run_mode`=3 | `cg0, rc14` |
| 13 | env-umon L140 | `cfx2rc cfx_hmon, cg3, rc10` | `hypv_excp_vector`=ENV_UENTRY | `cg3, rc15` |
| 14 | env-umon L142 | `cfx2rc cfx_hmon, cg3, rc8` | `hypv_switch_run_mode`=0(user) | `cg3, rc14` |

### Class B —— 故障现场读（`cg5`→`cg4`），**应改，3 处**

0.8.1 把入口记录/原因从 `cg5` 迁到 `cg4`（L1202）：`cg4 rc2`=excp_cause_ip（L402）、`cg4 rc4`=excp_cause_id（L404）；`cg5` 现为出口意图 `rc0`–`rc3`（L431–434）、`rc4+` reserved（L427/L436）。故故障处理器里读 `cg5 rc2`/`cg5 rc4` 是**陈旧引用**（`cg5 rc4` 已 reserved ⇒ 会 `CFXREG`；`cg5 rc2` 现为 escape_ip，语义不符）。

| # | 文件:行 | 旧引用 | 寄存器语义 | 新引用 |
|---|---|---|---|---|
| 15 | env-smon L97 | `cfx2rd cfx_hmon, cg5, rc2` | 记 cause_ip | `cg4, rc2` |
| 16 | env-umon L149 | `cfx2rd cfx_umon, cg5, rc2` | 记 cause_ip | `cg4, rc2` |
| 17 | env-umon L151 | `cfx2rd cfx_umon, cg5, rc4` | 记 cause_id | `cg4, rc4` |

> **Class B 不阻断「正常跑通」**：这三处只在 body 触发同步故障时才执行（`env_supv_fault`/`env_user_fault`）；正常 PASS 路径不经过。但它仍是 0.8.1 陈旧引用，属「逐条核对」范围，须一并改。改时**据 §5.2/§3.5 核实**：故障的 `cg4` 现场写在**目标 cfx**（`trap cfx_umon` ⇒ 写 `cfx_umon` 的 `cg4`），而 env-smon L97 读的是 `cfx_hmon` 的——若实测目标 cfx 与所读 cfx 不一致，据实登记（不擅自改 cfx 名），并在完成区注明是否为本件引入。

### Class C —— cfx 专属寄存器，**不变，2 处**（列出以便核对完整）

| # | 文件:行 | 引用 | 寄存器语义 | 判定 |
|---|---|---|---|---|
| 18 | env-umon L88 | `cfx2rc cfx_ptw, cg12, rc0` | TLB 失效命令（§4.5 L552） | cfx_ptw 专属，0.8.1 未迁，**不动** |
| 19 | env-umon L114 | `cfx2rc cfx_cache, cg8, rc9` | cache ctrl（§4.6 L630） | cfx_cache 专属，0.8.1 未迁，**不动** |

### 共享 `cfx_perm.inc` —— 不受 0.8.1 影响（预计不动）

只写 `rc0`–`rc3`（四类来源掩码，0.8.1 未迁）与 `cg3 rc12`（`hypv_cg_reg_deleg`，L383 未迁），**无 `rc8`/`rc10`/`cg5` 引用**。逐条核对若确认无命中即不改。

## 接口规范（目标形态）

1. env-smon/env.S 与 env-umon/env.S 的**向量写入/读取全部迁到 `rc14`/`rc15`**，故障现场读迁到 `cg4 rc2`/`cg4 rc4`（上表 Class A/B 共 17 处，**逐一改**，不得只改首条 L55）。
2. 语义**零改动**：`switch_run_mode` 的值（2=supv / 0=user / 3=hypv）、`excp_vector` 的目标（env_supv_entry / env_hypv_return / env_user_fault / ENV_UENTRY）、降/升模式次序、权限准备/收窄逻辑一律不变——**只换寄存器号**。
3. `env-MIGRATION.md`：当前 56 行只有 `m16-testcases-015` 的模式迁移记录，**缺 0.8.1 的 rc8/rc10→rc14/rc15（及 cg5→cg4）记录**。若复核确认缺失，在「已迁移」段补一行（本任务号 + 迁移内容 + spec 出处）。
4. 不改 `env-hmon`、不改 `cfx_perm.inc`（除非核对命中 0.8.1）、不改 spec/契约/QEMU/RTL。

## 验收标准

1. **修前/修后对照**：`arch-cache-001 --mode smon`（qemu）修前 rc=183 且 cpu log 首个 `cfx2rd cfx_hmon, cg3, rc10` 触发 `CFXREG`；修后给出**新 rc**（若绿 = rc=0，若仍红 = 新的实际根因，见下）。**至少 3 条 smon + 3 条 umon** 用例修前/修后对照（可取材 `arch-cache-001`/`arch-time-001`/`arch-umon-011` 各在 smon/umon 跑一次；对照表列 case/mode/platform/修前 rc/修后 rc/判读）。
2. **S/U 能否真绿——如实记录，不强行转绿**：本件修复的是**已核实的首个阻塞点**（`_start` 首条 `rc10` 读 ⇒ `CFXREG`），它是 S/U 转绿的**必要**条件；**是否充分不保证**——body 在 supv/user 下以 `cfx=cfx_hmon(3)` 从 hmon SRAM 取指，若 `cfxexe` 两轴（cfx 轴 + 模式轴）掩码不放行、或权限准备/收窄后仍有第二处阻塞，则修后 S/U 会以**不同 rc** 继续红。此时必须：把新 rc + cpu log 定位的新根因**逐条如实登记**，并登记 `issues-m20.yaml`/相关 issue；**不得**为变绿改语义、改用例判据、改 spec 期望值。若本件修后 S/U 真绿，同样逐条贴 rc=0 证据。
3. **门控 rc=0**：`run_arch --self-test`、`check-tests-index` 均 rc=0。
4. **注入（可达 FAIL + 还原回绿）**：把某处 `rc15`（如 env-smon L55 的 `rc15`）改回 `rc10` ⇒ 回到 `CFXREG` 形态（qemu rc=183 且 cpu log 该指令 `CFXREG`）可复现、非零 rc；`cp` + md5 还原 ⇒ 回绿（或回到修后稳定形态）。
5. **证据**：运行期证据目录内固定名 `run.sh`（不写运行期路径），逐条断言真实命令 + 退出码，禁转述；每条断言有可达 FAIL。

## 约束

独立 worktree（分支 = `m20-testcases-032`）；不提交 git；不改 spec/契约/QEMU/RTL/引擎/step5 固件；只动 `tests/arch/common/env-{smon,umon}/env.S` +（必要时）`env-MIGRATION.md`/`env/cfx_perm.inc`；`env-hmon`、`machine-vast.inc`、`signature.inc`、`env.lds`、`sram.py`、驱动 **只读复用不写**；还原一律 `cp`+md5；术语 bank = 寄存器组。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（工程师自审 subagent 的意见、问题、判决及 finding 处置）

#### 第 1 轮 reviewer 验收
（审查者独立验证的重跑记录、约束核验、判决；Needs Revision 返工后，下一轮标 `第 2 轮`）
