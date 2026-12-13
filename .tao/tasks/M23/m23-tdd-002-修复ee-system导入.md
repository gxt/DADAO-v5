# m23-tdd-002: 修复 `ee-system/system_lib.py` 的 `build_musl` 旧导入

**模块**：tdd
**项目里程碑**：M23
**依赖**：无
**可并行分片**：否
**预估**：30–60 min
**档位**：小改（复核 ≤20 min）
**状态**：待开始

## 背景

`build_musl.py` 迁到 `toolchain/tools/infra/` 后，`tdd/ee-system/system_lib.py` 的 `toolchain_bin()`/`musl_src()`（约 71/76 行）仍 `from tools.infra import build_musl`，调用即 `ImportError`；该目录 6 个 system 驱动都经 `system_lib` 取工具链路径，故整组不可用。同批 `m23-kernel-002` 已修 `kernel/` 侧两处，本件修剩余一处。

## 目标

1. `tdd/ee-system/system_lib.py` 两处导入改为 `toolchain/tools/infra/build_musl.py`（写法与 `kernel/tools/linux/make_ldso_image.py` 修正后一致：`sys.path` 指向该目录后直名导入）。
2. 不改驱动逻辑、不改计划/判据；不改其它 `tools.infra.*` 导入（若仍指向 `tools/infra/` 且模块存在，属正常）。

## 验收标准（逐条贴真实 rc/输出）

1. `python3 -c "import sys; sys.path.insert(0,'tdd/ee-system'); import system_lib; print(system_lib.build_musl.__file__)"` 之类最小导入验证 rc=0，路径指向 `toolchain/tools/infra/build_musl.py`；或调用 `toolchain_bin()` 的等价入口 rc=0。
2. `tdd/ee-system/` 内 `from tools.infra import build_musl` 0 处；`run_embench_system.py`/`run_libc_test_system.py`/`run_system_probe.py` 的 plan 构建阶段可运行（不必跑全量 gem5）。
3. `make check`、`check-dirs`、`check-comment-refs`、`check-task-number-refs` rc=0。
4. 注入：改回旧导入 ⇒ 上述导入命令 rc≠0；`cp`+md5 还原后回绿。
5. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `tdd/ee-system/system_lib.py` 的导入（及必要的 `sys.path` 行）与本任务书。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-tdd-002/`。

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
