# m24-linux-002: 修复 futex 内联原子访问缺异常表项

**模块**：linux
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（内核补丁单组件；同一组件同时只允许一个写者）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #7（实测，高）：`kernel/linux/patches/arch/dadao/include/asm/futex.h.patch` 中 `lr.t` / `sc.t` 内联汇编缺少 `__ex_table` 异常表项（清单位置 :68,84）。前面的 `get_user` 只检查可读性；对只读页执行 `sc.t` 会触发 NWPERM，找不到异常修复入口，内核走到 `dadao_die`（`die code=0xef`）。用户态可用 `FUTEX_WAKE_OP` 或 `FUTEX_LOCK_PI` 触发，测试以 root 运行但该调用不需要特权。

复现口径（审查清单第 1 节；主会话派单说明给出复现程序位置）：内核复现程序有 `futexrw`（可写页对照，应返回 0）、`futexro`（只读页 `FUTEX_WAKE_OP`，当前触发 `dadao: die` 且无 `ALIVE`）、`futexcx`（只读页 `FUTEX_LOCK_PI`，同样 die）；修复后两者应返回 `-1` 且 `errno=EFAULT(14)`，进程继续输出 `ALIVE`。

## 目标 / 范围

1. 在任务私有源码树（`sdd/flow/private_source.sh linux m24-linux-002`）中修改 `arch/dadao/include/asm/futex.h`，为 futex 路径中所有缺少修复入口的内联 `lr.t` / `sc.t`（至少清单指出的两处）补异常表项，使只读页/非法访问的原子操作失败返回 `-EFAULT`，不发生内核 panic/die。按 `arch/dadao` 现有 `_ASM_EXTABLE` / uaccess 风格实现，先核对本文件是否还有同类无表项内联原子访问，避免只补两行漏同文件。
2. 用 `sdd/flow/make_patch.py` 从私有树重导出补丁（禁手改 `.patch`；`series` 条目顺序不变），按需更新 `kernel/linux/changelog.md`（只写事实）；不改其它组件、`sdd/spec`、`sdd/contracts`。
3. 在任务私有构建树重建 K6 Linux 镜像（可用 `DADAO_LINUX_SOURCE` / `DADAO_LINUX_BUILD` 指向私有树/私有构建根，构建命令按 `kernel/tools/linux/boot_busybox.py --build`；不写共享源树/构建树），用审查复现程序验证 `futexrw`/`futexro`/`futexcx`。
4. 回归验证：现有 K5 futex/syscall 相关探针或 `check-linux-k5`/`check-linux-k6` 中至少相关项不回归（如环境耗时，记录实际跑的集合与退出码；优先以私有源构建验证）。
5. 可达 FAIL 注入：在私有源树撤掉新增异常表项（或改坏修复入口），重建后同一复现程序应重新出现 `dadao: die`/无 `ALIVE`；`cp`+md5 还原后重建回绿。注入用独立 phase 目录，禁 `git checkout/restore/stash`。

## 验收标准

1. `futexro` / `futexcx` 复现输出不再出现 `dadao: die`，进程输出 `ALIVE`，系统调用返回 `-1` 且 `errno=EFAULT(14)`；`futexrw` 仍正常返回 0；修复前后对照输出留档。
2. 私有源树 `check-patch-tree`（`DADAO_SOURCE_ROOT` 指向私有源根）0 problem；导出的补丁可重建私有源树（E1：worktree 干净、base+1）；`series` 与补丁文件双向一致。
3. 回归/注入证据完整：注入→FAIL（`dadao: die` 或无 `ALIVE`）→`cp`+md5 还原→重建→回绿，md5 对账一致；未改动被测文件之外的东西。
4. 门控 rc=0：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红按逐行 diff 归因；非本任务引入须写明）。
5. 证据脚本落运行期证据目录内的 `run.sh`：默认段+注入段 rc=0；主工作树执行拒绝 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD`（`BASE=$(git merge-base HEAD master)`）仅含本任务声明文件；完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改内核组件补丁（`kernel/linux/patches/**`、`kernel/linux/changelog.md` 及必要的测试/任务书）；不改 `sdd/spec`、`sdd/contracts`、QEMU/gem5/RTL/userland；不升组件版本号。
- 补丁必须经私有树 + `make_patch.py` 导出，禁手改；不写共享源树/构建树；不 commit、不 push；临时目录按 `AGENTS.md` §8。
- 注释遵循 `AGENTS.md` §9：只写契约/不变量/边界事实，无任务号/日期/辩解型注释。

## 完成区

（待填写）

## 审阅记录

（待填写）
