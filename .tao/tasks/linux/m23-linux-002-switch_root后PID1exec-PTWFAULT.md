# m23-linux-002: switch_root 后 PID1 exec 新镜像 PTWFAULT

**模块**：linux
**项目里程碑**：M23
**依赖**：`m23-linux-001`（cfx_blk 驱动）、`m23-userland-003`（rootfs 启动）
**可并行分片**：否（内核单点）
**预估**：8–16 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始

## 背景

`m23-userland-003` 在 QEMU/gem5 Vast 启动 rootfs 时发现：boot initramfs 挂载 erofs 后执行标准 `switch_root`（PID1 派生过子进程，再 exec 新镜像）⇒ **`PTWFAULT(ip=0)`**；任务用「挂载前移到 boot initramfs + rootfs `/init` 纯内建校验后 exec」绕行，未修内核。该缺陷会挡住将来「普通 `switch_root` / init 派生进程」的启动方式。

## 目标

1. 用最小复现（boot initramfs + 一个最小 `/init`，`switch_root` 后 exec）在 QEMU Vast 上稳定复现 `PTWFAULT(ip=0)`；记录 `excp_cause_id/cause_info`、`ip`、页表/ASID/PTBR 现场。
2. 定位根因（候选：`exec` 后 PTBR/ASID/页表基址未切、`switch_root` 的 mount/chroot 路径、PTW 对 `ip=0` 的翻译、用户栈/入口地址映射），按 `spec/DADAO-12 §5` 与 `arch/dadao` 实现逐条对照，给出证据。
3. 修复（若属实现缺陷）：改 `arch/dadao` 页表切换/exec 路径；若属 spec 语义缺口，停下写「待裁定」并给最小复现，不自行改 spec。
4. 回归：标准 `switch_root`（PID1 派生再 exec）在 QEMU 与 gem5 Vast 都能启动到 rootfs shell；`check-linux-k0` 146/146、`check-linux-k6` 111/111；`check-patch-tree` 0 problem。

## 验收标准（逐条贴真实 rc/输出）

1. 最小复现：修改前稳定 `PTWFAULT(ip=0)`（贴串口日志/cause 寄存器）。
2. 修复后同一流程 rc=0 到 shell；QEMU/gem5 各一遍。
3. 根因段：给出「代码/规范」证据（file:line + spec §），不是猜测。
4. **可达 FAIL**：把修复点回退 ⇒ 复现命令再次失败；`cp`+md5 还原后回绿。
5. `check-linux-k0`/`check-linux-k6`/`check-patch-tree` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `components/linux/patches/**`（私有树 + `make_patch`）；不改 QEMU/gem5/userland/spec；不 commit/push；临时目录 `/tmp/opencode/m23-linux-002/`。

## 待裁定

（若根因指向 spec 语义，写清选项与证据，交主会话）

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
