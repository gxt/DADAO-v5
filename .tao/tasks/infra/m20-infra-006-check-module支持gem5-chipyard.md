# m20-infra-006: `check-module` 支持 gem5（chipyard 显式拒绝）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-004`（私有安装根 + `check-module` 框架已落地；本任务在其上扩展组件表）；`m20-gem5-005`（已完成，实测并登记 `ISS-m20-013`）
**可并行分片**：否（动 `tools/infra/private_install.py`、`tools/infra/check_module.py`、`tools/infra/module_gates.toml`、`Makefile`，全局串行；与任何动这些文件的任务串行）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始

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
