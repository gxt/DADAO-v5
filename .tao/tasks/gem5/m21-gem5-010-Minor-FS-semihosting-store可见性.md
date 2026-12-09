# m21-gem5-010: Minor FS semihosting store 可见性（196 fail_sig0 + SYS_EXIT code 风险）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-009`（已验证；本件承接其 196 fail_sig0 根因）
**可并行分片**：否（`inst.cc` 单写者）
**预估**：4–6 h（无同类、粗估）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树 + 009 的 275 镜像复跑）

## 背景（009 证据）

`m21-gem5-009` 275 镜像全量下 196 个 `fail_sig0`（`rc=0` 但签名 0 B）与 1 个 `atomic_rmw`（另立 011）。根因已定位（009 新发现 #1）：

- `ld.o_rrii_rd`：期望签名 **176 B**，gem5 Minor 输出 **0 B**，atomic/timing 均为 **176 B**；
- 在最后一条参数 store 与 `trap` 之间插 **16 条 nop** 即恢复 176 B、**4 条 nop 不足**（提交时序竞态）；
- semihosting 在 `DadaoInst::execute()` 内调用，参数块/缓冲区经 **functional PortProxy** 读取，**看不到 Minor store buffer 中尚未提交的 store** ⇒ `SYS_WRITE` 读 `size=0`、`SYS_EXIT` 读 `code=0`（单看 rc 会假绿，判据必须用签名长度）。

## 范围

1. 让 Minor 下 semihosting **观察已提交的 store**：flush/drain Minor store buffer，或让 semihosting 走 commit/LSQ 可见路径，或等价方案。
2. 覆盖 `SYS_WRITE` 参数块/缓冲区与 `SYS_EXIT` code 两处（均经同一 functional 读路径）。
3. **不破坏 atomic/timing**（它们不走 Minor store buffer，行为逐字节不变）。

## 接口规范

- 输入：`src/arch/dadao/inst.cc`（semihosting 调用点）、`src/cpu/minor/*`（store buffer / commit / LSQ 可见性）、`m21-gem5-009` 的 275 镜像复跑口径。
- 输出：Minor 下 semihosting store 可见性修复 + 275 镜像复跑证据。
- 约束：不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号；只改 `components/gem5/patches/**` + 本任务书。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 009 的 275 镜像全量重跑：196 个 `fail_sig0` **归零**（或显著下降并逐条登记残留根因）；`ld.o_rrii_rd` 输出 176 B。
2. `SYS_EXIT` code 正确（失败镜像 rc 不再被读 0；判据仍用签名长度 + rc 双验）。
3. 不回归：atomic/timing 下 `ld.o_rrii_rd` 仍 176 B、275 镜像签名/退出码不变。
4. **注入**：把 flush/drain 绕过（回到「semihosting 看不到未提交 store」）⇒ `ld.o_rrii_rd` 回 0 B / 比较 FAIL；`cp`+md5 还原 ⇒ 回绿。
5. `check-patch-tree`（私有树）**489 patches OK / 0 problem**。

## 约束

只改 `components/gem5/patches/**`（+ 本任务书）；私有 gem5 树构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原，禁 git 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：flush 方案选型——① semihosting 入口先 drain store buffer（顺序核，成本可接受）；② semihosting 改走 commit/LSQ 可见读路径；③ 其它等价方案。实现按最小改动原则定，最终以「atomic/timing 不变 + Minor 全绿」为判据。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待工程师填写）

#### 第 1 轮 reviewer 验收
（待审查者填写）
