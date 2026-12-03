# m19-testcases-015: 新增 `tests/inst/00-isa-design/trap_semihosting`（专测 semihosting 通路）

**模块**：testcases
**项目里程碑**：M19
**依赖**：`m19-spec-007`（semihosting 限定 `cfx_hmon`）、`m19-testcases-014`（调用点改写）
**可并行分片**：否
**预估**：2–4 h
**档位**：小改
**状态**：待开始
**派发条件**：`m19-testcases-014` 合入后（同目录写者互斥）

## 背景

用户 2026-12-04：`trap_ciii_cfx` **只测 trap 指令本身**，不再包含 semihosting 断言（`m19-testcases-013` 已删 `__case1`）。semihosting 通路需要**独立用例**，并且要能在**板上**跑（FPGA 形态：`trap cfx_hmon, 0x3FFxx` → hmon 判 `0x3FF` → tohost → 返回）。

## 目标

1. 新增 `tests/inst/00-isa-design/trap_semihosting.S`，覆盖：
   - `trap cfx_hmon, 0x3FFxx` 进入 semihosting（**不**进异常向量），服务完成后**返回到 `trap+4`**（用返回后写入的哨兵值断言）；
   - 服务号取 `rd16`、参数指针 `rb16`、返回值落 `rd8`（用一条有返回值的服务，如 `SYS_CLOCK`/`SYS_ERC` 等价物）；
   - 至少两个服务（一个无返回如 `SYS_WRITE0`，一个有返回），逐字节比对输出/返回值；
   - 边界：`immu18 = 0x3FF00`/`0x3FFFF` 两端各一条。
2. **三方一致**：IDL/QEMU/gem5/chipyard 逐槽一致；板上可跑（走 hmon 转发，依赖 `m19-chipyard-024` 的 bitstream；若尚未就绪，标「待板级」）。
3. 纳入代表集与 `tests/case-ledger.tsv`；重生成签名数据（`--data-only` rc=0）。

## 验收（逐条贴真实 rc/输出）

1. 四方（含板）结果：退出码/签名/控制台逐字节一致；给每槽期望与实测。
2. 边界两端（`0x3FF00`/`0x3FFFF`）各有断言。
3. **可达 FAIL ≥2**：① 服务号改错 ⇒ 红；② 返回点改成 `trap` 本身（死循环）⇒ 超时红；均还原回绿。
4. 门控：`check-case-ledger`/`check-tests-index`/`validate-vectors`/`check-inst-macro-scope`/`check-knowledge-refs` rc=0。
5. 不改 RTL/spec；不升版本号；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；板级按 §5d（自动重烧 ≤3 次，上下电须用户在場）。
