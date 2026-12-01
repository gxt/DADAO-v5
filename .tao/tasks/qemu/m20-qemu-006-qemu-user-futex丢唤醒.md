# m20-qemu-006: qemu-user futex REQUEUE/WAKE 丢唤醒

**模块**：qemu
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（qemu 组件单写者）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（qemu 源树 + futex 探针）

## 背景

qemu-user 的 futex `REQUEUE`/`WAKE` 计数不一致与丢唤醒（约 1%，可致探针 0% CPU 挂死）。宿主同批 0/300 失败，故是 qemu-user futex 实现缺陷，非探针问题。

## 范围（逐个失败例）

1. `ISS-m20-160`：qemu-user futex `REQUEUE`/`WAKE` 计数不一致与丢唤醒。证据：① 未插桩顺序跑 300 次 3 失败（`requeue.sum-woken want=3 got=2` ×2、`sync.requeue-back want=3 got=2` ×1，均 rc=1），宿主同批 0/300；② 插桩：`sync.requeue-back got=2` 出站 `REQUEUE a→spare` 计满 3、回程只回 2，窗口内无 waiter 回用户态 ⇒ 非探针挪线程；③ 有 guest 线程在 50 ms 轮询超时下仍停 ≥5 s；④ 2 个 qemu 进程 0% CPU 挂死（4 h29 m / 2 h05 m）。现码证据：qemu-user futex `REQUEUE`/`WAKE` 实现（计数与唤醒投递）。

## 验收

1. 定位并修复 qemu-user futex `REQUEUE`/`WAKE` 的计数与唤醒投递，修复后 300 次连跑 0 失败（贴真实 rc 与计数）。
2. 探针确定性复现：`sync.requeue-back`/`sum-woken` 不再 got=2；无 0% CPU 挂死进程。
3. 注入：还原 futex 修复 ⇒ 300 次内复现 got=2/丢唤醒；`cp`+md5 还原 ⇒ 0 失败（贴真实 rc）。
4. 范围对账：改动仅限 `components/qemu/patches/linux-user/**`（futex 相关）与本任务书；合入时对 qemu `replay_source.sh` → 重建 → `install-host`。

## 约束

独立 worktree（分支 `m20-qemu-006`）；不提交 git；不改 `spec/`/契约/其它引擎；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`；新 issue 用预留号段 `ISS-m20-113`–`119`。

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
