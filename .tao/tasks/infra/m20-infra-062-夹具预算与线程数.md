# m20-infra-062: 夹具修正（arch gem5 单例预算 10 s→60 s、timing 成员 num-threads）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-testcases-065`
**可并行分片**：否
**预估**：1 h
**档位**：小改
**状态**：待开始
**执行环境**：本地

## 背景（065 判定的 E 类 6 例）

1. `run_arch.py:539` 的 `platform_timeout={"qemu":10,"gem5":10,…}` 对 gem5 太小：4 条 `arch-cache-00x` 实测 10.33–10.56 s，卡在 10 s 预算上被判 `rc=-2`；`--timeout 120` 四条全 PASS。
2. gem5 timing 的 `--num-threads` 默认 1（`se.py`），`pthread_cond-smasher` 因只有 1 个 ThreadContext 而失败；给 64 后 PASS。

## 范围

1. `run_arch.py` 的 gem5 单例预算提到 **≥60 s**（与其它平台口径一致：由 longrace 的 `--timeout` 覆盖时以覆盖为准）；
2. longrace 矩阵里 gem5 timing 成员按需传 `--num-threads ≥64`（或驱动默认改为 64，二者择一并说明）；
3. 不改测试语义。

## 验收

- `arch-cache-001..004` 在 gem5 上 PASS（无需手动 `--timeout 120`）；
- `pthread_cond-smasher` 在 gem5-se-timing 上 PASS；
- 证据 `run.sh` 正例 PASS + 注入 FAIL。

## 约束

不改 `spec/`、契约、版本号；不提交 git。
