# userland/ — 用户态软件包与镜像的组装层

本目录把**上游组件的构建产物**组装成可启动镜像，并锁定每个镜像的内容。上游源码一律来自
`manifests/components.lock.toml` 锁定的 checkout：编译器、musl、内核等由 `components/` 承载；
busybox 与 Buildroot 属镜像层，其补丁树就放在本目录（`ADR-0071` D2/D3）——本目录不存上游源码。

## 目录职责

| 目录 | 职责 |
| --- | --- |
| `busybox/` | busybox 的补丁树 + `config.min` + README/changelog（`ADR-0071` D3，M23 从组件目录迁入） |
| `buildroot/` | Buildroot 的补丁树 + external tree + 外部工具链 wrapper（`ADR-0071` D2/D4；上游只在 `.cache`/`.work/source`，不建 `components/buildroot`） |
| `packages/<pkg>/` | 单个用户态包的配方：选择、配置、链接方式（M23 后续任务按需建立；尚未建立，不复制组件源码或补丁） |
| `images/minifs/` | **minifs**（ramfs/initramfs）：`make_initramfs.py` 生成 `/init` + busybox 的确定性 cpio 镜像与 `manifest.json`（`make linux-initramfs`） |
| `images/rootfs/` | **rootfs**（块设备镜像；Buildroot 外部工具链 = 本仓 clang + musl sysroot）：`build_rootfs.py`（target）+ `make_image.py`（只读 EROFS + `sd.img` + manifest）+ `make_boot_initramfs.py` / `build_boot_kernel.py`（无 `root=` cmdline 的启动链）+ `boot.py`（QEMU/gem5 Vast）+ `build.sh`（一条命令；M23 `m23-userland-002`/`003`/`006`）。**最终产物落 `.dadao/images`**（`images_dir`，经 `tools/infra/paths.py` 解析），`.work` 只留构建中间物 |
| `tests/` | userland 端到端门控：`check_userland.py`（`make check-userland`）+ README；同一 Buildroot target / sd.img 跑 qemu-user、gem5-SE、QEMU/gem5 Vast 并做 manifest 对账（`m23-integ-001`；`m23-userland-009` 迁入本目录） |
| `configs/` | 镜像间共享的配置（applet 选择、FHS 布局、init 形态；M23 后续任务建立） |

两个产物的分工（`.tao/knowledge/milestones-m23.md`）：**minifs** 常驻内存，验证「核与 ISA
对不对」；**rootfs** 落在块设备上，验证「真实程序能不能跑」。

## 规则

1. **补丁树与上游源码各只有一份。** 镜像条目一律取自上游 checkout 的构建产物（如 busybox
   ELF、musl 的 `crt1.o`/`libc.a`、内核 `scripts/syscall.tbl`）；补丁归 `components/<c>/`，
   镜像层自有组件（busybox、Buildroot）的补丁归 `userland/<c>/`，两者用同一套
   `apply_series`/`make_patch`/`check_patch_tree`（路径取自 manifest）；版本锁定只归
   `manifests/`，同一补丁出现第二份副本即为错误。
2. **manifest 是镜像的唯一记录。** `manifest.json` 逐条目记录 sha256/size，镜像内容以它
   锁定；不写宿主路径、不写构建时间。
3. **确定性可复现。** `SOURCE_DATE_EPOCH=0`、`-ffile-prefix-map`、`--build-id=none`、
   cpio mtime/uid/gid 0、条目字典序、4 字节对齐；同一工具链连续两次构建字节一致。
4. **共享构建树的写者自行登记。** 绕过 `make` 包装直接调用（探针/套件）时，脚本自己调用
   `writer_guard.register_writer(...)`，组件由实际构建根派生，不写死。
5. **尺寸上限。** minifs 的 `INITRAMFS_MAX_BYTES = 4 MiB` 由构建脚本与 `check-linux-k6`
   双重断言；改上限属于设计变更，须先裁定。boot initramfs 沿用同一上限。
6. **镜像工具不自带于宿主。** rootfs 的 `mkfs.erofs`/`fsck.erofs` 只能来自 Buildroot
   host 包（`BR2_PACKAGE_HOST_EROFS_UTILS`），版本记入镜像 manifest；宿主是否装有同名
   工具不影响构建，也不得成为静默回退。
