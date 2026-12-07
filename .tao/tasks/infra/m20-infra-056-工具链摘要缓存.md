# m20-infra-056: writer_guard 工具链摘要缓存（每 item 重算 4 GiB md5）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-050`
**可并行分片**：否
**预估**：2–3 h
**档位**：中改（安全相关，需小心）
**状态**：待开始
**执行环境**：本地 + 节点

## 背景（2026-12-07 12:52，`m20-infra-050` 交付时归因）

`m20-infra-050` 做好了套件构建缓存（冷缓存 BUILD=1/HIT=19，warm HIT=20），但**总 CPU 几乎没降**（ics150 warm 65.3 s vs 基线 65.4 s、CPU 1086.5 s vs 1092.6 s，−0.6%）。工程师归因：**每个 item 的 `writer_guard` 都要重算工具链摘要**，约占批次 CPU 的 **80%**；重复构建只占 ~1%。

这与用户观察到的现象吻合：节点上大量 `python3` 100% CPU、无子进程、无日志增长 —— 是在**算 md5**，不是在跑测试。

注：`.dadao/cross-toolchain` 实际 **12 GiB**。

## 范围

1. `tools/infra/writer_guard.py` 的 `md5_of()` 改为**摘要缓存**：键 = `(绝对路径, size, mtime_ns, inode)`，值 = md5；缓存落 `.dadao/writers/digest-cache.json`（或等价），进程内 + 跨进程复用。
2. 失效条件：任一键字段变化即重算；缓存文件损坏/缺失则回退现算（fail-open 但记日志）。
3. **不得削弱语义**：guard 的判据仍是「当前内容摘要」，只是避免重复计算同一份不变文件。
4. 并发安全：多进程同时写缓存用文件锁 + 原子 rename。
5. 提供 `--refresh-digests`（或 env）强制全量重算，用于工具链刚变动后的首跑。

## 验收

1. 单 item 的 guard 摘要耗时：改前 vs 改后（同一文件集），下降 ≥10×；
2. 20 并发 libc 单例批次的 CPU 总量对比（改前 1092 s 级），给出实测降幅；
3. **正确性**：替换工具链中任一二进制（临时改一个字节再还原）⇒ 摘要变化被检出（guard 仍能判 stale）；内容不变仅 touch ⇒ 命中缓存（不误报 stale）；
4. 缓存文件损坏 ⇒ 回退现算，不崩；
5. 证据脚本「运行期证据目录内 `run.sh`」正例 PASS + 注入 FAIL；`longrace_sched`/`longrace`/`l3_run` self-test 全绿。

## 约束

不改 `spec/`、`.tao/contracts/`、版本号；不改测试语义；日志 `<任务ID>-<purpose>.log`；不提交 git。
