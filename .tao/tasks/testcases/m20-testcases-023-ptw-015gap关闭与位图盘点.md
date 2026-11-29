# m20-testcases-023: PTW 015 gap 关闭（ILLI cause_info）+ 位图/矩阵逐位盘点

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-022`（同改 `tests/arch/ptw/*` 与 `tests/arch.yaml`，串行）
**可并行分片**：否（同改 `rtl-coverage.yaml`/`expected.yaml`/`ptw_sig.S`/`tests/arch.yaml`）
**预估**：3–5 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

`tests/arch/ptw/rtl-coverage.yaml` 唯一 `status: gap` 是 `arch-ptw-015`（`ILLI` 的 `cause_info`
= 指令编码）：RTL 无「可构造的只读内存窗口页 + ILLI cause_info 语义核对」。本件关闭它，
并对 `cg8 rc4` 16 位位图之外的其余盘点项逐条给「已覆盖/缺/moot」结论（不重复造用例）。

## 目标

1. **关 015 gap**：在 RTL 承载（`ptw_sig.S` + `check_ptw_rtl.py`）补齐「内存窗口页（VA[47:42]=0、
   `ptw_enable=1`）内 ILLI ⇒ `cause_info = 指令编码（非 0、非访存地址）`」场景；判据派生自
   `spec/DADAO-12 §2.2.2/§4.1`、`ADR-0004 D5.6`、`contract-see §6.1`、`contracts/opcodes.yaml`
   （ILLI 编码），**禁按 RTL 实测反推**。达成后 `rtl-coverage.yaml` 015 由 `gap` 提 `signature`
   或 `guest`，删 `reason`/`close_when`。
2. **逐位/逐项盘点确认**（只核，不造已有用例）：
   - 权限矩阵 `H/S/U × R/W/X`：011 已覆盖（J 不测，用户 2026-11-22 裁定）；核 011 的 `checks_by_mode`
     与 `expected.yaml` 覆盖全、无遗漏，补结论到 README。
   - A/D 置位与写回：006（clean OR 回写）/007（flush 回写）/002（命中不重读 PTE）已覆盖；「访问置位
     A/D」（TLB-14）由 RTL `ptw_walk.S --log ad-wb` 覆盖；补结论。
   - TLB 替换/失效：失效 003/004 已测；替换 LRU 由 RTL `ptw_tlb.S tlb-evict` 覆盖（替换策略实现决定，arch 不测）。
   - I 侧取指 fault：010 `fetch_unmapped`（MISSIGP）已测；超页/小页取指缺失由 `m20-testcases-022` 补。
   - PTW 越界 ⇒ CFXMEM：核 `arch-ptw-013`（VA[47:42]≠0 旁路）与 `arch-ptw-009`（ptw_enable=0）已覆盖；
     确认「PTE PA 越界」按 spec 归 `PTWACCERR`（bit15，moot）而非 CFXMEM，补结论。
   - 嵌套 fault：不在本件（归 S1，`m20-testcases-024`），只登记指针。
3. 盘点结论落 `tests/arch/ptw/README.md`「覆盖与缺口」段（机器可读清单 `rtl-coverage.yaml` 为准，README 只做索引），不新建文档。

## 约束

独立 worktree（分支 = `m20-testcases-023`）；不提交 git；不改 `spec/`/契约/引擎源码/Makefile；
证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径；还原一律 `cp`+md5。

## 验收

1. `rtl-coverage.yaml` 015 不再是 `gap`；`check_ptw_rtl.py --selfcheck` 与 `tests/arch.yaml`
   双向核对 rc=0；新增 015 场景三平台（QEMU/gem5/RTL）逐槽全绿。
2. 015 场景注入反例（把期望 `cause_info` 改成「= 访存地址」）⇒ FAIL，`cp`+md5 还原回绿。
3. 盘点结论逐条有 spec/契约引用；`check-tests-index`、`check-knowledge-refs` rc=0。
4. 完成区给「位图 16 位覆盖状态（已测/缺/moot）+ 矩阵/AD/替换/取指/越界 逐条结论」。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待填）
