# m20-testcases-036: picolibc 的 `sysconf(_SC_CLK_TCK)` 与 `times()` 单位对齐

**模块**：testcases
**项目里程碑**：M20
**依赖**：无（组件补丁 + 重建）
**可并行分片**：否（改 `components/picolibc/**`，需重建安装根）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 问题（`ISS-506`）

`m15-infra-010` 修好 `times()` 后，`sysconf(_SC_CLK_TCK)` 仍返回 `SYS_TICKFREQ`（1e9），而 `times()` 的 `CLOCKS_PER_SEC` 是 1e6 ⇒ **两个单位不一致**（`ADR-0058 D2` 第 2 条后半未落地）。程序用 `times()` 的返回值除以 `sysconf(_SC_CLK_TCK)` 会算错 1000 倍。

## 目标

1. 在 `components/picolibc/patches/**` 里给 `sysconf` 的 `_SC_CLK_TCK` 分支一个与 `times()` 一致的常量（1e6），或让它读与 `times()` 同一真源；**不要**再引入第二个硬编码值。
2. 若 `SYS_TICKFREQ` 的语义就是 1e9（纳秒），则在注释里写明「`times()` 用 1e6 是本机约定，`sysconf` 必须跟随」并给出依据。

## 验收（逐条贴真实 rc）

1. 构建：`make build-picolibc`（或等价目标）+ `make install-host` rc=0；
2. 语义：写一个最小测试（`times()` 与 `sysconf(_SC_CLK_TCK)` 一致）在三平台（qemu 至少）跑通，贴 rc；
3. `check-picolibc-tests`（或等价）rc=0，`uncategorized=0`；
4. 注入：把 `sysconf` 改回 1e9 ⇒ 该最小测试红；`cp`+md5 还原 ⇒ 回绿；
5. 私有 `check-patch-tree` picolibc 段 0 problem、`check-component-changelog` rc=0；
6. 证据：运行期证据目录内 `run.sh`。

## 约束

独立 worktree（分支 = `m20-testcases-036`）；不提交 git；不改 spec/契约/RTL/引擎；组件补丁走 `private_source.sh picolibc` + 导出；还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径。
