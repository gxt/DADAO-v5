# m20-gem5-027: `exec/cfx_alloc.inc` 生成物漂移（`make check-gem5-decode` 红）

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-gem5-026`（同组件写者，等其合入）
**可并行分片**：否
**预估**：0.5–1 h
**档位**：小改
**状态**：待开始（实现中）
**执行环境**：本地

## 背景

`make check-gem5-decode` 在 master 红：

```
gen_decode_table: drift detected (regenerate with tools/gem5/gen_decode_table.py):
  stale: .work/source/gem5/src/arch/dadao/exec/cfx_alloc.inc
```

主会话已现场比对：**唯一差异是生成文件头部注释的来源措辞**（`contract-cfx-aliases.md` vs `contract-cfx-aliases.md §1`），代码体（`kCfxAllocated` 表）逐字节相同。根因是生成器/契约标题变了、补丁内生成物未重导出。

## 范围

1. 在**私有树**按 Process-01 重放 master 补丁集；
2. 用 `tools/gem5/gen_decode_table.py` 重新生成（只应改 `cfx_alloc.inc` 的注释行）；
3. 按 Process-01 重导出该文件的补丁（`components/gem5/patches/src/arch/dadao/exec/cfx_alloc.inc.patch`），`series` 行数不变；
4. 复核 `gen_decode_table --check` 无 drift、`make check-gem5-decode` rc=0（264 行断言 + 263/391/30/2 不变）。

## 验收

- 主树合并后 `make check-gem5-decode` **rc=0**；
- 除该注释行外无任何内容变化（`git diff` 证明）；
- `check-patch-tree --source-state gem5`、`check-component-changelog` PASS；`check-index-blobs` PASS（新导出补丁的 index 哈希一致）。

## 约束

不改 `spec/`、契约、版本号；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行。
