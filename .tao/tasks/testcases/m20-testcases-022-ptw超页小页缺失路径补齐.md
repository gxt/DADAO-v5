# m20-testcases-022: PTW 超页/小页缺失路径补齐（cg8 rc4 bit1–3/5–7）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无（spec/契约 0.8.1 已定版；`m16-testcases-010` 的 14 条 arch-ptw 载体已就绪）
**可并行分片**：否（同改 `tests/arch/ptw/expected.yaml`、`rtl-coverage.yaml`、`ptw_carrier_tlb.py`、
`ptw_sig.S` 与 `tests/arch.yaml`；与 `m20-testcases-023` 共享写者，串行）
**预估**：4–6 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

`cfx_ptw cg8 rc4` 是 16 位 one-hot 故障细节位图（`contract-see §6.1.1` = `spec/DADAO-12 §4.5`）。
现有 14 条 arch-ptw 只覆盖普通页（64 KiB）路径的 `MISSDGP/MISSIGP`（010）与权限位（011 的
`NUPERM/NSPERM/NHPERM/NRPERM/NWPERM/NXPERM`）。**超页（512 MiB）与「小页缺失」路径整条未测**，
对应 6 个细节位空缺。用户 2026-11-29 重点「PTW 能测尽测」。

## 逐位盘点（判据派生自 spec，禁按 RTL 实测反推）

| 位 | 名称 | 触发条件 | 现状 |
|---|---|---|---|
| bit0 | MISSIGP | 取指 L1/L2 P=0（普通页缺失） | 010 已测 |
| bit1 | MISSISP | 取指 L1 P=0 且 SP=1（超页缺失） | **缺** |
| bit2 | MISSIGPF | 取指 L2 P=1 且 GPF 位=0 | **缺** |
| bit3 | MISSISPF | 取指 L1 P=1 SP=1 且 SPF 位=0 | **缺** |
| bit4 | MISSDGP | 数据 L1/L2 P=0 | 010 已测 |
| bit5 | MISSDSP | 数据 L1 P=0 且 SP=1 | **缺** |
| bit6 | MISSDGPF | 数据 L2 P=1 且 GPF 位=0 | **缺** |
| bit7 | MISSDSPF | 数据 L1 P=1 SP=1 且 SPF 位=0 | **缺** |
| bit8–14 | NU/NS/NH/NR/NW/NXPERM | 权限（J 不测，用户裁定） | 011 已测 |
| bit15 | PTWACCERR | PTE 访问/回写失败 | DIV-04 不做用例（moot） |

判据来源：`spec/DADAO-12 §2.2.1（超页）/§2.2.2（普通页）/§2.2.6（优先级）/§4.5（位表）`、
`contract-see §6.1.1`、`contract-tlb §11 ⑨b`。页大小 = 64 KiB 普通页 / 512 MiB 超页（**不是 4 KiB**，
反套用清单）；超页内 64 MiB 小页、普通页内 8 KiB 小页。

## 目标

新增 6 个数据/取指 check（对应 bit1–3/5–7），每个 check 断言 `excp_cause_id == PTWFAULT(1<<15)` +
`cg8 rc4` 恰好该位 one-hot、`cause_info == 访问 VA`、`CFXMEM/CFXPERM == 0`：

- 数据：超页缺失（`MISSDSP`）、超页小页缺失（`MISSDSPF`，`VA[28:26]` 选 SPF 位）、普通页小页缺失（`MISSDGPF`，`VA[15:13]` 选 GPF 位）。
- 取指：同三类的 `I` 前缀位（`MISSISP`/`MISSISPF`/`MISSIGPF`），从相应缺失页取指。

几何（超页表）在 `tests/arch/ptw/gen_ptw_*_tables.py` 增补，按 `spec §2.2.3/§2.2.4` PTE 位域派生；
新增 case 登记到 `expected.yaml`（`subcause` = 位符号名、`source` 引用）、`rtl-coverage.yaml`
（`signature` 或 `guest`，与 `ptw_sig.S --defsym PTW_CASE` 对齐）、`tests/arch.yaml`（`arch-ptw-*`）。
取指侧若 RTL 无等价观测面，登记 `gap` + `reason`/`close_when`，不得冒充通过。

## 约束

独立 worktree（分支 = `m20-testcases-022`）；不提交 git；不改 `spec/`/`.tao/contracts/`/引擎源码；
不改 `tests/arch.yaml` 之外的门控/Makefile；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、
无运行期路径；还原一律 `cp`+md5；术语 bank = 寄存器组。

## 验收

1. 新增 case 的期望值**现场派生**（从 spec/契约解析位号与 PTE 几何，不写魔数），并可由
   `--selfcheck`/`--self-test` 双向核对；每条断言有可达 FAIL。
2. `run.sh`：三平台（QEMU/gem5 逐槽 + RTL 承载）跑新增 case 全绿；注入反例（把某 check 的
   `subcause` 改错位）⇒ FAIL，`cp`+md5 还原回绿。
3. `check-ptw-rtl`（`--selfcheck`）与 `tests/arch.yaml` 的 14+新条双向核对 rc=0；`check-tests-index` rc=0。
4. 完成区给「新增 6 位 → 对应 case id / 每平台 rc / 位表总覆盖状态」。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待填）
