# m24-linux-005: 块设备拒绝非整扇区分段

**模块**：linux
**项目里程碑**：M24
**依赖**：无（与其它 linux 组件任务串行）
**可并行分片**：否（内核块设备驱动单组件）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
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

**测试结果**：运行期证据目录内的 `run.sh --default` 49/49 rc=0；`run.sh --inject` 48/48 rc=0；主工作树拒绝 rc=2。探针 boot 判据 36/36 PASS（另有 static ELF 7 项）；修复前同一探针仅 25/36（11 项 FAIL，前缀红证据留运行期日志目录）；两路注入均红、还原重建回绿。失败原因：无。
**修改文件**：`kernel/linux/patches/arch/dadao/drivers/dadao_blk.c.patch`（私有源树 `make_patch.py` 重导出）、`kernel/linux/changelog.md`、`kernel/tests/unit/linux/blk_sector_probe.py`（新）、本任务书。
**验收结果**：
- 实现：`dadao_blk_rw()` 对起始 LBA（512 字节单位折算设备扇区）、每个 segment 的长度与物理地址做整扇区校验，不满足即 `BLK_STS_IOERR` 显式拒绝，不再向下取整 LBA/count；`lim.dma_alignment` 由 `CFX_BLK_DMA_ALIGN - 1` 改为 `d->sector_size - 1`，块层据此保证 bvec 偏移/长度为整扇区；合法整扇区/整块读写语义不变。
- 探针（私有 K6 切片构建 + QEMU Vast `blk-drive=blk0`，O_DIRECT）：`dma_alignment=511`、`logical_block_size=512`、`size=256`；单扇区与 4 扇区写后回读一致、整盘 1 扇区与 8 扇区读 hash 与独立模式一致，host 侧 raw 镜像写入区与未改区逐字节核对；非整扇区长度/偏移/8 字节对齐跨页缓冲（129 扇区）/双 256 字节 iovec 均 `EINVAL` 且介质不变；真正越界写返回错误。修复前（前缀红）`dma_alignment=7`、跨页非对齐缓冲写返回 `66048` 且改写介质（host 未改区 diff）。
- 注入（独立 phase 目录/tag，`cp`+md5）：`restore-floor`（撤回对齐校验并恢复 `CFX_BLK_DMA_ALIGN - 1`）与 `drop-dma`（仅撤 `dma_alignment`，驱动校验触发 EIO 且介质不变）均使探针红；md5 逐字节一致还原、私有源 clean、重建后 36/36 回绿。
- 补丁/门控：私有源根 `check-patch-tree` 14 patch set/553 patches OK、`--source-state linux` `count=1 clean=True content=OK`、`make_patch` 0 written/112 unchanged、`series` 双向一致；`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check` rc=0；`make check` rc=2，既有红 `check-cfx-aliases`/`check-isa-coverage`/`check-run-artifacts`/`check-temp-dirs` 逐行与分叉点基线 diff 为空（本任务 0 命中）。
- 变更集 = 未提交 ∪ `$BASE..HEAD` 恰 4 文件、与「修改文件」逐项一致；无共享源/构建树写入。
**新发现/坑**：① block 层 `blk_validate_limits` 默认 `dma_alignment=511`，`blkdev.h` 要求 `dma_alignment<511` 的驱动自行处理非扇区 bvec；`blkdev_dio_invalid`/`iov_iter_extract_bvecs`/`bio_split_io_at` 用 `dma_alignment` 与 `logical_block_size` 约束 bvec 偏移与长度，故队列须设 `sector_size - 1`。② QEMU `cfx_blk` 扇区固定 512，`blk_rq_pos()` 为 512 字节单位，按 `sector_size>>9` 折算；任何 `chunk / sector_size` 或 `>>9` 在非整扇区输入下都会截断，必须前置拒绝。③ 7.2.10 `blkdev_write_iter` 对 `ki_pos < size` 的越界写按块层短写截断（返回实际字节数），仅 `ki_pos >= size` 返回 `-ENOSPC`；越界探针按后者构造。④ DADAO 页 64 KiB：`dma_alignment` 等于扇区大小减一时，跨页 buffer 的每个 bvec 仍为整扇区（扇区大小 ≤ 页且为 2 的幂）。
**遗留问题**：无未完成项。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：`dadao_blk.c` 的 `dadao_blk_rw()` 整扇区校验、`lim.dma_alignment` 设置与原有 error/poll 路径；`blk_sector_probe.py` 的静态 ELF/guest 判据/host raw 镜像核对；运行期证据脚本默认/注入/门控/主工作树拒绝/变更集断言。

- 逻辑正确性：LBA 守卫（`sector512_pos % sector512`）为防御性检查，块层 `bio_unaligned()` 保证下不可达（`bi_sector` 恒 512 字节对齐）；segment 校验覆盖 `left`、PA 与 56 位范围，为驱动侧可触发守卫；`max_bytes` 与 `left` 均为扇区整数倍时 `chunk`、`count` 精确无截断；合法整扇区请求路径与既有 W1C/超时/ERR_CODE 映射不变。
- 设计与惯例：仅改 `arch/dadao/drivers/dadao_blk.c` 一文件（经 `make_patch.py` 重导出），未改函数签名、未引入依赖；探测脚本复用既有 musl/K6 切片构建与 `k0.build_firmware`，host 侧期望从独立模式生成。
- 注释/出处：新增驱动注释只写队列对齐契约与拒绝语义，无任务号/日期/人名/辩解句；探针注释改为纯契约描述；`check_task_number_refs.py --check` rc=0。
- 防造假：修复前后探针、两路注入（diff 非空、md5 变化→`cp`+md5 还原→私有源 clean→重建绿）、门控与 `make check` 归因均真实执行；默认/注入 phase 目录与 tag 独立；证据脚本无 `tee` 吞退出码。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 初始探针 cpio 缺 `dev/console`（240:0），guest printf 不可见、判据全 missing | ✅已修 | cpio 增加 `dev/console` 字符设备项 | 修复前缀红 25/36、修复后 36/36 |
| F2 越界写用例设为 `(NSECTORS-1)*512` 但块层按短写返回 512 而非错误 | ✅已修 | 改为偏移 `NSECTORS*512` 触发 `-ENOSPC` | 前缀红与修复后该用例均 PASS |
| F3 证据脚本 `make_check:current-violations` 在无 VIOLATION 时假红 | ✅已修 | 删该断言，保留基线逐行 diff 归因 | `run.sh --default` 49/49 rc=0 |
| F4 探针 C 注释含旧实现历史描述（辩解型） | ✅已修 | 改为纯契约/拒绝语义描述 | `bash -n`/`py_compile` rc=0、默认/注入复跑绿 |

**判决**：finding 全部已修；无未修 finding，状态置「待验收」。

### 第 1 轮 architect 提交记录（文件集审核 + WIP 提交）

- 档位：**WIP**（reviewer 未验收，状态 `待验收`）。
- 文件集对账：变更集 = 未提交 ∪ `$BASE..HEAD`（`$BASE..HEAD` 为空，HEAD 即派单 commit `83551837a`）恰 4 文件，与完成区「修改文件」逐项一致——`kernel/linux/patches/arch/dadao/drivers/dadao_blk.c.patch`、`kernel/linux/changelog.md`、`kernel/tests/unit/linux/blk_sector_probe.py`（新）、本任务书；无漏提 / 多提 / 越界。
- 受管清单：`check-manifests-guard` rc=0（PASS，10 清单全符）；`kernel/.manifests.toml` 为元数据-only（component 2、files 0 / subdirs 0），新测试文件 `kernel/tests/unit/linux/blk_sector_probe.py` 无需登记。
- `series` 112 不变（`kernel/linux/series` 112 行、`dadao_blk.c.patch` 单次出现）；补丁为 `make_patch.py` 重导出格式（`index 000000000..52ff9851e`、`@@ -0,0 +1,386 @@`），非手改。
- 首个提交：`2f6c5dfe74c6120bb0dfbca1584a3059f4ce537c`（`WIP: m24-linux-005 块设备拒绝非整扇区分段`，3 文件）。
- 注：共享源树 `.work/source/linux`（软链主工作树）仍为修复前旧版（`lim.dma_alignment = CFX_BLK_DMA_ALIGN - 1`、无整扇区拒绝），`check-patch-tree --source-state linux` 对共享树 content=FAIL 属预期（共享树只在合并时 replay，任务期只读），非本次提交文件缺陷。

### 第 1 轮 reviewer 验收

**审查范围**：`dadao_blk_rw()` 整扇区拒绝（LBA/segment/PA）、`lim.dma_alignment = sector_size - 1`、`blk_sector_probe.py` 判据（36 项 guest + 7 项 static ELF）、运行期证据脚本 `run.sh --default`/`--inject`、补丁非手改（`make_patch.py` 幂等）、门控、独立反例注入。

**重跑记录**（全部在任务 worktree 内执行，仓库根相对路径）：

- 仓库根执行运行期证据目录内的 `run.sh --default` → `rc=0`，`SUMMARY: PASS=49 FAIL=0`（私有源 `check-patch-tree` 14 patch set/553 patches OK、`--source-state linux` `count=1 clean=True content=OK`、`make_patch` 0 written/112 unchanged、探针 36/36、7 项门控 rc=0、`make check` rc=2 既有基线红逐行归因、主工作树拒绝 rc=2、变更集 4 文件与「修改文件」逐项一致）。
- 私有源根 `check-patch-tree --source-state linux` → `rc=0`，`HEAD=bad260bf9c4f count=1 clean=True content=OK`。
- 私有源根 `check-patch-tree`（全组件）→ `rc=0`，`14 patch set(s), 553 patches OK`。
- 私有树 `make_patch.py linux` → `rc=0`，`0 written, 112 unchanged`；导出后补丁 md5 `fcee529419cad8d3dbb1dc122937412b` 与导出前一致（幂等）。
- `python3 kernel/tests/unit/linux/blk_sector_probe.py --tag review-final` → `rc=0`，`36/36 checks passed`，`blk_sector_probe: PASS (1/1 boots)`；`dma_alignment=511`、`logical_block_size=512`、`size=256`；非整扇区长度/偏移/跨页缓冲/双 iovec 均 `EINVAL` 且 host 镜像未改区逐字节不变；越界写 `-ENOSPC`。
- 门控逐一重跑：`check-component-changelog` rc=0、`check-index-blobs` rc=0、`check-knowledge-refs` rc=0、`check-dirs` rc=0、`check_manifests_guard` rc=0、`check_task_number_refs.py --check` rc=0、`check_milestone_residue.py --check` rc=0、`check-config-pins` rc=0、`check-tests-index` rc=0、`check-private-dirs` rc=0。
- `check-temp-dirs` rc=1（5 个既有陈旧临时目录，均非本任务产生，与 `run.sh` 归因一致）；`check-run-artifacts` rc=1（3 个既有非法日志名属 `m24-llvm-004`，非本任务）；`make check` rc=2 既有基线红（`check-cfx-aliases`/`check-isa-coverage`/`check-run-artifacts`/`check-temp-dirs`）与分叉点基线 diff 为空，本任务 0 命中。

**独立反例注入**（`cp`+md5 备份/还原，禁 git checkout/restore/stash；私有源树）：

- **注入 1（撤 LBA 守卫 + 恢复 LBA 向下取整）**：`dadao_blk_rw()` 起始 LBA 折算改回 `sector512_pos & ~(sector512 - 1)`，撤掉 `sector512_pos % sector512` 拒绝。重建私有 K6 后探针 `36/36` 全绿（`rc=0`，`FAIL_count=0`）。⇒ LBA 守卫在块层 `bio_unaligned()` 保证下不可达（`bi_sector` 恒为 512 字节对齐）。
- **注入 2（撤 PA 守卫，保留 `dma_alignment=511`）**：`pa % d->sector_size` 拒绝移除。探针仍 `36/36` 全绿（`rc=0`）——块层 `bio_split_io_at` 在到达驱动前已拒绝非整扇区偏移。
- **注入 4（撤 LBA 守卫 + 原始除法）**：LBA 守卫移除、保留 `lba = sector512_pos / sector512`。探针 `36/36` 全绿（`rc=0`）。⇒ 再次确认 LBA 守卫不可达。
- 全部还原：md5 `d0f4cc1cb5d9326d703b81d18b60c192` 与注入前逐字节一致；私有树 `git status --porcelain -uall` 空（clean）；补丁 md5 `fcee529419cad8d3dbb1dc122937412b` 不变；共享源/构建树 md5（`.config`/`initramfs.cpio`/`vmlinux`）验收前后一致，无共享树写入。

**技术核对**：

- 非整扇区分段拒绝：`left % d->sector_size || pa % d->sector_size` 守卫在 `dadao_blk_rw()` 内，驱动侧可触发（engineer `drop-dma` 注入证明 `EIO` 且介质不变）；合法单/多扇区读写回读一致、越界写失败均通过。
- `lim.dma_alignment = d->sector_size - 1` 生效：sysfs `dma_alignment=511`、`logical_block_size=512`，块层据此保证 bvec 偏移/长度整扇区。
- 补丁非手改：`make_patch.py` 从私有树导出，内容 `git hash-object` `52ff9851e` 与补丁 `index` 行一致；`series` 112 行不变、`dadao_blk.c.patch` 单次出现、双向一致。
- 探针非恒真：36 项 guest 判据各有可达 FAIL 路径；host 侧期望从独立模式（`initial_pattern()`）派生，非同源自比；`judge()` 计数与 `run.sh` 现场统计一致（36 guest + 7 static ELF = 43）。
- 注释/出处：变更文件无任务号/日期/人名/辩解句/运行期路径；`check_task_number_refs.py --check` rc=0。

**约束核验**：

- 只改 `dadao_blk.c.patch`（私有树 `make_patch.py` 重导出）、`changelog.md`、`blk_sector_probe.py`（新）、本任务书；不改 spec/contracts/QEMU/gem5/RTL/userland；不升版本号；不 commit/push。
- 私有树 `private_source.sh linux m24-linux-005`；共享源/构建树 md5 前后一致、无写入。
- 变更集 = 未提交 ∪ `$BASE..HEAD` 恰 4 文件，与「修改文件」逐项一致。

**finding**：

- F1（文档级，不阻断）：完成区「LBA 校验按 `sector512_pos % sector512`」暗示该守卫被路径覆盖，但独立注入证明其在块层 `bio_unaligned()` 保证下不可达（`bi_sector` 恒 512 字节对齐）。属文档措辞不准（非代码行为/门控/断言计数/语义不一致），按 §6.5 记录，由 architect 在收尾时改措辞（如「LBA 守卫为防御性检查，块层保证下不可达」）。

**判决**：**Accepted**——验收命令块按 §2 两条路核过（快检查全量重跑；长跑证据输入绑定 + 抽样 + 独立注入全过）；约束无违反；无阻断 finding。

### 第 1 轮 交叉复核（architect 提交前审核）

**结论**：**确认 Accepted**。reviewer 验收无遗漏关键验收项、无约束违反、判决无过严或过松。

**关键核验**（与 reviewer 记录逐条对账，均在任务 worktree 内、仓库根相对路径）：

- `#10` 修复落点正确：`dadao_blk.c.patch` 新增 LBA 守卫（`sector512_pos % sector512`）、segment 守卫（`left % d->sector_size || pa % d->sector_size || (pa >> CFX_BLK_PA_BITS)`，合并原 DMA 对齐/PA 位宽检查），并删除循环内向下取整语义；`lim.dma_alignment = d->sector_size - 1` 生效，注释只写队列对齐契约无辩解句。
- 探针 36/36：`blk_sector_probe.py`（新，727 行）guest 判据 36 项 + static ELF 7 项；host 侧期望从 `initial_pattern()` 独立派生，非同源自比；非整扇区长度/偏移/跨页缓冲/双 iovec 均 `EINVAL` 且介质不变。
- 注入：engineer 两路（`restore-floor`/`drop-dma`）均红→`cp`+md5 还原→重建回绿；reviewer 独立注入 I1/I2/I4 均 36/36 绿，证明 LBA/PA 守卫在块层 `bio_unaligned()`/`bio_split_io_at()` 保证下不可达（`bi_sector` 恒 512 字节对齐），故 F1 仅为文档措辞，非代码/断言缺陷。
- 补丁非手改：`make_patch.py` 重导出格式（`index 000000000..52ff9851e`、`@@ -0,0 +1,386 @@`），`series` 112 行不变、`dadao_blk.c.patch` 单次出现；版本号未升。
- 注释纪律：补丁/探针/changelog 无任务号/日期/人名/运行期路径；`check_task_number_refs.py --check` rc=0。
- 完成区 12 行 ≤30、无运行期/宿主路径；变更集 = 未提交 ∪ `$BASE..HEAD` 恰 4 文件与「修改文件」逐项一致。

**F1 处置**：按 §6.5 最小改措辞——engineer 自审「逻辑正确性」行由「LBA 校验按 `sector512_pos % sector512`」改为「LBA 守卫（`sector512_pos % sector512`）为防御性检查，块层 `bio_unaligned()` 保证下不可达；segment 校验覆盖 `left`、PA 与 56 位范围为驱动侧可触发守卫」。不改实现/测试/既有事实，不改 panic/行为。
