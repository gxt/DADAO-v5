# m22-infra-001: fesvr 独立补丁树（`fpga/fesvr/`，不依赖 riscv-tools 的 dual-endian）

**模块**：infra
**项目里程碑**：M22
**依赖**：无（用户 2026-12-10 裁定：选 A，fesvr 放 `fpga/`、按补丁树维护、脚本不放 `tools/`）
**可并行分片**：否（单一构建/链接链）
**预估**：8–16 h
**档位**：大改（构建链 + 链接替换，复核 ≤60 min）
**状态**：待开始
**派发条件**：无

## 背景

Vast 要与 Rocket 同构：仿真用 `ExtMem + SimDRAM`、`+loadmem` 走 fesvr/SimDRAM。但 conda 的 `riscv-tools` 未开 `RISCV_ENABLE_DUAL_ENDIAN`（`strings libfesvr.a` 明确提示需 `configure --enable-dual-endian`），大端 ELF 的 `load_elf` 会抛。`SimDRAM.cc` 已支持 `+loadmem_be` 与 `get_target_endianness()=big`，缺的只是 fesvr 的 `load_elf` 大端支持。

用户裁定：**不重编整个 riscv-tools，也不 vendor 源码入库**；把 fesvr 单独作为 `fpga/fesvr/` 下的补丁树维护，脚本也放 `fpga/`，不依赖 `components/` 与 `tools/`。

## 目标

1. **建 `fpga/fesvr/` 补丁树**（只存补丁/脚本/说明，不入库上游源码）：
   - `README.md`：来源、版本锁、构建/链接方式、许可；
   - `NOTICE`：riscv-isa-sim fesvr 的 BSD/许可声明；
   - `upstream.lock`：引用 `manifests/chipyard-submodules.lock.toml:369` 的 `riscv-isa-sim` commit（不复制 URL/commit 两份）；
   - `patches/` + `series`：fesvr 的大端/dual-endian 改动；
   - `apply.sh`：从锁定的 riscv-isa-sim 源树（chipyard `toolchains/riscv-tools/riscv-isa-sim/fesvr`，节点由 fetch/sync 保证）取 `fesvr/` 子树 → 应用 `patches/` → 输出构建树；
   - `build.sh`：构建 `libfesvr.a`（可只编 fesvr，不必编整个 riscv-isa-sim）；
   - `link.sh`：把仿真器链接从 conda `-lfesvr` 切到本目录产物。
2. **补丁内容**：`elfloader.cc` 的大端 ELF 支持（或等价 `--enable-dual-endian` 的最小实现）；不改 RISC-V 核代码；只借 fesvr 的 host 库。
3. **构建/链接**：`build.sh` rc=0；`link.sh` 后仿真器 `nm`/`ldd` 证明用了自建 `libfesvr`（不是 conda 的）；Tiny/TinyFPGA/Vast 仿真仍能构建。
4. **验证**：Vast `+loadmem` 大端 ELF 写入 `SimDRAM`（`+loadmem_be`）成功；Tiny 的 `WumingLoadMem` 路径不变；不依赖 conda 的 dual-endian。

## 验收（逐条贴真实 rc/输出）

1. `fpga/fesvr/apply.sh` + `build.sh` 真实 rc=0；产物 `libfesvr.a` 存在，`nm` 有 `load_elf`/`memif` 符号。
2. `link.sh` 后仿真器链接使用自建库：`ldd`/`nm -D` 或链接命令行证明；conda `libfesvr.a` 未被链接（或用 `-L` 顺序证明）。
3. Vast `+loadmem_be` 大端 ELF：桩/真实 ELF 写入 SimDRAM 成功（贴 `load_elf` 返回、`entry`、回读字节）；Tiny `+loadmem` 仍走 `WumingLoadMem`、行为不变。
4. **可达 FAIL ≥1 路**：回退大端补丁（或去掉 `+loadmem_be`）⇒ 大端 ELF 加载失败；`cp`+md5 还原后回绿。
5. 门控：`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0；`check-patch-tree` 若动 chipyard 组件补丁须 0 problem。
6. 不提交 git；完成区 ≤30 行；不写运行期路径；上游源码不入库。

## 约束

- `fpga/fesvr/` 只放补丁/脚本/说明；上游源码从锁定源树取，不复制入库。
- 不改 `components/`、`tools/`、`spec/`、契约；不改 RISC-V 核；不动 conda 安装根（只切换链接）。
- 节点离线：`apply.sh` 的源码来源必须可由现有 fetch/sync 机制保证（chipyard 源树或 `.cache` 镜像），不新增外网依赖。
- 完成区不写具体运行期路径。

## 待裁定

- fesvr 的构建方式（configure `--enable-dual-endian` vs 直接改 `elfloader.cc` 的最小 patch）；默认后者，若 configure 更简单可改用。
- 链接替换的范围（只 Verilator 仿真器，还是所有 chipyard 仿真目标）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
