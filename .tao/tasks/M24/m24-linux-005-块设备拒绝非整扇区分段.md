# m24-linux-005: 块设备拒绝非整扇区分段

**模块**：linux
**项目里程碑**：M24
**依赖**：无（与其它 linux 组件任务串行）
**可并行分片**：否（内核块设备驱动单组件）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #10（高，证据：局部复现（算术））：`kernel/linux/patches/arch/dadao/drivers/dadao_blk.c.patch:201,217,334` 的块设备把非整扇区分段向下取整，`O_DIRECT` 可能静默读写错数据。修复方向：按扇区大小拒绝非整扇区分段，设置 `dma_alignment = sector_size - 1`，确保 count/length/lba/PA 校验与块层扇区边界一致，不静默截断。

## 目标 / 范围

1. 先写能失败的局部/回归测试（可用现有 `m23-linux-001`/QEMU Vast 的 blk probe 或算术单测；确认非整扇区分段在旧实现下被向下取整/静默读写错数据）。
2. 在任务私有源树（`sdd/flow/private_source.sh linux m24-linux-005`）修改 `arch/dadao/drivers/dadao_blk.c`（及必要的 `include/asm/blk.h`/`blk.h`），实现 `dma_alignment` 配置与非整扇区/长度拒绝（按 `sdd/spec/DADAO-12` cfx_blk 契约；不改变合法整扇区/整块读写语义）；用 `make_patch.py` 重导出补丁（禁手改 `.patch`），更新 `kernel/linux/changelog.md`。
3. 私有构建与验证：重建私有内核/驱动，用 QEMU Vast（或既有 blk probe）验证：合法单扇区/多扇区读写与回读一致、非整扇区读写返回错误且不写错数据、`dma_alignment` 属性正确；既有 `m23-linux-001` blk 探针/回归通过。
4. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：恢复向下取整/去掉 `dma_alignment`，对应测试红；还原重建后回绿。

## 验收标准

1. 非整扇区分段被显式拒绝，不静默向下取整/读写错数据；`dma_alignment = sector_size - 1`；合法整扇区/多扇区读写与既有 blk 行为不回归；修复前红/修复后绿证据留档。
2. 补丁由私有树 `make_patch` 导出、非手改，私有源根 `check-patch-tree` 0 problem、E1 clean/base+1、`series` 一致；`check-component-changelog`/`check-index-blobs` rc=0。
3. 至少 1 路注入红→还原→重建回绿，md5 对账；无共享源/构建树写入。
4. 门控 rc=0：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `kernel/linux/patches/arch/dadao/drivers/dadao_blk.c.patch`（及必要的同组件补丁/changelog/测试/本任务书）；不改 spec/contracts/QEMU/gem5/RTL/userland；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 私有树 `private_source.sh linux m24-linux-005`；不写共享源/构建树；注释遵循 `AGENTS.md` §9。

## 完成区

（待填写）

## 审阅记录

（待填写）
