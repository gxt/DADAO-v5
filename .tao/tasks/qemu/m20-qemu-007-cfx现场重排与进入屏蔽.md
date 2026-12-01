# m20-qemu-007: QEMU 按 ADR-0065 重排 cfx 现场寄存器与进入屏蔽

**模块**：qemu
**项目里程碑**：M20
**依赖**：`m20-spec-008`（ADR-0065 已合入）、`m20-llvm-009`（别名表已更新）
**可并行分片**：否（qemu 单写者；system/user 同引擎）
**预估**：1–2 天
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（qemu 私有树）

## 目标（按 ADR-0065 D1–D6）

1. **寄存器布局**（`target/dadao/{cpu.h,cpu.c,helper.c}`）：
   - `cg4`：rc0 prev mode / rc1 prev cfx / **rc2 prev intr mask** / **rc3 excp cause ip** / rc4 cause id / rc5 cause info；
   - `cg5`：rc0 escape mode / rc1 escape cfx / **rc2 escape intr mask** / **rc3 escape ip**；
   - monitor（umon/jmon/smon/hmon）`cg15 rc2` = async mask；`cg15 rc3` 保留读 0；
   - `cfx_hart cg15`：rc0 prev mode / rc1 prev cfx / **rc2 prev intr mask** / **rc3 async cause ip** / rc4 src frame / rc5 src pending；
   - `cfx_hart cg8`：rc0 current run mode / rc1 current cfx / **rc2 保留读 0** / rc3 hart id / rc4 cycle / rc5 insn；全 RO（写 ⇒ `CFXREG`）。
   - 所有内部按 rc 偏移取字段的地方同步改（`cfx_reg_ptr`、escape/trap/async、`cfx2rd/cfx2rc` 表、DUMP/信号帧若取这些字段）。
2. **进入即屏蔽（D1）**：同步异常、`trap`、异步进入时，硬件模型在跳向量前：
   - 保存进入前模式 monitor 的 mask 进入口记录（cg4 rc2 / cg5 rc2 / cfx_hart cg15 rc2）；
   - 把**进入后运行模式 monitor 的 `cg15 rc2`** 全置 1；
   - `escape` 用 cg5 rc2 整字恢复目标模式 monitor 的 `cg15 rc2`，返回地址取 cg5 rc3。
3. `cfx0` 无内部空间、`cfx_power cg6` 等 spec-006 已定的语义**不动**。

## 验收

1. **布局探针**（qemu-system，数值 cfx2rd/cfx2rc，不依赖 `/tests/arch` 旧签名）：逐项读写 cg4/cg5/cg15/cg8；cg8 RO、rc2 读 0、写 ⇒ `CFXREG`；monitor cg15 rc2 mask、rc3 读 0。
2. **进入屏蔽**：分别触发 sync fault、`trap`、异步（timer），读 cfx_hart cg8 rc0/rc1 与对应 monitor cg15 rc2，确认进入后为全 1、入口记录 rc2 = 进入前值；`escape` 后恢复目标模式 mask，IP 取 cg5 rc3。
3. **注入**：撤掉“进入置全 1”或把 cg5 rc3 改回 rc2 ⇒ 探针红；`cp`+md5 还原 ⇒ 绿。
4. `make check-qemu-forms`、`check-index-blobs`、私有 `check-patch-tree` qemu 段、`check-component-changelog` rc=0。
5. **不要求** `tests/arch`/`tests/inst`/Linux 全绿（测试与内核迁移是后续任务）；但 qemu 自身 unit/forms 不能红。

## 约束

- 独立 worktree（分支 `m20-qemu-007`）；不提交 git；**私有源树** `private_source.sh qemu m20-qemu-007`；共享树只读；合入后由主会话 replay/build/install。
- 不改 spec/契约/其它引擎/RTL/Linux/`tests/arch`/`tests/inst`（允许新增 qemu 自身 unit 探针）。
- 还原 `cp`+md5；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。
- 新 issue `ISS-m20-450`–`459`。

## 完成区

**测试结果**：运行期证据 `run.sh` 28 项全 PASS、0 failure：qemu 私有构建 rc=0；数值探针 162 槽全 PASS（cg4/cg5/cg15/cg8 布局、cg8 全 RO、cg15 rc3 读 0、sync/trap/async 进入后 mask 全 1、入口记录=前值、escape 恢复与返回 IP）；注入 A（撤置全 1）check rc=1，注入 B（cg5 rc2/rc3 互换）qemu rc=124/check rc=1；`cp`+md5 还原后两次回绿、私有树 `git status` 干净。
**修改文件**：`components/qemu/changelog.md`、`components/qemu/patches/target/dadao/{cpu.c,cpu.h,helper.c,translate.c}.patch`（`series` 69 不变）。
**验收结果**：`check-qemu-forms` rc=0；`check-index-blobs` rc=0（362 new-file patch(es) OK; 110 modification patch(es) skipped）；私有 `check-patch-tree` rc=0（12 集 472 补丁 OK）；`check-component-changelog` rc=0。未跑/未改 `tests/arch`、`tests/inst`、Linux（后续任务）。
**新发现/坑**：① 任务 worktree 缺 `.cache`，`private_source.sh` 先在 worktree 建 `.cache` 软链到主工作树（`.gitignore` 已忽略）；`DADAO_SOURCE_ROOT` 须用相对路径，绝对路径会让 Makefile 拼成重复路径。② bootrom 把应用交付在 hmon/hypv（非 power），探针按此建模；`cg8 rc1` 会随 async 从 3 变 15，已验证。③ async `src_pending` 还带 bit32（PMEM）且 ack 后仍在，像 bootrom 遗留 pending（不在本任务范围，已登记 `ISS-m20-450` 待定位）。
**遗留问题**：本任务范围内无；async `src_pending` bit32（PMEM）残留已登记 `ISS-m20-450`（待定位，非本任务阻断）；`tests/arch`/`tests/inst`/Linux 的旧布局迁移按要求留给后续任务。

## 审阅记录

### 第 1 轮 engineer 自审

逐行复核 `cfx_reg_ptr`/`cfx2rc` 写路径、`cfx_enter`、`dadao_async_enter`、`helper_cfx_escape`、`dadao_hart_reg_read` 与 DUMP 注释；探针用 162 槽覆盖三种进入路径和全部目标寄存器，注入两处失败路径可达。发现并处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| cg4/cg5/cg15 的 rc 映射在 `cfx_reg_ptr` 与写掩码分支只改一半会静默错位 | ✅已修 | `cfx_reg_ptr` 的 cg4 rc2/rc3、cg5 rc2/rc3 与 `cfx2rc` 特判同步互换 | 探针槽 1–3、22、35、144 全 PASS |
| monitor cg15 rc3 应「读 0」而非报 CFXREG | ✅已修 | `cfx2rd` 对 cfx0–3 cg15 rc3 返回 0；写仍走通用 CFXREG | 探针槽 0、snap*.rc3 PASS；写注入快照 cause=CFXREG |
| `cfx_hart cg8` 仅重排读面不够，任一写须 CFXREG | ✅已修 | `dadao_hart_reg_read` 改为 rc0–rc5 新布局；`dadao_hart_reg_write` 恒 false | 探针 6 次写产生 6 个 CFXREG 快照，读回值不变 |
| 进入屏蔽要置「进入后」模式 monitor，不是入口模式 | ✅已修 | `cfx_enter`/`dadao_async_enter` 在切换 mode/cfx 后用 `inner_run_mode` 取 post_mon 置全 1 | sync/trap/async 三路径 monitor mask 均全 1 |
| 旧注释仍写 cg15 rc3 / cg5 rc8-rc11 / ADR-0064 D5 | ✅已修 | cpu.h/helper.c 注释同步到 ADR-0065 D6、rc2/rc3、cg5 rc0-rc3 | 补丁重导出；gates rc=0 |

### 第 1 轮 reviewer 验收（2026-12-02 07:42）

**重跑（全部 reviewer 自己执行，不采信完成区转述）**
- 主工作树仓库根执行运行期证据目录内的 `run.sh` ⇒ `run.sh: refusing to run in the main worktree (...)`、rc=2（仓库根判据 ISS-left-019 实测生效）。
- 任务 worktree 仓库根执行运行期证据目录内的 `run.sh` 两次 ⇒ rc=0、`28` 行 PASS / `0` 行 FAIL（07:34:41、07:42:11 各 47 s）；私有构建 `build-qemu: PASS`（24/24 relink）、探针 1296 B = 162 槽、`check-probe: 0 failure(s)`（161 PASS）。
- 脚本内建注入 A（撤 post-mon 置全 1）⇒ `qemu=0 check=1`，28 条 FAIL 且全部落在目标断言（`trap monitor mask after entry all-1`、`snap1..10 monitor mask during entry all-1`、`snap2..10 cg4/cg5 rc2 prev mask`）；注入 B（cg5 rc2/rc3 互换）⇒ `qemu=124 check=1`（`terminating on signal 15 … timeout`）；两次 `cp`+md5 还原（`5c8a07ff…` 双侧相等）均回绿。
- reviewer 独立注入（engineer 未覆盖的 async 路径：`dadao_async_enter` 的 post-mon 置 `~0ULL` → `0ULL`）：重建 rc=0 ⇒ `FAIL: async monitor mask during entry all-1 (expected 0xfff…, actual 0x0)`、check rc=1；`cp`+md5 还原 ⇒ 重建 rc=0 ⇒ `check-probe: 0 failure(s)`、rc=0；私有源树 `git status` 干净。
- 门控 reviewer 直跑：`make check-qemu-forms` rc=0（PASS）、`make check-index-blobs` rc=0、`make check-component-changelog` rc=0（11 文件 × 4 = 44 项）、私有 `check_patch_tree.py` rc=0（`12 patch set(s), 472 patches OK`、0 problem、qemu 69 补丁未跳过 apply 检查）。
- 快照对账：验收前后 `git status --porcelain -uall` 逐行相同（6 个交付文件），14 个文件 `md5sum -c` 全 OK（注入已按 `cp`+md5 还原，无残留）。

**约束核验（补丁 + 私有源码 + 探针逐项对读）**
- 布局：cg4 rc2=prev_intr_mask / rc3=cause_ip；cg5 rc2=escape_intr_mask / rc3=escape_ip（`cfx_reg_ptr` 与 `cfx2rc` 掩码分支同步互换、复位序同步）；monitor `cg15 rc2`=mask、rc3 读 0 / 写落通用 CFXREG；cfx_hart `cg15 rc2`=prev_intr_mask、rc3=async cause ip；cg8 rc0 mode / rc1 cfx / rc2 读 0 / rc3 id / rc4 cycle / rc5 insn，`dadao_hart_reg_write` 恒 false ⇒ 6 次写产生 6 个 CFXREG 快照且读回不变。
- 进入屏蔽：`cfx_enter`（sync fault 与 `trap` 共用，`helper_cfx_trap` 调同一函数，无第二条同步入径）与 `dadao_async_enter` 均为「先存进入前 mask → 切 mode/cfx → 置进入后模式 monitor `cg15 rc2` 全 1 → 跳向量」；`escape` 由 `cg5 rc2` 整字写目标 mode monitor、PC 取 `cg5 rc3`；**未漏 `trap`**（trap 快照 128–143，注入 A 下该断言转红）。
- 范围：仅 4 补丁 + changelog + 任务书；`series` 69 不变（md5 `508c169a…`）；无 `tests/arch`/`tests/inst`/Linux/spec/契约；主工作树 `git status` 干净（未写共享树）；安装根 qemu 二进制 mtime 早于任务（未 install）；私有源树 origin 指向 `private_source.sh` 建的镜像、状态干净。
- 证据脚本审核：每条断言有可达 FAIL 路径（锚点缺失 / 源树未变 / 重建失败 / 探针红 / 门控非 0），无恒真、无两支同果、无同源自比强断言。

**新发现**：①`.cache` 软链、②bootrom 交付于 hmon/hypv（探针按此建模，`cg8 rc1` 3→15 已断言）已如实记录且不影响本任务语义；③async `src_pending` bit32（PMEM）ack 后残留已记录、未开 issue —— 不影响本任务断言（该源被进入后全 1 mask 封住），建议 architect 决定是否用预留号 `ISS-m20-450` 登记。

**非阻断 finding**：完成区「`check-index-blobs` rc=0（49 new OK）」的 `49` 与门控真实输出不符——实跑输出为 `362 new-file patch(es) OK; 110 modification patch(es) skipped`（49 只是 qemu 单组件 new-file 补丁数）；rc 与其余计数均属实，按文档级小错记录，由 architect 收尾改。

**判决：Accepted** —— 28 项证据与 4 项门控在 reviewer 自己的重跑下全绿、三路注入均红、`cp`+md5 还原回绿、快照对账一致、范围无越界。
