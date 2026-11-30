# m20-chipyard-006: check-idl-full 的 3 条 cfx 镜像仅 chipyard 腿红的定位与修复

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m20-chipyard-004`（Vast 地址图重定，重放并重建了 Tiny sim `20cabf1e…`）、`m20-chipyard-005`（只重建 Vast）
**可并行分片**：否（同改 `components/chipyard/**` 与私有源树）
**预估**：3–6 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 源树 + Verilator）

## 现象（`ISS-m20-047`，P1）

`make check-idl-full` 在 master 上 **271/274**（此前 M17 收口时为 274/274）：

```
[FAIL] escape_ciii_cfx   exc  槽 28 / rc {idl:0,qemu:0,gem5:0,chipyard:4}
[FAIL] cfx2rc_crrr_cfx   exc  槽 14 / rc {idl:0,qemu:0,gem5:0,chipyard:7}
[FAIL] fence_ciii_cfx    exc  槽 14 / rc {idl:0,qemu:0,gem5:0,chipyard:0}
```

- 三条都**只有 chipyard 腿**不同；IDL/QEMU/gem5 三方一致（0）；
- `fence_ciii_cfx` 的 chipyard rc=0 但**槽值**不同（槽 14）；
- 时间点：Vast 几何链合入后。`m20-chipyard-004` 重放并**重建了两机**（Vast `32e283ac…`、Tiny `20cabf1e…`），`m20-chipyard-005` 只重建 Vast。

## 怀疑面（先证伪，不预设）

`m20-chipyard-004` 动了 `WumingParams`（10 个 SRAM 字段）、`WumingCore`（CFXMEM 窗口表）、`WumingTile`（loader/semi）、gewu 各 cfx 的 `cg6` 空间/向量——Tiny 与 Vast 共用这些类，可能改了 Tiny 的 cfx 访问。
**不代表结论**：也可能是 004 之前就坏、或与本次并发重建相关。

## 目标

1. **定位**：用「004 之前的 Tiny sim」与「当前 Tiny sim」跑这三条（`run_inst_tiny` 或 `check-idl-full --platforms chipyard` 单例），给出哪一侧红、以及第一个分叉槽/信号。若需要重建旧 sim，在**私有源树**里 checkout 到 `m20-chipyard-004` 之前的补丁集重建，不要动共享树。
2. **判据**：三条的期望值必须**从 spec/契约派生**（`SimRISC-11`、`DADAO-12 §5.2/§5.3`、`contract-isa`），不得按 RTL 实测反推。
3. **修**：若确认是 004 引入，改 RTL 让 Tiny 行为回到与其余三方一致；若确认是既有缺口，**不改期望**，登记 `expected-divergences` 或新 issue 并说明。
4. **回归**：`make check-idl-full` 回到 274/274（或给出「3 条中 N 条已修、其余按既有缺口登记」的逐条结论）；`check-gem5-decode`/`check-tiny-hmon` 与私有 `check-patch-tree` chipyard 段不回归。

## 验收

- `make check-idl-full` 的 chipyard 腿对这三条的 rc 与槽值（贴改造前后）；
- `check-idl`（L2，两方）保持 274/274；
- 注入：把修复点改回原样 ⇒ 该条重新红；`cp`+md5 还原 ⇒ 回绿；
- 证据：运行期证据目录内 `run.sh`（含注入/还原）。

## 约束

独立 worktree（分支 = `m20-chipyard-006`）；不提交 git；不改 `spec/`/`.tao/contracts/`/其它引擎；私有源树改完导出补丁；还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径。
