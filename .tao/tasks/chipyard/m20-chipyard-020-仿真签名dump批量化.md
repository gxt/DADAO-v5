# m20-chipyard-020: 仿真签名 dump 批量化（去掉逐字节 hmon+tohost 往返）

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m19-chipyard-030`（semihosting 单形态收敛，已实现待验收）
**可并行分片**：否（改 inst harness + 写协议）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**派发条件**：`m19-chipyard-030` 合入 master（同一 sim harness 不双写）

## 背景

`m19-chipyard-030` 把仿真收敛到与 FPGA 相同的 `trap → hmon → tohost` 单形态后，实测新共享 sim 相对旧 sim（同用例、3 次中位数）：

- `trap_semihosting` 7.88 → 13.30 s（1.69×）
- `ld.o_rrii_ra` 8.78 → 33.18 s（3.78×）
- `st.o_rrii_rb` 8.68 → 28.73 s（3.31×）
- `cs.eq_rrrr_rd` 8.28 → 21.81 s（2.63×）

030 的测量结论：根因是 inst harness 的逐字节 `SIG_DUMP_CHARS`（每字节一次 hmon+tohost 往返），不是 trap 路径本身。

## 目标

1. **量化分解**：在固定用例上给出往返次数 / 单次往返周期与墙钟、trap/服务/串行开销占比；改造前后同口径各测 3 次取中位数。
2. **批量 dump**：一次 semihosting 调用承载多字节或一段签名（harness 侧先收集再批量写；如必须扩 hmon 写服务，按既有流程重建 BootROM 并回灌 canonical hex）。**保持 ABI 单形态**——不得重新引入 DPI 短路或第二个 semihosting 形态。
3. **签名不变**：`tests/data/inst-signature/expected.tsv` 与改造前逐字节一致；任何差异逐例解释，不得少例/放宽。
4. **性能目标**：上述四例相对旧 sim 目标 ≤1.3×（以实测标定）；达不到须给剩余长尾分解，是否接受由用户裁定。
5. **门控与重建**：sim 重建；`check_tiny_hmon`、`check-inst-asm`、`check-idl`、`check-patch-tree`、`--source-state`、`check-component-changelog`、`check-index-blobs` 全绿。
6. 不改 spec 正文、不升版本号、不接板、不提交 git；完成区 ≤30 行。

## 验收（逐条贴真实 rc/输出）

1. 改造前后四例各 3 次中位数与倍数表；往返次数现场计数（不得写死）。
2. 签名 `expected.tsv` 逐字节一致（逐例计数现场派生）。
3. **可达 FAIL**：关闭批量路径回到逐字节 ⇒ 性能断言红；批量边界错位（少/多一字节）⇒ 签名断言红；还原后回绿。
4. 门控全绿（见目标 5），贴 rc 与关键输出。
5. 补丁以 manifest base 重导出，`check-patch-tree` 0 problem；若动 BootROM，附 canonical hex 回灌与 md5。

## 约束

独立 `git worktree`；私有源树 apply/构建；共享 sim 由合并动作重建；禁 `git checkout/restore/stash` 还原、禁 `git add -A`、禁 `pkill -f`；证据脚本固定写「运行期证据目录内的 `run.sh`」，正文不写具体 `.work/**` 路径。
