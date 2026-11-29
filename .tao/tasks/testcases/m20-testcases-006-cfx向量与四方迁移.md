# m20-testcases-006: cfx 测试向量与四方迁移

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-integ-002`（三方 cfx/cg/rc 一致性实测）；W2/W3（QEMU/gem5/RTL 实现）；M16/M17 收口后派发
**可并行分片**：否（共享 tests/case-ledger/signature）
**预估**：4–8 h
**档位**：大改（测试数据）
**状态**：待开始

## 背景

执行 `m20-spec-001` 已决口径：cg4–7、PTWFAULT/PTWACCERR、cfx 编号、UART32/33、中断删除、每 cfx 五种原因。需要刷新测试向量/签名/台账，并保持四方差分可解释。

## 范围

- `tests/inst/11-cfx/**`、`tests/arch/**`、`tests/unit/gem5/**` 中受影响的探针/期望；
- `tests/case-ledger.tsv`、`tests/data/inst-signature/**`（生成器写）；
- 四方差分/夜跑基线/README（只改与本批相关部分）。

## 验收

1. 旧 cg/编号/原因/名称残留 0；生成器产出可复现，签名/台账一致。
2. `check-inst-asm`、`check-idl`、`check-case-ledger`、`check-tests-index`、`check-arch-smoke` 真 rc；四方代表集可运行（缺引擎时按门控语义披露）。
3. PTW 故障复用现有 PTW 用例，改期望为 `PTWFAULT 1<<15` + `cfx_ptw cg8 rc4` ID；**不新增专用 PTWFAULT/PTWACCERR 用例**。
4. UART32/33 cg16、power 五种原因、hart 无 IPI 各有最小代表覆盖；不重造全量矩阵。
5. 证据落运行期证据目录内 `run.sh`。

## 约束

独立 worktree（分支 = `m20-testcases-006`）；不提交 git；不改 `spec/`、契约、引擎源码、`Makefile`；生成物禁手改。

## 已知红集（2026-11-29 现场，派单时按现场复算，不写死）

`m20-integ-002`/`m20-testcases-015` 之后的残留红，预计由本任务收口（逐条现场复核）：

- `tests/inst/11-cfx` 4 个旧编号向量：`cfx2rc_crrr_cfx`、`cfx2rd_crrr_cfx`、`escape_ciii_cfx`、`fence_ciii_cfx`（`check-idl` 红 4 的来源；`fence_ciii` 因保留集 35..61→33..60 需改期望）。
- `tests/arch`：`m5_perm_unimpl_cfxreg`（仍用已删别名 `cfx_llc`）、`m5_trap_escape`（旧 `cg5 rc4/rc10`）、`m5_perm_mask_cfxperm`（旧 `cg5 rc5/rc2`）、`m5_perm_badcombo_cfxreg`（旧 cfxperm 期望）。
- `tests/arch/ptw/check_ptw_regs.py`：`### 3.6 cg5 - 异常现场寄存器` 锚点在 `m20-spec-002` 后改名（现为「退出异常现场寄存器」）⇒ `ISS-m20-016`；同文件旧 `DGPTRAP`/`ADWBFAIL` 位表说明同步。
- PTW 用例期望：`PTWFAULT=1<<15` + `cfx_ptw cg8 rc4`（`ISS-m20-013` 判定归本件）。
- `tests/unit/llvm/lit/MC/DADAO/cfx2-escape-frame.s:60` 注释仍写 `cg5 rc8–rc11`（若属本件范围则一并改）。
- **不是本件**：`arch-umon-001/002/004/010` 等与干净 master 逐行相同的基线红，只记录不修。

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
