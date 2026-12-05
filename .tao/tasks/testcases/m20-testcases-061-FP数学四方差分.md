# m20-testcases-061: picolibc 7 例 FP 数学四方差分（`test-sin` 等）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m19-fpga-014`（发现者）、`m19-integ-005`（四方 semihosting 收紧，已合入）
**可并行分片**：是（只读跑用例，不改源码）
**预估**：2–3 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**派发条件**：无

## 背景（`m19-fpga-014` 板级发现）

picolibc 自测里 7 例 FP 数学在 **QEMU 上跑崩**（console 0 B、exit=1），而板上 exit=0、有 164–188 B 输出：

- `test-sin`、`test-sincos-sin`、`test-ccos`、`test-ccosh`、`test-csin`、`test-csinh`、`test-ctan`

用 QEMU 的失败运行当 oracle 无效。用户 2026-12-05 裁定：**先做四方差分（IDL/QEMU/gem5/chipyard），看结果再说**，不预设是 QEMU bug 还是用例限制。

## 目标

1. 7 例各跑 **四方**：IDL / QEMU / gem5 / chipyard；逐例记录 exit、console（字节+md5）、签名（如有）、失败点。
2. 输出四方对照表；对不一致的例给**最小复现**（哪条指令/哪个函数先偏离、是否 NaN/errno/fenv）。
3. 定性（三选一并给证据）：① 仿真器 bug（哪个平台、哪条语义）；② 用例本身不适用该平台（如依赖未实现的复数/errno）；③ oracle（QEMU）实现定义差异，按合同可接受。
4. 若是真 bug：登记 issue（M20），并给出修复入口（不要求本任务修）。

## 验收（逐条贴真实 rc/输出）

1. 7×4 表（每格给 rc/console 长度/md5 或 `-`），计数加总 = 28 次运行（或不适用要写明）。
2. 至少 2 例给最小复现与偏离点（反汇编/调用栈/首个不符断言）。
3. **可达 FAIL**：把某例期望改一字节 ⇒ 对照红；还原回绿。
4. 门控：`check-tests-index`/`check-case-ledger`/`check-knowledge-refs` rc=0。
5. 不改 RTL/测试源码/spec；不升版本号；不提交 git；完成区 ≤25 行。

## 约束

独立 `git worktree`；**不提交 git**；不改用例（只跑与记录）；QEMU/gem5/chipyard 用当前 master 构建，记录 md5。
