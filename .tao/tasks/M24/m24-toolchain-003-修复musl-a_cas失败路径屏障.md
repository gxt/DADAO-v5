# m24-toolchain-003: 修复 musl a_cas 比较失败路径屏障

**模块**：toolchain
**项目里程碑**：M24
**依赖**：`m24-toolchain-002`（同组件串行；基于其合入后）
**可并行分片**：否（musl 补丁单组件）
**预估**：30–60 min
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #30（核对）：`toolchain/musl/patches/arch/dadao/atomic_arch.h.patch:125` 的 `a_cas` 比较失败时没有屏障，可能违反原子/CAS 失败路径内存序；修复：比较失败返回前加 `a_barrier()`（按 musl 现有 `atomic_arch.h` 风格与内存序约定）。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh musl m24-toolchain-003` 建私有源树（基于含 `m24-toolchain-002` 后的 musl 分支/源码），先构造可失败测试/探针（可用原子 CAS 失败后的可见性检查或汇编/单测确认缺少屏障；若现有单线程测试无法触发，记录代码级证据与最小 QEMU user 复现），修改 `arch/dadao/atomic_arch.h`；用 `make_patch.py` 重导出补丁（禁手改 `.patch`），必要时更新 `series`/`changelog.md`。
2. 私有构建 musl（静态/共享按需，不写共享源/构建树），跑原子/线程探针与代表回归；验证失败路径新增 `a_barrier()` 且成功路径不变。
3. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：撤掉新增屏障使测试/证据红，还原重建后回绿。
4. 门控：私有源根 `check-patch-tree` 0 problem、E1 clean/base+1、`series` 一致；`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `toolchain/musl/patches/arch/dadao/atomic_arch.h.patch`（及必要同组件补丁/series/changelog/测试/本任务书）；不改 spec/contracts/其它组件；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 不写共享源/构建树；注释遵循 `AGENTS.md` §9。

## 完成区

（待填写）

## 审阅记录

（待填写）
