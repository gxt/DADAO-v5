# m23-userland-005: perl 与 python3 交叉编译可行性验证

**模块**：userland
**项目里程碑**：M23
**依赖**：`m23-userland-002`（Buildroot external toolchain = 本仓 clang + musl sysroot）
**可并行分片**：否（同一 Buildroot 外部树）
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始

## 背景

用户 2026-12-10 要求 rootfs 具备真实构建工具（make 及脚本解释器）。perl/python3 能否由本仓 clang 交叉编译尚未验证，不能凭 Buildroot 的通用支持推断。

已知机制（事实）：`perl` 走 perl-cross（`--target-tools-prefix=$(TARGET_CROSS)`）；`python3` 依赖 `host-python3` 做构建期解释器（`PYTHON3_DEPENDENCIES = host-python3 libffi`）。两者都不要求目标侧 GCC。

本任务只验证「能编、能跑」，**不把两者纳入主线 defconfig**。

## 目标

1. 在与默认 rootfs 构建树分开的独立构建树中，用外部工具链交叉构建 `perl` 与 `python3`（最小配置：python3 关闭 ssl/sqlite/readline/curses，`ctypes` 按 libffi 可得性决定并记录）。
2. QEMU user 运行 `perl -e 'print 6*7,"\n"'` 与 `python3 -c 'print(6*7)'`，要求输出 `42`、rc=0。
3. 记录构建 rc、耗时、target 体积、是否新增补丁或配置项；新增补丁必须走 `userland/buildroot/patches` + `series`，禁手改生成物。
4. 失败时保留现场（configure 日志、错误输出），给出失败点与后续方案，不静默回退。

## 验收标准（逐条贴真实 rc/输出）

1. 两个包构建 rc=0；`llvm-readelf -h` 对产物显示 `Machine: DADAO`。
2. QEMU user 两条命令 rc=0、输出 `42`。
3. 记录 target 体积与构建耗时；若新增补丁，私有源根 `check-patch-tree` 0 problem。
4. 主线 `dadao_vast_defconfig` 未被改动：`git diff -- userland/buildroot/external/configs/dadao_vast_defconfig` 为空；如临时改动必须还原并 md5 对账。
5. `check-tasks` / `check-knowledge-refs` / `check-dirs` rc=0。
6. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `userland/buildroot/**`（补丁/README/changelog）与本任务书；不改内核/QEMU/gem5/spec/契约；不 commit、不 push。
- 临时目录 `/tmp/opencode/m23-userland-005/`；长构建用后台并留 `*_EXIT` 与日志。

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
