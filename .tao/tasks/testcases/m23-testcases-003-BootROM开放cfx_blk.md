# m23-testcases-003: BootROM 向 smon 开放 cfx_blk

**模块**：testcases
**项目里程碑**：M23
**依赖**：`m23-spec-001`（cfxha 33 已分配）、`m23-linux-001`（内核驱动需要 supv 权限；本件为其前置）
**可并行分片**：否（单固件一行 + 回归）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

## 背景

内核在 `cfx_umon`（ADR-0066 D1）上下文，`cfx_blk` 的 supv source 0 需要内核 early pass 打开，但 **BootROM 仍须先把 cfx33 交给 smon**（`tests/ee-vast/hmon_k0_vast.S` 的 `OPEN_SUPV_REGS` 列表没有 `cfx_blk`）。`m23-linux-001` 打开 `CONFIG_DADAO_BLK=y` 后，默认 K6 镜像在首次访问 cfx_blk 处 `CFXPERM` 停机（`die mode=2 code=0xe7`）；该任务已用一行固件变体验证驱动完整功能，但按约束未改本文件。

## 目标

1. `tests/ee-vast/hmon_k0_vast.S` 在 `OPEN_SUPV_ALL` 块内加 `OPEN_SUPV_REGS cfx_blk`（放在 cfx_time 之后、cfx_power 之前）；同步该段注释（如列举 cfx 的说明）。
2. 不改其它 cfx 的开放面；`OPEN_SUPV_ALL=0` 的权限负例变体不含 cfx_blk（与本件语义一致）。
3. 若 `cfx_blk` 别名在汇编层不可用，按 `contracts/cfx-aliases.txt`/`.tao/contracts/contract-cfx-aliases.md` 确认别名已存在（`m23-spec-001` 已加）；不得手写数字替代别名。

## 接口规范

- 输入：`tests/ee-vast/hmon_k0_vast.S`、`contracts/cfx-aliases.txt`、`m23-linux-001` 的 `CFXPERM` 证据。
- 输出：固件一行 + 注释；K0/K6 回归证据。
- 约束：只改 `tests/ee-vast/**`；不改内核/qemu/gem5/spec/契约。

## 验收标准（逐条贴真实 rc/输出）

1. `grep` 显示 `OPEN_SUPV_REGS cfx_blk` 在 `OPEN_SUPV_ALL` 块内、且 `OPEN_SUPV_ALL=0` 负例路径不含它。
2. `make check-linux-k0` rc=0（146/146，与基线同）；`make check-linux-k6` rc=0（111/111，与基线同）。
3. 组装/固件构建 rc=0；`check-arch-self-test`/`check-inst-asm` rc=0。
4. **可达 FAIL**：删该行 ⇒ 用 `m23-linux-001` 的驱动分支（或最小 cfx_blk 访问探针）实测 `CFXPERM`；`cp`+md5 还原后回绿（若内核分支不可用，至少用权限位探针/负例证明）。
5. `check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 不 commit、不 push；失败保留现场；临时目录 `/tmp/opencode/m23-testcases-003/`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
