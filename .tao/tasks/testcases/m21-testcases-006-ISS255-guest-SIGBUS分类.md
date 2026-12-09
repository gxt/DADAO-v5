# m21-testcases-006: ISS255 known-fail 判据容纳 guest SIGBUS 7

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-gem5-013`（SE MALIGN 投递 SIGBUS，验收后派）
**可并行分片**：否（`tests/ee-user` known-fail 判据单写者）
**预估**：1–2 h（无同类、粗估）
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树 + libc 337 复跑）

## 背景（013 遗留 ②）

`m21-gem5-013` 修复后，`regression/flockfile-list` 从 host panic 变 **guest SIGBUS 7（rc=135）**，driver 判 `fail`。而 `tests/ee-user` 的 ISS255 known-fail 判据只认 **qemu host SIGBUS / gem5 non-guest end**，不认「gem5 guest SIGBUS 7」，故全量 libc 的 known-fail/fail 计数跨版本不可直接比较。

## 范围

1. 让 `tests/ee-user` 的 ISS255 known-fail 判据容纳 **guest SIGBUS 7**（与 013 的 MALIGN→SIGBUS 对齐），保留 qemu host SIGBUS / gem5 non-guest end 口径。
2. 不改 gem5 / `spec/` / `contracts/`；只改 `tests/ee-user` 相关判据。

## 接口规范

- 输入：`tests/ee-user` 的 ISS255 known-fail 判据（`run_libc_test_user.py` 或同源判据文件）、`m21-gem5-013` 的 `flockfile-list` guest SIGBUS 证据。
- 输出：扩展后的判据 + libc 337 复跑证据。
- 约束：不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号；只改 `tests/ee-user` 判据 + 本任务书。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. `flockfile-list` 在 Minor/atomic 下分类正确（guest SIGBUS 7 归入 known-fail，非 fail）。
2. 现有 libc 337 无回归（known-fail/fail 计数与 013 前基线对齐、可跨版本比较）。
3. **注入**：把判据改回「只认 qemu host SIGBUS / gem5 non-guest end」⇒ `flockfile-list` 变 fail FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `tests/ee-user` 判据（+ 本任务书）；私有 gem5 树复跑，共享树只读；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：guest SIGBUS 7 是否对所有 known-fail 站点统一容纳（而非仅 `flockfile-list` 特判）——按最小改动原则，先只扩 ISS255 判据，其它站点视需要跟进。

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
