# m19-chipyard-025: 多放核（re-arm）+ settle 探测——把每例 38 s 降到 ~6–8 s

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-spec-008`（语义）、`m19-chipyard-024`（hmon semihosting）、`m19-fpga-011`（通用 runner）
**可并行分片**：否
**预估**：8–16 h
**档位**：大改
**状态**：待开始
**派发条件**：`m19-chipyard-024` 合入后（同一组件 + 同一 BootROM hex，写者互斥）

## 背景（用户 2026-12-04 裁定）

板级全量/套件跑批每例都要重烧（~38 s/例：烧录 + ~12 s UART 稳定 + 清握手 + 装载）。用户批准：

- **A：多放核（re-arm）**——`SYS_EXIT` 写完全部结果后**返回放核轮询**，宿主清 `MAILBOX` → 写下一例 → 重新放核 ⇒ 正常退出例**不再重烧**；
- **C：settle 探测**——烧录后用**轮询探测**（读一个已知地址）替代固定 12 s 等待；
- **B（TSI 软复位）不做**。

## 目标

1. **runtime/固件**：`SYS_EXIT` 路径在写 `EXIT_BLOCK`（`+0x30`/`+0x38`）与控制台 flush 之后，**跳回 `power_wait`**（`cfx_power_tiny.S` 的放核轮询），不再永久停机；`power` 的握手循环要能被**重复触发**（`MAILBOX` 撤销后重新比较）。
2. **宿主**：`dadao_tsi_host` 增加「撤销 + 重放」能力（如 `--rearm`：清 `MAILBOX`、写 payload、`VERSION=1`、`MAILBOX` 低/高半），供 runner 连续跑多例。
3. **runner**：`board_*_run.py` 改成「一个 bitstream 跑多例」：每例 `rearm` + load，**不再每例重烧**；仅当 `TIMEOUT`/`DESYNC` 时才重烧（自动 ≤3 次）。
4. **settle 探测**：烧录后轮询读（如 `VERSION`/一个固定地址）直到成功，替代固定 sleep；记录实测 settle 时间分布。
5. **度量**：给出改前/改后每例耗时（目标 **38 s → 6–8 s**），并在 `inst` 子集（≥10 例）与一条 Embench 上实测。

## 验收（逐条贴真实 rc/输出）

1. 连续 ≥10 例在同一 bitstream 上跑完（日志证明**只烧了一次**），逐例结果与重烧路径**逐字节一致**。
2. 挂死/超时例仍能恢复（触发重烧，≤3 次），且 DESYNC 与 FAIL 分流不变。
3. settle 探测：给烧录后到首次成功读的实测时间（≥5 次样本），与固定 12 s 对比。
4. **可达 FAIL ≥3**：① 不撤销 `MAILBOX` ⇒ 第二例不启动（红）；② `SYS_EXIT` 返回前未写完 `EXIT_BLOCK` ⇒ 宿主判定错（红）；③ settle 不探测（固定 0 等待）⇒ 首读失败（红）。
5. 仿真不回归：短路形态与该改动无关，但 hmon/power 固件改动须三方全绿（45 例 + 回归）。
6. BootROM hex 重生成 + 补丁重导出；`check-index-blobs`/`patch-tree`/`--source-state`/`changelog` rc=0。
7. 两档综合（50/100）：`EXIT=0`+`FLOW_OK`，WNS 不退化。
8. 不改 spec 正文（由 `m19-spec-008` 落）、不升版本号、不接板、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；私有树构建；板级按 §5d。
