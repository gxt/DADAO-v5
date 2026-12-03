# m19-spec-007: semihosting 限定 `trap cfx_hmon` + 交付机制（仿真短路 / FPGA 经 hmon）

**模块**：spec
**项目里程碑**：M19
**依赖**：`m19-spec-005`（tohost 协议）
**可并行分片**：否
**预估**：2–4 h
**档位**：中改
**状态**：待开始

## 背景（用户 2026-12-04 裁定）

原来 spec 规定 semihosting 判定「只看 `immu18`、与 cfxha 无关」，导致：
- 源码里普遍写 `trap cfx0, 0x3FFxx`（77 个文件）；
- FPGA 上无法实现（短路后的宿主应答者是 C++ DPI，综合不了）。

用户裁定 **方案 A**：**semihosting 的 trap 统一规定为 `trap cfx_hmon`**（cfxha=3）；并明确**交付机制两形态**：
- **仿真**：保持现状（译码短路 → 宿主应答者/DPI），行为不变；
- **FPGA**：**正常执行 trap**（进 hmon 向量），由 **`cfx_hmon` 检查 `immu18[17:8]`**：`== 0x3FF` ⇒ 用 `tohost` 与宿主通信；否则按正常 trap 流程处理。

## 目标

1. 改 `spec/Kaiwu-测试机运行环境.md` §5.1/§4.3：
   - semihosting 判定收紧为 **`cfxha == 3`（hmon）且 `immu18[17:8] == 0x3FF`**；`trap` 到其它 cfxha 且落在该窗口 ⇒ **不再是 semihosting**（按一般 trap 规则：Tiny 上为未实现 cfx ⇒ ILLI）。
   - 新增「交付机制」段：两种实现形态（短路/监视器转发），并规定 **FPGA 形态下 hmon 的职责**：读 `immu18[17:8]`、服务号取 `rd16`、参数指针取 `rb16`、结果写 `rd8`、`escape` 回 `trap+4`。
   - 说明与 `tohost/fromhost`（§6.4）的关系：hmon 转发沿用同一命令字/参数块协议。
2. 同步 `contracts/`（若有 semihosting 调用约定条目）与 `docs/`/`spec` 交叉引用；`spec/.manifests.toml` 哈希。
3. **不升版本号**（用户未认可）；**不改实现**。

## 验收（逐条贴真实 rc）

1. spec 中可 grep 到「cfx_hmon」「0x3FF」「交付机制」「hmon 转发四步」；旧表述「与 cfxha 无关」已删除或在「历史」语境。
2. `check-spec-refs`/`numbering`/`changelog`/`purity`/`codeblocks`、`check-contracts-*`、`check-knowledge-refs`、`check-manifests-guard` rc=0。
3. **可达 FAIL**：把判定改回「与 cfxha 无关」⇒ 断言红；还原回绿。
4. 不改 RTL/工具/测试源码；不升版本号；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**。
