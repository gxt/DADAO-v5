# m21-gem5-022: IALIGN 覆盖与校验（ISS-m21-015）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-019`（同组件串行，合入后）
**可并行分片**：否（`sim/gem5/patches/**` 单写者）
**预估**：6–10 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树）

## 背景（ISS-m21-015）

`m21-gem5-013` 只修了数据侧 MALIGN 投递（SIGBUS/BUS_ADRALN）；**IALIGN**（取指地址未对齐，`ip[1:0] ≠ 0`）在 gem5 SE/FS 测试中未覆盖（无 task/无断言），是已知覆盖缺口。

## 目标

1. 从 `sdd/spec/SimRISC-00`（IALIGN/取指对齐）派生独立定向用例（不依赖 gem5 自身预期作 golden），覆盖 SE/FS、atomic/timing/minor（若 SE 适用），以及 QEMU/RTL 对照（按现有平台能力）；明确 IALIGN 触发条件、cause/退出表现。
2. 若 gem5 对 IALIGN 处理缺失/错误：最小修复并回归；若已正确：补覆盖判据/断言（落测试/运行期证据，不改语义），使未来回归可捕获。
3. 不改 ISA/契约语义；不改 `sdd/`；改动范围符合 gem5/testcases 既有规范（若只加证据/测试脚本则按运行期证据落，若入 `tdd/` 则先写清）。

## 验收

1. 定向用例由 spec 派生并与 QEMU（及 RTL 若有）对拍；SE/FS/CPU 类型覆盖矩阵与结果表；至少一条可达 FAIL 注入（破坏 IALIGN 判定/取指对齐）⇒ 断言红、`cp`+md5 还原绿。
2. 回归：`m21-gem5-013` MALIGN/数据侧用例、SE/FS 代表集不回归；三 CPU 对照（适用处）。
3. 门控：私有 gem5 树 `check-patch-tree --source-state gem5` OK、全量 patch-tree 0 problem、`check-gem5-decode`、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs`、`check-manifests-guard` rc=0；`sdd/` 0 改；未提交/未 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
4. 证据固定运行期证据目录 `run.sh`（派生/复现/三平台对照/注入/门控）、日志与 `*_EXIT`；独立 oracle 来自 spec，不从 gem5 生成期望。

## 约束

- 只改 `sim/gem5/patches/**` + `sim/gem5/series` + `sim/gem5/changelog.md` + 任务书（若新增测试脚本，按现有测试目录/运行期证据规范；不擅改 `sdd/`）；组件补丁私有树重建/导出；不提交/不 push。

## 待裁定

- 无（测试落点若需加入 `tdd/` 共享套件，写本段由主会话确定）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 112/112 CHECK PASS rc=0（1m26s）；`--repro` 75/75 rc=0（26s）；`--inject` 52/52 rc=0（15m31s）。定向矩阵：SE 探针（offset +1/+2/+3、对齐负例、handler 不改 PC 重触、可执行映射页目标、未映射未对齐优先级、MALIGN 回归）在 QEMU 与 gem5 atomic/timing/minor 均 PASS；默认动作 rc=135 与 QEMU 一致；未映射未对齐目标 gem5 三 CPU 按 spec 报 SIGBUS/BUS_ADRALN（pc=si_addr=非法 IP）；FS Tiny 探针 4 例（3 映射 + 1 未映射优先级）在 QEMU-system Tiny、chipyard RTL Tiny 与 gem5 atomic/timing/minor 的 128 B 记录逐字节相同且与 spec oracle 一致；FS Vast 探针 3 例在 QEMU-system Vast 与 gem5 atomic/timing/minor 96 B 逐字节相同；既有 Tiny hmon 单元 304 checks/64 records PASS（atomic），timing/minor 退出 0x21 且结果表与 atomic 逐字节相同；SE libc 代表集 5 例 ×3 CPU 与 QEMU 判决一致（15/15）；FS inst 代表集 6 镜像 ×3 CPU 6/6 PASS。独立 oracle 现场解析 `SimRISC-00`/`contract-isa`/`contract-see`/`DADAO-12`/内核 `traps.c` 与 uapi/musl 头（cause=1<<13、info=IP、IP 停留、SIGBUS=7、BUS_ADRALN=1、默认 rc=135）。**已知平台差异**：QEMU user-mode 对未映射未对齐取指报 SIGSEGV（11），与 spec 优先级 1 及 QEMU-system Tiny/Vast、chipyard RTL、gem5 SE 的 IALIGN 不同，已记档不作 gem5 缺陷。
**修改文件**：`sim/gem5/patches/src/arch/dadao/{faults.hh,node_tlb.cc,process.hh,se_workload.cc,tlb.cc}.patch`（5 改；`series` 123 行未变）；`sim/gem5/changelog.md`；本任务书；运行期证据目录内 `run.sh`、`ialign_oracle.py`、`probe_ialign*.c`、`probe_malign.c`、`probe_fs_ialign.{S,lds}`、`probe_vast_ialign.{S,lds}`、`REPORT.md`。
**验收结果**：私有 gem5 树 `check-patch-tree --source-state gem5` OK（content=OK，HEAD base+1、worktree clean）；全量 patch-tree 13 patch set(s)/551 patches 0 problem；`check-gem5-decode`（gen_decode_table --check + check_decode）rc=0；`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-manifests-guard` rc=0；变更集 `sdd/`、`tdd/` 0 改、任务分支未提交未暂存；主工作树执行拒绝 rc=2；`make_patch.py` 二次导出 0 written / 123 unchanged（无漂移）。注入四路（SE TLB、Tiny FsTLB、Vast NodeTLB、rt_sigreturn 对齐拒绝）各自重建后探针红（SE 基线式 t1..td 非 0 / FS cause 变 0x200 / 重触 rc=139），`cp`+md5 还原重建后绿。
**新发现/坑**：① SE `TLB::translate` 原无 IALIGN 判定，gem5 将取指地址掩到对齐下址并执行（基线三 CPU 均错，见基线输出）；② Vast NodeTLB 同样缺 IALIGN，补在 cfx 权限/PTW 前；③ `doSigreturn` 的 `(pc & 3) != 0` “坏帧”拒绝会阻断 handler 不改 PC 返回时按精确异常重触 IALIGN，需去掉（kernel/QEMU 允许非对齐恢复 IP）；④ QEMU user-mode 未映射未对齐取指报 SIGSEGV 而 QEMU-system/RTL/gem5 按 spec 报 IALIGN；⑤ FS timing 必须传 `--cycle-table`；⑥ 独立探针中 call 到未对齐目标会先压 RAS 返回地址，handler 改 PC 后 ret 会多用该槽，改用 jump 触发与对齐 call 负例。
**遗留问题**：无功能遗留；ISS-m21-015 建议按本证据关闭；Vast RTL 探针未跑（RTL 对照已由 chipyard Tiny 覆盖，Vast 由 QEMU-system/gem5 三 CPU 覆盖）；QEMU user-mode 未映射未对齐优先级差异记档；**非阻断 finding 处置（记档，不返工）**：② `faults.hh` 新增 `IalignInstruction::ipValue()` 无调用方（孤儿访问器），建议后续清理；③ `discussing.md` 仍记 `ISS-m21-015 …（无任务）` 与本任务已立不符，主会话会修（本件不擅自改共享文件）；④ 分支落后 master（`43ade53eb`→`215989408`）随本次 rebase 处理。**后续可派**：`m21-gem5-023`/`024`/`025` 同改 `sim/gem5/patches/**`（单写者），本件合入后按序派单。

## 审阅记录

#### 第 1 轮 engineer 自审

**审查方式**：逐行审查 5 个补丁与 `run.sh`/`ialign_oracle.py`，实跑默认（112/112）、--repro（75/75）、--inject（52/52）与门控；独立核对 spec/合约/内核推导值与探针断言，逐条检查注入/还原 md5 与日志。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 SE 修复只补 TLB 判定时，handler 不改 PC 返回会在 `rt_sigreturn` 被 `(pc&3)` 判坏帧改 SIGSEGV（重触用例红） | ✅已修 | `se_workload.cc::doSigreturn` 去掉对齐拒绝，保留 unreadable 帧检查 | 删后默认 SE 三 CPU `ialign checks=000000 PASS`；注入该拒绝复现红 |
| F2 Vast NodeTLB 亦缺 IALIGN，初版只改 SE/Tiny 会漏 Vast FS | ✅已修 | `node_tlb.cc` 在权限/PTW 前判 `IP[1:0]!=0` 并报 `FaultIALIGN`（ip=info） | Vast 探针 QEMU-system 与 gem5 三 CPU 96 B 一致；注入后 cause 变 0x200 |
| F3 探针用 call 跳未对齐目标会压 RA，handler 重定向后 `ret` 复用残留返回地址 | ✅已修 | SE 探针改为跳转目标（computed goto / exec-anchor+2）+ 对齐 call 负例；call-RAS 行为记新发现⑥ | QEMU/gem5 三 CPU 探针 PASS，无重复 landing |
| F4 QEMU user-mode 与 spec 在未映射未对齐取指上不一致（SIGSEGV 11） | ✅已分类记档 | 探针把该点独立为 prio 用例；gem5 断言按 spec 报 SIGBUS，QEMU 结果写差异文件 | 默认段 `probe_ialign_prio` gem5 三 CPU PASS；QEMU 输出记于证据目录 |
| F5 FS timing 未传 `--cycle-table` 直接 rc=2 | ✅已修 | `run.sh` 对 FS timing/minor 统一传 cycle table | 默认段 FS timing/minor 三 CPU PASS |
| F6 `--inject` 的 FS 红检查引用了不存在的相对 QEMU 路径且还原后缺绿检查 | ✅已修 | 注入段先跑 QEMU oracle；`$PHASE/qemu/{tiny,vast}.bin` 比较；二/三路还原后重跑探针绿 | 重跑 `--inject` 52/52 PASS |
| F7 oracle 解析未匹配带缩进的 `.equ`，`verify-fs` 报无 TGT | ✅已修 | 两处正则改为 `^\s*\.equ` | `verify-fs` 对 QEMU/gem5 Tiny/Vast 均 PASS |
| F8 注释与范围：不得写任务号/运行期路径；不得改 `sdd/`/`tdd/` | ✅已修（验证） | 新增注释仅写契约/事实，未出现任务号与运行期路径 | `check-knowledge-refs`/变更集范围门控 rc=0 |

**自审判决**：所有 finding 已修，无未修项；状态更新为 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑（仓库根、本人执行、真实退出码）**：运行期证据目录内 `run.sh` 默认段 `checks=112 failed=0 rc=0`；`--gates` `checks=18 failed=0 rc=0`（注入前后各跑一次）；`--inject` `checks=52 failed=0 rc=0`；`--repro` `checks=75 failed=0 rc=0`；主工作树执行 `run.sh --gates` 拒绝 `rc=2`。
**独立注入（本人自选，非 engineer 四路）**：把 SE 取指 IALIGN 的异常 IP 由 `req->getPC()` 改为对齐下址 `pc & ~0x3`（注入前 `cp` 备份 + md5 `d8f4d659…`）→ 重建 → `run.sh --repro` **15 CHECK FAIL、rc=1**；`cp` 还原、md5 相等、私有树 `git status` 空 → 重建 → `run.sh --repro` **75/75、rc=0**。
**门控（本人实跑，均 rc=0）**：`check-patch-tree --source-state gem5`（`content=OK count=1 clean=True`）；全量 `13 patch set(s), 551 patches OK`；`gen_decode_table --check`、`check_decode`；`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs`、`check-manifests-guard`、`check-run-artifacts`；`check_task_number_refs.py --root .` PASS。
**证据抽验（本人解析）**：FS Tiny 128 B 四记录在 QEMU-system / RTL / gem5 三 CPU 逐字节相同，cause `0x2000`、ip=info=目标、ret=land；第 4 目标超 `RAM_END`（真未映射）⇒ 优先级用例成立；Vast 96 B 三记录 QEMU 与 gem5 相同；证据目录内基线 SE 输出 `t1=4 t2=14 t3=54 t4=154 ta=154` 与报告一致（基线缺陷真实）。
**Spec/ABI**：`SimRISC-00` 取指对齐、`contract-see` `1<<13`/info=IP/IP 停留、`DADAO-12` 优先级 1 与精确异常、内核 `traps.c` SIGBUS/BUS_ADRALN/`regs->ip`，与 5 补丁一致；SE 检查位于权限/页表之前且读 `req->pc`；Vast NodeTLB 检查位于 cfx 权限/SRAM/PTW 之前；Tiny `fs_tlb.cc` 未改；`doSigreturn` 仅去 `(pc&3)` 拒绝、保留不可读帧检查；与 013 MALIGN、019/020/021 无冲突（MALIGN 探针、hmon 304 checks、libc 15/15、FS inst 6×3 全绿）。
**边界**：变更集 = 5 补丁 + `changelog.md` + 本任务书共 7 项（`git status -uall` 与 `BASE..HEAD` 对账一致），`series` 123 行未变，`sdd/`/`tdd/` 0 改，0 commit、0 staged，HEAD 仍为 `43ade53eb7e138db168cd393129d46385367c0a8` 未动，未 push，任务书无运行期路径，完成区 9 行，状态 `待验收`。
**Finding（文档/孤儿级，不阻断）**：① 完成区「二次导出 5 written / 118 unchanged」现不可复现——本人实跑导出为 `0 written, 123 unchanged`，导出前后 123 个补丁 md5 全等（无漂移），建议改写为「导出 0 written / 123 unchanged（无漂移）」；② `faults.hh` 新增 `IalignInstruction::ipValue()` 无调用方（孤儿访问器）；③ `discussing.md` 仍记 `ISS-m21-015 …（无任务）`，与本任务已立不符。
**判决**：**Accepted** —— 快检查全量本人重跑、长跑证据按「输入绑定 + 抽样 + 独立注入」核过，硬约束无违反（Vast RTL 未跑已披露，仓库默认 RTL harness 为 Tiny，RTL 腿由 Tiny 覆盖）。
**收尾建议**：按本证据关闭 `ISS-m21-015`；`m21-gem5-023`/`m21-gem5-024`/`m21-gem5-025` 可派——023 依赖 019、024 依赖 020、025 依赖 `m21-testcases-021` 均已合入；三者同改 `sim/gem5/patches/**`（单写者），须在本件合入后按序派单。
