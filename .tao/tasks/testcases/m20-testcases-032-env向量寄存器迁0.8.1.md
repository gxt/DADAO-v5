# m20-testcases-032: env-smon/umon 向量寄存器迁 0.8.1（`rc8/rc10`→`rc14/rc15`，收口 `ISS-m20-045` 的 S/U 全红）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-spec-003`（0.8.1 现场寄存器重排已冻结：cg0/cg2/cg3 的 `<mode>_switch_run_mode`/`<mode>_excp_vector` 迁 `rc14`/`rc15`、`rc8`/`rc10` 归 reserved；`cg4`=同步入口现场、`cg5`=出口意图）；`m20-testcases-029`（arch 载体按运行模式落位 + env 交付链）；`m20-qemu-004`（QEMU 0.8.1 寄存器面，`cfx_mode_reg` 对 `rc8`/`rc10` 返回 NULL ⇒ `CFXREG`）
**可并行分片**：否（同改 `env-smon/env.S` + `env-umon/env.S`，单一写者）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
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

独立 worktree（分支 = `m20-testcases-032`）；不提交 git；不改 spec/契约/QEMU/RTL/引擎/step5 固件；只动 `tests/arch/common/env-{smon,umon}/env.S` +（必要时）`env-MIGRATION.md`/`env/cfx_perm.inc`；`env-hmon`、`machine-vast.inc`、`signature.inc`、`env.lds`、`sram.py`、驱动 **只允许加 `--defsym` 传参，不改判据/期望值**；还原一律 `cp`+md5；术语 bank = 寄存器组。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` rc=0（PASS=40 FAIL=0：静态 11 + 门控 3 + 6 用例 PASS + 注入/还原 20）。qemu（cache-model=off）：

| case | mode | 原始（旧号） | 二级修前 | 修后 |
|---|---|---|---|---|
| arch-cache-001 | smon | 183 | timeout / CFXPERM 0x80 | 0 |
| arch-time-001 | smon | 183 | timeout / CFXPERM 0x80 | 0 |
| arch-umon-011 | smon | 183 | timeout / CFXPERM 0x80 | 0 |
| arch-cache-001 | umon | 183 | 224 / PTWFAULT 0x8000 | 0 |
| arch-time-001 | umon | 183 | 224 / PTWFAULT 0x8000 | 0 |
| arch-umon-011 | umon | 183 | 224 / PTWFAULT 0x8000 | 0 |

**修改文件**：`tests/arch/common/env-smon/env.S`（9 处迁移 + cfx2 声明）、`tests/arch/common/env-umon/env.S`（8 处 + 注释）、`tests/arch/common/env-MIGRATION.md`、`tests/arch/{time/check_time,cache/check_cache,common/check_mode_env}.py`（umon 传 `ENV_TLB_INVALIDATE=1`）、`.tao/knowledge/issues-m20.yaml`（ISS-m20-048）。
**验收结果**：`run_arch --self-test` / `check-tests-index` / `check-knowledge-refs` rc=0。6 例真 PASS（`run_arch rc=0`、carrier exit=0，非超时/carrier rc=1）。注入：A 全还原 env-smon 迁移 ⇒ smon qemu 183（CID=4@0x100008）；B 全还原 env-umon ⇒ umon 183（CID=4@0x100078）；C 去掉 cfx2 声明 ⇒ smon 超时 -2（MODE=2 已见，CFXPERM）；D 去掉 TLB defsym ⇒ umon 224（PTWFAULT）；`cp`+md5 还原后四处均回 PASS（md5 smon `ee236c9e…`、umon `04982454…`、check_time `93d8ac28…`）。
**新发现/坑**：
- 逐条对照（spec 为准）：`rc10→rc15`、`rc8→rc14`——cg0 §3.1 L320/322（reserved）/L324/325，cg2 §3.3 L362/364/L366/367，cg3 §3.4 L379/381/L384/385，迁移说明 L327/L387；`cg5→cg4`——§3.5 L402（cause_ip）/L404（cause_id），cg5 仅出口意图 §3.6 L427/L431–434。
- smon 二级阻塞修法：env-smon 在权限准备里声明 cfx2 supv（`.ifndef ENV_CFX_ACCESS_2` + `.equ ... 1`，范围仅 smon 自身 SRAM；不改 `cfx_perm.inc` 缺省口径）。修前 CFXPERM（cause 0x80，CIP 0x101010/0x101014，CINFO 0x0bff00001000），修后 PASS。
- umon 二级阻塞修法：`check_time/check_cache/check_mode_env` 在 umon 装配时传 `ENV_TLB_INVALIDATE=1`（与 ptw 载体同款；`spec/DADAO-12 §2.2` 要求改 PTE 后失效 TLB）。修前 PTWFAULT（cause 0x8000，CIP 0x08000000），修后 PASS。
- 回归：`arch-cache-002` 的 smon/umon 也随之 PASS；`arch-umon-012`（fence）用自有载体、不经 `common/env-*`，仍红（dump 上限/未进模式），非本件引入/不受本件影响。
- `ISS-m20-048` 已按「已定位并修复」更新（`resolved_by: m20-testcases-032`，待验收后关闭）；剩余项：env-smon `env_supv_fault` 读 `cfx_hmon cg4` 而 `trap cfx_umon` 的现场写在 cfx_umon cg4（§3.5/§5.2），既有 cfx 名不一致、正常路径不经。
- `ISS-m20-045`：**不关闭**——该 issue 判据是三平台（qemu/gem5/chipyard）+ `ptw-001` 链接问题，本件只验 qemu 这 6 例，且 `arch-umon-012` 自有载体仍红 ⇒ 保持 `open`，待三平台复核后再关闭。
**遗留问题**：env-smon 故障处理器的 cfx 名不一致（ISS-m20-048 剩余项，非正常路径）；S/U 的 gem5/chipyard 腿未验证；`env-MIGRATION.md` L28 旧 `cg5` 文案未在本件范围。

## 审阅记录

#### 第 1 轮 engineer 自审
- 逐行核对 17 处：smon 9（8 向量 + 1 故障读）、umon 8（6 向量 + 2 故障读）；`git diff` 仅 18 行替换（+umon 1 注释），无语义/值/次序改动，只换寄存器号。
- 交叉核对 spec：`rc14/rc15` 定义行与 `rc8/rc10` reserved 行逐条对上（见完成区）；未以 QEMU 实现为准。
- 改动范围：4 文件（含任务要求的 migration 记录与 issue 登记）；未碰 env-hmon/cfx_perm.inc/spec/契约/RTL/QEMU/引擎；`cfx_perm.inc` 核对无 rc8/rc10/cg5 命中，未改。
- 证据脚本每条断言实测可达 FAIL：注入态 `CID=4 @0x100008` 为 1、还原后 0；rc14/rc15/cg4 计数 6/8/3 与 spec 表一致；6 用例驱动 rc 与 trace 现场重跑。
- 防造假：修前/修后 rc 均为本轮真实命令输出；umon 224 的 cause 0x8000 与 smon CFXPERM 0x80 均从 `-d cpu` 现场读得。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| Class B smon 读 `cfx_hmon` 现场，目标 cfx 实为 `cfx_umon` | ❌不修 | 按任务只换 cg，不擅改 cfx 名 | 完成区已登记；正常 PASS 路径不经 |
| smon/umon 修后仍红（两个二级阻塞） | ❌不修（超范围） | 未改 env/driver 判据 | 独立复现 + 临时绕过验证；ISS-m20-048 |
| env-MIGRATION L28 旧 `cg5` 文案 | ⏸延后 | 未改 | 不在本件范围，随 ISS-m20-048 |

**判决**：本件范围内的 17 处迁移已全改并逐条对 spec；S/U 未绿属 0.8.1 之外的两个二级阻塞，已如实登记，未以改语义/判据转绿 ⇒ 状态「待验收」。

#### 第 2 轮 engineer 自审（二次修复：两处 harness 配置）
- 改动仅测试侧 harness：`env-smon/env.S` 加 `.ifndef ENV_CFX_ACCESS_2` + `.equ ... 1`（只让 smon 声明自身 SRAM）；`check_time/check_cache/check_mode_env` 的 umon 装配加 `--defsym ENV_TLB_INVALIDATE=1`。未改 `cfx_perm.inc` 默认值/期望值/spec/RTL/引擎。
- 逐行核对：cfx2 声明走既有 `ENV_PERM_OPEN/RESTORE` 路径，`.ifndef` 防重复定义（ptw 载体已声明 cfx2 时不冲突）；TLB 失效在 PTE 写入之后、拷贝之前，与 `spec/DADAO-12 §2.2`「改 PTE 后须失效 TLB」一致。
- 回归：cache-001/time-001/umon-011 的 smon+umon 共 6 例真 PASS；cache-002 S/U 也 PASS；未发现第三阻塞。
- 证据脚本改为断言「真 PASS rc=0」，并新增 A/B（全还原迁移）与 C/D（分别去掉两处 harness）四组注入，均实测可达 FAIL 且 `cp`+md5 还原回 PASS；脚本带 EXIT trap 还原，防中断残留。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| smon 收窄 cfx2 ⇒ CFXPERM | ✅已修 | env-smon 声明 cfx2 supv | 修前超时/修后 rc=0；注入 C 可复现 |
| umon 改 PTE 后未失效 TLB | ✅已修 | 3 个 umon 驱动传 defsym | 修前 224/修后 rc=0；注入 D 可复现 |
| `arch-umon-012` 自有载体仍红 | ❌不修（非本件） | 未改 `umon_fence.py` | 该载体不经 `common/env-*`，不受本件影响 |
| env-smon 故障处理器 cfx 名不一致 | ⏸延后 | 未改（正常路径不经） | ISS-m20-048 剩余项 |

**判决**：两处二级阻塞均为 harness 配置并已修复，6 条目标用例 qemu 真 PASS；剩余项已登记 ⇒ 状态「待验收」。

#### 第 1 轮 reviewer 验收
- **范围**：`git status -uall` 8 文件（`env-smon/env.S`、`env-umon/env.S`、`env-MIGRATION.md`、`check_{time,cache,mode_env}.py`、`issues-m20.yaml`、本任务书），与派单声明一致；无 spec/契约/RTL/QEMU/引擎改动；`env/cfx_perm.inc` 无 diff（md5 `3fdc7e3c…`）。注入前/后快照逐行 `diff` 相同，5 个目标文件 `md5sum -c` 全 OK（注入一律 `cp` 备份 + md5，未用 checkout/restore）。
- **寄存器抽查（对 spec，非 QEMU）**：① smon `env.S L63 cfx2rd cfx_hmon, cg3, rc15` ⇒ §3.4 L385 `hypv_excp_vector`（`rc10`=L381 reserved ⇒ 旧引用必 `CFXREG`）；② umon `env.S L142 cfx2rc cfx_hmon, cg3, rc14` ⇒ §3.4 L384 `hypv_switch_run_mode`（值仍 0=user）；③ umon `env.S L149 cfx2rd cfx_umon, cg4, rc2` ⇒ §3.5 L402 `excp_cause_ip`（旧 `cg5 rc2` = §3.6 L433 `escape_ip`，语义不符）。另核 cg0 §3.1 L322/324/325、cg2 §3.3 L364/366/367 同构；`rc8/rc10/cg5` 残留 = 0，`rc14/rc15/cg4` 计数 6/8/3。
- **6 例真 PASS（本人自跑，非转述）**：`arch-cache-001`/`arch-time-001`/`arch-umon-011` × smon/umon，`run_arch` rc=0、verdict **PASS**（非 GAP）、carrier `exit_code=0`、`observed_body_modes` = `[2]`（smon）/`[0]`（umon）⇒ body 确在 supv/user 实跑，非超时记 PASS、非 carrier rc=1 被放过。
- **证据脚本**：仓库根执行运行期证据目录内的 `run.sh` ⇒ `summary: PASS=40 FAIL=0`、rc=0；40 项 = 静态 11 + 门控 3 + 6 用例 + 注入 A–D（A/B 断 `rc=183`、C 断 `rc=-2`、D 断 `rc=224`），每条有可达 FAIL，无恒真/两支同果。
- **我独立注入两组**：C 去掉 env-smon 的 `ENV_CFX_ACCESS_2` ⇒ `run_arch rc=1`、carrier `-2`、modes=`[2]`（超时，body 已进 supv）；D 去掉 `check_time` 的 `ENV_TLB_INVALIDATE` ⇒ `run_arch rc=1`、carrier `224`、签名槽0=`0x08000000`、槽1=`0x8000`（=PTWFAULT `1<<15`，与完成区口径一致）。`cp`+md5 还原后两组各回 `run_arch rc=0`，md5 与注入前相等。
- **门控（本人自跑）**：`run_arch --self-test` rc=0（self-test: PASS）、`make check-tests-index` rc=0（509 条 PASS）、`make check-knowledge-refs` rc=0（0 悬空）。回归：`arch-cache-002` smon/umon 各 `run_arch rc=0`、verdict PASS。
- **语义零改动核验**：`cfx_perm.inc` 未动（缺省口径不变）；`ENV_CFX_ACCESS_2` 只在 `env-smon/env.S` 内 `.ifndef` 定义、先于 `.include "cfx_perm.inc"`；`ENV_TLB_INVALIDATE` 全仓仅 `env-umon/env.S` `.ifdef` 消费，三个驱动只在 `mode == "umon"` 分支传 ⇒ hmon/smon 不受影响。驱动改动仅新增 `--defsym`，未改判据/期望值/签名槽。
- **finding（不阻断，文档级）**：本任务书「约束」写「驱动 只读复用不写」，与本件改 3 个驱动冲突；派单复核清单已把 3 个驱动列为预期改动，按文档级矛盾记录，请 architect 收尾时同步修订该约束行。
- **ISS-m20-045 建议**：**合理，应采纳**——该 issue 判据是三平台（qemu/gem5/chipyard）+ `ptw-001` 链接问题，本件只验 qemu，且 `arch-umon-012` 自有载体仍红 ⇒ 保持 `open`，待三平台复核后由 architect 关闭；`ISS-m20-048` 同理留待合入后关闭。
- **判决：Accepted**——验收命令块在本人重跑下全部通过（含 6 例真 PASS、四组注入中我自复现 C/D 均 FAIL 并回绿、三门控 rc=0），约束除上述文档级矛盾外无违反。

#### architect 收尾（Accepted 后）
- **文档级 finding 处置**：F① 约束行「驱动 只读复用不写」→「驱动 **只允许加 `--defsym` 传参，不改判据/期望值**」；F② 完成区「新发现/坑」`ISS-m20-045` 改为显式「**不关闭**」（判据 = 三平台 + `ptw-001`，本件只验 qemu，`arch-umon-012` 自有载体仍红）。`ISS-m20-048` `resolved_by` 保持指向本件、状态 `open`（待主会话验收后关闭），未改动。
- **重跑证据**：`bash .work/evidence/m20-testcases-032/run.sh` rc=0、`summary: PASS=40 FAIL=0`；三门控逐条 rc=0（`run_arch --self-test`、`check-tests-index` 509 PASS、`check-knowledge-refs` 0 悬空）。
- **文件集对账**：staged 8 文件（env-smon/env.S、env-umon/env.S、env-MIGRATION.md、3 驱动、issues-m20.yaml、本任务书）与完成区「修改文件」一致，无漏提/多提/越界；注入已由 trap 还原（md5 对账通过）。
- **提交**：档位 = 正常（Accepted）；commit `b7f196e3a`；**未 push**（分支无 upstream，`origin/m20-testcases-032` 不存在）。
