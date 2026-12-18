# m24-qemu-004: 修复 64 KiB 地址缓存掩盖 8 KiB 小页

**模块**：qemu
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（QEMU 地址转换/页映射单组件）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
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

**测试结果**：`sim/tests/unit/qemu/check_gpf_fragment.py` 修复后 2/2 PASS（data：已映射小页填充后访问同页缺失 8 KiB 小页 ⇒ `PTWFAULT`+`MISSDGPF`；fetch：同页缺失小页取指 ⇒ `MISSIGPF`）；旧 64 KiB 整页填充行为（修复前/注入）对应探针红：data 退出码 0x43、fetch 退出码 0x66（被整页缓存吞掉的调用/取指）。回归：PTW/TLB carrier 36/36 checks rc=0（含全存在 GPF 与超页）、tiny 指令冒烟 `ld.o_rrii_ra` 1/1 镜像 rc=0。运行期证据目录内的 `run.sh` 默认 25/25 PASS、`--inject` 13/13 PASS，主工作树反射 rc=2。
**修改文件**：`sim/qemu/patches/target/dadao/helper.c.patch`、`sim/qemu/changelog.md`、新增 `sim/tests/unit/qemu/check_gpf_fragment.py`、本任务书。
**验收结果**：私有源根 `check-patch-tree` rc=0（14 patch set(s), 551 patches OK，非跳过应用校验）；`--source-state qemu` OK（`HEAD=726ae15a0fd9 count=1 clean=True expected=1 content=OK`）；`make_patch.py` 私有树复导出 0 written、patch md5 不变；`check_component_changelog`/`check_index_blobs`/`check_qemu_forms`/`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check` 均 rc=0。`make check` 等价主体 `_locked-check` rc=2 停在 `check-patch-tree`：22 problem = 20 条 chipyard（⑥/⑨ 各 10 文件，分叉基线既有红）+ 2 条 qemu `helper.c`（⑥/⑨，共享树未 replay，合并后 `replay_source.sh` 消除）；正式 `make check` 被并发会话持有的 gate.lock 阻塞未等待。
**新发现/坑**：① QEMU softmmu 每条 TLB 条目按 `TARGET_PAGE_SIZE`（64 KiB）填充，而 DADAO 普通页 GPF 存在位按 8 KiB 判定；给 `tlb_set_page` 传 `size < TARGET_PAGE_SIZE` 会标 `TLB_INVALID_MASK` 令每次访问重经 `tlb_fill`（ARM 子页同机制），且 `get_page_addr_code_hostp` 对子页返回 -1 使取指逐条翻译；GPF 全 1 或超页（SPF 64 MiB 粗于页粒度）保持 64 KiB 填充。② 私有源树 `make_patch` 的 E1 要求 base+1：改源后需 amend 保持 1 个 commit；任务 worktree 缺本地 mirror 软链时 `private_source.sh` 报缺 mirror。
**遗留问题**：共享源树 `replay_source.sh qemu`、重建与 `install-host` 由主会话合并后执行；无其它未完成项（chipyard 20 条为分叉基线既有红，非本任务引入）。

## 审阅记录

### 第 1 轮 engineer 自审

- 逻辑/边界：规格依据 `DADAO-12「普通页的地址转换」「一级页表条目格式」`（普通页 64 KiB、GPF 8 KiB 片段、SPF 64 MiB 片段）；根因 `tlb_set_page(..., TARGET_PAGE_SIZE)` 整页缓存命中掩盖同页缺失片段。修复仅普通页 `frags != 0xFF` 时传 8 KiB 子页填充，全存在 GPF/超页/其它映射保持 64 KiB；命中/探测/步进三路一致计算 `fill_size`；8 字节对齐访问不跨 8 KiB 边界，逐访问片段检查与 guest TLB 语义一致，A/D 与权限检查仍走原路径。
- 设计/风格：复用量化 QEMU subpage 机制（`tlb_set_page` size < `TARGET_PAGE_SIZE`），不改 `TARGET_PAGE_BITS`/guest TLB 结构；注释只留契约指针与非显然约束，无任务号/日期/辩解；补丁由私有源树 `make_patch` 重导出，`series` 72 不变。
- 防造假：探针期望独立取自 spec（`PTWFAULT` + `cg8 rc4` 细节位）；修复前/注入红→`cp`+md5 还原重建绿；注入独立 phase 目录且未用 git 还原命令；变更集=未提交 ∪ `$BASE..HEAD` 仅声明文件；证据脚本主工作树拒绝 rc=2。
- 判决：无未修 finding，状态改「待验收」。

### 第 1 轮 architect 提交与文件集审核

- 档位：`WIP:`（reviewer 未验收，任务 `待验收`）
- 提交：`WIP: m24-qemu-004 修复 64 KiB 地址缓存掩盖 8 KiB 小页` → `64d5fc1c34e753006604932995a418e4e3b651d3`
- 文件集对账：`git status -uall` 4 项 == 完成区「修改文件」3 文件（`helper.c.patch`、`changelog.md`、新增 `check_gpf_fragment.py`）+ 本任务书；逐路径显式 staging（禁 `-A`），无多提/漏提/越界；`sim/qemu/series` 未改动（72 不变）。
- 受管目录：`sim/` 带 `.manifests.toml` 但 metadata-only（仅 `[[component]]`，无 `files`/`subdirs`，不做文件双向校验）；`.tao/` 只校验直接子项 + `knowledge` 子树（`tasks/` 非递归）；本次 4 文件均无需清单登记；`check_manifests_guard.py --root <worktree>` PASS rc=0。
- 变更集：未提交 ∪ `$BASE..HEAD` = 上述 4 文件（`$BASE` = `217ae5d56`，任务分支基于 master）；提交落在本任务分支 `m24-qemu-004`，未 merge master、未 push。

### 第 1 轮 reviewer 验收

- **证据重跑**：仓库根执行运行期证据目录内的 `run.sh --default`，真实输出 `25/25 PASS`、`run.sh: PASS (default)`，`REVIEWER_DEFAULT_EXIT=0`；同脚本 `--inject` 输出 data `0x43`、fetch `0x66`，还原重建后 `2/2 passed`、`REVIEWER_INJECT_EXIT=0`；主工作树执行 `--default` 反射 `rc=2`。
- **输入绑定**：私有源根 `check-patch-tree` 实测 `14 patch set(s), 551 patches OK`，qemu 非跳过；`--source-state qemu` 为 `HEAD=726ae15a0fd9 count=1 clean=True expected=1 content=OK`，`make_patch.py` `0 written` 且补丁 md5 `a86ed6d10ba87b5441313ef3331e7a51` 未变。
- **独立注入**：我独立把私有源 TLB 命中分支改为固定 `TARGET_PAGE_SIZE`，未复用 engineer 注入步骤；运行默认证据脚本实测 `FAIL fetch ... guest exit 0x66`、`run.sh: FAIL (6 check(s))`，`REVIEWER_INDEPENDENT_INJECT_EXIT=1`；`cp` 还原后源 md5 `84baa9f7d662cf67bea0f29735948a7a` 相等、源 diff 空，重跑 `run.sh: PASS (default)`，退出码 0。
- **抽样与回归**：自选 `arch-ptw-017`（超页 SPF 缺失）与 `arch-ptw-018`（普通页 GPF 缺失）均 `1/1 checks passed`、退出码 0；默认 PTW/TLB carrier `36/36 checks passed`，tiny 指令 smoke `1/1 镜像通过`，GPF 探针 `2/2 passed`。
- **静态/变更集**：`check_task_number_refs --check`、`check_milestone_residue --check`、`check_knowledge_refs`、`check_dirs`、`check_manifests_guard`、`check_component_changelog`、`check_index_blobs`、`check-qemu-forms` 均 rc=0；`git diff --check` rc=0；未提交 ∪ `$BASE..HEAD` 仅 4 个声明文件，`series` 72 行且未改。完成区提交号 `64d5fc1c34e753006604932995a418e4e3b651d3` 存在；当前 HEAD `928ddbf77ef4bde257fe5d95dfcf41237ef426c1` 是审核记录追加。
- **L1 红归因**：`make _locked-check` 实测 rc=2，`check-patch-tree: 22 problem(s)`，其中 chipyard 20 条而 `git diff $BASE..HEAD -- hdl/chipyard` 空；qemu 2 条 `helper.c` 是共享源尚未 replay（共享源仍固定 `TARGET_PAGE_SIZE`），按任务约束留待合并后 replay。gate.lock 非阻塞探测 rc=1，未等待或改写共享安装根。
- **语义/约束**：DADAO-12「普通页的地址转换」「一级页表条目格式」「二级页表条目格式」的 GPF 片段/异常细节位已核；`dadao_tlb_fill_size()` 对部分 GPF 返回 8 KiB、全 GPF/超页返回 64 KiB，QEMU `cputlb.c` 对子页置 `TLB_INVALID_MASK`，数据/取指实际探针覆盖。未改 spec/contracts/其它组件，无提交/push；无阻断 finding。
- **非阻断 finding**：新增探针的 `HANDLER2_OFF`、`PTE_G` 未使用，建议 architect 收尾清理；不影响行为、断言或门控。合并后仍须 replay qemu、重建并 `install-host`，再复跑 L1。
- **判决**：Accepted（任务范围，待架构师终审；既有 L1 红与上项合并后动作按上文留痕）。

### 第 1 轮 architect 交叉复核（/complete 步骤 2.5）

- **复核判决**：确认 Accepted。reviewer 验收未遗漏关键验收项、未违反约束、判决无过严/过松。
- **关键核验**：修复逻辑三路一致——`dadao_tlb_fill_size()` 普通页 `frags != 0xFF` 传 8 KiB 子页、全 GPF（`0xFF`）/超页（`size_log2==29`）传 `TARGET_PAGE_SIZE`；TLB 命中（`e->frags`）、PTW 探针（`leaf_pte>>FRAG_SHIFT`）、TLB 插入（`e->frags`）三处 `fill_size` 同源同口径；`tlb_set_page` 最终以 `fill_size` 落条目。`series` 72 不变、`git diff --check` rc=0。
- **文件集对账**：`git diff master...HEAD` 4 文件（`helper.c.patch`/`changelog.md`/新增 `check_gpf_fragment.py`/本任务书）== 完成区「修改文件」声明；未提交仅本任务书 1 项；无多提/漏提/越界。
- **规范核对**：完成区 5 行 ≤30；任务书无运行期/宿主绝对路径；补丁注释无任务号/日期/辩解句（`changelog.md` 任务号属 §9 豁免的审计链）；`dadao_tlb_fill_size` 与三处调用注释仅留契约指针与非显然子页约束。
- **非阻断 finding 处置**：`HANDLER2_OFF`、`PTE_G` 未使用，另发现 `PTE_SP` 亦未使用（reviewer 未点名）。均为测试脚本内死常量，不影响行为/断言/门控，记为后续清理项（非阻断），不在本任务改实现/测试代码。
- **遗留（主会话合并后）**：`replay_source.sh qemu` → 重建 → `install-host` → 复跑 L1；chipyard 20 条为分叉基线既有红。
