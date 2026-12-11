# rootfs（Buildroot target → 只读 EROFS 镜像）

M23 的 **rootfs**：Buildroot 产出 `output/target`（`ADR-0071` D4），本目录把它打成
**只读 EROFS 块设备镜像**，并定义 Vast 启动链与 SD 原始布局（`m23-userland-003`）。

```
output/target ──mkfs.erofs──> rootfs.erofs ──offset 0 + 零尾──> sd.img
      │                                                           │
      └── build_manifest ──> manifest.json（布局 + 逐文件 sha256） │
                                                                  │
vmlinux（内嵌 boot initramfs：/init 挂 /dev/dadao-blk0、switch_root）┘
```

## 文件

| 文件 | 职责 |
| --- | --- |
| `build_rootfs.py` / `make_manifest.py` | Buildroot 外部树构建入口 + 逐文件 sha256（`m23-userland-002` 建立，`m23-userland-003` 只补 dl 镜像回退） |
| `make_image.py` | `target` → `rootfs.erofs` + `sd.img` + `manifest.json`（本任务新增） |
| `make_boot_initramfs.py` | boot initramfs：`/init` 挂 erofs 并 `switch_root`（本任务新增） |
| `build_boot_kernel.py` | 把 boot initramfs 嵌入 vmlinux（私有 build 目录，不碰共享内核树） |
| `boot.py` | QEMU / gem5 FS Vast 启动同一套产物并给 shell 喂脚本 |
| `build.sh` | 一条命令：target → 镜像（可选 `--kernel`、`--check-repro`） |

## target 软件集

`userland/buildroot/external/configs/dadao_vast_defconfig` 决定 target 内容
（`m23-userland-004`）：

- **构建工具**：busybox（init/switch_root/基础 applet 仍是默认）、`make`、
  `bash`、coreutils、util-linux、file、which、tar、gzip、xz、zstd。
  `BR2_PACKAGE_BUSYBOX_SHOW_OTHERS` 只让完整包在 Kconfig 中可选，不替换 busybox。
- **可再分发基准**：dhrystone、whetstone、lmbench（musl 无原生 RPC ⇒
  Buildroot 选 libtirpc）、coremark-pro（Apache-2.0；上游 Perl 结果解析脚本
  已改为可选，默认用最小 sh 驱动，target 不含 perl）、stress-ng（GPL-2.0+）。
  SPEC 后置；镜像不含 ssh/网络设备。

## 用法

```sh
# 一次性：工具链与源树
make install-host && make fetch
tools/infra/private_source.sh busybox <task-id>   # 带 v5 补丁集的私有 busybox 树

# 镜像 + 启动内核
userland/images/rootfs/build.sh \
    --busybox-src .work/private/<task-id>/source/busybox \
    --kernel --check-repro

# 启动到 shell（QEMU / gem5 同一 sd.img；--kernel/--sd 默认取 images_dir）
python3 userland/images/rootfs/boot.py --engine qemu \
    --command 'mount; touch /tmp/x && echo tmp-ok; exit 0'
```

**产物与构建树分离**（`m23-userland-006`）：五个最终产物——`rootfs.erofs`、
`sd.img`、`manifest.json`（镜像）、`initramfs.cpio`、`vmlinux`——默认写到
`images_dir`（`manifests/install-dirs.lock.toml` 的 `.dadao/images`，经
`tools/infra/paths.py` 解析，构建脚本不硬编码），可用 `build.sh --out DIR` 覆盖。
`--build-dir`（默认 `.work/build/rootfs`）只留运行期中间物：Buildroot 树/`output`、
boot initramfs 的 manifest、内核构建树与 mkfs/fsck 日志。

`--check-repro` 用第二个干净 build 目录重建并逐字节比较 `rootfs.erofs`、`manifest.json`
与 boot initramfs。所有运行期路径由命令行给出；提交树里没有宿主路径。

## 镜像布局（SD 原始布局）

| 区间 | 内容 | 说明 |
| --- | --- | --- |
| `[0, erofs_bytes)` | EROFS 文件系统 | **偏移 0**：无分区表、无 FAT、无保留引导区 |
| `[erofs_bytes, sd_total_bytes)` | 全零 | 尾对齐到 1 MiB；保留给未来的 overlay/数据区 |

- `sd_total_bytes = round_up(erofs_bytes, 1 MiB)`；`cfx_blk` 扇区 512 B，镜像长度必为
  512 的整数倍（1 MiB 对齐自动满足）。
- 偏移/大小/两个 SHA-256 都写进 `manifest.json` 的 `image` 段；`dd` 取出
  `[0, erofs_bytes)` 必须与 `rootfs.erofs` 逐字节相同（构建入口自己回读断言，证据脚本
  再独立 `cmp` 一次）。
- **为什么偏移 0**：首期只有一个只读文件系统，不需要引导区；少一层 `losetup` 少一个
  失败点。**未来对齐点**：M22 重定后 SD 物理通道不在其范围（`.tao/knowledge/MEMORY.md`），
  本任务只定义形态——若以后要加分区表/FAT 引导区，把 EROFS 起点移到 `EROFS_OFFSET`，
  同时让 boot initramfs 用 `losetup -o <offset>`（内核 `CONFIG_BLK_DEV_LOOP=y`）挂载，
  README/manifest 的布局字段随之更新。

## erofs 工具来源与确定性

- `mkfs.erofs` **不是宿主包**：由 Buildroot 2025.02.20 的 host 包
  `BR2_PACKAGE_HOST_EROFS_UTILS`（erofs-utils **1.8.5**，kernel.org snapshot）构建到
  `output/host/bin/`；版本与 flag 记进 `manifest.json` 的 `image.mkfs_erofs`。
- 确定性 flag：`--all-root`（uid/gid 0）、`-T 0`（所有时间戳 0）、`-U <固定 UUID>`、
  `-b 4096`；manifest 不含时间戳/宿主路径。两次干净构建的 `rootfs.erofs` 逐字节相同。
- `mkfs.erofs` 之后用同包的 `fsck.erofs` 复核镜像结构；产物缺失/工具缺失都是硬错误。

## 启动链

内核**没有 `root=` cmdline**（启动 ABI 不携带命令行），因此：

1. `make_boot_initramfs.py` 生成 boot initramfs（复用 minifs 的 `newc` 写入器与静态
   busybox，但**不是** minifs 镜像）：`/init` 挂 `proc/sys/dev`，等
   `/dev/dadao-blk0`（`m23-linux-001` 的 cfx_blk 驱动），以只读方式挂 erofs 到
   `/newroot`，把 `proc/sys/dev` 与 `/tmp`、`/var` 的 tmpfs **挂到 `/newroot` 上**，
   校验 `/newroot/init` 后 `exec switch_root /newroot /init`；任一步失败打印步骤并
   `exit 1`（内核 panic 可见，不会伪装成启动成功）。
2. 镜像里的 `/init`（`userland/buildroot/external/board/dadao/rootfs-overlay/init`）
   作为 PID 1 在 **只读 erofs 根**上运行：逐个校验 `mount` 表里的 erofs 只读根、
   `proc/sys/dev`、`/tmp`/`/var` tmpfs（**纯 shell 内建，不 fork**），任一缺失/类型不符
   即具名报错退出；全部成立后 `exec /bin/sh`。
3. `build_boot_kernel.py` 把该 cpio 作为 `CONFIG_INITRAMFS_SOURCE` 嵌入 vmlinux；
   defconfig/config slice 复用 K6 交付集（`kernel/tools/linux/boot_busybox.py` 的 pins）。

**为什么挂载在 switch_root 之前**：本内核在「已切换根之后、PID 1 派生过子进程再
exec 新镜像」时触发 `PTWFAULT(ip=0)`（`m23-userland-003` 最小化隔离：切换根后
`mount` 再 exec、或先跑任一外部命令再 exec 都崩；同样的命令放在 switch_root 之前、
或由子进程 exec，均正常）。因此挂载放在 boot initramfs 里、在新根上完成，rootfs
`/init` 只用内建命令校验后 exec，避开该内核缺陷。这是**内核侧待修缺陷**，已登记在
本任务「遗留问题」，不是 rootfs 设计选择。

## 已知限制（本任务绕行，须另立任务）

- **内核（exec-after-mount）**：见上；最小复现是 rootfs `/init` 里
  `mount -t proc proc /proc` 后 `exec /bin/echo` ⇒ `PTWFAULT(ip=0)`，同一序列放在
  switch_root 之前则正常。根因待内核侧定位。
- **gem5 FS Vast（多次 applet exec）**：连续约 4 次 applet exec 后出现 `PTWFAULT` /
  `unserved PTW detail=0x1 (MISSIGP)`；对 2 MiB `/bin/busybox` 做 `sha256sum` 必现，
  QEMU 无此问题。故 gem5 证据只用一次 `mount` + shell 内建（挂载/只读/可写/扇区）；
  镜像内容 sha256 由 QEMU 与宿主 manifest 覆盖。
- **BootROM（`tests/` 侧）**：`m22-testcases-001`（`d5f5a22a8`）重写
  `tests/ee-vast/hmon_k0_vast.S` 时丢了 `OPEN_SUPV_REGS cfx_blk`，内核首次访问
  cfx_blk 即 `CFXPERM`；证据在运行期注入该行（`boot.py --hmon-src`，不改 `tests/`），
  需另立任务补回。

## overlay 选择（本任务内定）

`/tmp`、`/var` 用**两个独立 tmpfs 挂载**，不用 overlayfs 的 upper/work 层：

- 根仍是纯粹的只读内容镜像（掉电安全、无需 fsck），可写面只有两个 tmpfs；
- `mount` 输出直接显示「erofs 只读根 + tmpfs /tmp + tmpfs /var」，验收断言无需解析
  overlay 内部结构；
- 当前没有跨重启持久化需求；需要持久化时再加 `overlayfs` upper（镜像布局的尾部保留区
  就是为此留的）。

## 关键口径

- **不编内核**（`BR2_LINUX_KERNEL` off）：内核来自 `kernel/linux`，本目录只提供
  启动镜像；`build_boot_kernel.py` 用**私有** build 目录，共享 `.work/build/linux`
  仍归 Linux 门控。
- **只改 `userland/`**：不碰内核/QEMU/gem5/spec/契约。
- **manifest 是唯一记录**：镜像内容以它锁定；不写构建时间、不写宿主路径。
