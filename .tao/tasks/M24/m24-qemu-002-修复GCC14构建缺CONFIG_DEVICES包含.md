# m24-qemu-002: 修复 GCC 14 构建缺 CONFIG_DEVICES 包含

**模块**：qemu
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（QEMU 补丁单组件）
**预估**：30 min
**档位**：小改（复核 ≤20 min）
**状态**：待开始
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

（待填写）

## 审阅记录

（待填写）
