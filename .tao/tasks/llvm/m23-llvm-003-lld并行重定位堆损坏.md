# m23-llvm-003: ld.lld 并行重定位堆损坏（大共享库链接）

**模块**：llvm
**项目里程碑**：M23
**依赖**：`m23-userland-005`（证据：`libpython3.12.so` 链接 3/3 `rc=134`，`--threads=1` 稳定）
**可并行分片**：否（调查/定位单点）
**预估**：8–16 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：待开始

## 背景

`m23-userland-005` 用 `ld.lld` 链接共享 `libpython3.12.so`（700+ 对象）时，并行重定位扫描阶段堆损坏：`realloc(): invalid old size`，进程 `rc=134`（3/3 复现）。加 `-Wl,--threads=1` 后稳定通过，当前作为 workaround 写在 python3 补丁里。

影响面：**任何较大的共享库/可执行文件链接**都可能触发，不只是 python3；不能长期靠单线程规避。

## 目标

1. **最小复现**：写一个确定性脚本，生成 N 个对象（目标文件含跨段重定位），用 `ld.lld` 以默认线程数链接共享库；找到稳定的最小 N/线程组合，3/3 复现 `realloc(): invalid old size`。
2. **归属判定**：确定是本仓 `components/llvm-project` 的 DADAO 相关补丁引入，还是上游 lld 公共代码缺陷。方法至少包括：
   - 同一脚本在 x86_64 目标（或纯上游 lld）上跑同规模链接；
   - 逐段排除本仓补丁（如仅在 `ELF/DADAO` 相关改动），或 bisect 补丁集；
   - 若可复现，抓 `MALLOC_CHECK_`/ASAN 或 gdb backtrace，指出出错的数据结构与调用栈。
3. **修复或结论**：
   - 若属本仓补丁 ⇒ 修复并给出 A/B；
   - 若属上游 ⇒ 记录影响版本、上游 issue 链接（若已存在）、本仓临时规避与性能影响，并给出升级/回补建议。
4. **回归**：修复后同一链接默认线程数连续 5 次 rc=0；`--threads=1` 仍 rc=0。

## 验收标准（逐条贴真实 rc/输出）

1. 复现脚本与最小输入规模、线程数；修复前 3/3 rc=134（贴 stderr）；修复后 5/5 rc=0。
2. 归属证据：x86_64 对照 / 补丁排除 / backtrace（至少两项）。
3. 若改代码：`check-patch-tree`（私有源根）0 problem、`check-lld` 或现有 lld 门控 rc=0；注入（撤修复）⇒ 复现红，还原回绿。
4. 若判定上游：不改代码，交付「复现脚本 + backtrace + 影响面 + workaround + 上报链接」；`check-patch-tree` 0 problem。
5. 不改 spec/契约/QEMU/gem5；不擅自升级组件 manifest 版本号；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `components/llvm-project/**`（若需修复）、新增最小复现脚本（落 `tools/` 或 `tests/` 前先确认门控归属）与本任务书；不改 `userland/`。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-llvm-003/`；复现脚本放运行期证据目录，入库形式在完成区说明。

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
