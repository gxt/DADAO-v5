# m20-gem5-024: gem5 FS timing+D-cache 与 cfx_pmem DMA 不一致 / pcompress2 CFX11

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-testcases-065`
**可并行分片**：是（与 022/023 文件不同）
**预估**：4–6 h
**档位**：大改
**状态**：待开始
**执行环境**：本地

## 背景（065 判定）

1. **pmem + caches**：同一 ELF 在 `timing+no-caches` 与 `atomic+caches` 均 PASS，仅 `timing+caches` 全 0 ⇒ gem5 FS 的 D-cache 与 `cfx_pmem` DMA 路径不一致（3 例）。
2. **pcompress2**：同一 ELF qemu 正常（82292 B），gem5 取到 CFX11/RASUF（exit 139）；机制「RA 环欠载」未定位（1 例）。

## 范围

1. pmem：查 gem5 `cfx_pmem` 的 DMA/一致性处理与 D-cache 的交互（`timing` 下是否绕 cache 或未失效），修到与 atomic/no-caches 一致；
2. pcompress2：先定位 CFX11（0x8B）触发点（`+verbose` 或 trace），再判断是 gem5 CPU 模型缺陷还是用例依赖未实现特性；
3. 两者都要给「qemu 同 ELF 对照」证据。

## 验收

- 3 个 pmem 例在 `timing+caches` 下 PASS（与 atomic 一致）；
- pcompress2：PASS，或给出明确的能力缺口结论（含 trace 证据）供 architect 标 not-applicable；
- 证据 `run.sh` 正例 PASS + 注入 FAIL。

## 约束

不改 `spec/`、契约；日志 `<任务ID>-<purpose>.log`；不提交 git。
