# m19-testcases-008: 补异常类 inst 用例（ISS-547 收口）

**模块**：testcases
**项目里程碑**：M19
**依赖**：`m19-chipyard-017`
**可并行分片**：否
**预估**：2–4 h
**档位**：小改
**状态**：待开始
**派发条件**：无（随时可派；不写 chipyard 补丁）

## 背景

`ISS-547`：`m19-chipyard-017` 把异常判定拆成两段（`ILLI`/`UNDI` 与 cfx 地址/权限在 `sDec`；RAS/MALIGN/CFXESC/TLB 在 `sExec`），但 45 张 oracle 图不含 `tests/inst/11-cfx/*` 与 `ILLI`/`UNDI`，该语义改动目前**只有源码核对 + `static` 断言覆盖、没有功能回归**。后续每一刀都可能再动这条路径，缺一条固定回归。

## 目标

1. 在 `tests/inst/` 增补异常类代表例（各一条即可，规模按「一能力一向量」）：
   - **非法指令**（`ILLI`）与**未定义指令**（`UNDI`）各一条，覆盖「译码段判定」路径
   - **cfx 地址异常**与**cfx 权限异常**各一条，覆盖 `sDec` 里的 cfx 地址/权限检查
   - 若已有现成向量（`tests/inst/11-cfx/` 等）可直接纳入代表集，不重复造
2. 纳入 `tests/inst` 的 oracle 图与代表集清单，使后续时序任务的 46 例回归自动包含这些例。
3. 期望值必须**独立派生自 spec**（不从 RTL 反推）：退出码按 spec §7.1 分段编码；`cause_info` 按 spec 的异常记录口径。

## 验收（逐条贴真实 rc/输出）

1. 新增/纳入的用例在 chipyard 上跑通，签名**逐字节**与 spec 派生的期望一致（贴用例名与签名/退出码）。
2. 代表集清单更新后，回归总数与 `check-case-ledger` / `check-tests-index` 一致（rc=0）。
3. **可达 FAIL ≥2 路**：① 把某条期望退出码改错 ⇒ 该例红；② 把 RTL 的 `sDec` 判定改成 `sExec`（或反向）⇒ 至少一条异常例行为变化（如无法在预期时点进入 hmon）并给出真实输出；均 `cp`+md5 还原回绿。
4. 不改 chipyard 补丁实现（只读）；不改 spec 语义；不升版本号；不接板。
5. `ISS-547` 关闭并更新 issue 计数锁；`check_issues.py` rc=0。
6. 完成区 ≤30 行，不写具体 `.work/**` 路径。

## 约束

独立 `git worktree`；**不提交 git**；测试向量与期望值不得从 LLVM/QEMU 生成（须独立派生自 `spec/`）。
