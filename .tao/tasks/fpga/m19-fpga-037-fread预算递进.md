# m19-fpga-037: fread-fwrite 预算递进测试（1800 s → 3600 s）

**模块**：fpga
**项目里程碑**：M19
**依赖**：`m19-fpga-033`（13 例分类）、`m19-chipyard-036`（新 bitstream）
**可并行分片**：否（板级单通道）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**派发条件**：无

## 背景（用户 2026-12-05 裁定）

`test-fread-fwrite` 在 600/900 s 下均未完成，但 console 45 B == oracle 头行、文件在推进，判「semihost 文件 I/O 慢」而非挂死。用户要求：**先跑 1800 s；若仍在推进，再翻倍到 3600 s** 测一次，据此定性。

## 目标

1. 用 036 的 bitstream（md5 `bdbf49413acb974a3285d8d699089575`）与 host，单例 `test-fread-fwrite`，预算 **1800 s** 跑一次；记录 rc、wall、console（应为 45 B，md5 对齐 oracle 头行）、文件 mtime/大小推进、tohost/fromhost 状态。
2. 若 1800 s 仍未结束且文件/console 仍在推进 ⇒ 预算翻倍 **3600 s** 再跑一次；同样记录。
3. 若在 3600 s 内完成 ⇒ 记 PASS（备注实际墙钟）；若仍不完成但确认推进 ⇒ 记 `SLOW >3600 s` 并给每 60 s 的进度采样。
4. 结论写回任务书（含是否建议缩 `repeat` 变体），状态置「待验收」。

## 验收（逐条贴真实 rc/输出）

1. 1800 s（必要时 3600 s）单例结果：rc/wall/console md5/文件进度/tohost 状态。
2. 证据脚本固定「运行期证据目录内的 `run.sh`」，主树执行 rc=2；**可达 FAIL**：把 console 期望翻 1 字节 ⇒ 红，还原回绿。
3. 不改源码/spec/版本号；不提交 git；不上下电、`--max-reburn 3`；完成区 ≤30 行。

## 约束

独立 `git worktree`；板级单通道；证据与临时件放任务目录；禁 `git checkout/restore/stash` 还原、`git add -A`、`pkill -f`。
