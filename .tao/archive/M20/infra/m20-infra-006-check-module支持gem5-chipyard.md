# m20-infra-006: `check-module` 支持 gem5（chipyard 显式拒绝）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-004`（私有安装根 + `check-module` 框架已落地；本任务在其上扩展组件表）；`m20-gem5-005`（已完成，实测并登记 `ISS-m20-013`）
**可并行分片**：否（动 `tools/infra/private_install.py`、`tools/infra/check_module.py`、`tools/infra/module_gates.toml`、`Makefile`，全局串行；与任何动这些文件的任务串行）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证

## 背景（事实，非推测）

`m20-gem5-005` 实测（`tasks/gem5/m20-gem5-005-cfx寄存器与异常迁移.md` 完成区「新发现/坑」① + reviewer 第 1 轮第 4 条）：

- `make check-module COMPONENT=gem5` 先 rc=2（缺私有安装根），补 `install-host-private COMPONENT=gem5` 又 rc=2（`invalid choice: 'gem5'（可选 llvm,qemu）`）。
- 根因已登记 `ISS-m20-013`（`.tao/knowledge/issues-m20.yaml:228`，scope infra，open）：`tools/infra/private_install.py` 的 `--component` 只接受 `llvm|qemu`（`choices=("llvm","qemu")`，`private_install.py:251`），`tools/infra/check_module.py` 的 `OWNED_TOOL = {"llvm":"llvm-mc","qemu":"qemu-system-dadao"}`（`check_module.py:50`）无 gem5 条目 ⇒ gem5/chipyard 模块级门控没有统一入口，只能手跑 `module_gates.toml` 的 gem5 三项（`check-gem5-decode`/`check-wuming-cycles`/`check-tiny-hmon`）。

### 产物路径核实（本任务书自包含，内容溯源非执行依赖）

- **gem5**：`gem5.opt` = `<GEM5_SRC>/build/DADAO/gem5.opt`（**源树内 SCons 构建**；`tools/gem5/build_gem5.py:146/197` 在 `<src>` cwd 下 `scons build/DADAO/gem5.opt`）。`GEM5_BUILD`（默认 `.work/build/gem5`）是 `build_gem5.py:101` 建的、指向 `<GEM5_SRC>/build` 的**稳定 symlink**，不是独立构建树。
  - `dadao-decode-test` = `<GEM5_BUILD>/dadao-decode-test`（`tools/gem5/check_decode.py:36/41-43` 用 `g++ -std=c++17` 编译 `<GEM5_SRC>/src/arch/dadao/decode/{decode.cc,decode_test.cc}` 产出的**独立 harness，不依赖 gem5 构建**）。
  - 门控读源树/构建树、**不读安装根**：`check-gem5-decode` 用 `--source $(GEM5_SRC)` + `--out $(GEM5_BUILD)/dadao-decode-test`（Makefile:544-547）；`check-wuming-cycles` 用 `--source $(GEM5_SRC)`（Makefile:556-557）；`check-tiny-hmon` 用 `--gem5 $(GEM5_SRC)/build/DADAO/gem5.opt` + `--config $(GEM5_SRC)/configs/dadao/fs.py` + `--toolchain-bin $(HOST_TOOLCHAIN_BIN)`（Makefile:566-571）。唯一安装根依赖是 `check-tiny-hmon` 的 llvm 工具链（`$(HOST_TOOLCHAIN_BIN)` = 安装根）。
  - `GEM5_SRC ?= $(DADAO_SOURCE_ROOT)/gem5`（Makefile:55）——`check_module.py` 已导出 `DADAO_SOURCE_ROOT=<private>/source`（`check_module.py:240`），故私有模式下 `GEM5_SRC` 自动落到私有源树。
  - **md5 不可作内容判据**：`gem5.opt` relink 内嵌构建时间戳，md5 必变（`m20-gem5-005` 完成区「坑」⑦ + reviewer 遗留①：同源多次 relink 得 `b6d47e…`/`1d39b2…`/`a4e6065b…`/`8195be16…`；chipyard 侧同类 `ISS-453`）。

- **chipyard**：Verilator 产物 = `<chipyard源树>/sims/verilator/simulator-chipyard.harness-WumingTinyConfig`（Vast 同形 `…-WumingVastConfig`；`tools/testcases/lib/chipyard_engine.py:67`、`tools/infra/sync_node_artifacts.sh:36`）。**源树内 sbt+verilator 构建**（`components/chipyard/README.md:267/282`：`make verilog CONFIG=WumingTinyConfig -j32` + `make CONFIG=WumingTinyConfig -j32`，须 `.conda-env` 的 PATH+RISCV）。`module_gates.toml` 的 chipyard 段 `build_var=""`、`gates=[]`（**有意空**，见该文件头注释：chipyard 无独立 per-platform target，四方位走 `idl_four_way.py --platforms chipyard`）。chipyard 无任何安装根消费者，所有驱动硬编码共享源树路径。

## 目标（分条，可验收）

1. **gem5 纳入统一入口**：`install-host-private COMPONENT=gem5 TASK_ID=<id>` 可用，`private_install.py` 的 owned-tool 表新增 gem5 条目：`gem5.opt`（真源 `<GEM5_SRC>/build/DADAO/gem5.opt`）与 `dadao-decode-test`（真源 `<GEM5_BUILD>/dadao-decode-test`）；路径解析以 `GEM5_BUILD`/`GEM5_SRC` 真源为准，不得臆造。
2. **`check_module.py` 的 `OWNED_TOOL`/`ALL_TOOLS`/`SHARED_MD5_FILES` 同步**：gem5 的 owned 工具可识别；私有根里 gem5 owned 产物必须是真实文件（非 symlink），llvm 工具链按既有镜像继承。
3. **`check-module COMPONENT=gem5 TASK_ID=<id>` 跑通**：打印解析到的 gem5 产物路径 + **内容级判据**，**不能只靠 md5**（`gem5.opt` md5 必变）——用 `dadao-decode-test` 的 263/263+391/391+30/30 断言（`check-gem5-decode` 已产出）、`gem5.opt --version`（或构建树内 `--version`/decode 结果）作为内容判据；md5 只作记录。
4. **chipyard 显式拒绝**：核实结论 = chipyard Verilator 产物**无法私有安装**（无 install-root 消费者、无 build_var、源树内构建、驱动硬编码共享源树）⇒ **明确写「不支持 + 显式拒绝」**（`install-host-private`/`check-module` 对 chipyard 返回 rc=2 + 指路 `idl_four_way.py --platforms chipyard` 按需跑），**不静默继承、不做空跑**。`module_gates.toml` 的 chipyard 段保持空映射并校验不变。
5. **共享只读保持**：共享安装根（`install-dirs.lock.toml` 的 `sdk_dir`）与共享源树（`.work/source/**`）只读；写守卫（`DADAO_SHARED_INSTALL_OWNER`/`DADAO_SHARED_SOURCE_OWNER` token 风格）保持。
6. **范围红线**：不改 `check-modules`/`check-full`/`check` 成员；不改 `spec/`/契约/引擎；不改变默认 `make check` 行为。

## 验收（逐条贴真实 rc）

1. **真跑**：`check-module COMPONENT=gem5 TASK_ID=selftest` 用现成私有 gem5 树或新建（`tools/infra/private_source.sh gem5 selftest`）真跑，打印私有 `gem5.opt`/`dadao-decode-test` 路径 + 内容判据（decode 断言 + `--version`）；共享树（源树 + 安装根）md5/`git status` 前后不变（脚本化逐文件对账）。
2. **内容级判据**：证明判据不依赖 md5——同一私有树两次 relink `gem5.opt` 得不同 md5 仍判 PASS（decode/`--version` 绿），或等价内容判据证据。
3. **注入→FAIL→还原→回绿**（证据脚本「运行期证据目录内 `run.sh`」）：注入错误 target/组件（如 `module_gates.toml` 的 gem5 gate 改名、`OWNED_TOOL` 写错）⇒ rc=2；`cp`+md5 还原后回绿。chipyard 注入 `check-module COMPONENT=chipyard` ⇒ rc=2（显式拒绝）。
4. **默认不回归**：`make check` 默认行为不变；`check-module-gates`（`module_gates.toml` 校验：target 真实存在）绿。
5. **共享树不变**：gem5 真跑前后共享源树 `git status` 0 行、共享安装根逐文件 md5 相同。

## 约束

独立 `git worktree`（分支 = `m20-infra-006`）；不提交 git；只改 `tools/infra/private_install.py`、`tools/infra/check_module.py`、`tools/infra/module_gates.toml`、`Makefile`（最小接线：`install-host-private` 传 gem5 路径参数）、本任务书；不改门控判据语义（`check-gem5-decode`/`check-wuming-cycles`/`check-tiny-hmon` 红绿结论不变）；不改 `spec/`/契约/引擎；术语「寄存器组」；完成区不写具体 `.work/**` 路径。

## 说明（设计决策留白，工程师按此落地并在完成区记录）

- gem5 与 llvm/qemu 的本质差异：llvm/qemu 的产物**装进安装根**、门控读 `DADAO_INSTALL_ROOT`；gem5 的产物**在源树内**、门控读 `DADAO_SOURCE_ROOT`（私有源树）+ `GEM5_BUILD`。私有安装根对 gem5 只承担「提供 `check-tiny-hmon` 需要的 llvm 工具链（镜像继承）+ 落 owned 产物作守卫」职责；门控实际跑在私有源/构建树上。若工程师认为 `install-host-private` 对 gem5 应改为「仅镜像共享根 + 校验源树 owned 产物」而非复制二进制，须在完成区写明理由与最终机制，验收口径不变。
- chipyard 若后续要纳入统一入口，需先解决「无 build_var、无 install-root 消费者、源树内构建、驱动硬编码」四件事，本任务**只做显式拒绝**，不硬做。

## 完成区

**Needs Revision 返工**：按 reviewer 意见重做证据脚本：去掉跨任务私有树依赖、禁止共享硬链 seed（改 `cp` + inode 断言）、删除 md5-diff 断言改为行为级 + AST 证明、缺 `dadao-decode-test` 前置时 rc=1 指路（不再自动构建）。实现本体未改。
**测试结果**：运行期证据目录内 `run.sh` **56/56 PASS、rc=0**（含两路注入：`module_gates.toml` 的 gem5 gate 改名、`check_module.py` 的 gem5 owned 路径写错 ⇒ 均 rc=2 ⇒ `cp`+md5 还原 ⇒ 回绿）。前置缺失路径实测：私有树无 `dadao-decode-test` 时脚本 **rc=1** 并打印 `make check-gem5-decode …`，不静默构建。gem5 门控 3/3 绿：`check-gem5-decode`（positive 263/263、negative 391/391、legality 30/30、failures 0）、`check-wuming-cycles`、`check-tiny-hmon`（250 checks / 50 records）。chipyard 双入口 rc=2；未知组件 rc=2。
**修改文件**：`tools/infra/private_install.py`（gem5 安装分支 + owned 表 + chipyard 显式拒绝 + 按 TASK_ID 解析私有源/构建树）；`tools/infra/check_module.py`（`OWNED_ARTIFACTS`/`ALL_TOOLS`/`SHARED_MD5_FILES` 同步、gem5 内容级探针、chipyard 拒绝）；`Makefile`（`install-host-private` 传 gem5 路径参数、帮助/usage、仅在显式覆盖时传值）；本任务书。`module_gates.toml` 未改（映射与校验保持）。
**验收结果**：
- 私有产物：`host-tools/bin/gem5.opt` 与 `host-tools/bin/dadao-decode-test` 均为私有根内真实文件（非 symlink）；私有 gem5.opt 是共享预构建的独立副本（inode 不同，非硬链），staged md5 == 私有源树 md5 `34e1cc54…`。
- md5 非判据（行为级）：对私有 gem5.opt 追加 1 字节得第二份 md5 `6a74b268…`，两份 `--build-info` 均 rc=0 且含 `gem5 version 25.1.0.1`；AST 断言 `gem5_content_probe` 不引用 `md5`；decode harness 直跑 `failures 0`。
- 继承：llvm 工具链按既有镜像以 `cross-toolchain` 目录 symlink 继承（不复制、不写共享根）。
- 共享不变：7 个共享安装根文件逐文件 md5 前后相同（与 `check-module` 日志内 7 项 `[PASS]` 同集合）；共享 gem5 源树 `git status` 前后 0 行；`check-source-state` gem5 段 `clean=True`。
- 默认不回归：`_locked-check`/`_locked-check-modules`/`_locked-check-full` 成员行与 master 逐行相同；`check-module-gates`、`check-dirs`、`check-writer-guards`（27/27）绿。
**新发现/坑**：① `dadao-decode-test` 是 `check-gem5-decode` 的门控产物而非构建产物：`install-host-private` 时若缺失即 rc=2 并指路先跑该门控（安装只 staging，不偷偷编译）；② `private_source.sh` 预建 `build/gem5` 目录，`build_gem5.link_build_dir` 不会改为 symlink，实际 gem5 构建留在源树、`GEM5_BUILD` 只放 decode harness——安装分支已按真源分别取 `<GEM5_SRC>/build/DADAO/gem5.opt` 与 `<GEM5_BUILD>/dadao-decode-test`；③ `gem5.opt` md5 随 relink 变：证据用同一内容、不同 md5 的副本（`34e1cc54…` vs `6a74b268…`）均过 `--build-info` + AST 证明探针不引用 `md5`，判据只用 `--build-info` + decode summary。
**遗留问题**：无（本任务）。`check-private-dirs` 现场 **PASS**（私有目录仅剩在用任务；本任务 `selftest` 已由证据脚本清理，无残留）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| E1 证据：`llvm-mc` 继承断言按“文件本身是 symlink”写，而镜像把整个 `cross-toolchain` 目录设为 symlink ⇒ 误红 | ✅已修 | 断言改为「目录 symlink + 文件可读」 | 证据 52/52 PASS |
| E2 证据：用 `git diff` 判“注入已还原”会把本任务未提交改动算进去 ⇒ 恒红 | ✅已修 | 改为与备份 `cmp` + md5 对账 | `restored=yes`、md5 复原 |
| E3 实现：首版 `install-host-private COMPONENT=gem5` 会静默从共享源/构建树取产物（Makefile 传默认 `GEM5_SRC`） | ✅已修 | 按 TASK_ID 派生私有树；Makefile 仅在调用方覆盖 `GEM5_SRC`/`GEM5_BUILD` 时传值 | staged md5 `8195be16…` == 私有源树，≠ 共享 `34e1cc54…` |
| E4 `SHARED_MD5_FILES` 未覆盖 gem5 门控实际读取的 `ld.lld`/`llvm-nm`/`llvm-objcopy` | ✅已修 | 加入 3 个共享文件 | `check-module` 日志 7/7 `[PASS]` |
| E5 `OWNED_ARTIFACTS[component]` 对将来新增组件会 KeyError（traceback 而非 rc=2） | ✅已修 | 增加 fail-closed refuse | 未知组件 rc=2，无 traceback |
| E6 证据：md5 差异检查写成期望=实际同值（恒真） | ✅已修 | 改为 `md5_diff` 分支后 `check ... yes/no` | yes/yes PASS，存在可达 FAIL 路径 |
| E7 探针 `dadao-decode-test` 子进程无超时（可能挂死 runner） | ✅已修 | 与 `--build-info` 一致加 `timeout=120`，超时计入 failures | 证据 52/52 PASS，探针 rc=0 |
| E8 安装失败会在私有根旁留下 `install.new.<pid>` 半成品 staging 树（gem5 缺产物时较易触发） | ✅已修 | staging 分支 try/except `_remove(staging)` 后重抛；旧根不动 | 缺产物 rc=2，临时安装根仅剩日志、无 `*.new.*`；证据 52/52 |

### 第 1 轮 reviewer 验收

**判决：Needs Revision**（唯一阻断 = 证据脚本 `run.sh` 我方重跑 rc=1、计数与完成区不符；实现本体我独立核验全绿）

**重跑记录**（均在仓库根执行，以下为本人终端实测输出/退出码，路径按门控口径写作运行期位置）：
- 运行期证据目录内 `run.sh` ⇒ **rc=1，48 checks / 1 failure**（完成区称 52/52 rc=0）：`CHECK two prebuilt gem5.opt have different md5 expected=yes actual=no [FAIL]`，紧接 `SKIP md5-relink comparison` ⇒ 后 4 条内容检查未执行（52−4=48）。
- `make check-module COMPONENT=gem5 TASK_ID=selftest` ⇒ **rc=0**：owned 两件均 regular file、realpath 落运行期私有根 `private/<id>/install/…`（inode 与共享源树不同；共享安装根内根本没有 gem5.opt，无静默继承）；`gem5.opt --build-info: rc=0 gem5 version 25.1.0.1`；`dadao-decode-test: rc=0 summary: positive 263/263, negative 391/391, legality 30/30, legacy 2/2, failures 0`；三门控 `target=… rc=0`；7 项 shared `[PASS]`。
- chipyard：`check-module`、`install-host-private` 均 **rc=2** 且报错含 `idl/tools/idl_four_way.py --platforms chipyard`；未知组件 rc=2。
- 注入①（我方独立做）：`check_module.py` owned 路径改 typo ⇒ rc=2（报「not a private regular file」）；注入前备份 md5 `00bd2d73…` 与还原后一致、`cmp` byte-identical ⇒ 复跑 rc=0。注入②：`module_gates.toml` gate 改名 ⇒ `check-module-gates` rc=2、`check-module` rc=2；还原 md5 `9e2009ba…`（= HEAD）⇒ rc=0。
- 共享只读：共享安装根 7 文件 md5 我前后两次采集 `diff` 为空；共享 gem5 源树 `git status --porcelain` 0 行；`make check-source-state` rc=0（gem5 `clean=True`）。
- 默认不回归：`_locked-check`/`_locked-check-modules`/`_locked-check-full` 成员行与 master `diff` SAME；`check-module-gates` PASS（4 components, 9 gates）rc=0；`check-dirs` rc=0；`check-writer-guards` 27/27 rc=0；`check-private-dirs` rc=0。
- 范围：`git status -uall` 仅完成区声明的 4 个文件；`module_gates.toml` md5 与 HEAD 相同；无 spec/契约/引擎改动；完成区 9 行、无运行期路径；证据注入均 `cp`+md5 还原，我方自身注入亦已还原（md5 与注入前一致）。

**阻断根因**：`run.sh` 的 seed 候选第一顺位是**另一任务**的私有 gem5 树（该类目录正是 `check-private-dirs` 要求清理的），已不存在 ⇒ 回退分支改为从共享源树硬链接取 `gem5.opt` ⇒ 私有与共享 md5 必然相同 ⇒ 「两份 gem5.opt md5 必须不同」这条断言在常态环境下**必然 FAIL**、后续 4 条 SKIP（故 48≠52）；同时「staged 来自私有树」退化为同源自比。候选目录不可恢复，重试无意义（重试次数记 1）。

**返工要求（只动证据脚本与完成区数字，实现无需改）**：
1. 去掉跨任务私有树依赖：在任务自有私有源树内 relink 一次产出第二份 `gem5.opt`，或删掉该 md5 断言、改为「判据不读 md5」的行为级证明；禁止保留常态必 FAIL 的检查。
2. 禁止从共享源树硬链接 seed；缺前置应直接 rc=1 报「缺前置」，或改 `cp` 并把该断言改为「私有源树与安装根内容一致且 inode 与共享不同」。
3. 修好后重跑 `run.sh` 贴真实 rc 与计数，完成区「52/52」等数字与实测一致。

**约束核验**：范围红线、共享只读、默认不回归、术语、不提交 git 均守住；阻断面仅为「验收命令退出码 + 计数」两类。

### 第 2 轮 reviewer 验收

**判决：Accepted**（第 1 轮阻断项已消解；验收命令块在我方重跑下全绿）

**重跑记录**（本人终端实测，路径按门控口径写作运行期位置）：
- 运行期证据目录内 `run.sh`：**前置缺失路径**——私有树无 `dadao-decode-test` ⇒ **rc=1** 并打印 `run: make check-gem5-decode GEM5_SRC=… GEM5_BUILD=…`（不静默构建、私有树保留）；按指路建好后复跑 ⇒ **56 checks / 0 failure、rc=0**，与完成区数字一致。
- 脚本 grep：无跨任务私有树引用、无 `ln -f`/硬链 seed；seed 为 `cp`，并断言 `private gem5.opt is not a hardlink of shared`（我方实测私有 inode `28846575` ≠ 共享 `27800278`）。
- 行为级证明（脚本第 4 节，全部 rc=0）：私有副本追加 1 字节 ⇒ md5 `34e1cc54…` vs `6a74b268…` 不同，两份 `--build-info` 均 rc=0 且含 `gem5 version 25.1.0.1`；AST 断言 `gem5_content_probe` 不引用 `md5` —— 我在**临时副本**注入一处 `md5(...)` 调用 ⇒ 同一 AST 片段输出 `yes`（可达 FAIL），交付物输出 `no`；decode harness 直跑 rc=0、`failures 0`。
- 我方独立真跑 `make check-module COMPONENT=gem5 TASK_ID=selftest` ⇒ **rc=0**：owned 两件 regular file、realpath 落运行期私有根、共享安装根内无 gem5.opt；三门控 `target=… rc=0`；`--build-info: rc=0 gem5 version 25.1.0.1`；`summary: positive 263/263, negative 391/391, legality 30/30, failures 0`；7 项 shared `[PASS]`。
- chipyard 双拒绝：`check-module`、`install-host-private` 均 **rc=2** 且指路 `idl/tools/idl_four_way.py --platforms chipyard`；`check-module-gates` PASS（4 components / 9 gates）rc=0。
- 共享只读：共享安装根 7 文件 md5 我三轮采集（`run.sh` 前 / 后、独立真跑后）逐份 `diff` 为空；共享 gem5 源树 `git status --porcelain` 0 行。
- 默认不回归：`_locked-check`/`_locked-check-modules`/`_locked-check-full` 成员行与 master `diff` SAME；`check-private-dirs` **PASS** rc=0（`selftest` 已清，仅剩在用任务目录）。
- 范围：`git status -uall` 仍仅 4 个文件（实现三件 + 任务书），实现三件 md5 与第 1 轮快照逐一相同（`ef22bbc1…` / `00bd2d73…` / `876efca6…`），`module_gates.toml` = HEAD；证据脚本在运行期目录、不入库；两路注入（gate 改名、owned 路径 typo）均 rc=2 ⇒ `cp`+md5 还原 ⇒ 复跑回绿。

**约束核验**：返工仅动证据脚本与完成区（实现三件 md5 未变）；范围红线、共享只读、默认不回归、术语、不提交 git 均守住；完成区 11 行、无运行期路径。

**遗留（非阻断）**：证据目录留有约 700 MB 的 `gem5.opt.alt` 临时副本，建议脚本收尾一并删除。

### 第 2 轮 engineer 返工（Needs Revision）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| R1 证据脚本首顺位依赖另一任务的私有 gem5 树，且共享树 seed 用硬链 ⇒ 该树被清理后 md5 断言必红 | ✅已修 | 删除跨任务路径；共享预构建改为 `cp`（只读共享）+ inode 不同断言 | 证据 56/56；`private gem5.opt is not a hardlink of shared` PASS |
| R2 md5-diff 断言依赖“存在第二份预构建”，常态环境不成立 | ✅已修 | 删除；改为同二进制追加 1 字节得不同 md5 仍过 `--build-info`，并 AST 断言探针不引用 `md5` | `34e1cc54…` vs `6a74b268…` 均 rc=0；AST=`no` |
| R3 缺 `dadao-decode-test` 时脚本自动构建（静默回退） | ✅已修 | 改为 rc=1 打印 `make check-gem5-decode …` 并保留私有树 | 实测 PREREQ_RC=1 + 指路输出 |
| R4 完成区 52/52 与实跑不符 | ✅已修 | 改为实测 56/56；md5 叙述改为行为级证据 | 证据日志 `RESULT: 56 checks, 0 failure(s)` |
| R5 `selftest` 私有目录残留 | ✅已修 | 成功路径 trap 清理；缺前置时有意保留并提示 rerun | 脚本末 `private selftest tree removed` PASS；私有目录根下无 selftest |
