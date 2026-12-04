# m19-integ-007: `guard_lo` 逐访问检查（ISS-m19-004）

**模块**：integ
**项目里程碑**：M19
**依赖**：`ISS-m19-004`、`m19-testcases-018`（发现）
**可并行分片**：否（qemu + chipyard 两组件，逐个落地）
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**派发条件**：`m19-chipyard-026`/`022` 收尾后（同组件写者）；qemu 写者空闲

## 前置裁定（ISS-m19-005，必须先有结论）

`guard_lo` 与「连续 256 KiB SRAM、无翻译」的机器模型矛盾：物理上连续 SRAM 不会 CFXMEM；现状是 **QEMU 按 spec 字面人工挖洞、RTL 按连续窗口实现**。两条路：
- **①（推荐）**：改 spec——`guard_lo` 为「保留区、不做地址解码」，删 QEMU `ram_guard_*`；本任务缩为「删 QEMU 洞 + 断言写入正常落 SRAM」，不需改 RTL。
- **②**：保留 spec 字面——RTL 增加地址解码把 `0x38000..0x39000` 挖成洞（CFXMEM），并修 QEMU 逐访问判定。
**未裁定前不得开工。**

## 背景

`spec/Kaiwu` 地址表：`0x38000..0x39000`（4 KiB）= `guard_lo`，**不映射**，访问/取指 ⇒ **CFXMEM**。`m19-testcases-018` 实测：

- 从 `main` 写 `0x38ff8` **不挂**（`rc=0`）——QEMU `TARGET_PAGE_BITS=16`，栈页 `tlb_fill` 后整页缓存为已映射，洞判定只在 fill 时做一次
- 只有首次访问（fill 时）才 CFXMEM ⇒ 洞内后续写入漏检；`tests` 侧因此只能用 canary 当判据

## 目标

1. QEMU：`guard_lo`（及 `guard_hi` 若同构）改为**逐访问**判定（或 fill 后仍按 hole 检查），任何读写/取指进洞都报 CFXMEM。
2. **RTL（chipyard）实际未实现 guard_lo**（`ISS-m19-005` 已登记）：Tiny 的 `loadWindows` 是整段 256 KiB，`inSpecWindow` 把 `0x38000` 判为合法 ⇒ 板上/仿真写 guard 不报 CFXMEM。要求：把 Tiny 的 SRAM 窗口拆成 `0x2000..0x38000` 与 `0x39000..0x40000` 两段（排除 `guard_lo`），使洞内访问/取指 ⇒ CFXMEM；Vast 无 guard，保持。
   - 若实现代价大或语义有争议，**停下报主会话/用户裁定**（可选：删 spec 的 guard_lo，改走纯软件 canary）。
3. 用例：`tests/inst` 或 arch 侧加一条「写 guard_lo ⇒ CFXMEM」（三平台一致）。
4. `m19-testcases-018` 的 canary 保留（栈/堆边界软件哨兵），但不再承担「洞检查」职责。

## 验收（逐条贴真实 rc/输出）

1. 到达 `0x38ff8`/`0x39000−8` 的读写与取指 ⇒ QEMU 报 CFXMEM（`rc` 与 trap 信息），gate 三平台一致。
2. **可达 FAIL**：改回「只 fill 判」⇒ 写 `0x38ff8` 不报 ⇒ 新用例红；还原回绿。
3. 回归：`m19-testcases-018` 的 malloc/sbrk 用例仍 PASS；`check-idl`/`check-case-ledger`/`--data-only` rc=0。
4. 补丁以当前 master 为 base 导出；`check-patch-tree`/`--source-state`/`check-component-changelog` rc=0。
5. 不改 spec（若需改 spec 另提待裁）、不升版本号、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；组件逐个子树（qemu → chipyard）；同组件单写者。
