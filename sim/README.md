# 仿真器层（sim/）

QEMU 与 gem5 的组件补丁树、驱动脚本与单元测试统一归入本目录
（用户裁定）。**chipyard 与 `tdd/ee-*`
执行环境不迁**：chipyard 仍是 `hdl/chipyard/`，执行环境仍在
`tdd/ee-*`。

## 归属

- `sim/qemu/`：QEMU 树形补丁集（`patches/` + `series`）、`README.md`、
  `changelog.md`；上游基线与补丁序列由 `一级 .manifests.toml 的 [[component]] 段`
  锁定。
- `sim/gem5/`：gem5 树形补丁集（`patches/` + `series`）、`README.md`、
  `changelog.md`、解码断言数据（`decode-assertions.tsv` /
  `decode-negative.tsv`）。
- `sim/tools/qemu/`：QEMU 侧驱动与检查脚本（构建、解码树、语义门控、
  syscall ABI 等）。
- `sim/tools/gem5/`：gem5 侧驱动与检查脚本（构建、解码表、执行核断言、
  Minor 周期报告、RTL/契约侧周期模型 YAML/文档生成等；gem5 侧 wuming-cycle
  工具与旧时序探针已退役）。
- `sim/tests/unit/gem5/`：gem5 单元测试（Tiny hmon 载体与独立 oracle）。

## 构建与校验入口

```make
make build-qemu          # QEMU 构建（树外）
make build-gem5          # gem5 SCons 构建
make check-gem5-decode   # 解码表 + 断言
python3 sim/tools/gem5/gen_wuming_cycles.py --check # 周期模型 → YAML/分层册生成块一致（不产 C++ 表）
make check-gem5-fs-minor # Vast FS Minor 周期报告（按需；不读周期表；WITH_RTL=1 加 RTL 比值）
make check-tiny-hmon     # Tiny hmon 单元用例（按需）
make check-inst-asm      # .S 载体（单平台 QEMU）
make check-patch-tree    # 补丁树门控
```

脚本均按仓库相对路径运行（如 `python3 sim/tools/gem5/check_decode.py`）；
构建产物仍落在运行期工作区，不进入本目录。

## 与 manifest 的关系

`一级 .manifests.toml 的 [[component]] 段` 的 `qemu` / `gem5` 组件条目仍以组件名
（`qemu` / `gem5`）标识，`patch_dir` / `patch_series` 指向 `sim/<组件>/`；
`hdl/.manifests.toml` 的子目录清单不再包含 `qemu` / `gem5`。
`make fetch` / `make apply-series` / `private_source.sh` 均从 manifest 读取
补丁位置，因此本目录只承载补丁与脚本，不改变上游基线或应用顺序。

## 门控

- `check_component_changelog` 扫描 `sim/*/changelog.md`；
- `check_comment_refs` 的扫描面包含 `sim/`；
- 补丁树内容仍由 `check_patch_tree`（含 `--source-state`）逐字节校验。
