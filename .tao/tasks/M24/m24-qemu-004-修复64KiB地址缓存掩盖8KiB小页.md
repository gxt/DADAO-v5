# m24-qemu-004: 修复 64 KiB 地址缓存掩盖 8 KiB 小页

**模块**：qemu
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（QEMU 地址转换/页映射单组件）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #6（高，证据：核对，是否触发依赖上游；先写能失败的测试确认再修）：`sim/qemu/patches/target/dadao/helper.c.patch:1354` 使用 64 KiB 地址缓存/映射路径，掩盖 8 KiB 小页的页表缺失/映射粒度（GPF 不全的页按 64 KiB 映射）。修复方向：GPF 不全的页按 8 KiB 映射（不能把未映射的 8 KiB 页当成 64 KiB 缓存命中）。

## 目标 / 范围

1. 先核对 QEMU DADAO 页表遍历/地址缓存代码（`target/dadao/helper.c` 及相关 `cpu.h`/`mmu` 路径）与 `sdd/spec/DADAO-12-SEE` / `SimRISC` 的页粒度规定；用最小探针/单元复现确认 8 KiB 小页缺失被 64 KiB 地址缓存掩盖的触发条件（若上游行为导致无法触发，记录精确代码/命令证据并说明，不盲改）。
2. 在任务私有源树（`sdd/flow/private_source.sh qemu m24-qemu-004`）修改并 `make_patch.py` 重导出补丁（禁手改 `.patch`），更新 `sim/qemu/changelog.md`（只写事实）；不改 spec/contracts 其它组件。
3. 私有构建（不写共享源/构建树），用最小探针/现有 QEMU 测试验证：GPF 不全的 8 KiB 页按 8 KiB 映射/正确触发缺页，不发生 64 KiB 缓存假命中；既有 64 KiB 大页路径和 QEMU smoke 不回归。
4. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：恢复旧的 64 KiB 缓存掩盖行为，对应探针必须红，还原重建后回绿。

## 验收标准

1. 有可失败的复现/探针证据（修复前红、修复后绿）及代码依据；8 KiB 小页缺失不再被 64 KiB 地址缓存掩盖，按 8 KiB 正确映射；既有行为不回归。
2. 补丁由私有树 `make_patch` 导出、非手改，`series`/补丁一致、私有源根 `check-patch-tree` 0 problem、E1 clean/base+1；`check-component-changelog`/`check-index-blobs`/`check-qemu-forms` rc=0。
3. 至少 1 路注入红→还原→重建回绿，md5 对账；无共享源/构建树写入。
4. 门控 rc=0：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `sim/qemu/patches/target/dadao/helper.c.patch`（及必要的同组件补丁/changelog/测试/本任务书）；不改 spec/contracts/LLVM/gem5/内核/RTL/userland；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 不写共享源树/构建树；注释遵循 `AGENTS.md` §9。

## 完成区

（待填写）

## 审阅记录

（待填写）
