# m19-chipyard-028: `uartpty*` 落盘位置修复（不得写仓库根）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：无（独立缺陷修复；与 027/026 同组件，须串行）
**可并行分片**：否（改 `components/chipyard` 补丁，组件单写者）
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**派发条件**：`m19-chipyard-027` 合入后（同组件单写者）

## 背景（用户 2026-12-04 指出：不许用 .gitignore 隐藏）

chipyard `testchipip` 的 UART bridge 在**当前工作目录**创建 `uartpty<N>` 软链：

- `generators/testchipip/src/main/resources/testchipip/csrc/uart.cc:69`
- `symlink(ttyname(...), "uartpty<N>")`（firechip 的同名代码同样）

任何 Verilator 仿真只要 cwd 落在仓库根，就会在根目录留下 `uartpty1`。本项目已多次出现（17:06 由 M20 的 verilator 会话产生），此前用 `.gitignore` 忽略是**掩盖**，已撤销（`49100131a`）。

## 目标

1. 在组件补丁里改该 bridge：软链落点由环境变量控制
   - `DADAO_UARTPTY_DIR`（缺省 `${TMPDIR:-/tmp}/dadao-uartpty`）；
   - 目标目录不存在则创建；**不再写 cwd**；
   - 打印实际路径，便于交互使用；doc 说明「需要 `./uartptyN` 时设 `DADAO_UARTPTY_DIR=.`」。
2. 覆盖 firechip 同名实现（若本项目构建会用到）。
3. **检测而非隐藏**：仓库根出现 `uartpty*` 应判 FAIL——加入现有主树巡检/`check-dirs` 类门控（或新增一条最小检查），不再用 `.gitignore`。
4. 重建受影响的最少仿真（Tiny 一份冒烟即可）证明新路径生效；Vast 若成本高可只报「未重建」。

## 验收（逐条贴真实 rc/输出）

1. 补丁导出（以当前 master 为 base，整文件补丁按规范重导出）、`check-patch-tree`/`--source-state`/`check-component-changelog`/`check-index-blobs` rc=0。
2. 在**仓库根**跑一次最小 Verilator 仿真：根目录**无** `uartpty*`，软链出现在 `DADAO_UARTPTY_DIR`；给 `ls` 证据。
3. 设 `DADAO_UARTPTY_DIR=.` 时行为回到 cwd（兼容交互），并清理干净。
4. **可达 FAIL**：把落点改回 cwd ⇒ 根目录检测项红；还原回绿。
5. 不改 spec、不升版本号、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；组件构建用私有源树；同组件单写者。
