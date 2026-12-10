# m23-userland-003: erofs 镜像、init 与 tmpfs overlay

**模块**：userland
**项目里程碑**：M23
**依赖**：`m23-userland-002`（Buildroot `output/target`）、`m23-linux-001`（内核块设备）
**可并行分片**：否（镜像/init 单点）
**预估**：8–16 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始

## 背景

rootfs 采用**只读 erofs + tmpfs overlay**（用户 2026-12-08 裁定）。Buildroot 负责 `output/target`；本任务把 target 变成可启动的块设备镜像与 `/init`，并定义 SD 原始布局（Vast 用）。

## 目标

1. **erofs 镜像**：把 `output/target` 打成只读 erofs 镜像（宿主 `mkfs.erofs` 缺失时，用 Buildroot `host-erofs-utils` 或组件内构建；版本/来源记录在 manifest）；镜像内文件 sha256 与 manifest 对账；`SOURCE_DATE_EPOCH=0`、无时间戳。
2. **`/init`**：在 target overlay 中放 `/init`（脚本或 busybox init）：挂 `proc/sys/dev(tmpfs)`、把根只读挂载、用 tmpfs overlay 覆盖 `/tmp`、`/var`（`/var` 可用 tmpfs + 预置空目录）；然后 `exec /bin/sh`（或按需启动负载）；失败必须显式报错退出。
3. **SD 原始布局**：定义 Vast 用的原始镜像布局（如 `[0, off)` 保留、`off` 起 erofs、尾部可扩展），写入 `userland/images/rootfs/README.md` 与 manifest；**不引入分区表/FAT**（除非任务内证明必要）；布局需与 M22 侧 SD 读能力对齐（M22 重定后 SD 不在其范围，本任务只定义，不依赖）。
4. **构建入口**：`userland/images/rootfs/build.sh`（或 Makefile 目标）一条命令产出 `rootfs.erofs` + `sd.img` + manifest；确定性。
5. 不改内核/QEMU/gem5；`/init` 的挂载依赖内核 `EROFS_FS`/`OVERLAY_FS`/`TMPFS`（`m23-linux-001` 已配）。

## 验收标准（逐条贴真实 rc/输出）

1. `mkfs.erofs`（或等价）rc=0；`rootfs.erofs` 可用只读挂载（宿主或 QEMU 内）验证至少 1 次；镜像内 `/bin/busybox`、`/lib/ld-musl-dadao.so.1`、`/init` 存在且 sha256 与 target 一致。
2. `sd.img` 的 erofs 偏移/大小与 README/manifest 一致；`dd` 取出该段与 `rootfs.erofs` 逐字节相同。
3. `/init` 在 QEMU/gem5 Vast（内核 + cfx_blk + sd.img）能启动到 shell，`mount` 显示 erofs 只读根 + tmpfs overlay；`/tmp` 可写、根不可写（写根报只读）。
4. 两次干净构建的 `rootfs.erofs`/manifest 相同（或差异逐条解释，禁时间戳）。
5. **可达 FAIL ≥2 路**：① 把 `/init` 的 overlay 挂载命令删掉 ⇒ `/tmp` 不可写/挂载断言红；② 把 sd.img 偏移改错 ⇒ 内核挂载失败；均 `cp`+md5 还原后回绿。
6. `check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；完成区 ≤30 行、不写运行期路径。

## 接口规范

- 输入：`output/target`（userland-002）、`m23-linux-001` 的块设备、erofs-utils。
- 输出：`userland/images/rootfs/**`（build 入口、`/init` overlay、manifest）、`userland/images/rootfs/README.md`（布局）。
- 约束：只改 `userland/`；不改内核/QEMU/gem5/spec。

## 待裁定

1. `mkfs.erofs` 来源（宿主包 vs Buildroot host package vs 组件构建）。
2. SD 布局细节（偏移/对齐/是否留 FAT 引导区）。
3. `/init` 形态（busybox init + inittab vs 纯脚本）。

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
