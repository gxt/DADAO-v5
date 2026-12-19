# m24-chipyard-013: 清理 RTL 论证型注释与 ADR 决策引用

**模块**：chipyard
**项目里程碑**：M24
**依赖**：`m24-chipyard-011`、`m24-chipyard-012`（同组件 RTL 单写者；串行）
**可并行分片**：否（同组件 RTL 补丁单写者）
**预估**：2–3 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-19 指出：RTL 中不要保留类似 `// A page-table page outside ... plain CFXMEM (detail 0, ADR-0062 D3)` 这种「论证/为什么这样实现/绑定 ADR 决策点」的注释；此前 `m24-chipyard-001` 做过注释瘦身但保留了大量 spec/ADR/contract 引用与论证型段落，当前 `hdl/chipyard/patches/generators/**` 中仍有约 671 处 `ADR-/§/spec/DADAO-12/contract-` 等引用/说明（含论证型长注释）。需要立任务系统清理 RTL 源码注释（只改注释，不改逻辑）。

## 目标 / 范围

1. 在 `m24-chipyard-012` 合入后，用 `sdd/flow/private_source.sh chipyard m24-chipyard-013` 私有源（不写共享源/构建/安装根）；范围聚焦 RTL 模块源码补丁（`hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/**`、`dadao-wuming/src/main/scala/wuming/**`，以及 `chipyard/src/main/scala/config/DadaoConfigs.scala` 等硬件配置中与 RTL 相关部分；具体清单在完成区列全）。
2. 逐文件审查注释，按 `AGENTS.md §9` 清理：
   - 删除「为什么这样实现/与某实现一致/此前如何/为了…」等论证型/历史型/辩解型长注释；
   - 删除 `ADR-xxxx Dn` 决策点引用与 `§` 数字章节指针（规范名是否保留按 §9「写名称，不写数字章节」；若保留必须只留名称且与当前实现一致，不得保留旧/冲突决策论证）；删除与实现无关的说明；
   - 保留必要五类：外部契约/规范指针（仅名称，如需）、不变量与前置/后置条件、非显然硬件/ABI/端序/对齐约束、踩坑事实（一句带触发条件）、安全/许可约束；避免删掉真正的硬件约束/坑事实（逐条判断并记录）。
   - 不改任何 Scala 逻辑/常量/位宽/地址/参数/信号/注释外的代码；不改测试/文档（除任务书）；不改 spec/contracts。
3. `make_patch.py` 重导出全部改动补丁（禁手改），更新 `hdl/chipyard/changelog.md`（如组件变更需要）；`series` 不变、版本未升；用去注释后代码流比对证明逻辑零变化（逐文件核对，不靠肉眼）。
4. 构建/冒烟验证：私有 Chipyard 至少 WumingVast/Tiny `/hmon` 或既有轻量编译/单元测试证明源码仍可 elaborate/编译（真实日志/EXIT，不只读代码）；注入红：临时把一处约束注释改为代码或破坏注释不影响逻辑（至少证明门控/证据可达 FAIL 与还原回绿，`cp`+md5 还原，禁 git checkout/restore/stash）。
5. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；门控 `check-chipyard-decode`/`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（共享源未 replay/并发基线红逐行归因；勿用裸 flock 包 make）。
6. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；不干扰 longrace/其它任务。

## 验收标准

1. RTL 源码补丁内论证型/ADR 决策引用/§数字章节注释清零或按 §9 仅保留必要规范名称/不变量/硬件约束/坑事实；逐文件清单与保留理由在任务书说明。
2. 去注释后 Scala 代码流与基线逐文件相同（逻辑零变化）；私有源构建/冒烟通过；补丁非手改、`series` 不变、版本未升；证据脚本默认+注入+主工作树拒绝 rc=2 合规；门控通过或基线红逐行归因。

## 约束

- 允许改：`hdl/chipyard/patches/generators/**`（仅注释；私有树导出）、`hdl/chipyard/changelog.md`、本任务书；不改 spec/contracts/QEMU/gem5/LLVM/内核；不升版本号；不 commit/push；不写共享源/构建/安装根。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
