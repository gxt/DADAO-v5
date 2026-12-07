# m20-infra-061: Linux lane 单写者（共享树 headers_install / LTP 并发写）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-057`
**可并行分片**：否
**预估**：2–3 h
**档位**：中改
**状态**：待开始
**执行环境**：本地 + 节点

## 背景（`m20-infra-057` 复核实测，2026-12-07 20:45）

057 给节点腿加了 `--reuse-kernel`，避免了 `.work/build/linux` 的 `writer-guard REFUSED(75)`。但 reviewer 另测出**残留缺口**：同一节点上两条 linux per-case 并发时，

- 一轮双双 rc=0；
- 另一轮双双失败：`unifdef: can't open …/unistd.h.tmp`、`libltp.a did not build (rc=2)`。

说明 `headers_install` 与 LTP 构建仍在**共享树**里并发写，且没有 writer-guard 保护。`--reuse-kernel` 只绕开了内核构建，没解决 LTP/头文件。

## 范围

1. 在调度层把 **linux lane 按节点串行化**（同一节点同一时刻只跑一个 linux 族 item），或在共享写点加 guard/锁；
2. 覆盖点：`headers_install`、LTP 构建（`libltp.a`）、内核构建（若不走 reuse）；
3. 不得靠「重试」掩盖：冲突必须是**结构性避免**，不是失败后重跑；
4. 与 054 的 kill_tree、055 的语料门控不冲突。

## 验收

1. 同节点两条 linux item 连续跑 3 轮 ⇒ 每轮都 rc=0（无 `unifddef ... .tmp`、无 `libltp.a did not build`）；
2. 注入：故意让两条并发 ⇒ 被调度层串行化（时间线显示不重叠），或 guard 明确拒绝且**自动重排**而非判红；
3. 端到端：ics150 上 `ltp-msgctl03`/`shmt07`/`msgget02` 各跑一遍全 PASS；
4. 证据脚本「运行期证据目录内 `run.sh`」正例 PASS + 注入 FAIL。

## 约束

不改测试语义；不改 `spec/`、契约、版本号；不提交 git。
