# m20-spec-014: SYS_ISTTY 标准句柄（1/2）口径判定——契约缺口 vs 实现 bug（ISS-m20-281）

**模块**：spec
**项目里程碑**：M20
**依赖**：无（只读三引擎 semihosting 实现 + 契约；不依赖任何未合入分支）
**可并行分片**：否（诊断 + 候选口径单点；只读取证，不写引擎）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min；诊断取证 + 候选口径落盘，大概率无生产代码改动）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：
**待裁定**：

## 审阅记录
