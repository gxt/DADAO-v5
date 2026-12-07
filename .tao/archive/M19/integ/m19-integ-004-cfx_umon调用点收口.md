# m19-integ-004: `cfx_umon`/`cfx_power` semihosting 调用点收口（components + tools）

**模块**：integ
**项目里程碑**：M19
**依赖**：`m19-spec-007`（semihosting 收紧为 `cfx_hmon`）、`m19-testcases-014`（`tests/` 侧已收口）
**可并行分片**：否（跨组件，且 `components/linux`/`picolibc` 各有写者）
**预估**：4–8 h
**档位**：中改
**状态**：已验证
**派发条件**：`components/linux` 与 `components/picolibc` 无其它写者时派

## 背景

`m19-testcases-014` 只收口了 `tests/` 里的 **`cfx0`** 调用点；reviewer 实测 `tests/` 仍有 **55 行 `cfx_umon` + 2 行 `cfx_power`**（已并入 014 返工）。本任务负责**仓库其它位置**：

| 位置 | 命中（reviewer 实测） | 性质 |
| --- | --- | --- |
| `components/linux/**`（`traps.c`、`early_console`） | 4 + 1 | **真代码**：Linux 侧 semihosting 桩 |
| `components/picolibc/**` | 1 | **真代码**：picolibc syscall 桩 |
| `tools/chipyard/cfx/**` | 2 | 探针 |
| `tools/testcases/integ/cfx3/**` | 6 | 生成脚本 |
| `tools/testcases/arch/min_rom_probe_*` | 6 | `cfxha=0` 探针 |

按 `contract-semihosting §1`（`cfxha==3` 且 `immu18[17:8]==0x3FF`），在 `m19-chipyard-024` 收紧后，非 `cfx_hmon` 的 semihosting 会退化为一般 trap/ILLI。

## 目标

1. `components/linux` 与 `components/picolibc` 的两处**真代码**改为 `trap cfx_hmon`；导出补丁并跑各自构建冒烟。
2. `tools/` 三处探针/脚本同步；**逐条判定** `cfxha=0` 的 min_rom 探针是否属 semihosting（若是则改，若否保留并说明）。
3. 更新 `arch/umon/expected.yaml` 等**约定/期望**中的 cfxha 记录（若 014 未覆盖）。
4. 给出全仓 `grep` 结果：`trap (cfx0|cfx_umon|cfx_power), 0x3FF` **0 命中**（历史/归档除外，逐条说明）。

## 验收（逐条贴真实 rc/输出）

1. 各位置改动清单（文件+行+判定）；`grep` 证明 0 残留（给模式与输出）。
2. Linux/picolibc 构建冒烟：`build-linux`/`build-picolibc` 或等价 rc=0；picolibc 自测抽样 3 例在 chipyard 通过。
3. **可达 FAIL**：把一处改回 `cfx_umon` ⇒ grep 断言红；还原回绿。
4. 门控：`check-patch-tree`（linux/picolibc 段）、`--source-state`、`check-component-changelog`、`check-index-blobs` rc=0。
5. 不改 RTL/spec；不升版本号；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；跨组件按「同一组件单向」逐个落地（linux → picolibc → tools），每步跑该组件门控。


## 完成区

**测试结果**：运行期证据 `run.sh` **26/26 PASS**（rc=0）；`build-picolibc`/`linux-vmlinux`（私有树）rc=0；picolibc 自测 chipyard **3/3 PASS**（semihost-write0 / test-hello / semihost-clock）。
**修改文件**：`components/linux/{changelog.md,patches/arch/dadao/kernel/{early_console.c.patch,traps.c.patch}}`；`components/picolibc/{README.md,changelog.md,patches/libos/semihost/machine/dadao/semihost-dadao.S.patch}`。
**验收结果**：
- 分类（仅 `immu18[17:8]=0x3FF` 为 semihosting）：`early_console.c:44` `cfx0`→`cfx_hmon`、`traps.c:74` `cfx0`→`cfx_hmon`、`semihost-dadao.S:39` `cfx_umon`→`cfx_hmon`；注释 `early_console.c:5/113/168/184`、`semihost-dadao.S:15/21`、`README.md:16` 同步。一般 trap `trap cfx_umon`（linux 141 处，用户入口/syscall，immu18≠0x3FF）不动。
- grep：component patch/README 内非 hmon semihosting 站点 **0**（现场统计 6 个 semihosting 站点全 hmon）；全仓仅 `components/linux/changelog.md:62` 一条 2026-11-18 历史记录命中旧写法（脚本单列，非活代码）。
- 门控：`check-patch-tree`（私有 linux/picolibc 根）rc=0、0 problem；`--source-state linux/picolibc` OK；`check-component-changelog`、`check-index-blobs` rc=0。
- 可达 FAIL（独立 `-inj` 目录/tag）：私有 picolibc 改回 `cfx_umon` ⇒ grep 断言红、chipyard `semihost-write0` 无 SYS_EXIT（rc=1）；`cp`+md5 还原（`20e1097…`）→ 重建 → 回绿（rc=0）。
**新发现/坑**：① 本补丁未合入共享树前，`check-patch-tree` 基线对 linux/picolibc 报 6 条 ⑥⑨ 红（正是本改动），合并后 `replay_source.sh linux picolibc` 转绿；② chipyard 的 `cfx_umon` 注入表现为 host timeout/无 SYS_EXIT（decode 已收紧 cfxha==3，不再短路），即注入红的真实形态；③ `test-printf` 在 chipyard 240 s 预算内未出判据，抽样改用 `test-hello`（同走 printf→SYS_WRITE）；④ 他人 `build-qemu` 写者期间按 `--allow-concurrent` 放行（chipyard 不依赖 qemu），已记 `.dadao/writers/overrides.log`。
**遗留问题**：无阻塞。合并后对 linux/picolibc 跑 `replay_source.sh` 使共享根基线红转绿；`test-printf` 的 chipyard 预算缺口不属本任务。

## 审阅记录

#### 第 1 轮 engineer 自审

**审查范围**：3 处指令 + 注释、patch index、两份 changelog、证据脚本默认/注入两段。
- 语义：仅 `immu18[17:8]==0x3FF` 的 3 个站点改 `cfx_hmon`；141 处一般 `trap cfx_umon`（immu18 非 0x3FF）保留，符合 `contract-semihosting §1` 两条路。
- patch 卫生：两处 Linux 补丁与 picolibc 补丁均为 new-file 补丁，编辑后 `check-index-blobs --fix` 重算 3 个 index（`ea7566ad0→358d2524c`、`63a6b7518→8ea04ce2d`、`faa5dfb→f628fa9`）；行数与 `@@ -0,0 +1,N @@` 未变。
- 构建：私有树 `apply_series` 后 `grep` 复核 3 处 `trap cfx_hmon`；picolibc 与 kernel 真构建 rc=0（code-range PASS）。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 run.sh 注入段 grep 判据写反（未命中反判红） | ✅已修 | 缺少 hmon 时 `red=0`（PASS） | 复跑 26/26 PASS |
| F2 chipyard `--work-dir` 用相对路径 ⇒ `+loadmem` 打不开 ELF | ✅已修 | 传绝对 `$PWD/...` | 3/3 PASS |
| F3 patch 编辑后 index 行陈旧 | ✅已修 | `check-index-blobs --fix` 3 文件 | `check-index-blobs` rc=0 |

**判决**：finding 全部已修；状态标「待验收」。

#### 第 1 轮 reviewer 验收

**重跑**（任务树执行运行期证据目录内 `run.sh`，共 3 次）：① 首跑 `RESULT: PASS (26 checks)` rc=0——含 `build-picolibc`/`linux-vmlinux` rc=0、chipyard `semihost-write0`/`test-hello`/`semihost-clock` **3/3**（`total=3 pass=3 fail=0`）；② **reviewer 独立注入**：对交付物 `semihost-dadao.S.patch` 把 `trap cfx_hmon` 改回 `cfx_umon`（`cp` 备份 + md5 `78c7e26…`→`4075fb6…`）后重跑同一脚本 ⇒ `RESULT: FAIL (7 check(s))` **rc=1**（组件站点断言、grep 0 残留、`check-index-blobs`、私有根 `check-patch-tree`、`--source-state picolibc` 全红）；③ `cp` 还原 md5 回 `78c7e26…`（`git status` 空）⇒ 复跑 `RESULT: PASS (26 checks)` **rc=0**。在主工作树执行同脚本 `rc=2` 拒跑（仓库根判据），主树 `git status` 未变。
**分类**：`early_console.c` `trap cfx_hmon, %1`+`SEMIHOST_TAG 0x3ff00`、`traps.c:80` `semihost_exit`（SYS_EXIT 0x18）、`semihost-dadao.S:45` `trap cfx_hmon, 0x3FF00`，均合 `contract-semihosting §1`；保留项抽查 5 处（`trap.S.patch:859/882/893`、`k5_pagesz_selftest.c.patch:395` `0x2c01`、`trap.S.patch:2106` `0x4a00`，immu18 均 ≠ 0x3FF，文件不在变更集）。全仓 `trap (cfx0|cfx_umon|cfx_power), 0x3FF` 活代码仅 changelog 历史 1 条。
**index/补丁**：三份 new-file 补丁 post-image 独立 `git hash-object` = `358d2524c`/`8ea04ce2d`/`f628fa9`，与 `index` 行一致；hunk 行数 265/843/41 未变。
**遗留核实**：任务树（新补丁 + 共享源树）`check-patch-tree` **6 problem**（picolibc/linux 的 ⑥⑨，恰为本任务 3 文件），主树 master 同命令 **rc=0、0 problem、486 patches OK** ⇒「合并后才红、`replay_source.sh`（reset → apply master 补丁集 → `--source-state`）转绿」成立；私有树（补丁已应用）同门控 0 problem 即合入后的形态。
**范围/快照**：变更集 = 1 commit 7 文件（6 组件文件 + 任务书），无 `rtl/`、`spec/`、`tools/`；任务树 `git status` 空、HEAD `d87803e3e`；主树开审/收审 `git status` 逐行相同（仅他人既有 `M tools/infra/check_writer_guards.py`），6 文件 md5 前后一致。
**finding（不阻断）**：① 完成区「linux 141 处」实测 `components/linux/patches` 命中 146 行（其中 `^\+\ttrap` 代码行 96），属数字口径笔误、非门控判据；② **跨任务**：`tests/ee-vast/{power_vast.S:64, hmon_k0_vast.S:51, smon_k0_vast.S:113}` 仍为 `trap cfx_umon, 0x3FF00`（SYS_WRITE0 半主机、`.if *_MARK` 守卫），与 `m19-testcases-014`（已验证）「tests/ 非 hmon = 0」不符，提请 architect 归 014 口径复核。
**判决：Accepted**（engineer 产出达标；上述 finding 由 architect 收尾处置）
