# m23-integ-001: userland 端到端（user 直挂 + Vast SD rootfs）

**模块**：integ
**项目里程碑**：M23
**依赖**：`m23-userland-002`（rootfs target）、`m23-userland-003`（erofs/SD/init）、`m23-linux-001`（cfx_blk 驱动）、`m23-qemu-001`/`m23-gem5-002`（Vast 设备模型）
**可并行分片**：是（user 模式 / Vast 两路可并行执行，但同一套产物）
**预估**：12–24 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始

## 背景

M23 的两种产物与载体已就绪：minifs（内核/ISA 验证）与 rootfs（Buildroot 组装，只读 erofs + overlay）。本任务做**端到端验收**：user 模式直接挂载宿主目录跑真实负载；Vast 从 SD 镜像启动 rootfs 跑同一负载。

## 目标

1. **user 模式**（无块设备）：
   - QEMU user：`qemu-dadao -L <Buildroot output/target>` 跑 coremark/embench/自建 C/C++；
   - gem5 SE：`configs/dadao/se.py` 的 `-L <target>` 跑同一组二进制；
   - 记录每例退出码/输出/md5；两平台输出一致（差异逐条解释）。
2. **Vast 模式**（SD + `cfx_blk`）：
   - QEMU `-M kaiwu-vast` + `blk-drive=` + 内核 + `sd.img`（userland-003）启动，rootfs 挂载到只读 erofs + overlay，跑同一组负载；
   - gem5 FS Vast `--sd-image=` 同；记录启动日志（block device、mount、负载输出）。
3. **同一产物**：user 模式与 Vast 模式使用**同一份** Buildroot target / rootfs manifest；贴 manifest 对账。
4. **门控**：新增 `make check-userland`（或等价）作为本任务的机械入口：user 模式两平台负载跑通、Vast 两平台启动到负载、manifest 一致；是否入 L2/L3 在任务内说明（不擅自塞进 L1）。
5. 不改实现（除测试脚本/配置）；不改 spec/契约。

## 验收标准（逐条贴真实 rc/输出）

1. `make check-userland`（或任务内定义入口）rc=0；每例退出码/输出摘要贴出。
2. user 模式：QEMU user 与 gem5 SE 对 coremark/embench/自建 C/C++ 的输出逐例一致（或差异逐条解释）；动态链接器路径正确（`/lib/ld-musl-dadao.so.1`）。
3. Vast：QEMU 与 gem5 各启动到 rootfs shell/负载，`mount` 显示 erofs 只读根 + tmpfs overlay；同一负载输出与 user 模式一致。
4. manifest：user/Vast 使用的 target/rootfs 逐文件 sha256 相同；构建时间戳 0 处。
5. **可达 FAIL ≥2 路**：① 把 user 模式 `-L` 指向错误目录 ⇒ 动态链接失败（红）；② 把 Vast `sd.img` 换成空镜像 ⇒ 挂载失败（红）；均 `cp`+md5 还原后回绿。
6. `check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；完成区 ≤30 行、不写运行期路径。

## 接口规范

- 输入：`userland/images/rootfs/**`、Buildroot target、内核 vmlinux、QEMU/gem5 Vast。
- 输出：`tests/unit/userland/**`（或 `tools/userland/**`）的端到端脚本/配置、`Makefile` 入口、证据。
- 约束：只改测试/入口与 `userland/` 配置；不改实现/spec。

## 待裁定

1. 门控挂载层级（L2/L3 vs on-demand）。
2. 负载集合（coremark/embench/自建 C/C++ 各取哪些）。
3. Vast 启动时 `sd.img` 的传递方式（QEMU `blk-drive`、gem5 `--sd-image` 已有）。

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
