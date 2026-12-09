# m23-linux-001: 内核 cfx_blk 块设备驱动

**模块**：linux
**项目里程碑**：M23
**依赖**：`m23-spec-001`（cfx_blk 契约）、`m23-qemu-001` + `m23-gem5-002`（Vast 两平台设备模型，均已验证）
**可并行分片**：否（内核单点；与 `m23-qemu-002` 文件不交集）
**预估**：24–40 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：待开始

## 背景

`spec/DADAO-12 §4.12` 定义 `cfx_blk`（cfxha 33）：`cg8` INFO/几何、`cg15` 命令/DMA/状态、`cg16` 中断；QEMU/gem5 Vast 已实现（`m23-qemu-001`/`m23-gem5-002`）。内核现状：

- `arch/dadao/include/asm/cfx.h` 提供 `DADAO_CFX_READ/WRITE(cfxname, cg, rc)`（`cfx2rd`/`cfx2rc`）；
- 当前内核 D-cache 关闭（`arch/dadao/include/asm/cacheflush.h` 为 no-op），DMA 侧暂无需 cache 维护；
- 内核无块设备驱动，rootfs 只能靠 initramfs。

## 目标

1. 新增内核块设备驱动（建议 `drivers/block/dadao_blk.c` 或 `arch/dadao/drivers/`，按现有 Kconfig/Makefile 风格）：`DADAO_CFX_READ/WRITE(cfx_blk, cg, rc)` 访问寄存器；`INFO` 取扇区大小/总扇区数/flags/`max_transfer`；注册 gendisk（blk-mq 单队列或等价最小实现），设备名建议 `/dev/dadao-blk0`（或 `vda`，按内核惯例定）。
2. 请求路径：`READ`/`WRITE` 将 bio/请求映射为 LBA/count/PA，写 `cg15` 参数与 `cmd.START`；完成用状态轮询（`BUSY/DONE/ERROR`）或 `cg16` 中断等待（先轮询、后接中断，二选一在任务内定并记录）；错误按 `ERR_CODE` 映射为块层错误。
3. 配置：defconfig 增 `CONFIG_DADAO_BLK` 与 `CONFIG_EROFS_FS`/`CONFIG_OVERLAY_FS`/`CONFIG_TMPFS`（EROFS/overlay 供后续 rootfs；本任务至少编译在内核中）。
4. 测试：QEMU 与 gem5 Vast 各跑一遍：
   - 用一个小 raw 镜像（已知 pattern）验证：设备出现、容量正确、单扇区/多扇区 `read` 与镜像逐字节一致、`write` 后回读一致、越界 LBA 报 I/O 错误；
   - 用 minifs（现有 `userland/images/minifs`）里的测试程序或 `dd` 做端到端；不要求本任务挂载 EROFS（`mkfs.erofs` 宿主当前无，归 Buildroot/集成任务）。
5. 不改 QEMU/gem5/厂商实现；仅内核侧。

## 接口规范

- 输入：`DADAO-12 §4.12`、`arch/dadao/include/asm/cfx.h`、现有块层/中断框架、QEMU `blk-drive=` 与 gem5 `--sd-image=`。
- 输出：`components/linux/patches/**`（私有树导出）、defconfig patch、测试载体与证据、changelog。
- 约束：只改 `components/linux`；不改 spec/契约/qemu/gem5/chipyard/userland；不引入 DT/ACPI。

## 验收标准（逐条贴真实 rc/输出）

1. 私有内核构建 rc=0；`check-patch-tree DADAO_SOURCE_ROOT=<私有>` 0 problem。
2. QEMU/gem5 Vast 各：`/dev/dadao-blk0` 出现、`blockdev --getsize64`/`cat /sys/block/*/size` 与镜像一致；单扇区/多扇区读逐字节等于镜像（md5/hexdump）；写后回读等于写入内容；越界请求 ⇒ I/O error。
3. `BUSY=1` 期间不发新请求（驱动串行化）；`DONE/ERROR` W1C 在下次请求前清；超时路径有界（不挂死）。
4. 内核 config 断言：`CONFIG_DADAO_BLK=y`、`CONFIG_EROFS_FS=y`、`CONFIG_OVERLAY_FS=y`（`configs/defconfig` 或 `zcat /proc/config.gz` 实测）。
5. **可达 FAIL ≥2 路**：① 把 `max_transfer`/count 故意算错 1 扇区 ⇒ 回读比对红；② 把 `INFO` 容量读成 0 ⇒ 设备容量断言红；均 `cp`+md5 还原后回绿。
6. `check-linux-*`（K0/K6 现有门控，不新增 L1）、`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 私有树 `private_source.sh linux m23-linux-001`；不写共享 `.work/source`；共享重放由主会话合并后做。
- 不 commit、不 push；失败保留现场继续推进；临时目录 `/tmp/opencode/m23-linux-001/`。
- D-cache 当前关闭：DMA 直接用 PA、不做 cache 维护；若你在实现中发现必须开 cache/维护，写「待裁定」停下，不自行改 cache 配置。

## 待裁定

1. 完成方式：轮询 `BUSY/DONE` vs `cg16` 中断 + completion（先最小可行）。
2. 设备名/主次设备号（`/dev/dadao-blk0` vs `vda`）。
3. 测试镜像生成方式（宿主 `dd`/Python pattern；不入库大文件）。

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
