# m23-firmware-001: 建立 `firmware/` 并迁移 BootROM 代码与脚本

**模块**：firmware
**项目里程碑**：M23
**依赖**：`m22-testcases-001`（Tiny/Vast BootROM 构建）、`m22-fpga-001/002`（FPGA 镜像）
**可并行分片**：否（跨目录引用单点）
**预估**：3–6 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始

## 背景

用户 2026-12-11 裁定：仓库根目录建立 **`firmware/`**，把 **BootROM 相关的代码与脚本**都迁入。当前 BootROM 固件源码散在 `tests/ee-tiny/`、`tests/ee-vast/`（它们是执行环境目录，混有 benchmark/探针资产），构建脚本在 `tools/testcases/arch/`，内嵌一致性守卫在 `tools/testcases/lib/`，与“固件是被测产品代码、不是测试资产”不符。

## 目标

1. 新建 `firmware/`，布局：
   ```
   firmware/
     README.md                # 归属、构建入口、与 spec/Kaiwu §6.1/§6.2 的关系
     tiny/                    # Kaiwu-Tiny 8 KiB BootROM
       cfx_power_tiny.S  cfx_power_tiny.lds
       cfx_hmon_tiny.S   cfx_hmon_tiny.lds
     vast/                    # Kaiwu-Vast 64 KiB BootROM
       power_vast.S  power_vast.lds
       hmon_vast.S   hmon_vast.lds
       smon_vast.S   smon_vast.lds
     build/
       build_tiny_bootrom.py  build_step5_bootrom.py
     lib/
       bootrom_guard.py
   ```
   用 `git mv` 保留历史。
2. 更新全部活引用（禁改 `.tao/archive/**`）：
   - `Makefile` 的 `build-bootrom` 块（4 处 `--power-src/--hmon-src/--smon-src` 路径）与相关注释；
   - `tests/unit/gem5/check_tiny_hmon.py`（`TINY_FW`）；
   - `tests/unit/host/check_board_rearm.py`、`check_vast_smoke_app.py`、`check_tiny_power_handshake.py`；
   - `tools/qemu/k0_boot_probe.py`（`STEP5_DIR`）；
   - `tools/testcases/arch/min_rom_probe_integ007t.py`、`min_rom_probe_integ046t.py`；
   - `tools/testcases/check_tests_index.py`（`power_lds` 路径）；
   - `tools/testcases/lib/chipyard_engine.py`（`import bootrom_guard` 改为从新位置导入/按路径加载）；
   - `tests/ee-tiny/.manifests.toml`（删除已迁出的 4 个 `[files.*]` 条目）；
   - 文档/注释：`userland README` 无关；`fpga/README.md`、`tests/ee-vast/README.md`、`tests/shared/README.md`、`components/chipyard/README.md`、`tests/arch/*.md` 等处的路径引用（注释级，可保留语义但路径要指新位置）。
3. 脚本内部路径深度调整：三个脚本的 `REPO_ROOT`/`repo` 由 `parents[3]`/`os.path.dirname` 三层改为新位置（`firmware/build|lib` 距根 2 层）；`-I REPO_ROOT` 的汇编 include 根保持不变。
4. 不改固件行为：`.S`/`.lds` 内容逐字节不变（`git mv` 纯重命名），只改路径与导入。

## 验收标准（逐条贴真实 rc/输出）

1. `git status -uall` 文件集与完成区一致；`git diff -M --summary` 显示所有 `.S/.lds/.py` 均为 rename（相似度 100%），无内容改动（脚本内路径除外）。
2. `make build-bootrom` rc=0：产出 `bootrom_tiny.bin`（8 KiB）、`bootrom_step5.bin`、`bootrom_step5_inst.bin`、`bootrom_vast.bin`、`bootrom_vast_fpga.bin` 与对应 `.hex`；`--check-hex` 通过；`--compare` 两种 fault policy 差异符合预期。
3. `make check-tiny-hmon`（或对应 K6/Tiny hmon 门控）rc=0；`check_tests_index` rc=0（`power_vast.lds` 路径已更新）；`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-component-changelog` rc=0。
4. `git grep -n "tests/ee-tiny/cfx_power_tiny\|tests/ee-tiny/cfx_hmon_tiny\|tests/ee-vast/power_vast\|tests/ee-vast/hmon_vast\|tests/ee-vast/smon_vast\|tools/testcases/arch/build_.*bootrom\|tools/testcases/lib/bootrom_guard"`（排除 `.tao/archive/**`）在活文件 0 命中；历史任务书/ADR 豁免需逐条列出。
5. 注入：把 `Makefile` 的 `--power-src` 指回旧路径 ⇒ `build-bootrom` 失败；`cp`+md5 还原后回绿。
6. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改上述文件 + `firmware/**` + 本任务书；不改 `spec/`/`.tao/contracts/`、不改固件源码内容、不改内核/QEMU/gem5。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-firmware-001/`。
- 主工作树可能有并行 rootfs `--check-repro` 在跑：不要写 `.work/build/rootfs*`；`build-bootrom` 只写 `.dadao/tests/bootrom`。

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
