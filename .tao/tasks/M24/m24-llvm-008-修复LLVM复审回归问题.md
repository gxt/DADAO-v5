# m24-llvm-008: 修复 LLVM 复审回归问题

**模块**：llvm
**项目里程碑**：M24
**依赖**：无（基于已合入 `m24-llvm-007` 的共享补丁集；同组件串行）
**可并行分片**：否（同一 `llvm-project` 补丁集单写者）
**预估**：3–5 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

2026-12-19 第二轮复审（范围 `ea800173b..cba4f4808`，复查 POC 实测/推理）发现 LLVM 相关遗留：

1. **[高] 栈重对齐函数传出错误局部变量地址（#2 修复引入，实测）**：`DADAOFrameLowering.cpp.patch:130-139`。函数含超默认对齐（如 64B）局部变量、无 VLA、且某次调用有参数放栈上时，局部变量从 `rb1` 寻址但传栈参数时 `rb1` 临时下移、偏移未补回；O0/O1/O2、QEMU/gem5 均错误（被调函数写入别处）。建议重对齐函数用 `rb63` 基址或把最大出参区计入帧/修正 `hasReservedCallFrame`；补「重对齐 + 栈上出参」用例。
2. **[高] 带帧指针函数间接尾调用目标可能被覆盖（#18 修复引入，已生成错误代码）**：`DADAOFrameLowering.cpp.patch:554`、`DADAORegisterInfo.td.patch:227` 的 `GPRBTC` 含 `rb7`；`llc -O2` 可生成 `ld.o rb7,[rb2,-8]; ...; jump [rb7,...]` 跳到旧帧指针值（POC 用内联汇编占住其它寄存器，普通代码触发概率低）。建议从 `GPRBTC` 去掉 `rb7`。
3. **[低] sret 尾调用恢复**：返回大结构体的函数以尾调用结束时 `rb16` 仍不恢复（`DADAOISelLowering.cpp.patch:1600`，推理）。
4. **[小] `fp_frame_e2e.c` 对齐断言在 O2 被优化掉**：测不出错误；按 `abi_fixes_e2e.c` 的 `opaque_addr()`/volatile 方式改。
5. **[小/推理] #1 byval 复制强制内联**：很大结构体会明显增大代码（核实并在必要时收敛）。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh llvm-project m24-llvm-008` 建私有源/私有构建（不写共享源/构建/安装根），先写失败复现（POC 场景与新增 lit/E2E），确认 1/2/3 现状失败与 4 的断言可测。
2. 修复 1–4（5 核实后按需最小修/记录证据），用 `make_patch.py` 重导出改动补丁（禁手改 `.patch`），更新 `toolchain/llvm-project/changelog.md`，新增/更新 `toolchain/tests/unit/llvm/**` 可达 FAIL 向量（重对齐+栈出参；帧指针间接尾调用目标；sret 尾调用 `rb16`；O2 对齐探针有效化）。
3. 保持 `m24-llvm-006/007` 新向量（HFA/i128/mixed aggregate）与既有 ABI 代表不回归；`series` 100 不变、无 spec/contracts 越界；先红后绿 + 至少 2 路独立注入（`cp`+md5 还原，禁 git checkout/restore/stash）。
4. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；门控 `check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`check_tests_index`/`make check`（基线红逐行归因）。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；若发现契约歧义写「待裁定」；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释 §9；不干扰 longrace/其它任务；勿用裸 flock 包 make。

## 验收标准

1. 重对齐+栈上出参、帧指针间接尾调用、sret 尾调用三个缺陷均修复并有可达 FAIL 回归（O0/O2，QEMU/gem5 适用环境通过）；`fp_frame_e2e` 对齐断言 O2 下真实可测；byval 膨胀核实/处置。
2. 补丁非手改导出、`series` 100 不变、版本未升、无 spec/contracts 越界；既有 ABI 向量不回归；独立注入红→还原回绿；证据脚本与门控合规。

## 约束

- 允许改：`toolchain/llvm-project/patches/**`（私有树导出）、`toolchain/llvm-project/changelog.md`、`toolchain/tests/unit/llvm/**`、本任务书；不改 spec/contracts/QEMU/gem5/RTL/内核/userland；不升版本号；不 commit/push；不写共享源/构建/安装根。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
