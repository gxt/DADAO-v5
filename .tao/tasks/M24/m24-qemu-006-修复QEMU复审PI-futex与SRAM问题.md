# m24-qemu-006: 修复 QEMU 复审 PI futex 与 SRAM 问题

**模块**：qemu
**项目里程碑**：M24
**依赖**：无（基于已合入 `m24-qemu-005` 的共享补丁集；同组件串行）
**可并行分片**：否（同一 `qemu` 补丁集单写者）
**预估**：2–4 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

2026-12-19 第二轮复审发现 QEMU 遗留：

1. **[高] 用户态 PI futex 丢唤醒、线程永久挂死（#46 修复引入，实测）**：`sim/qemu/patches/linux-user/syscall.c.patch:192-200,218`。1 个等待者正常；2/3 个等待者时只有 1 个拿锁，其余 15s 内未醒（O0/O1/O2 一致）。原因：解锁清锁字只唤醒一个；被唤醒者拿锁后锁字无等待者标记，随后用户态直接解锁不再唤醒别人。建议凡在内核里等待过的线程拿锁时都置 `FUTEX_WAITERS`；现有 `check_pi_futex.py` 27 项只测 1 个等待者，须补 ≥2 等待者并走 `pthread_mutex_unlock` 的用例。**注意**：不模拟优先级继承是已接受限制，本项不是该限制。
2. **[中] QEMU 上 SRAM 越界访问仍可能不报异常（#22 未修，实测）**：cfx15 SRAM 为 8 KiB；先访问 +0 再访问 +0x2000 读写都无异常；不预访问 +0 时相同越界访问不会正常继续。原因：`space_start` 低 16 位为 0 只约束起始地址未约束大小，SRAM 仍按 64 KiB 整页映射。建议 SRAM/ROM 小于一页时按真实大小（8 KiB）填充，可复用 #6 的机制（`helper.c.patch:1184`）。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh qemu m24-qemu-006` 私有源/构建（不写共享源/构建/安装根），先写失败复现（2/3 等待者 PI futex；8 KiB SRAM 先热后越界与冷越界）确认现状红。
2. 修复两缺陷：PI futex 等待者唤醒链（保留不模拟优先级继承的既有声明）；SRAM/ROM 小页精细映射（与 #6 机制一致，不漏异常、不破坏正常超页映射）。用 `make_patch.py` 重导出补丁（禁手改 `.patch`），更新 `sim/qemu/changelog.md`。
3. 补强 `sim/tests/unit/qemu/check_pi_futex.py`（≥2 等待者 + `pthread_mutex_unlock` 路径）与新增/扩展 SRAM 越界探针（可达 FAIL），先红后绿；至少 2 路注入（撤等待者标记/退回 64KiB 映射等）→红→`cp`+md5 还原重建回绿。
4. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；门控 `check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`check-qemu-forms`/`make check`（基线红逐行归因）。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释 §9；不干扰 longrace/其它任务；勿用裸 flock 包 make。

## 验收标准

1. 2/3 等待者 PI futex 全部能顺序拿锁释放不挂死；8 KiB SRAM 热/冷越界均按规范报异常；既有 QEMU 回归（ptw/ret/sigframe/pi 等）不回归。
2. 补丁非手改导出、`series` 不变、版本未升；新增/增强测试非恒真、注入红→还原回绿；证据脚本与门控合规。

## 约束

- 允许改：`sim/qemu/patches/**`（私有树导出）、`sim/qemu/changelog.md`、`sim/tests/unit/qemu/**`、本任务书；不改 spec/contracts/其它组件；不升版本号；不 commit/push；不写共享源/构建/安装根。5 个 QEMU 回归脚本的门控接线由独立任务处理，本任务不改 Makefile/门控清单。

## 完成区

**测试结果**：修复后：`check_pi_futex.py` 43/43 PASS（`SUMMARY checks=43 fails=0`、`order=True`；2/3 等待者 pthread PI 互斥锁全部顺序拿锁释放，私有/共享模式均绿）；`check_sram_oob.py` 5/5 PASS（cold/warm ld/st 均 `CFXMEM`，inrange 全可访问）。修复前基线红：`check_pi_futex` 2/3 等待者各只 1 人获锁（fails=2）；`check_sram_oob` warm_ld/warm_st 退出 0x41（未报异常），cold/inrange 绿。既有回归全绿：ptw_oob 2/2、gpf_fragment 2/2、ret_precise 3/3、sigframe_ra、user_mode_smoke 94/94、ptw/tlb carrier、check_qemu_trans 263/263、Tiny 指令冒烟 1/1。运行期证据目录内的 `run.sh` 默认 52/52 PASS、`--inject` 22/22 PASS（2 路注入：撤等待者标记 / SRAM 退回 64 KiB 填充，`cp`+md5 还原重建回绿），主工作树拒绝 rc=2。
**修改文件**：`sim/qemu/patches/linux-user/syscall.c.patch`、`sim/qemu/patches/target/dadao/helper.c.patch`（均由私有源树 `make_patch.py` 重导出，`series` 72 不变）、`sim/qemu/changelog.md`、`sim/tests/unit/qemu/check_pi_futex.py`、新增 `sim/tests/unit/qemu/check_sram_oob.py`、本任务书。
**验收结果**：私有源根 `check-patch-tree` rc=0（14 patch set(s), 553 patches OK）、`--source-state qemu` E1 OK；`make_patch.py` 0 written、两补丁 md5 不变；`check_component_changelog`/`check_index_blobs`/`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check-qemu-forms` 均 rc=0；`make check`（`DADAO_SOURCE_ROOT` 指向私有源根）rc=0。未设该变量时共享源树尚未 replay 本任务补丁，`check-patch-tree` 报 4 条 ⑥/⑨（合并后 replay 消除，非基线红）。
**新发现/坑**：① musl PI mutex 解锁在锁字无 `FUTEX_WAITERS` 时走用户态快路径、不调 `FUTEX_UNLOCK_PI`，故内核等待过的线程重新拿锁必须置 `FUTEX_WAITERS` 才能串起后续等待者；② `tlb_set_page` 传小于 `TARGET_PAGE_SIZE` 的 8 KiB 填充可令每次访问重经 `tlb_fill`，与 GPF 小页机制一致的修法同样适用于 8 KiB SRAM/BootROM；③ `make_patch` 的 E1 要求 base+1 提交，改源后需 amend；④ 已结束任务的陈旧临时目录会使 `check-temp-dirs` 红（按活动 worktree 排除后清理）。
**遗留问题**：共享源树 `replay_source.sh qemu`、重建与 `install-host` 由主会话合并后执行；无其它未完成项。

## 审阅记录

### 第 1 轮 engineer 自审

- **逻辑/边界**：PI futex 只在进入内核等待路径的线程上置 `waited`，拿锁（tid==0 / OWNER_DIED 两分支）保留/置 `FUTEX_WAITERS`，解锁清字并 `FUTEX_WAKE` 1；竞争下被唤醒者即使 CAS 失败重试仍带等待者位，用户态解锁必走 `FUTEX_UNLOCK_PI`，2/3 等待者链式唤醒成立；不模拟优先级继承的既有声明不变。SRAM/ROM `fill_size` 仅对小于 64 KiB 的 profile 区域取真实 8 KiB，64 KiB SRAM/超页/普通页保持 64 KiB；probe 路径与区间检查不变。
- **设计/注释**：复用 QEMU 子页 `TLB_INVALID_MASK` 机制（同 `dadao_tlb_fill_size`），不新增全局状态；补丁注释只留契约指针/不变量/踩坑事实，无任务号/日期/辩解句；`changelog` 审计链按体例保留任务号。
- **findings**：

  | finding | 处置 | 改了什么 | 复验证据 |
  |---|---|---|---|
  | inrange 异常处理 handler 落到自身会超时而非显式失败 | ✅已修 | `check_sram_oob.py` 新增 `handler_fail()`（异常即退出 0x7F） | 最终默认/注入复跑 5/5、红绿可达 |
  | 探针等待 `WAITERS` 位依赖 musl 锁字布局但无说明 | ✅已修 | `check_pi_futex.py` 注释 `_m_lock = __u.__vi[1]` | 私有/共享模式均 43/43 PASS |
  | `make check` 共享源根报 4 条 ⑥/⑨（任务补丁未 replay） | ✅已确认（非缺陷） | 证据脚本改用私有源根变量执行 `make check` | `make check` rc=0；`--source-state qemu` E1 OK |
- **防造假**：探针期望来自 spec/futex(2)；修复前基线已实测红；注入用独立 phase 目录与独立私有源根，`cp`+md5 还原、无 git 还原命令；变更集=未提交 ∪ `$BASE..HEAD` 仅声明 6 文件；无共享源/构建/安装根写入。
- **判决**：无未修 finding；状态改「待验收」。

### architect 提交 + 文件集审核（第 1 轮，状态 `待验收` ⇒ WIP 档）

- **档位**：WIP（reviewer 尚未验收）。
- **文件集对账**：显式 staging 6 文件 = 完成区「修改文件」声明，无漏提/多提/越界；变更集 = 未提交 ∪ `$BASE..HEAD`（`$BASE=9029972a1`，与 `HEAD` 同，全部为未提交改动）仅这 6 文件。series 72 不变（`git diff $BASE -- sim/qemu/series` 空）。无 spec/contracts/版本号/其它组件改动。
- **语义核对**：PI futex `do_futex_pi` 新增 `waited`，等待路径置真、拿锁两分支（tid==0 / OWNER_DIED）`waited ? PI_FUTEX_WAITERS : 0`，不引入优先级继承、保留既有声明；SRAM/BootROM `dadao_small_region_fill_size()` 仅 `size < TARGET_PAGE_SIZE` 时按真实 8 KiB 填，64 KiB SRAM/超页保持整页。
- **门控/规约**：`check_manifests_guard.py` PASS（清单 10、文件 82、双向一致）；代码/测试/补丁注释无任务号、无辩解句；任务书无运行期/宿主路径；新增 `check_sram_oob.py` 非恒真（5 例、FAIL 可达、`handler_fail` 0x7F）。
- **提交**：① engineer 文件 `370dec5253ef82b6c6c990994849a9e958d81962`（5 文件，351+/15-，新建 check_sram_oob.py）；② 本记录追加后另提交。
- **finding 处置**：无新增 finding；备注（非阻塞）——`dadao_small_region_fill_size` 注释里 `(8 KiB)` 括注位置易被读作 `TARGET_PAGE_SIZE` 的值（实为 64 KiB），语义正确但措辞略歧义，交 reviewer 定夺是否顺改。

### 第 1 轮 reviewer 验收

- **重跑记录**（仓库根执行；完整输出留运行期日志目录）：
  - 运行期证据目录内的 `run.sh`（默认段）→ rc=0，`PASS` 52/52（含主工作树拒绝 rc=2、change set 6 文件、两补丁 `make_patch.py` 重导出 0 written/md5 不变、私有源 `check-patch-tree` 14 set 553 patches OK、`--source-state qemu` E1 content=OK）；`run.sh --inject` → rc=0，`PASS` 22/22。
  - 共享源（未设 `DADAO_SOURCE_ROOT`）`check_patch_tree.py` → rc=1，恰 4 problem：⑨×2（`linux-user/syscall.c`、`target/dadao/helper.c`）+⑥×2，逐行归因「共享源未 replay 本任务补丁」；未见并发红。
  - 快门控：`check_component_changelog`/`check_index_blobs`/`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check` 各 rc=0；`make check-qemu-forms` rc=0；`make check`（`DADAO_SOURCE_ROOT` 指私有源根）rc=0。
  - 私有构建探针：`check_pi_futex.py` 私有模式 43/43（`order=True`）、`--mode shared` 43/43；`check_sram_oob.py` 5/5（cold/warm ld/st + inrange）；Tiny 8 KiB ROM `ld.o_rrii_ra` 1/1；回归 ptw_oob 2/2、gpf_fragment 2/2、ret_precise 3/3、sigframe_ra PASS、user_mode_smoke 94/94、ptw/tlb carrier 38/38、check_qemu_trans 263/263（orphan 0）全绿。
- **独立注入**（`cp` 备份 + md5 对账，禁 git 还原；两路均不沿用 engineer 注入）：
  - A：仅删 `do_futex_pi` `tid==0` 拿锁分支的 `(waited ? PI_FUTEX_WAITERS : 0)`（engineer 为 `waited = false`）→ 重建后 `check_pi_futex.py` rc=1、`pi_mtx.w2/w3.all-acquired want=2/3 got=1`、`SUMMARY checks=43 fails=2`；还原 md5 `7255320f6ce0d676575b6a4498e2ba07` 相等、重建回绿 rc=0。
  - B：`dadao_small_region_fill_size` 阈值 `size < TARGET_PAGE_SIZE` 改 `size < TARGET_PAGE_SIZE/8`（engineer 为调用点改整页）→ 重建后 `check_sram_oob.py` rc=1、`[FAIL] warm_ld/warm_st: guest exit 0x41`、`cold_*`/`inrange_rw` 仍 PASS；还原 md5 `818325d39ab8b4e133960e3a711434df` 相等、重建回绿 rc=0；源树 `git diff --name-only` 归 0。（另试阈值 /2（32 KiB）对 8 KiB 仍为真、未变红，非有效反例，已还原。）
- **约束核验**：变更集=未提交 ∪ `$BASE..HEAD` 仅 6 文件且=完成区「修改文件」；`series` 72 不变（diff 空），`.manifests.toml`/`sdd/spec`/`sdd/contracts` 无改动、无版本号升级；两补丁 hunk 计数独立复核 17+1 零不符、base/补丁 blob hash 与 index 一致、`make_patch.py` 重导出 0 written；新增/改动注释无任务号/日期/辩解句，`changelog` 审计链按体例；任务书无运行期/宿主路径；`check_manifests_guard` PASS。
- **技术核对**：PI 仅补等待者唤醒链（拿锁两分支置 `FUTEX_WAITERS`），未引入优先级继承、保留已声明限制；SRAM/BootROM 仅 `size < TARGET_PAGE_SIZE` 走真实大小填充，64 KiB SRAM/Vast ROM/RAM 保持整页，复用既有子页重入机制；完成区基线红声称与注入红一致（PI got=1、SRAM warm 0x41）。
- **finding**：①（非阻断，文档措辞）`dadao_small_region_fill_size` 注释「smaller than TARGET_PAGE_SIZE (8 KiB)」括注位置易读成 `TARGET_PAGE_SIZE=8 KiB`（实为 64 KiB），`changelog` 摘要同句同歧义；建议收尾最小改为「smaller than TARGET_PAGE_SIZE (64 KiB) … at its real size (8 KiB for core SRAM/BootROM)」；按 §6.5 记 finding、不阻断。
- **判决**：**Accepted**。

### 交叉复核 + 提交（/complete 步骤 2.5）

- **判决**：**Accepted**（复核确认，无阻断问题）。
- **关键核验**：变更集 `$BASE(9029972a1)..HEAD` + 未提交 = 6 文件，与完成区「修改文件」逐项一致；`series` 72 不变（`git diff $BASE -- sim/qemu/series` 空）；无 `sdd/spec`/`sdd/contracts`/`.manifests.toml`/版本号改动。PI futex 仅补等待者唤醒链（`waited` 标志 + 拿锁两分支置 `FUTEX_WAITERS`），未引入优先级继承；SRAM/BootROM 仅 `size < TARGET_PAGE_SIZE`（64 KiB）按真实 8 KiB 填子页，复用既有重入机制。补丁/测试/注释无任务号、无辩解句。提交号 `d1e018579`、`370dec525` 均真实存在（`git cat-file -t` = commit）。
- **finding 处置**：①文档歧义——`sim/qemu/changelog.md` 摘要已最小修正为「小于 `TARGET_PAGE_SIZE`（64 KiB）时按真实大小（核心 SRAM/BootROM 8 KiB）填…」，不改语义/既有事实；补丁 `helper.c.patch` 内同句注释属代码补丁，**未手改 `.patch`**（不阻断合并），登记为非阻断观察，留待后续无私有源重建时随补丁重导出顺改。
- **提交**：显式 staging `sim/qemu/changelog.md` + 本任务书（reviewer 第 1 轮验收记录 + 本交叉复核记录），提交到分支 `m24-qemu-006`；未 push、未合并 master、未删 worktree。
