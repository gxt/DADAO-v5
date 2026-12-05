# m19-integ-008: `image_window` 200 KiB 贯通（profile/qemu/gem5/构建器）

**模块**：integ
**项目里程碑**：M19
**依赖**：`m19-spec-010`（spec 值）
**可并行分片**：否（跨 qemu/gem5/tools，逐个）
**预估**：2–3 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**派发条件**：spec-010 合入后（避免同时改两处口径）

## 背景

`image_window` 的唯一真源是机器 profile（`tests/ee-tiny/runtime.yaml` / `tools/testcases/lib/machine_profile.py`），派生到：QEMU（`DADAO_TINY_IMAGE_WINDOW`）、gem5（`DadaoFsWorkload.image_window`）、构建器（`tools/testcases/lib/build_test_binary.py`）。spec-010 把值从 0x2_0000 改为 **0x3_2000**，本任务把实现/工具链贯通。

## 目标

1. `tests/ee-tiny/runtime.yaml`：`image_window: 0x3_2000`。
2. QEMU：`DADAO_TINY_IMAGE_WINDOW`（及注释 `ENTRY + 128 KiB`）改 200 KiB；`load_window_size` 生效。
3. gem5：确认 `image_window` 由 profile 生成（不写死）；若写死同步。
4. `build_test_binary.py` / `machine_profile.py` 的值随 profile；检查是否有硬编码 0x20000。
5. 装载器**拒绝**超过窗口的镜像：QEMU/gem5 已有检查（保持）；chipyard/板级**新增**检查（`board_app_run.py`/`board_inst_run.py` 或 `tools/testcases/lib/build_test_binary.py`）——超窗即报错，不静默跑（`ISS-m19-006`）。
6. picolibc 7 例（145–197 KB）在 QEMU/gem5 上装载通过并可运行（FP 结果另行由 `m20-testcases-061` 定性）。

## 验收（贴真实 rc/输出）

1. 7 例在 QEMU/gem5 不再 `outside the window`（给 rc/输出首行）。
2. 超窗注入（造一个 >0x32000 的镜像）⇒ QEMU/gem5/chipyard/板级装载器均**拒绝**（可达 FAIL）。
3. 回归：`trap_semihosting`、arch 4 例、inst 代表集不变；`check-idl 275/275`。
4. 补丁以 master 为 base 重导出；`check-patch-tree`/`--source-state`/`changelog`/`index-blobs` rc=0。
5. 不改 RTL/spec 正文；不升版本号；不提交 git；完成区 ≤25 行。

## 约束

独立 `git worktree`；qemu → gem5 → tools 逐个落地；与 `m19-chipyard-030`（sim 收敛）不冲突（不同文件）。
