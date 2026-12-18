# m24-qemu-002: 修复 GCC 14 构建缺 CONFIG_DEVICES 包含

**模块**：qemu
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（QEMU 补丁单组件）
**预估**：30 min
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #67（中，构建失败）：`sim/qemu/patches/target/dadao/helper.c.patch:55-57` 包含 `common-semi.h` 的条件是 `CONFIG_ARM_COMPATIBLE_SEMIHOSTING`，但文件没有先包含定义它的 `CONFIG_DEVICES`，`do_common_semihosting` 因此没有声明。GCC 14 默认按错误处理 `-Wimplicit-function-declaration`；当前主控机 GCC 13 需用 `-Werror=implicit-function-declaration` 模拟该错误。修复：在系统模式部分加 `#include CONFIG_DEVICES`（确认 `CONFIG_USER_ONLY` 条件和头文件包含顺序；`common-semi.h` 的条件与 `collect` 一致）。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh qemu m24-qemu-002` 建私有源树，在私有树 `target/dadao/helper.c` 补缺失的配置头包含（按 QEMU 上游惯例，系统模式部分，勿破坏 user-only 构建）；用 `sdd/flow/make_patch.py` 重导出 `sim/qemu/patches/target/dadao/helper.c.patch`（禁手改；`series` 不变）。按需更新 `sim/qemu/changelog.md`（只写事实）。
2. 构建与编译验证：在私有构建树用现有 QEMU configure 参数编译（至少 `helper.c` 目标；最好 `make` 全量 QEMU 目标 `dadao-softmmu,dadao-linux-user`），普通编译 rc=0；另以 `-Werror=implicit-function-declaration` 触发原错误：修复前私有源应 FAIL（先保存失败日志），修复后应 PASS。也可检查是否存在可用的 GCC 14；若没有，记录真实编译器版本与模拟参数。
3. 最小冒烟：用私有构建产物 `qemu-system-dadao` / `qemu-dadao` 跑一个现有 smoke（如 `run_user` 里的简单程序或现有 `check-inst-asm` 单例），确认补丁不改变运行行为。
4. 可达 FAIL 注入：在私有源撤掉新增的 `#include CONFIG_DEVICES`，用 `-Werror=implicit-function-declaration` 重编对应目标应失败；`cp`+md5 还原后回绿（独立 phase 目录，禁 `git checkout/restore/stash`）。
5. 组件门控：`check-patch-tree`（私有源根）0 problem、`series` 与补丁一致、`check-component-changelog`、`check-index-blobs`、`check-qemu-forms` 等可执行项。

## 验收标准

1. 私有源树补丁经 `make_patch` 导出、非手改；`check-patch-tree`（私有源根）0 problem、`series` 不变、E1 干净/base+1。
2. 修复前（缺包含 + `-Werror=implicit-function-declaration`）编译失败日志与修复后编译 rc=0 日志均留档；私有 QEMU 目标构建成功并最小冒烟 PASS。
3. 注入红→还原→回绿证据完整、md5 对账；无共享源/构建树写入。
4. 门控 rc=0：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）。证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅含声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `sim/qemu/patches/target/dadao/helper.c.patch`（`make_patch` 导出）、`sim/qemu/changelog.md`（如需）、本任务书；不改 spec/contracts/LLVM/gem5/内核/RTL/userland；不升版本号。
- 不写共享源树/构建树；不 commit/push；临时目录按 `AGENTS.md` §8；注释遵循 `AGENTS.md` §9。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` **35/35 PASS**（rc=0，默认+注入）；主工作树执行同一脚本 rc=2。宿主机 GCC 13.3.0（无 GCC 14），用 `-Werror=implicit-function-declaration` 模拟：修复前缺 `#include CONFIG_DEVICES` 时 `do_common_semihosting` implicit declaration（helper.c:311）编译失败（rc=2）；修复后 `dadao-softmmu,dadao-linux-user` 全量构建 rc=0，两个目标的 `helper.c` 均编译通过。系统冒烟 `run_inst_tiny` 单例 `ld.o_rrii_ra` PASS（1/1 镜像、28 检查点/224 B）；用户态 `qemu-dadao` 跑既有静态 ELF rc=0 且输出与应用基线逐字节相同。
**注入反例**：独立 phase 目录撤掉新增加的行 → `-Werror=...` 重编失败（rc=2，日志含 `implicit declaration of function` + `do_common_semihosting`）；`cp`+md5 还原（原/新 md5 相同）后源树 diff 空、重建 rc=0。补丁由私有源树 `make_patch` 重导出（1 written 后复导出 0 written，`series` 72 不变），私有源根 `check-patch-tree` 0 problem、E1 `BASE+1` 干净。
**修改文件**：`sim/qemu/patches/target/dadao/helper.c.patch`、`sim/qemu/changelog.md`、本任务书。
**验收结果**：`run.sh: PASS`（35/35）；`check-patch-tree: 14 patch set(s), 550 patches OK`；`source-state qemu: OK HEAD=bfc61dd44f3c count=1 clean=True`；`build-qemu: PASS`；`run_asm_suite: 1/1 镜像通过`；门控 `check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check-index-blobs`/`check-component-changelog`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check-qemu-forms` 均 rc=0。`make check` rc=2 停在 `check-patch-tree`：23 problem = 20 条 chipyard（assertion ⑥/⑨ 各 10 文件，逐行同分叉基线，patch 不在本任务变更集）+ 2 条 qemu（`helper.c` ⑥/⑨，共享树合并前未 replay，合并后 `replay_source.sh` 消除）+ 1 条 musl（`src/linux/prctl.c` ⑨，分叉点 series 即缺 `prctl.c.patch`，属既有基线红）。仓库 HEAD 保持 `fefafdf8c0c8b5be681be5ef9e37186886aa0ccb`（未提交）。
**新发现/坑**：① `CONFIG_ARM_COMPATIBLE_SEMIHOSTING` 由 `CONFIG_DEVICES` 头（`<target>-config-devices.h`）提供，仅系统模式生成；user-only 无该头且 `dadao_cpu_do_interrupt` 整段在 `CONFIG_USER_ONLY` 外，故 `#include CONFIG_DEVICES` 必须放在 `#ifndef CONFIG_USER_ONLY` 内。② 在仓库根直接跑 QEMU `configure --help` 会留下 `config-temp/`，须清理。
**遗留问题**：共享源树 `replay_source.sh qemu`、重建与 `install-host` 由主会话合并后执行（共享树只读约束）。

## 审阅记录

### 第 1 轮 engineer 自审

- 逻辑：补丁仅加一行 `#include CONFIG_DEVICES`，置于既有 `#ifndef CONFIG_USER_ONLY` 包含块首；系统构建下 `<target>-config-devices.h` 提供 `CONFIG_ARM_COMPATIBLE_SEMIHOSTING=1`，`common-semi.h` 在 `do_common_semihosting` 调用前可见；user-only 构建不引入不存在的 config-devices 头。
- 边界：全量构建验证 `dadao-softmmu` 与 `dadao-linux-user` 两个 `helper.c` 目标均 rc=0；`-Werror=implicit-function-declaration` 下修复前红/修复后绿；system/user 最小冒烟行为与基线一致。
- 注释/风格：未加注释（一行上游惯例包含，无待解释语义）；补丁由私有树 `make_patch` 重导出，`series` 与其余 71 补丁未动。
- 防造假：计数与 md5 现场采集；注入用独立 phase 目录，`cp`+md5 还原（禁 git 还原命令）；证据脚本自证主工作树 rc=2；变更集=未提交 ∪ `$BASE..HEAD` 仅声明文件。
- 判决：无未修 finding，状态改「待验收」。

### 第 1 轮 architect 提交与文件集审核

- 档位：`WIP:`（reviewer 未验收）。
- H1：`21267e9714059a3be1fc5a579352e9a68497da83`（`WIP: m24-qemu-002 修复 GCC 14 构建缺 CONFIG_DEVICES 包含`，3 files changed）。
- 文件集对账：`git status --short -uall` 与 `git diff --stat fefafdf8c` 均仅 3 文件——`sim/qemu/patches/target/dadao/helper.c.patch`、`sim/qemu/changelog.md`、本任务书；与完成区「修改文件」逐项一致，无越界/漏提/多提。
- 抽核：补丁仅新增一行 `#include CONFIG_DEVICES`（位于 `#ifndef CONFIG_USER_ONLY` 包含块首，`+@@ -0,0 +1,4815 @@` 与 `index 0000000..95a05dd` 为补丁重导出固有变化，无手改痕迹/无额外改动）；`series` 未变；`sim/.manifests.toml` 仅登记组件不列单个补丁文件，无清单变更。
- 门控 rc：`check-knowledge-refs` rc=0；`check-component-changelog` rc=0（PASS）；`check-qemu-forms` rc=0（PASS）；`check-manifests-guard` rc=0（PASS）。

### 第 1 轮 reviewer 验收

**文件集**：`git diff --stat fefafdf8c` = 3 files（`sim/qemu/patches/target/dadao/helper.c.patch` +2/-1、`sim/qemu/changelog.md` +6、本任务书 +25/-2）；`git status --porcelain -uall` 空；与完成区「修改文件」逐项一致，无越界。
**补丁抽核**：`git diff fefafdf8c -- sim/qemu/patches/target/dadao/helper.c.patch` 仅 `+@@ -0,0 +1,4815 @@` 行号与 `+#include CONFIG_DEVICES` 一行（位于 `+#ifndef CONFIG_USER_ONLY` 块首，patch 第 32-33 行）；`series` 72 条 `git diff` 空。
**证据脚本重跑**：仓库根执行运行期证据目录内的 `run.sh` ⇒ rc=0、`run.sh: PASS`（35/35）；主工作树执行同一脚本 ⇒ rc=2（拒绝）。
**独立注入（reviewer 自做）**：私有源树 `cp` 备份 `helper.c`（md5 `150f696f150211614f294071b5957b46`）→ 删 `#include CONFIG_DEVICES` → `make build-qemu`（`-Werror=implicit-function-declaration`）⇒ rc=2，日志含 `error: implicit declaration of function`（1 处）+ `do_common_semihosting`（3 处）→ `cp` 还原 ⇒ md5 相同、`git status --porcelain` 空 → 重建 rc=0（`build-qemu: PASS`）。未用 `git checkout/restore/stash`。
**门控（私有源根）**：`check-patch-tree`（私有源根）rc=0（`14 patch set(s), 550 patches OK`）；`check-component-changelog` rc=0；`check-qemu-forms` rc=0；`check-knowledge-refs` rc=0；`check-dirs` rc=0；`check-manifests-guard` rc=0；`check_task_number_refs --check` rc=0；`check_milestone_residue --check` rc=0；`check-index-blobs` rc=0。
**`make check`**：rc=2 停在 `check-patch-tree`，23 problem = 20 chipyard（⑥/⑨ 各 10 文件）+ 2 qemu（`helper.c` ⑥/⑨，共享树未 replay）+ 1 musl（`src/linux/prctl.c` ⑨，分叉点 `fefafdf8c` series 即缺 `prctl.c.patch`，属既有基线红）。
**findings**：① 完成区「验收结果」写 `22 problem`，实测 `23 problem`（遗漏 musl 既有基线红）——文档级数字笔误，不阻断。② 完成区「测试结果」写 `helper.c:311` 与修复前日志一致，无问题。
**快照对账**：验收前后 `git status --porcelain -uall` 均空；`helper.c.patch` md5 `74563b3de2a4b51ca2afa87abbaebb45`、`changelog.md` md5 `c560f058db16e465a812448edafe26b4` 不变；HEAD `108a8b16e62c7e3f4b420539a0b27146439f4c45` 未变。
**判决**：**Accepted**。补丁仅加一行系统模式包含、`series` 不变、证据脚本 35/35 全绿、独立注入红→还原→回绿闭环、门控全 rc=0；仅 1 条文档级 finding（22 vs 23 计数笔误），按规则不阻断。
