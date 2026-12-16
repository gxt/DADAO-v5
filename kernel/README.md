# kernel — Linux 内核移植、LTP 语料与内核测试

本目录是 **DADAO Linux 内核层**的唯一真源：内核移植补丁树、LTP 语料补丁树、
内核测试/探针、内核构建与套件脚本同处一树。按用户
2026-12-11 裁定从 `hdl/` 的两棵内核组件补丁树、`tdd/unit/` 的内核
测试与 `tools/` 的内核脚本 1:1 迁入（`git mv`，补丁与源码内容逐字节不变）。

## 布局

```text
kernel/
  linux/        内核组件：patches/（arch/dadao + 少量上游文件）、series、README、
                changelog、kernel-diff-vs-mainstream-isa.md
  ltp/          LTP 语料组件：patches/、series、README、changelog
  tdd/unit/   内核门控与探针（check_k0..k6、check_toolchain、check_config_pins、
                check_boot_contract、k1/k2/k4/k5/m18/m45 探针）+ suite/（kselftest 与
                LTP 的用例清单、分诊台账、适配补丁）
  tools/        构建与运行脚本（make_defconfig / make_vmlinux / boot_busybox /
                make_ldso_image / make_fpga_linux_image / check_vast_linux_image /
                config_pins / paths）+ suite/（镜像构建、用例加载、套件运行）
```

## 构建与验证入口

```sh
make linux-defconfig        # 生成 DADAO defconfig（写者，持 gate.lock）
make linux-vmlinux          # 构建 vmlinux + 产物断言 + 代码跨度护栏（写者）
make linux-initramfs        # 构建 initramfs（写者）
make linux-shell            # 启动到 busybox shell（K6 交付镜像）
python3 kernel/tools/linux/make_fpga_linux_image.py   # 外部 minifs initramfs 的 FPGA Linux 镜像
python3 kernel/tools/linux/check_vast_linux_image.py  # 同一镜像 QEMU/gem5 Vast 最小脚本
make check-linux-toolchain  # 交叉工具链可用性（L1，只读）
make check-linux-boot-contract  # 启动 ABI 契约三方比对（L1，只读）
make check-config-pins      # CONFIG_DADAO_* 钉子全集（L1，只读）
make check-linux-k0         # K0 收口（L2，会增量构建）
```

运行期源树/构建树/产物目录**只**由 `kernel/tools/linux/paths.py` 从 `一级 .manifests.toml` 解析，
脚本不得自行拼路径。上游基线与补丁序列由 `一级 .manifests.toml 的 [[component]] 段` 的
`linux` / `ltp` 条目锁定（`patch_dir` / `patch_series` 指本目录）。

## 与 spec / contracts 的关系

- 内核启动 ABI（boot info 字段、ELF 布局、入口地址）的规范正文在
  `sdd/spec/Kaiwu-测试机运行环境.md`，归一化投影是
  `sdd/contracts/contract-linux-boot.md` 与机器可读的
  `sdd/data/linux-boot.yaml`；三者的一致性由
  `kernel/tests/unit/linux/check_boot_contract.py` 逐字段比对。
- 体系结构（页表几何、异常/页故障、PTW/TLB）、syscall 号表与调用约定见
  `sdd/spec/DADAO-12`、`sdd/spec/DADAO-13`、`sdd/spec/SimRISC-*` 与
  `sdd/contracts/contract-syscall.md`、`contract-see.md`。
- 补丁组织与构建编排规范见 `sdd/process/Process-01`；门控分层见 `sdd/process/Process-07`。
