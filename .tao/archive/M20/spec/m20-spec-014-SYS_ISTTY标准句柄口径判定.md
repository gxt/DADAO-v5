# m20-spec-014: SYS_ISTTY 标准句柄（1/2）口径判定——契约缺口 vs 实现 bug（ISS-m20-281）

**模块**：spec
**项目里程碑**：M20
**依赖**：无（只读三引擎 semihosting 实现 + 契约；不依赖任何未合入分支）
**可并行分片**：否（诊断 + 候选口径单点；只读取证，不写引擎）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min；诊断取证 + 候选口径落盘，大概率无生产代码改动）
**状态**：已验证
**执行环境**：本地（只读 qemu/gem5/chipyard 源 + `contract-semihosting §3`；可选跑三平台 `SYS_ISTTY(1/2)` 复现探针）

## 背景（ISS-m20-281，P3；来源 m20-qemu-005 第 2 轮复核 finding F-b）

semihosting 未打开标准句柄的 `SYS_ISTTY(1/2)` 三平台不一致，契约 `§3` 只写「`0x09` `SYS_ISTTY` 判断交互设备 · 参数块〔句柄〕· 返回 `1`/`0`」，**未规定未打开句柄（1/2）的返回值**，属**候选 divergence**：
- QEMU：`GuestFDConsole`（标准句柄 0/1/2）硬编码返回 1；
- chipyard RTL：`isatty(fileno(console))`，`+semiout=<file>`（cfx3 直连）时为 0；
- QEMU 自己 `SYS_OPEN(":tt")` 后的句柄走 `host_isatty`，管道/文件时也为 0；
- gem5：待取证（`BaseSemihosting`/`src/arch/dadao/semihosting.cc` 的 `SYS_ISTTY` 实现，`m20-gem5-018` 邻域）。
当前无用例触达（min_rom 的 `svc_istty` 先 `SYS_OPEN` 普通文件，不测未打开句柄）。

## 范围（先判、后处置；判定为缺口则不擅改契约）

1. **判「契约缺口 vs 实现 bug」**：读 `contract-semihosting §3` 全表与 §1/§2 口径，确认「标准句柄 0/1/2 的交互语义」是否已有规定；取三引擎（qemu/gem5/chipyard）`SYS_ISTTY` 实现源码位置与行为，判断是「契约未定义（缺口）」还是「契约已定义、某引擎实现错（bug）」。**判定依据写清：契约原文 + 三引擎 file:line + 实测值。**
2. **若契约缺口（预期）**：把**候选口径**写入本任务书「完成区/待裁定」，交用户裁定，**不改 `contract-semihosting.md`、不改任何引擎**。候选至少列全且写明三平台影响：
   - 候选 A「标准句柄恒交互」：未打开 0/1/2 ⇒ `SYS_ISTTY` 恒 1（console 定义即交互；QEMU 现行为，chipyard/gem5 需改）；
   - 候选 B「底层 isatty」：返回底层 fd 的 `isatty`（真 TTY ⇒ 1，文件/管道重定向 ⇒ 0；chipyard 现行为，QEMU 标准句柄需改）；
   - 候选 C「未打开 ⇒ EBADF」：未打开句柄 ⇒ `-1`（与 `SYS_CLOSE`/句柄错误的 fail-fast 一致，三平台均需改）。
   每条候选附：三平台现行为偏离面、改动量、以及 `min_rom::svc_istty`（先 open 普通文件）是否受影响。
3. **若判为实现 bug（兜底，需先证契约已定义）**：修该引擎并三平台对齐（改 `components/{qemu,gem5,chipyard}` 补丁，按 `docs/Process-01` 重放/重建），此时本任务才动引擎代码。
4. 可达 FAIL（诊断可证伪）：跑一个最小 `SYS_ISTTY(1/2)` 未打开句柄探针，实测三平台返回值并断言**三平台确实分歧**（qemu=1 / chipyard=0 / gem5=？）；若三平台一致（前提不成立）⇒ 判 FAIL。证据 `run.sh` 落运行期证据目录。

## 验收

1. 诊断结论（缺口 vs bug）有据：贴契约 `§3` 原文、三引擎 `SYS_ISTTY` 实现 file:line 与实测值。
2. 若缺口：候选口径（≥3 条 + 三平台影响 + 改动量）写入任务书完成区，`contract-semihosting.md` 与三引擎 **0 改动**；结论交用户裁定，本任务不自行落契约。
3. 可达 FAIL：三平台分歧复现探针——断言分歧存在；任一引擎实测与取证不符 ⇒ FAIL（贴真实 rc）；`cp`+md5 还原（如注入过探针）。
4. `git status -uall` 只含本任务书（缺口判定时）；若走 bug 分支则列引擎补丁并 `check-patch-tree` 对应段 0 problem。

## 约束

独立 worktree（分支 `m20-spec-014`）；只读三引擎 + 契约取证，缺口判定时**不写** `spec/`/`.tao/contracts/`/`components/**`；不提交 git；还原一律 `cp`+md5；证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、无运行期路径；新 issue 号段 `ISS-m20-550`–`559`（派单口径）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 27/27 PASS（rc=0）；`--inject` 20/20 PASS（注入 `OBS_QEMU_H1=0` ⇒ 预期 FAIL，还原后回绿）。
**复核**：第 1 轮 Accepted（2026-12-03；27/27、inject 20/20、独立注入 rc=1/还原绿）。
**修改文件**：`.tao/tasks/spec/m20-spec-014-SYS_ISTTY标准句柄口径判定.md`（仅完成区/审阅记录）；生产文件 0 改动（变更集检查 PASS）。
**验收结果**：
- 判定 = **契约缺口**（非实现 bug）：`contract-semihosting §3` L48 只写「`0x09` `SYS_ISTTY` 判断交互设备 · 参数块〔句柄〕· 返回 `1`/`0`」，§1/§2 及全文均无「标准句柄 / 未打开（无效）句柄」规定，`1`/`0` 只覆盖有效句柄域（run.sh check 01/02）。
- 三平台实测（未打开句柄，宿主 `$?`；`255` = `rd8=-1`）：qemu 0/1/2 = `255/1/1`；chipyard = `0/0/0`；gem5 = `255/255/255`（check 10–21；1/2 三值互异 check 22/23）。
- file:line：qemu `components/qemu/patches/semihosting/arm-compat-semi.c.patch:247-252`（1/2 未打开硬编码 1；0 走 EBADF）；chipyard `components/chipyard/patches/generators/dadao-wuming/src/main/resources/wuming/csrc/WumingSemi.cc.patch:513-516`（`isatty(fileno(f))`，`+semiout=<file>` ⇒ 0）；gem5 上游 `src/arch/generic/semihosting.cc:327-337`（`files` 仅 `[0]=nullptr`，0/1/2 全 EBADF；注册补丁 `components/gem5/patches/src/arch/dadao/semihosting.cc.patch:42`）。
- 既有 `min_rom::svc_istty`（先 open 普通文件）仍 PASS、rc=0（check 26）；三候选均不改「已打开普通文件 ⇒ 0」。
**新发现/坑**：
- gem5 `--cpu-type timing` 必须带 `--cycle-table`，否则 rc=1 且只打一行错误；首跑曾被误读为「平台回报」。
- gem5 文件表只有 `files[0]=nullptr`、chipyard 预置 `gfiles[0..2]=stdin/console/stderr`，两平台「标准句柄是否存在」模型相反。
- `SYS_ISTTY(0)` 同样分歧（qemu −1 / chipyard 0 / gem5 −1），裁定需连 0 一起规定；chipyard 的 0/2 依赖宿主 fd（本次 stdin=/dev/null、stderr 重定向到日志）。
**遗留问题**：无（本任务只诊断，契约与三引擎均未改）。
**待裁定**：候选（三平台影响 / 改动量 / min_rom 影响），请用户择一后另立任务落契约+三引擎：
- **A 恒交互**（未打开 0/1/2 ⇒ 1）：qemu 1/2 已符合、0 需 `−1→1`（约 2 行）；chipyard 0/1/2 改常量 1（约 5 行）；gem5 三值→1（override `callIsTTY`，约 10 行）。确定、最省；但输出重定向到文件也报 1。min_rom 不受影响。
- **B 底层 isatty**：qemu 需把未打开 0/1/2 接到 console chardev 的 `host_isatty`（中改，20–40 行）；chipyard 0 改动；gem5 0/1/2 接 `isatty(stdin/stdout/stderr)`（约 10 行）。最贴近 POSIX，但随宿主 tty/重定向变化 ⇒ CI 不确定。min_rom 不受影响。
- **C 未打开 ⇒ EBADF `−1`**：qemu 删 1/2 硬编码（约 3 行）；chipyard 需加「经 `:tt` 显式打开」标记（中改，15–25 行）；gem5 已符合。确定/fail-fast；但契约须把返回改为 `1`/`0`/`−1`，且与 `SYS_WRITE(1/2)` 可用矛盾。min_rom 不受影响。
**用户裁定**：2026-12-03 选 **B（底层 isatty）**；实现转 `m20-integ-011`（含 `DADAO-22`/`contract-semihosting` 0.8.3）。

## 审阅记录

### 第 1 轮 engineer 自审

- 初版 `--inject` 子 shell 只返回末条断言 rc（恒 0），注入不触发 FAIL → ✅已修：子 shell 末尾加 `[ "$FAILS" -eq 0 ]`；`--inject` 20/20 PASS，日志命中 qemu h1 FAIL。
- gem5 首跑漏 `--cycle-table`，rc=1 只打一行错误，易误读成平台回报 → ✅已修：运行命令补 `--cycle-table contracts/wuming-cycles.yaml`；复验 rc=255、`simInsts=30`、`GEM5_EXIT_CAUSE=semi:ADP_Stopped_ApplicationExit`。
- qemu 的 rc=1 无法与 QEMU 自身启动失败区分 → ✅已修：增加 control 探针（return 7）三平台各跑一次；qemu/chipyard/gem5 ctrl rc=7（check 06–08）。
- 契约缺口判定可能被质疑为「从实现反推」→ ✅已修：断言只引 §3 原文 + 「标准句柄/未打开」0 命中；引擎行为单列为现状（check 01/02）。
- chipyard 的 0/2 依赖宿主 fd，换终端可能变 1 → ✅已披露：证据固定 `</dev/null`、`+semiout` 文件与日志重定向，结论标注「本次宿主环境」；`chipyard_c_h*.out` 均有 `SYS_ISTTY -> 0x0`。
- 修改文件集合 → ✅已确认：只改任务书；证据落运行期证据目录（gitignored）；check 27 变更集 PASS。

### 第 1 轮 reviewer 验收

**重跑**（仓库根执行运行期证据目录内 `run.sh`，下同）：`run.sh` ⇒ `checks=27 fails=0`、rc=0，观测 qemu `255/1/1`、chipyard `0/0/0`、gem5 `255/255/255`，check 编号与完成区逐条对上（01/02、06–08、10–23、26、27）。`--inject` ⇒ `checks=20 fails=0`、rc=0，子 shell 内 `FAIL [06] qemu SYS_ISTTY(1) 期望=1 实际=0`、`FAIL [17] 三值互异 实际=2（0/0/255）`，还原轮回绿。
**独立反例注入**（改被测产物：契约追加「标准句柄」一行 → 重跑同一 `run.sh`）⇒ **rc=1**：`FAIL [02] 期望=0 实际=1`、`FAIL [27] 变更集越界`；`cp` 还原后 md5 与注入前相同、重跑 ⇒ 27/27 rc=0 回绿。主工作树执行 ⇒ `refusing to run in the main worktree`、rc=2。
**门控**：`make check-knowledge-refs` rc=0（脚本内 check 24；本记录写入后复跑 rc=0）、`git diff --check` rc=0。
**判定核验**：契约 L48 原文确为「返回 `1`/`0`」，全文「标准句柄/未打开/0/1/2」0 命中，§1/§2/§4–§6 亦无标准句柄语义 ⇒ 缺口成立、非实现 bug；其 Arm 出处亦只把入参限定为「previously opened file object」。
**file:line 抽核**：chipyard `…WumingSemi.cc.patch:513-516`、gem5 `src/arch/generic/semihosting.cc:327-337` + 注册补丁 `:42`、qemu `arm-compat-semi.c.patch:245-254`（`common_semi_std_out` 仅 `handle==1||2` 且未打开 ⇒ 0 走 EBADF）逐行对上；完成区 `:247-252` 指改动行区间，可接受。
**约束**：`git status -uall` 仅本任务书；契约与三引擎 md5 注入前后一致（0 改动）；候选 A/B/C 只列不裁、未动契约与引擎；完成区 18 行、本记录 ≤20 行、无运行期路径。
**判决：Accepted**（候选口径由用户裁定，本验收不代选）。
