# m19-testcases-031: gem5 补跑 3 例未测 TIMEOUT 用例（long-long-int / atexit / memcpy-1）

**模块**：testcases
**项目里程碑**：M19
**依赖**：`m19-fpga-014`（picolibc 用例构建与板级 13 例 TIMEOUT 清单）
**可并行分片**：是（只读跑 gem5，不改源码）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**派发条件**：无

## 背景（用户 2026-12-05 裁定）

`m19-fpga-014` 板级 197 例中 13 例 120 s 超时。按 gem5 复核结果分三类，本任务处理第三类：**gem5 从未跑过的 3 例**（`test-long-long-long` 已跑过、terminated 无退出码，归 `m19-gem5-032`）。

- `test-long-long-int`
- `atexit`
- `memcpy-1`

必须先有这 3 例的 gem5 结果，才能判断它们是「板级专属挂起」还是「gem5 也慢/挂」。

## 目标

1. 用与 `m19-fpga-014` 相同的 ELF 在 **gem5 Tiny FS 裸机**上跑这 3 例，单例墙钟上限 ≥240 s（先 240 s，未完成再升到 600 s 并记录）；记录每例 `rc`、console 字节数与 md5、墙钟、gem5 stats（至少 `simInsts`/`hostSeconds`）。
2. 结果分类：`pass` / `slow-but-finishes` / `hang`，并给最小复现命令。
3. 结论写回任务书：4 例 gem5 判定表 + 命令；`hang`/`slow` 的用例把现场（gem5 日志/PC/最后输出）留给 `m19-gem5-032`/`m19-fpga-033`。
4. 不改源码、不改 gem5 配置（只跑）；若必须改运行方式（如提高超时），只改运行期证据脚本。

## 验收（逐条贴真实 rc/输出）

1. 3 例各一行：`name rc=… console=…B wall=…s simInsts=…`；命令完整可复现。
2. 证据脚本固定为「运行期证据目录内的 `run.sh`」，主工作树执行拒绝 rc=2。
3. 明确写出 3 例分别归入哪一类，以及给 032/033 的输入。
4. 门控：`check-tests-index`、`check-knowledge-refs` 全绿；不改 spec/契约/版本号；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；不改 `components/**`/`tests/**` 源码；不接板；临时件放任务目录；禁 `git checkout/restore/stash` 还原、禁 `git add -A`、禁 `pkill -f`。gem5 与 032 共用二进制时，**不得重建/替换 `gem5.opt`**（032 负责重建协调）。
