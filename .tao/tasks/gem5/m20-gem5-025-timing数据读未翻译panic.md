# m20-gem5-025: gem5 timing `DADAO timing data read … did not translate` panic（13 例）

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-testcases-068`
**可并行分片**：否
**预估**：4–6 h
**档位**：大改
**状态**：待开始
**执行环境**：本地

## 背景（068 实测）

新 gem5 二进制（含 022/023/024）下，llvm-ts 有 **13 例**在 `gem5-se-timing` 触发同一 panic（atomic 同例 0 例）：

```
src/arch/dadao/inst.cc:494: panic: DADAO timing data read of N B at 0x… did not translate;
the exec cores read memory synchronously (inst.cc |functionalMem|)
```

067 的 12 例中 11 例复现；`pcompress2` 已由 022 修复消失；新增 `JM/lencod`、`CoMD` 2 例。**023 修的是 `completeIfetch` 断言，与本 panic 不同**。

复现例（068 报告）：`Burg`、`ClamAV`、`JM/lencod`、`SIBsim4`、`obsequi`、`SMG2000`、`Fhourstones`、`Fhourstones-3.1`、`18-imp`、`Misc/ffbench`、`Shootout/ary3`、`Shootout/hash`、`CoMD`。

## 范围

1. 定位 `inst.cc:494` 的 timing 数据读「未翻译」路径（多半是跨页/非对齐多字节读或 `functionalMem` 与 `initiateAcc` 的地址翻译不一致）；
2. 判断是实现缺陷（应翻译）还是用例越界（不该发生）；给出 trace/断点证据；
3. 修或给出「为何不可修 + not-applicable 依据」；若修，覆盖 13 例两引擎对照（atomic 必须保持 PASS）。

## 验收

- 13 例在 timing 下 PASS（或明确的能力缺口结论 + 证据 + 建议标注）；
- atomic 同 13 例仍 PASS（不得回归）；
- 证据 `run.sh` 正例 PASS + 注入 FAIL（把修复关掉 ⇒ panic 复现）。

## 约束

不改 `spec/`、契约；组件补丁按 Process-01；日志 `<任务ID>-<purpose>.log`；不提交 git。
