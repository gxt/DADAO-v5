# m20-qemu-005: semihosting SYS_WRITE(handle 1) 不落 chardev（qemu-system + gem5）

**模块**：qemu
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（qemu 组件单写者；gem5 同源改动需跨引擎对账）
**预估**：3–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（qemu 源树 + gem5 源树 + `tools/testcases/integ/cfx3` 探针）

## 背景

semihosting `SYS_WRITE(handle 1)` 在 `qemu-system-dadao` 与 gem5 不落 chardev（`SYS_WRITEC` 正常、chipyard RTL 正常），探针签名/console 输出被迫走逐字节回落。

## 范围（逐个失败例）

1. `ISS-m20-190`：`SYS_WRITE(handle 1)` 在 `qemu-system-dadao` 与 gem5 不落 chardev。现码证据：`tools/testcases/integ/cfx3` 探针 `PUTBUF` 先试 `SYS_WRITE` 再回落 `SYS_WRITEC`；对照：同一 reserved 探针去掉逐字节回落后 QEMU Vast console 0 B、gem5 0 B、chipyard RTL 18 B（`RESERVED OK n=48`）。qemu/gem5 的 semihosting `SYS_WRITE` 实现（句柄 1 应写 stdout/chardev）。

## 验收

1. 定位 qemu-system 与 gem5 的 `SYS_WRITE` 句柄 1 实现（应写 stdout/chardev）；修复后 `SYS_WRITE(handle 1)` 在 qemu-system（vast）与 gem5（FS）上落 chardev（console 非 0 B，与 `SYS_WRITEC`/chipyard RTL 对齐）。
2. 探针逐字节回落可去掉（或保留为兼容但不再是被迫路径）；去回落后签名/console 输出正常。
3. 若判定为「平台行为差异」（句柄 1 语义不同），只记「候选 divergence」，不写 `expected-divergences.yaml`（待用户书面认可），并在探针保留回落。
4. 注入：回退 `SYS_WRITE` 实现（或仅回落）⇒ console 0 B 复现；`cp`+md5 还原 ⇒ 回绿（贴真实 rc）。
5. 范围对账：改动仅限 `components/qemu/patches/**`（semihosting）与 `components/gem5/patches/**`（semihosting，如需）与本任务书；合入时对 qemu/gem5 `replay_source.sh` → 重建 → `install-host`。

## 约束

独立 worktree（分支 `m20-qemu-005`）；不提交 git；不改 `spec/`/契约/其它引擎/RTL；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`；新 issue 用预留号段 `ISS-m20-113`–`119`。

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
