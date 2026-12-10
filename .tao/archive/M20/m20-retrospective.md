# M20 里程碑回顾

> **达成日**：2026-12-11 ｜ **范围**：M20「可修复缺陷收口」 ｜ **任务**：271 册全部「已验证」，open issue 0

## 1 目标与结果

M20 的定位是**把当前能修的缺陷一次收口**：gem5 功能/时序模型、qemu/RTL 语义对齐、测试基础设施与 7 节点长跑回归。

- **引擎**：gem5 SE 的 `struct stat` 144 B/64-bit nlink、`dup3`、timing fork、FS/SE semihosting 一致性、`fsync` 族、`setuid/setreuid` 族、fork 后宏操作跨线程指针，全部修复并有回归；
- **RTL/固件**：WumingSemi 转发器按 ABI 传 `rb16` 地址（`DADAO_SEMIHOST_OUTPUT_BLOCK`），三份 BootROM hex 重出；Vast FPGA 平台铺路（`m22` 承接）；
- **测试资产**：inst 向量补齐 add/sub/mul/clmul/rol 的**单源 rd0 与同源寄存器**用例（24 组），并接入 L1 门控（`--check-reg`）；`test-stat`/picolibc link error/LLVM `readelf` 显示名等跨任务副作用逐条消化；
- **基础设施**：longrace 逐 case 分发（3656→3388 items）、套件构建缓存、worker 启动 ControlMaster 复用、lane 单写者、按引擎逐 case 剔除、marathon 隔离、节点语料源树门控与产物同步补全（`share/dadao`、`layout.json`）；
- **长跑**：第十轮 3388 items，`PASS 3233 / TIMEOUT 0`；22 条 FAIL 由节点缺 `cfx-aliases.txt` 引起，修复后定向复验 PASS。

## 2 关键缺陷与修复（代表性）

- gem5 SE 数据读在 timing 下跳过 `MemState::fixupFault` ⇒ 惰性页首次读 panic（改 `translateAtomic`）；
- gem5 SE `BaseSimpleCPU::curMacroStaticInst` 是 CPU 级状态，fork 后在多线程间串用 ⇒ 子进程 MALIGN（线程切换清空）；
- chipyard semihosting 转发器对 `SYS_HEAPINFO/SYS_ELAPSED` 把 word1 传成内容而非地址（hmon 宏 + 三份 hex）；
- LLVM DADAO 后端缺 f128 `ceill/nearbyintl/fminl/fmaxl/modfl` 与 `log2/log10` libcall（补齐并加 lit/E2E）；
- 节点侧缺 `share/dadao/cfx-aliases.txt` 与 `bootrom_*.layout.json` ⇒ 长时间"汇编器不认别名/IDL 2M 步耗尽"。

## 3 数字

- 任务：271（infra 66 / testcases 74 / gem5 30 / chipyard 18 / linux 22 / spec 17 / integ 16 / llvm 12 / qemu 11 / idl 5）；
- issue：`issues-m20.yaml` 209 条全部 closed（208 条 closed_in=M20，1 条属 M19 快照）；
- 门控：L1 PASS、L2 PASS、L3 PASS（`2026-12-10T202319Z`）；
- 长跑：7 节点、qemu 3 h / gem5 6 h / RTL 9 h 逐 case 预算；ansibench:hint 与 chipyard picolibc 分别移出/移 marathon。

## 4 教训（可执行口径）

1. **组件/固件改动必须同步产物**：改 BootROM/工具链后要重建 sim、`install-host`、`sync_node_artifacts`，且产物清单要含运行期数据（`share/dadao`、`layout.json`）；漏一项就会让整片用例在下一轮才炸。
2. **跨会话合入会漂移基线与工具链**：L3/L1 的节点代码树、共享工具链必须在开跑前重新同步；L3 均衡类指标要按工作负载归一，否则假红。
3. **证据判据取分叉点/固定 commit**：不能用移动的 `master`；运行期路径不得进任务书；`check-hex` 的负例输出要与真红区分。
4. **长跑要素**：逐 case 分发 + 按平台超时 + 长尾剔除 + marathon 隔离 + 节点源树门控，缺一就会把单轮拖到 17 h 或产出假红。

## 5 移交

- 后续里程碑（M21/M22/M23）继续处理：gem5 Minor 线、Vast FPGA、userland/镜像；M20 遗留的 `setreuid` 族之外能力（如 Minor SE fork）已在 M21 登记。
- 活台账：`.tao/knowledge/milestones-m21.md`、`milestones-m22.md`、`milestones-m23.md`；issue：`issues-m21.yaml`。
