# m19-testcases-016: tohost 客户端必须保存/恢复它用到的寄存器（ABI 回归）

**模块**：testcases
**项目里程碑**：M19
**依赖**：`m19-testcases-010`（非 `call` 入口）、`m19-fpga-009`（实测暴露）
**可并行分片**：否
**预估**：2–4 h
**档位**：小改
**状态**：待开始

## 背景（`m19-fpga-009` 实测暴露）

`m19-fpga-009` 全量跑到第 55 例时出现**新的板级 FAIL**：

```
[FAIL] tests/inst/01-load-store/st.o_rrii_rb.S  checks=23 exit=0 sig=184B
       signature mismatch at byte 118      （008 时同例 PASS，md5 fc341…）
```

根因：`m19-testcases-010` 的 `SEMI_TOHOST` 客户端**使用了 `rd4–rd7`/`rb4`/`rb6`/`rb17` 等 caller-saved 寄存器但未保存**。仿真走 `trap` 路径**不碰任何寄存器**，所以三方仿真全绿；板上走 tohost 客户端 ⇒ 跨一次 `SIG_DUMP` 的中间状态被破坏。

这不是「用例写错」——板上 semihosting 是**库函数**，其可见副作用必须与仿真一致（仿真不改寄存器）。

## 目标

1. 客户端（`tests/shared/asm/semihost_tohost.inc`）在入口**保存**自己用到的全部寄存器、出口**恢复**（栈可用：`SP` 在 guest 上下文有效；注意不要破坏返回点 rb17 的使用顺序）。
2. 保证：跨一次 semihosting 调用后，**除 `rd8`（返回值）外所有寄存器与内存副作用与仿真一致**（除 §6.4 协议区）。
3. 复跑 `st.o_rrii_rb.S` 与另外两条 `st.*`/`ld.*`，板上 PASS 且签名与 oracle 一致；并抽两条会多次 `SIG_DUMP` 的用例。
4. 三方仿真保持全绿（客户端在仿真中不参与，但源码改动不得影响 `trap` 路径）。

## 验收（逐条贴真实 rc/输出）

1. 客户端入口/出口的保存/恢复清单（哪些寄存器、存哪里、栈偏移），并证明**栈平衡**（进出 `SP` 相同）。
2. 板上：`st.o_rrii_rb.S` PASS（贴签名 md5 与 oracle 对照）；≥3 例复跑 PASS。
3. **可达 FAIL**：去掉某一处保存 ⇒ `st.o_rrii_rb.S` 复现 byte 118 不一致；还原回绿。
4. 门控：`check-inst-macro-scope`、`check-tests-index`、`check-knowledge-refs` rc=0；签名数据若受影响重生成并 `--data-only` rc=0。
5. 不改 RTL/spec、不升版本号、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；板级按 §5d；**注意 `m19-fpga-009` 仍在跑（板子独占）**，等它跑完再做板上验证。
