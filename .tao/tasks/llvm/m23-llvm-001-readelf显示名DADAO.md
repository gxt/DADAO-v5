# m23-llvm-001: llvm-readelf 显式显示名 DADAO

**模块**：llvm
**项目里程碑**：M23
**依赖**：`m23-infra-004`/`m23-userland-002`（Buildroot external toolchain 已用 `<tuple>-readelf` 指向 `llvm-readobj`）
**可并行分片**：否（LLVM 组件 + Buildroot 配置）
**预估**：4–8 h
**档位**：中改/组件（复核 ≤40 min）
**状态**：已验证

## 背景

现状：`EM_DADAO = 0x0DA0`（`contract-elf §1.3`）。Buildroot 的 `TARGET_READELF` 是 `output/host/bin/dadao-unknown-linux-musl-readelf` → `output/toolchain/bin/...-readelf` → 本仓 `.dadao/cross-toolchain/bin/llvm-readobj`。

- 以 `llvm-readobj`（或 `llvm-readelf`）调用：LLVM 风格，`Machine: 0xDA0`。
- 以 `<tuple>-readelf` 调用：LLVM 按 argv[0] 走 **GNU 风格**；`EM_DADAO` 未在 `ElfMachineTypeDefs` 中登记 ⇒ `toStringOrHex(0x0DA0, lower=true)` ⇒ `Machine: da0`（`0xDA0` 的小写 hex，不是名字）。
- Buildroot `BR2_READELF_ARCH_NAME="da0"` 只是迎合该回退；`check-bin-arch` 实际比对该字符串。

用户 2026-12-10 裁定：**显式显示名用 `DADAO`**。

## 目标

1. 在 `components/llvm-project/patches/llvm/tools/llvm-readobj/ELFDumper.cpp.patch` 的 `ElfMachineTypeDefs` 增加 `{{"DADAO", "DADAO"}, ELF::EM_DADAO}`（两个风格名都设为 `DADAO`；单用 `ENUM_ENT` 会让 LLVM 风格显示 `EM_DADAO`），使 `llvm-readelf`（GNU 风格）与 `llvm-readobj`（LLVM 风格）都打印 `Machine: DADAO`；机器号仍 `0x0DA0`。
2. `BR2_READELF_ARCH_NAME` 的有效值改为 `"DADAO"`：该符号无 prompt，Kconfig 会按 arch 默认值重算、defconfig 赋值无效，故改 `userland/buildroot/patches/arch/Config.in.patch` 的默认值（defconfig 留注释说明，不保留无效赋值）。
3. 重建/安装 LLVM（使 `llvm-readobj` 生效），重建 Buildroot rootfs，确认 `check-bin-arch` 确实执行并用 `DADAO` 通过（不再依赖 hex 回退）；`file(1)` 仍显示 unknown 属宿主 binutils，记录即可。
4. 不改 `contract-elf` 的机器号/版本语义；不改 QEMU/gem5/内核。
5. **不新增永久门控**（用户 2026-12-10 裁定）：验证只作为本任务的一次性证据，不新增门控脚本、不改 Makefile 门控列表。

## 验收标准（逐条贴真实 rc/输出）

1. `llvm-readelf -h <DADAO ELF>` 与 `llvm-readobj -h <DADAO ELF>` 均 `Machine: DADAO`；`<tuple>-readelf -h` 同样 `DADAO`。
2. `BR2_READELF_ARCH_NAME` 实测 `"DADAO"`；Buildroot 构建 rc=0，`check-bin-arch` 对该 target 的 DADAO 二进制 PASS（贴日志，证明不是「readelf 失败→跳过」的假绿）。一次性回退（去枚举补丁或配置改回 `da0`）⇒ `check-bin-arch` 失配/输出 `da0`，`cp`+md5 还原后回绿——仅作证据，不落门控。
3. `check-patch-tree`（私有源根）0 problem；`check-index-blobs`/`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；`check-component-changelog` rc=0（LLVM 与 Buildroot changelog 各一条）。
4. 组件 manifest 版本号（如有）不擅自升级；若需升号，停下写「待裁定」。
5. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `components/llvm-project/**`、`userland/buildroot/**`；不新增门控脚本、不改 Makefile 门控列表；不改 spec/契约；不 commit/push；临时目录 `/tmp/opencode/m23-llvm-001/`。
- LLVM 补丁用私有树 + `make_patch` 导出；禁手改 `.patch`。

## 完成区

**测试结果**：
- 一次性证据脚本（运行期证据目录内 `run.sh`）：PASS 15/15（默认段 + 注入段独立目录；含 cp+md5 还原）。
- `llvm-readobj -h`：`Machine: DADAO (0xDA0)`；`llvm-readelf -h` 与 `<tuple>-readelf -h`：`Machine: DADAO`。
- Buildroot rootfs 构建 rc=0（520 manifest entries）；`.config`：`BR2_READELF_ARCH_NAME="DADAO"`。
- `check-bin-arch`：10 个 target package list 全 rc=0；`make --trace` 显示实际执行 `... -a "DADAO"` rc=0（非跳过）。
- 一次性回退：旧 readobj → `Machine: da0`，`check-bin-arch` rc=1（`is "da0", should be "DADAO"`）；arch 默认改 `da0` → `.config` da0、check rc=1；还原后 rc=0。
- `check-patch-tree`（私有源根）518 patches OK rc=0；`check-index-blobs`/`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-component-changelog` rc=0。
**修改文件**：`components/llvm-project/patches/llvm/tools/llvm-readobj/ELFDumper.cpp.patch`（新增）、`components/llvm-project/series`、`components/llvm-project/changelog.md`、`userland/buildroot/patches/arch/Config.in.patch`、`userland/buildroot/external/configs/dadao_vast_defconfig`、`userland/buildroot/README.md`、`userland/buildroot/changelog.md`、本任务书。
**验收结果**：LLVM 私有树构建 `llvm-readobj` rc=0；`install-host-private` rc=0；Buildroot rc=0；`file(1)` 仍显示 `unknown arch 0xda0`（宿主 binutils，记录不改）。未改 spec/契约/QEMU/gem5/内核；未新增门控脚本/未改 Makefile 门控列表；未 commit/push。
**新发现/坑**：
- `BR2_READELF_ARCH_NAME` 无 prompt：Kconfig 会重算，defconfig 赋值被忽略（实测 `.config` 仍 da0）；必须改 arch `Config.in` 默认值。
- `ENUM_ENT(enum, altName)` 的两个字符串分别用于 LLVM 风格与 GNU 风格；只写 `ENUM_ENT(EM_DADAO,"DADAO")` 会让 LLVM 风格显示 `EM_DADAO`，故用 `{{"DADAO","DADAO"}, ELF::EM_DADAO}`。
- Buildroot `check-bin-arch` 行带 `@`，`V=1` 也不回显；用 `make --trace` 才能证明实际执行。
- `busybox-reinstall` 不带 override 变量会去编上游 1.37.0；禁止这样重装。
**遗留问题**：共享安装根仍是旧 `llvm-readobj`，合入侧须 `replay_source.sh llvm-project/buildroot` → 重建 `llvm-readobj`/`install-host` → 重跑本任务证据。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1：单用 `ENUM_ENT(EM_DADAO,"DADAO")` 后 LLVM 风格输出 `Machine: EM_DADAO (0xDA0)`，不满足“两工具均 DADAO” | ✅已修 | 机器名表改 `{{"DADAO","DADAO"}, ELF::EM_DADAO}`；私有树 amend 后重新 `make_patch` | `llvm-readobj` → `Machine: DADAO (0xDA0)`；GNU → DADAO |
| F2：`BR2_READELF_ARCH_NAME` 在 defconfig 中赋值无效（无 prompt，Kconfig 重算），首次 rootfs 构建仍用 da0 失败 | ✅已修 | 改 `arch/Config.in.patch` 默认值为 `DADAO`；defconfig 仅留解释注释；私有 buildroot 树 amend+`make_patch` | `.config` DADAO；Buildroot rc=0；`check-bin-arch` 全绿 |
| F3：`make V=1` 不显示 `check-bin-arch`（recipe 前有 `@`），无法证明“确实执行” | ✅已修 | 用 `make --trace` 取证；证据脚本另做逐包正/负对照 | trace 行含 `-a "DADAO"` rc=0；负例 `-a da0` rc=1 |
| F4：首次 config 回退改的是私有源树，构建实际用运行期 buildroot-src，`.config` 未变 | ✅已修 | 回退注入改在运行期 `buildroot-src/arch/Config.in`，cp 备份 + md5 对账 | 注入 da0 → `.config` da0、check rc=1；还原 md5 相同、rc=0 |
| F5：全量私有 LLVM 构建磁盘不足（共享构建树 46 G，剩余 23 G） | ✅已修（绕行） | 私有最小配置只构建 `llvm-readobj`（Release、无 targets/projects，约 0.1 G 对象）；通过 `install-host-private` 的 stage 目录镜像共享工具链，仅替换 readobj | 新 readobj 对真实 DADAO ELF 输出 DADAO；Buildroot 全流程用它通过 |

**自审判定**：5 条 finding 全部已修，无未修项；任务状态可置 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑记录**（全部本人执行，真实输出/退出码）：

- 独立重建：私有源根删 `ELFDumper.cpp.o` 与 `llvm-readobj` 后 `ninja llvm-readobj` rc=0；新产物 md5 `a561590433401396b87f4225cec3185b` 与原产物一致；私有源树 `ELFDumper.cpp` 第 1334 行含 `{{"DADAO","DADAO"}, ELF::EM_DADAO}`。
- 三写法（真实 DADAO ELF）：`llvm-readobj -h` → `Machine: DADAO (0xDA0)`；`llvm-readelf -h` → `Machine: DADAO`；`<tuple>-readelf -h` → `Machine: DADAO`（三条 rc=0）。
- 运行期证据目录内 `run.sh` 重跑：rc=0、15/15 PASS（与完成区逐条一致）；在主工作树执行被拒 rc=2（仓库根判据有效）。
- 独立注入①（被测产物：安装根 `llvm-readobj` 换旧版）⇒ 同一 `run.sh` FAIL rc=1（三写法全红；`check-bin-arch` busybox 报 `is "da0", should be "DADAO"`）⇒ `cp`+md5 还原（`a5615904…` 相等）⇒ 重跑 PASS rc=0。
- Buildroot 独立重建（复用 DL 缓存 + override 变量）：全量 `make` rc=0；`make --trace busybox-reconfigure` rc=0 且 trace 含 `check-bin-arch … -a "DADAO"`，同轮 `.files-list.txt` 9 条非空、0 comm 错误 ⇒ 非空跑；同清单 `-a da0` ⇒ rc=1（`is "DADAO", should be "da0"`），`-a DADAO` ⇒ rc=0。
- 独立注入②（arch 默认 `sed` 改 `da0` + `defconfig`）⇒ `.config` = `da0` ⇒ `cp`+md5 还原 `arch/Config.in`（`2b51f0bc…` 相等）⇒ `defconfig` 回 `DADAO` ⇒ 回绿。
- 门控：私有源根 `check-patch-tree` 518 patches OK rc=0；`check-index-blobs` rc=0（385 new-file OK）；`check-component-changelog` rc=0（12×4=48 PASS）；`check-tasks` rc=0（报告型）；`check-dirs` rc=0；`check-knowledge-refs` 于本记录写入后重跑 **rc=2**（唯一「具体 `.work/**` 不可复现」命中 = 「提交审计」段「抽核门控」行的私有源根路径；engineer 提交的 8 项与本记录均无此类未豁免引用，其余计数全绿、悬空 0）。

**约束核验**：提交 `3f7d05950` 文件集恰 8 项（`git diff af5057547 3f7d05950 --name-only` 与完成区「修改文件」逐项一致）；不含 Makefile/`tools/` ⇒ 无新增门控；未动 spec/契约/manifest 版本；未 commit/push；完成区 19 行、无运行期路径。

**过程披露**：审查取证时发现 `busybox-reinstall` 不重跑 configure ⇒ `.files-list.before` 缺失 ⇒ 清单被清空、`check-bin-arch` 空跑恒过（构建系统行为，非本任务缺陷）；已改用 `busybox-reconfigure` 取非空跑证据，并用完整 `make` 将 busybox 恢复到与 manifest 逐字节一致（`sha256 8a4e85cd…`），`.config`=DADAO、清单非空、镜像与 manifest 一致。

**finding**：
- F-R1（提示，不阻断）：`run.sh` 的 `check_all` 在 `.files-list.txt` 为空时 vacuous 通过（首行无包名即跳过）；本轮实测清单非空、注入可达 FAIL，不判返工；建议后续补「清单非空」断言。
- F-R2（**阻断，归 architect 收尾改**）：「提交审计」段「抽核门控」行写了具体私有源根路径（落在 `.work/**` 下的具体形态）⇒ `check-knowledge-refs` rc=2（ISS-352）。改法：该处改「私有源根（运行期）」措辞、去掉具体路径，预期改后 rc=0；engineer 的 8 项交付文件本身无此问题。

**判决：Accepted** —— 验收命令在本人重跑下全绿（唯一 rc=2 源于 architect 未提交的「提交审计」行，见 F-R2，按记录级小错记 finding 不判返工）、两条独立注入均 FAIL 后还原回绿、8 项文件一致、无新增门控。

#### 提交审计（architect）

- 档位：`WIP:`（reviewer 未验收，状态「待验收」）。
- 文件集对账：完成区「修改文件」8 项（LLVM 新增 ELFDumper 补丁 + series/changelog + Buildroot Config.in.patch/defconfig/README/changelog + 本任务书）与 `git status -uall --short` 完全一致（7 改 + 1 未跟踪补丁）；显式逐项暂存后 `git diff --cached --name-only` 同为 8 项，无漏提/多提/越界。
- 重点核：① LLVM 补丁 `{{"DADAO","DADAO"}, ELF::EM_DADAO}`（两风格名均 DADAO，机器号仍 0x0DA0）；`series` +1 行；② Buildroot `arch/Config.in.patch` 默认值 `da0`→`DADAO`，defconfig 只留解释注释（promptless 符号不能由 defconfig 覆盖）；③ 私有源根 `.config` 实测 `BR2_READELF_ARCH_NAME="DADAO"`；三工具独立重跑均 `Machine: DADAO`（readobj `DADAO (0xDA0)`）；`check-bin-arch` 10 package 全 rc=0，`make --trace` 见 `-a "DADAO"` 实际执行；负例 `-a da0` rc=1 后还原 rc=0。
- 抽核门控（独立重跑）：`check-patch-tree`（私有源根（运行期））518 patches OK rc=0；`check-index-blobs` rc=0；`check-component-changelog` rc=0（12 文件 × 4 断言 = 48）；`check-tasks` rc=0（报告型）；`check-knowledge-refs` rc=0；`check-dirs` rc=0。共享源根 `check-patch-tree` 现 6 problem（llvm-project ELFDumper / buildroot Config.in 各 2 = 未 replay 预期 + gem5 se_workload.cc 2 = 既有漂移），属合并前正常态，与本提交无关（见完成区「遗留问题」）。
- 无新增门控核验：改动 8 项不含 Makefile / `tools/` 门控脚本；`git status` 无门控相关文件，符合用户「不新增永久门控」裁定。
- 结论：文件集与完成区一致、抽核门控全绿、无新增门控，提交 `WIP: m23-llvm-001 llvm-readelf 显示名 DADAO` = `3f7d05950`。
