# m20-infra-060: 报告一致性（qemu-user libc 墙钟全 0 + embench case id 跨引擎不一致）

**模块**：infra
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否
**预估**：1–2 h
**档位**：小改
**状态**：待开始
**执行环境**：本地

## 背景（第六轮数据缺陷，2026-12-07）

1. **`user:qemu-user:libc-test` 337 行的 `wall_s` 全是 0.0**：其余引擎（gem5 libc）有正常墙钟。导致「qemu 对照时间」不可用（例：4 个 gem5 pthread 超时例在 qemu 上标 PASS 但 wall=0）。
2. **embench 的 case id 跨引擎不一致**：chipyard 侧同时出现 `crc32` 与 `embench/aha-mont64-O2` 两种形态，qemu 侧同样混用；跨引擎对账只能模糊匹配（本次 triage 就因此先丢了 8 条）。

## 范围

1. 修 qemu-user libc 驱动的单例墙钟上报（`cases.tsv` 的 `wall_s` 必须反映真实执行时间）；
2. embench（tiny 与 user）的 case id 统一为**同一形态**（建议 `embench/<bench>-<opt>`），且 `--list-cases`、`--only/--filter`、`cases.tsv` 三者一致；
3. 加断言：同一 suite 在 qemu 与 gem5 两引擎下的 case id 集合必须相同（不等即 FAIL）。

## 验收

1. qemu-user libc 抽 5 例（含 4 个 pthread）⇒ `cases.tsv` 里 `wall_s > 0` 且与驱动日志一致；
2. embench 两侧 case id 形态一致（给出集合对比）；跨引擎 id 集合断言可失败（注入一个改名 ⇒ 红）；
3. `check-tests-index` 等静态门控与 self-test 全绿；
4. 证据脚本「运行期证据目录内 `run.sh`」正例 PASS + 注入 FAIL。

## 约束

不改测试语义/期望；不改 `spec/`、契约、版本号；不提交 git。
