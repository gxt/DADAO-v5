# m19-testcases-013: `trap_ciii_cfx` 删去 `__case1`（semihosting 段）

**模块**：testcases
**项目里程碑**：M19
**依赖**：`m19-fpga-008`、`m19-testcases-010`
**可并行分片**：否
**预估**：2–4 h
**档位**：小改
**状态**：待开始
**派发条件**：`m19-fpga-009`（全量 274 复跑）跑完后做板上验证；代码/仿真部分现在就能做

## 背景（用户 2026-12-04 裁定）

`tests/inst/11-cfx/trap_ciii_cfx.S` 的 `__case1` 用 `trap cfx_hmon, 0x3FF10` 断言 **semihosting 窗口短路**（不进向量、要返回）。板级没有 semihosting 应答者（`ISS-551`），该例卡在 `sSemi`，**导致其后 8 个正常 trap 检查点一个都没执行**（板上签名全零、0/9 槽）。

用户的意图：**这条用例要测的是正常 `trap` 指令，不是 semihosting 短路语义** ⇒ 删掉 `__case1`。

## 目标

1. 删除 `trap_ciii_cfx.S` 的 `__case1` 块（含 `__fail1` 与相邻跳转），使**首个用例从原来的 `__case2` 开始**：
   - 检查点编号连续化（`__CHECK_RD` 的序号参数与 `__EXIT` 失败码相应顺移）；
   - 头部注释的「链例 9 + 故障例 6」等计数、`@@ 用例：` 段、以及 `boundary` 描述同步更新；
   - **不要**动其余语义用例（`immu18 = 0/1/2/0x100/0xFFFF` 等）。
2. 仿真侧三方（chipyard / QEMU / IDL）复跑该例：退出码 0、签名槽数与 `expected.tsv` 一致、逐槽通过。
3. 重生成 `tests/data/inst-signature/`（`make inst-signature-data`），`--data-only` rc=0；并说明本次 `expected.tsv` 的差异**只**来自删掉的这一例（槽数 −1 及后续编号顺移）。
4. **板级验证**（等 `m19-fpga-009` 结束后做）：`trap_ciii_cfx` 在板上 **PASS**（退出码 0、签名与 sim 逐字节一致）；给真实输出。
5. 更新 `ISS-551`：说明该缺口**不再由本用例暴露**（本条用例已删该断言）；是否新建「semihosting 短路」的仿真专属用例，属待裁定（见下）。

## 验收（逐条贴真实 rc/输出）

1. 源码 diff：只有 `__case1` 删除 + 编号/注释顺移；其余用例逐字未动。
2. chipyard/QEMU/IDL 三方签名逐槽一致（贴 `expected.tsv` 与实测）。
3. `--data-only` rc=0；差异归因给「删 1 例 + 编号顺移」。
4. 板级单例：**exit 0**、签名 md5 == sim oracle（每例前重烧；§5d 目录）。
5. **可达 FAIL**：把某槽期望改一字节 ⇒ 该例红；还原回绿。
6. 门控：`check-case-ledger`、`check-tests-index`、`validate-vectors`、`check-inst-macro-scope`、`check-knowledge-refs` rc=0。
7. 不改 RTL/spec/契约、不升版本号、不提交 git；完成区 ≤30 行。

## 待裁定

- 是否另建 `trap_semi_ciii_cfx.S`（仿真专属）来保留「semihosting 短路」覆盖？**未定**，本任务不做；删掉后该语义在仿真侧也不再有专门用例。

## 约束

独立 `git worktree`；**不提交 git**；板级操作按 §5d，自动重烧 ≤3 次，上下电须用户在場。
