# rootfs（Buildroot 外部树产物）

M23 的 **rootfs** 构建入口（`ADR-0071` D4）。这里不放配方——配方在
`userland/buildroot/external/`，补丁在 `userland/buildroot/patches`；本目录只有
**构建入口** 与 **manifest 工具**。

## 用法

```sh
# 1) 一次性：工具链与源树（主控机）
make install-host                 # clang/llvm + musl sysroot 就位
make fetch                        # .work/source/{buildroot,busybox,linux,embench-iot}
tools/infra/private_source.sh busybox <task-id>   # 带 v5 补丁集的私有树

# 2) 构建（无内核；BR2_LINUX_KERNEL off）
python3 userland/images/rootfs/build_rootfs.py \
    --build-dir .work/build/rootfs \
    --busybox-src .work/private/<task-id>/source/busybox \
    --check-repro

# 3) 产物
#   .work/build/rootfs/output/target      <- Buildroot target 树（QEMU user -L 直挂）
#   .work/build/rootfs/manifest.json      <- 逐文件 sha256（无时间戳）
```

`--phase0` 只构建「外部工具链 + 自建 `dadao-load`」的最小 defconfig，用来单独
验证工具链探测；`--check-repro` 再建一棵干净树并比较两份 manifest。

## 关键口径

- **external toolchain = 本仓 clang + musl sysroot**：构建入口在运行期生成
  GCC 形状的 wrapper（`userland/buildroot/toolchain/cc-wrapper.sh.in`），不把宿主
  路径写进仓库；sysroot 是 musl 公开头 + 锁定内核 uapi + musl 库的 GNU 布局副本。
- **busybox 源码/补丁/config 真源** 是 `userland/busybox`：私有源树经
  `<PKG>_OVERRIDE_SRCDIR` 进入 Buildroot，配置由 `config.min` 现场生成（复用
  `tools/linux/build_busybox.py` 的解析/断言代码）。
- **不编内核**；rootfs 只含 busybox + 动态 musl + coremark/embench/自建 C/C++。
- **可复现**：`SOURCE_DATE_EPOCH=0`，manifest 不含时间戳；两次干净构建逐条比较。
- `/lib/ld-musl-dadao.so.1` 由 `board/dadao/post-build.sh` 建为 `libc.so` 的符号
  链接（`contract-dynlink.md` 的 PT_INTERP 路径）。
