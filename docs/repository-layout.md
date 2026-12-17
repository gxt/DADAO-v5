# Repository Layout

DADAO-v5 仓库布局与一次性工作区（`.work/`）约定。

仓库**永不跟踪**上游源码树或构建产物；源码 checkout 由组件清单（根/一级 `.manifests.toml`）
加有序补丁序列完全复现（参考 v5 ADR-0002 `.tao/adr/adr-0002-build-orchestration.md`：一次性数据集中在 `.work/`）。

## 纳入版本控制的目录

- `AGENTS.md` / `README.md`：项目规则与总览。
- `.tao/`：agent 交互目录（任务 / 知识 / 日志），详见 `.tao/README.md`。
- 根/一级 `.manifests.toml`：不可变输入——规范、参考组件与组件锁（精确 commit）；不再有集中的锁目录。
- `sdd/`：**规范驱动开发层**（索引见 `sdd/README.md`）——`sdd/spec/` 技术规范、`sdd/contracts/` 人读契约、`sdd/data/` 机器可读合约数据、`sdd/tools/` 规范工具、`sdd/process/` 工程流程规范。
- `sdd/spec/`：**技术规范**（上游 SimRISC/DADAO + v5 自定技术册 Toolchain/Machine）；总索引 `sdd/spec/README.md`（spec 模块任务可改，见 ADR-0012 D4）。
- `hdl/`：**硬件描述层**——`chipyard/`（**树形补丁集** `patches/<上游相对路径>.patch`，一文件一补丁；子模块补丁集在 `chipyard/submodules/<子模块 path>/{series,patches/}`，manifest `[[component.submodule_patch]]` 声明，规范见 `sdd/process/Process-01「子模块（submodule）的获取、镜像与补丁集」`）、`board-genesys2/`（板级外壳）、`fesvr/`（主机前端补丁树）、`hdl/tools/chipyard/`（平台探针/生成器/判据）与 `hdl/tools/lib/chipyard_engine.py`（Verilator-harness 运行入口）；入口见 `hdl/README.md`。**测试集补丁集**（只改测试语料的套件）随套件落在 `tdd/tset/<suite>/`（同形态 `patches/` + `series` + `README.md`/`changelog.md`；台账 = `hdl/*/changelog.md` + `tdd/tset/*/changelog.md`）。**镜像层自有组件**（busybox、Buildroot）的补丁树在 `userland/<name>/{patches,series,README.md,changelog.md}`（同形态同规，`ADR-0071` D2/D3），台账并入 `userland/*/changelog.md`。规范见 `sdd/process/Process-01-组件补丁组织与构建编排.md`。
- `toolchain/`：**工具链层**（LLVM/musl/picolibc）——组件补丁树（`llvm-project/`、`musl/`、`picolibc/`）、测试资产（`toolchain/tests/unit/{llvm,picolibc}/`、`toolchain/tests/tset/{libc-test,llvm-ts}/`）与专用脚本（`toolchain/tools/llvm/`、`toolchain/tools/infra/{build_musl,build_picolibc,check_musl_freshness,test_picolibc_smoke}.py`）；入口见 `toolchain/README.md`。`hdl/` 只保留平台/系统类组件（chipyard）。
- `sim/`：**仿真器层**（QEMU/gem5）——组件补丁树（`sim/qemu/`、`sim/gem5/`）、驱动与检查脚本（`sim/tools/{qemu,gem5}/`）、单元测试（`sim/tests/unit/gem5/`）；入口见 `sim/README.md`。上游基线与补丁序列仍由 `一级 .manifests.toml 的 [[component]] 段` 锁定，`patch_dir`/`patch_series` 指向 `sim/`。
- `sdd/flow/`：流程与治理工具（fetch / 准备 / 校验 / 状态等，Python 标准库）；测试域与规范域工具分别在 `tdd/tools/`、`sdd/tools/`，平台专属脚本在 `hdl/tools/`。
- `sdd/data/`：**规范派生的机器可读数据**（编码表、合法性规则、ABI）；**人读契约正文在 `sdd/contracts/`（归一化叙述，为其源）——本目录是它的派生投影**。
- `sdd/tools/`：规范校验 / 生成工具（`check_*` / `gen_*`）；`sdd/process/`：工程流程规范 `Process-01`–`Process-09`。
- `docs/`：**仓库级索引（如本布局说明）+ `DDLN/` 讲义素材**——面向「**给别人看**」；技术规范在 `sdd/spec/`、结论/口径在 `.tao/knowledge/`（三分界口径见 `AGENTS.md`）。索引 `docs/README.md`。
- `tdd/`：独立于组件单元测试的接口与执行测试（按需创建）。
- `sail/`：Sail 形式化规范（按需创建）。

## 一次性工作区 `.work/`（整体忽略，不入库）

所有一次性数据集中在 `.work/` 下，其子目录职责如下：

- `.work/source/`：上游组件工作树（从 `.cache/` 的 mirror 建，+ 有序补丁）；可随 `.work/` 重建。
- `.work/build/`：树外构建目录。**只允许规范名** `gem5` / `qemu` / `llvm`（及工具链小产物）；**派生构建目录**（如 `gem5-se-baseline-103t`）随任务收尾删除，不得长期堆积（2026-11-10 清理时此类占 72G）。
  - **gem5 变体**：默认只建 `gem5.opt`；**跑批一律用 `opt`**（`fast` 关闭内部 `assert`，差分测试不可用）；`gem5.debug` 仅在需要源码级调试时临时构建、用完即删。
  - 体积参考（实测）：`gem5.opt` 702 MB，其中 DWARF 符号占 662 MB，`strip --strip-debug` 后 40 MB（行为不变，仅丢 backtrace 行号）。
- `.work/install/`：宿主工具与产物。
- `.work/sysroot/`：目标 sysroot。
- `.work/log/`：构建与测试日志（agent 任务验证日志，`<任务ID>-<命令名>.log`）。

`.work/` 整体由 `.gitignore` 忽略，**仓库不预先建立这些子目录、也不跟踪其内容**；
子目录在需要时由构建脚本创建。

## 持久对象库 `.cache/`（整体忽略，不入库）

`.cache/<name>.git` 存放上游组件的 **bare mirror（本地对象库）**，`.cache/refs/<id>.git` 存放参考仓库的 bare mirror，分别由 `sdd/flow/fetch.py` / `sdd/flow/fetch_refs.py`
`.cache/submodules/<由 path 派生的名字>.git` 存放**带子模块组件所需的子模块镜像**（当前为 chipyard 的 `lite ∪ dadao_extra` 并集：29 个上游最小集 + `toolchains/riscv-tools/riscv-isa-sim`，由 `hdl/.manifests.toml 的 [submodules]` 锁定），由 `fetch.py --populate-submodules` 建立、`sync_cache.py` 校验并在节点间分发；子模块的获取与镜像规则见 `sdd/process/Process-01「子模块（submodule）的获取、镜像与补丁集」`。
首次 `git clone --mirror` 下载一次、以后只增量 `git fetch`。`.cache/` **持久保留**（`clean_work`
不删除），使 `.work/` 下的工作树即使被清空也能从本地 mirror 重建、无需重新下载大仓库。

## 参考仓库工作树 `.cache/refs/`（整体忽略，不入库）

`.cache/refs/<id>/` 存放**参考仓库的只读工作树**（`DADAO-0628`、`DADAO`），由
`sdd/flow/fetch_refs.py` 按 `根 .manifests.toml 的 [[reference]]` 的 `path` 从
`.cache/refs/<id>.git` 本地克隆并 detach 到锁定 `head`；`make fetch-refs` 幂等重建。

- 定位：**长期只读**的工程经验参考（上游已停止更新），**不随 `clean-work` 删除**，与一次性工作区 `.work/` 明确区分。
- 用途：查阅历史实现、架构与工程教训；**不复制其实现**，任务书引用时标注「内容溯源，非执行必需」。
- **路径变更记录（2026-09-23 / 2026-10-02）**：参考仓库工作树由 `.work/DADAO-0628` / `.work/DADAO` 迁至
  `.dadao/DADAO-0628` / `.dadao/DADAO`（2026-09-23），再迁至
  `.cache/refs/DADAO-0628` / `.cache/refs/DADAO`（2026-10-02，`根 .manifests.toml 的 [[reference]]` 的 `path` 同步）；
  历史任务书中的旧路径已按新位置更新。
