# m23-sdd-002: `tools/infra` 迁入 `sdd/infra` 并去掉顶层 `tools/`

**模块**：sdd
**项目里程碑**：M23
**依赖**：`m23-hdl-002`（`tools/host` 迁出后 `tools/` 只剩 `infra`）
**可并行分片**：否
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始

## 背景

`tools/infra/` 是跨组件的工程门控与基础设施（71 个脚本：L1 检查、补丁组织/应用、私有源树、清单/台账校验、节点同步），被 `Makefile` 91 处、29 个 Python 模块（`from tools.infra import paths / manifest_data / writer_guard / heartbeat ...`）和约 90 个活文件引用。

用户裁定：不再保留顶层 `tools/`，`tools/infra` 归入规范层 `sdd/infra`（门控是流程规范的执行面，与 `sdd/tools` 相邻）。

目录深度不变（`tools/infra` 与 `sdd/infra` 都在仓库根下两层），`paths.py` 的 `parents[2]` 等相对定位无需改；仓库现状无 `__init__.py`，依赖 PEP 420 命名空间包，迁后导入为 `from sdd.infra import ...`。

## 目标

1. `git mv tools/infra sdd/infra`（71 个脚本逐字节不变）；`tools/` 目录整体消失（含历史 `__pycache__` 残留，不入库）。
2. 全仓引用改路径：
   - `Makefile` 全部 `tools/infra/...`（91 处，含 `REPO_ROOT :=` 等变量行、`GATE_LOCKED_TARGETS`、`help`、longrace 成员）；
   - Python 导入 `from tools.infra import X` → `from sdd.infra import X`；`sys.path.insert(.../"tools"/"infra")` → `"sdd"/"infra"`；
   - 脚本内的字面路径/注释/Usage（`tools/infra/check_*.py`）；
   - `AGENTS.md`、`.opencode/**`、`sdd/process/**`、`docs/**`、`.tao/README.md`、`.tao/knowledge/**`；
   - 各组件脚本中的调用（`tdd/`、`kernel/`、`toolchain/`、`userland/`、`hdl/`、`sim/`）。
3. 门控自身的扫描面：`check_dirs.py` 的 `"tools/**/*.py"` 等模式、`check_root_entries`/`check_manifests_guard` 的根清单与守卫根按现场实际调整（若 `sdd/infra` 需登记则同批登记）。
4. 不改任何门控判据、阈值、脚本逻辑；只改路径与导入。

## 验收标准（逐条贴真实 rc/输出）

1. `git diff -M --summary == 71 rename`；`tools/` 不存在；`sdd/infra/` 71 脚本就位。
2. 导入可用：`python3 -c "from sdd.infra import paths, manifest_data, writer_guard, heartbeat"` rc=0；`python3 sdd/infra/paths.py repo_root` 输出仓库根。
3. `make check`（L1 全量）rc=0；`check-dirs`、`check-root-entries`、`check-manifests-guard`、`check-knowledge-refs`、`check-comment-refs`、`check-task-number-refs`、`check-run-artifacts`、`check-temp-dirs`、`check-tests-index` rc=0。
4. 旧路径 `tools/infra` 活文件 0 命中（豁免：`.tao/archive/**`、`.tao/tasks/**`、`.tao/adr/**`、`*/changelog.md`、`*.patch`，逐条登记）；`tools\.infra` 点模块 0 命中。
5. 注入：`Makefile` 任一 `sdd/infra` 改回 `tools/infra` ⇒ 门控红；改坏某脚本 `sys.path` 目标 ⇒ 对应命令红；`cp`+md5 还原后回绿。
6. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改路径/导入/清单登记；不改脚本逻辑与门控判据；不动 `sdd/spec`、`sdd/contracts`、`sdd/data`。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-sdd-002/`。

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
