# m23-userland-007: 撤掉 `-fno-builtin-log*` workaround 并重建验证

**模块**：userland
**项目里程碑**：M23
**依赖**：`m23-llvm-002`（LOG2 f32/f64）、`m23-llvm-004`（LOG10_F32）、`m23-llvm-005`（LOG10/LOG2 f128）
**可并行分片**：否（同一 Buildroot 外部树）
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

## 背景

`m23-userland-004` 为绕开 DADAO 后端缺数学 libcall，在 Buildroot 补丁里加了：
- `stress-ng.mk.patch`：`-fno-builtin-log10/log10f/log2/log2f/log10l/log2l`；
- `python3.mk.patch`：`-fno-builtin-log2`。

对应注册已由 `m23-llvm-002`/`004`/`005` 补齐（f32/f64/f128）。这些 flag 已无必要，继续保留会掩盖后端缺口的回归。

## 目标

1. 从 `userland/buildroot/patches/package/stress-ng/stress-ng.mk.patch` 移除全部 `-fno-builtin-log*`；从 `patches/package/python3/python3.mk.patch` 移除 `-fno-builtin-log2`。补丁其余内容（stress-branch 桩、ctypes、link 选项）保留。
2. 重建 rootfs（`build.sh`，产物落 `.dadao/images/`），确认 stress-ng 在**无**这些 flag 下编译、链接、运行 rc=0（至少 `stress-ng --cpu 1 --timeout 1`）。
3. 若 python3 不在主线 defconfig（当前不在），只需用私有树/临时构建验证该补丁可移除后 python3 仍能构建（可复用 `m23-userland-005` 私有树方式）；说明验证范围。
4. 确认 `-Wl,--threads=1` 也可撤（`m23-llvm-003` 已修 lld 并发堆损坏）：移除后重建 python3，链接 rc=0。

## 验收标准（逐条贴真实 rc/输出）

1. `grep -n "fno-builtin-log" userland/buildroot/patches -r` 无命中；`series`/补丁数量不变。
2. rootfs 重建 rc=0；stress-ng 运行 rc=0；`check-userland` FAIL=0（基线 104/0/1）。
3. 若移除 `--threads=1`：python3 私有构建链接 rc=0（或说明为何暂不撤）。
4. 镜像 `--check-repro` rc=0（两棵干净树三对 `cmp` 一致）。
5. 可达 FAIL：把任一 `-fno-builtin-log*` 加回 ⇒ ?（不需要红；改为：确认后端缺口回归会被编译暴露——删 `LOG10_F32` 注册后 stress-ng 编译失败，属工具链任务，不在此重复）。本任务以“无 flag 可构建 + 运行”为正面判据。
6. `check-patch-tree`（私有源根）0 problem；`check-component-changelog`/`check-index-blobs`/`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `userland/buildroot/**`、`userland/images/**`（如需）与本任务书；不改 LLVM/内核/QEMU/gem5/spec/契约。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-userland-007/`。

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
