# m21-gem5-014: FS semihosting 写方向可见性（pending store 覆盖 guest 缓冲）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-010`（FS semihosting 读方向 overlay，已验证）+ `m21-gem5-012`（SE syscall 写覆盖实证，验收后派）
**可并行分片**：否（`inst.cc`/`semihosting` 路径单写者；可与 `m21-gem5-013` 串行）
**预估**：3–5 h（无同类、粗估）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树 + 275 镜像复跑）

## 背景（010/012 证据）

- `m21-gem5-010` 只对 FS semihosting **读**方向（`SYS_WRITE` 参数块/缓冲区）做 pending-store overlay，修好了 196 个 `fail_sig0`。
- **写方向同类风险未覆盖**：semihosting **写** guest 缓冲时，Minor 已执行未写回的 pending store 可能在 semihosting 写之后回写、覆盖 guest 缓冲。
- `m21-gem5-012` 已在 **SE 侧实证**：`statvfs` 的降序清零 store 覆盖 off8（`f_bsize`）/off16（`f_blocks`），同一「store 覆盖 functional 写」模式。

## 范围

1. 修 FS semihosting **写**路径与 pending store 的顺序/可见性（覆盖 `SYS_READ`/`SYS_WRITE` 参数块与缓冲区、`SYS_EXIT` code 的写方向）。
2. 构造「semihosting 写被 pending store 覆盖」探针，证明修复前后行为差。
3. 全量 275 镜像回归不退化；不破坏 atomic/timing。
4. 只改 `components/gem5/patches/**`；不改 `spec/`、`contracts/`、`.tao/contracts/`。

## 接口规范

- 输入：`src/arch/dadao/inst.cc`/`semihosting.hh`、`src/cpu/minor/*`（pending store overlay）、`m21-gem5-012` 的写覆盖实证。
- 输出：FS semihosting 写方向可见性修复 + 探针 + 275 回归证据。
- 约束：不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号；只改 `components/gem5/patches/**` + 本任务书。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 写覆盖探针：构造 semihosting 写被 pending store 覆盖的场景，修复后 guest 缓冲正确、不被覆盖；修复前（注入回退）FAIL。
2. 全量 275 镜像回归：`fail_sig0` 仍归零（读方向不退化）、无新增 fail；`ld.o_rrii_rd` 仍 176 B。
3. 不回归 atomic/timing（semihosting 写方向行为逐字节不变）。
4. **注入**：把写方向修复回退（semihosting 写仍可见 pending store 覆盖）⇒ 探针 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/gem5/patches/**`（+ 本任务书）；私有 gem5 树构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原，禁 git 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：写方向修复是否复用 010 的 `overlayPendingStores` 三队列遍历（DRY），还是独立走 commit/LSQ 可见写路径——按最小改动原则定；若与 `m21-gem5-012` 的 `hasPendingStores` 同构，一并评估合并（012 follow-up ②）。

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
