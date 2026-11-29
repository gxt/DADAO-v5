# m20-infra-007: infra 小修批（写守卫归属 / tset 私有根守卫 / builtins 前置 / gem5 建目录 / interface 计数 / 日志名归档）

**模块**：infra
**项目里程碑**：M20
**依赖**：无（相关框架 `m20-infra-003`（写守卫）、`m20-infra-006`（check-module）已合入，非阻塞）
**可并行分片**：否（动 `tools/infra/`、`tools/llvm/check_lit_bytes.py`、`tools/gem5/build_gem5.py`、`Makefile`，全局串行；与任何动这些文件的任务串行）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景（6 个 issue，逐条现状 + 真源）

### ① ISS-m20-011：共享树写守卫归属判定偏窄

`tools/infra/apply_series.py:121` `refuse_shared_write(label, source, shared_root)` 只比对
`source.resolve() != (shared_root / label).resolve()`，故 `--source <共享根>/<另一组件>` 或共享根本身
被判为非共享而放行（`m20-infra-003` reviewer F-a 实测放行）。token 本就是「自证非认证」，绕过代价与直接设
token 等价 ⇒ 不阻断，但归属判定应改对。建议改为 `source == shared_root or shared_root in source.resolve().parents`。

### ② ISS-m20-012：`check-tset-*` 缺 `guard_private_source_root`

`Makefile:41` 已定义 `guard_private_source_root`（非 `.work/source` 即 `$(error)`），`build-musl`/`build-picolibc`/`build-busybox`
（`Makefile:1121/978/1180`）均已接线；但 `check-tset-*`（已改用 `$(DADAO_SOURCE_ROOT)`）**未加该守卫** ⇒ 私有 root 下报「not found」而非「not supported」，误导使用者以为是缺产物（`m20-infra-003` reviewer F-c）。与 `$(error)` 口径统一。

### ③ ISS-513：`_locked-build-builtins` 前置缺 `build-lld`

`Makefile:742` `_locked-build-builtins: manifest-check build-mc`，recipe `:747` 断言
`test -f $(LLVM_BUILD)/bin/ld.lld` 存在，但前置无 `build-lld` ⇒ 冷树上 `make -jN install-host`
（前置含 `build-builtins` 与 `build-lld`，`-jN` 下并发）会先跑 builtins 再报 `ld.lld not found`
（`zzx-NF5280` 首次引导实测）。建议把 `build-lld` 加入该目标前置，或 recipe 里显式构建。

### ④ ISS-355：`build_gem5.py` 在 `.work/build/gem5` 不存在时 ValueError（疑似已修，需现场核实）

`tools/gem5/build_gem5.py` `link_build_dir`（约 L83-101）：`.work/build/gem5` 与 `.work/source/gem5`
非父子目录时 `Path.relative_to` 抛 `ValueError`。**现场核实**：当前树（commit `0f6f03988`，`m13-infra-001`）
已改为 `build_link.parent.mkdir(parents=True, exist_ok=True)`（L100）+ `os.path.relpath(...)`（L101），
且注释已引 ISS-355 ⇒ 疑似已修。本件须**现场核实**：若已完全解决则只需关闭 issue + 留一条可达 FAIL 证据（如临时把
`os.path.relpath` 改回 `Path.relative_to` 复现 ValueError）；若仍有缺口（如 `build_link` 为非 symlink 目标时误判）则补。

### ⑤ ISS-left-030：`check-interface` lit 计数 295≠312

`tools/llvm/check_lit_bytes.py:134` 报 `N ({n_matched}) != independent count ({independent_count})`，实测 295≠312
（M18 交接记 294≠309，随 lit 增加同步变大）。根因：严格正则 `OBJ_RE`（`check_lit_bytes.py:27-33`，要求
`{{[0-9a-f]+:}}` 4 字节 + mnemonic）与宽松计数 `OBJ_LITERAL_RE`（`:36`，字面 `@@ OBJ:`）口径不一致 ⇒ 17 条
`@@ OBJ:` 行不匹配严格正则、不被计入 `n_matched`。处置：现场对齐两个计数口径（扩展 `OBJ_RE` 覆盖这些行，或收敛
`independent_count` 到严格语义），更新到当前 lit 集合；**不写死计数**（保持现场派生）。

### ⑥ ISS-left-029：`.work/log` 675 个历史日志名不合规

L1 `check-run-artifacts` 长期红：`.work/log` 里 675 个历史日志名不符合 `check-<name>.log` /
`<TASK-ID>-<purpose>.(log|json|txt)`（如 `ansibench-out/*.log`、`linux/m14-linux-025-regress/*.log`、`qemu/rebuild-*.log`）。
全部早于 2026-11-28 `.work` 清理（非新增）。处置：按任务号前缀批量改名，或把已收口任务的历史日志归档后删除；
**门控保持只报告不删除**（不改 `check-run-artifacts` 判据）。

## 目标

1. ① 写守卫归属判定改为 `source == shared_root or shared_root in source.resolve().parents`，`--source <共享根>/<另一组件>` 与共享根本身判共享并拒绝。
2. ② `check-tset-*` 目标加 `guard_private_source_root`（与 build-musl/picolibc/busybox 同 `$(error)` 口径）。
3. ③ `_locked-build-builtins` 前置补 `build-lld`（或 recipe 显式构建），消除冷树 `install-host` 的 `ld.lld not found`。
4. ④ ISS-355 现场核实并收口（修/证已修 + 关 issue）。
5. ⑤ `check_lit_bytes.py` 两个计数口径对齐，`check-interface` rc=0。
6. ⑥ 675 个历史日志批量改名/归档，`check-run-artifacts` 回绿（只动日志文件，不动门控判据）。

## 范围（真源与落点）

- `tools/infra/apply_series.py`（①）、`Makefile`（②③，最小接线）、`tools/llvm/check_lit_bytes.py`（⑤）、`tools/gem5/build_gem5.py`（④，仅当有缺口）、本任务书。
- ⑥ 只动运行期 `.work/log/**`（改名/归档），**不写盘入库**（日志不入 git）；完成区不写具体 `.work/**` 路径。
- **不碰** `spec/`、`.tao/contracts/`、引擎（qemu/gem5/RTL/linux/llvm 语义）、chipyard 补丁。

## 约束

独立 `git worktree`（分支 = `m20-infra-007`）；不提交 git；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径；`Makefile` 只做最小接线（不改变 `check`/`check-modules`/`check-full` 成员行）；还原一律 `cp`+md5。

## 验收（逐条贴真实 rc）

1. 真跑：`make check-interface`、`make check-run-artifacts`、`make check-writer-guards` rc=0；`check_lit_bytes.py` 输出 `N == independent count`（`check_lit_bytes: N patterns OK`）。
2. ② 私有 root 下 `make check-tset-libc-smoke`（带非 `.work/source` 的 `DADAO_SOURCE_ROOT`）报 `$(error)` 的「not supported」而非「not found」。
3. ③ 冷树（或删 `$(LLVM_BUILD)/bin/ld.lld`）下 `make build-builtins` 不再报 `ld.lld not found`（前置顺序正确）。
4. **可达 FAIL ≥2 路**：注入①把 `refuse_shared_write` 归属判定改回只比对 `(shared_root/label)` ⇒ `--source <共享根>/<另一组件>` 被放行 ⇒ 红；注入⑤把 `OBJ_LITERAL_RE` 改回与 `OBJ_RE` 同源（或反过来）⇒ `N != independent count` 红；均 `cp`+md5 还原后回绿。
5. 基线红判据：若某门控在 master 基线即红，证据按「与基线逐行相同」判 KNOWN-RED 并在完成区登记（不假绿）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
