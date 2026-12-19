# `tdd/tset/embench/` — Embench-IoT（外部套件，user 成品系统）

上游语料 **不入库**：由 `一级 .manifests.toml 的 [[component]] 段` 锁定，`make fetch` 后位于
`.work/source/embench-iot/`。本目录放**套件独有 glue**（`Process-09`）：

- `embench_user_boardsupport.c` — user-mode 板级 shim（`initialise_board` /
  `start_trigger` / `stop_trigger` 打点；上游 semihosting shim 在 user 模式不可用）。
- `embench_runtime.c` — 最小运行时（`str*` / `ctype` / `sqrt` / `abort`，不引 libc）。
- `embench_include/` — freestanding 头（`assert.h` / `stdio.h` / …）。

 从旧共享区迁入；迁移期符号链接已在 （P6）删除。`tdd/ee-user/mem_runtime_user.ll` 是**共享**运行时，未随本
套件移动。

## 补丁集

- 形态：**树形补丁集**（`patches/<上游相对路径>.patch`，一文件一补丁），清单见 `series`；
  规范见 `sdd/process/Process-01-组件补丁组织与构建编排.md`；上位决策：`ADR-0005`（组件锁多源）。
- 上游基线与补丁序列由 `一级 .manifests.toml 的 [[component]] 段` 锁定；`make fetch` + `make apply-series` 在
  `.work/source/embench-iot` 建档。
- 现行补丁（+ ， 重写）：**DADAO 板级接入** ——
  `examples/dadao/{README.md,boardsupport.c,boardsupport.h}`（board shim 3 函数）+
  `src/md5sum/md5.c`（大端适配）。
- 校验：`make check`（含 `check-patch-tree` + `check-index-blobs`）、`make check-component-changelog`。

本目录的 `embench_*.c` / `embench_include/` 是**套件 glue**，不入上游树、不进补丁集；
补丁只改上游语料。补丁集归位到本目录（上游 commit 不变）。

## 上游选择

- 上游身份与精确 commit 以 `一级 .manifests.toml 的 [[component]] 段` 为唯一真源；基线变更只改清单 + 本套件 `changelog.md`。
- 选正式上游仓库，并按用户裁定「按正式镜像走，直接最新版本即可」锁定其最新 `master` tip 的精确 commit；镜像内已有 tag 只作溯源、不作基线（用 commit 不用 tag）。
- 不引入 Embench 之外的基准套件。

## 入口

| 用途 | 命令 |
|---|---|
| L2 smoke（全量 benchmark × `-O0/-O2`） | `make check-tset-embench-smoke` |
| 驱动（按需） | `python3 tdd/ee-user/run_embench_user.py --link-mode static --json-out /tmp/.../embench.json` |

- 驱动实现：`tdd/ee-user/run_embench_user.py`
  （从 `tdd/tools/tset/embench/` 迁入；`tdd/tools/run_embench_user_suite.py`
  仍是等价薄 wrapper）。
- 运行目录 / 三件套：`<test-artifacts>/embench-user/<UTC>-embench-user-<档>/`
  （`sdd/process/Process-08`；目录名**未改**）。
- `test-m6` 的 Embench E2E（`tdd/ee-tiny/run_embench_tiny.py`）共用本目录 glue，
  路径已同步。

## 口径

- 期望值 = 上游 `support/main.c` 返回 `!correct`（即 guest exit 0）+ 三个板级
  打点均出现；没有从 QEMU/LLVM 反推的期望。
- 全量 benchmark 数、`pass/fail/blocked` 计数均现场派生，不写死。
