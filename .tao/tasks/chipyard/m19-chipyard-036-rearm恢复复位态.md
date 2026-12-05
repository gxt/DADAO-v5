# m19-chipyard-036: rearm 恢复复位态（RF/cfx），使 one-bitstream + rearm 达到 274/274

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-fpga-015`（12 例 ENV 现场）、`m19-chipyard-035`（rearm 链修复）
**可并行分片**：否（RTL/固件 + 板级）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**派发条件**：无

## 背景（用户 2026-12-05 裁定 B）

`m19-fpga-015` 全量 275 例在 **one-bitstream + `--rearm`** 协议下为 **PASS 263 / ENV 12 / FAIL 0**。用户裁定：**要求 rearm 协议也达到 274/274**，不接受「逐例重烧推得」的口径。

12 例 ENV（`ISS-m19-007`）根因：rearm 只清 mailbox/RACNT，不恢复复位态，导致下一例读到上一例残留：

- 窄写依赖入口零态（10 例）：`ld.t_rrii_rf`、`ldm.t_rrri_rf`、`lr.b.{ar,nn}`、`lr.t.{an,ar,nn}`、`lr.w.{an,ar,nn}`
- cfx 控制寄存器残留（2 例）：`cfxreg_deny_cfxperm`、`cfxtrap_deny_cfxperm`（影响 `escape_ciii_cfx`）
- 每例单独全新烧录全 PASS；两例链稳定复现第 2 例失败

## 目标

1. **定义 rearm 的复位语义**：明确 `--rearm` 应恢复哪些架构状态（RF `rd/rb/rf/ra`、cfx 控制/权限寄存器、CSR/fcsr、RAS 等）；与 spec（若有）或用户口径对齐，写入任务书。
2. **最小修复**（二选一或组合，按证据定）：
   - **固件/power 路径**：re-arm 分支在跳 ENTRY 前把上述状态清零/恢复复位值（可利用现有块写指令，给出周期代价）；
   - **RTL**：re-arm 触发一个局部复位脉冲，只复位 RF/cfx/CSR 状态，不动 SRAM/BootROM；
   - 若某些状态不应由 rearm 恢复，则改对应测试在入口显式初始化（需逐例说明理由，不能静默放宽）。
3. **验证**：one-bitstream + rearm 下 **274/274 PASS**（275 含新例；12 例 ENV 必须转 PASS），并跑 ≥40 例链与 13 例慢例回归。
4. 若改 RTL/固件：重出 BootROM canonical、重建共享 sim、重出 50 MHz bitstream（含 030/026/035/036），记录 md5/WNS。
5. 更新 `ISS-m19-007`（关闭或说明剩余）；周期表若变化按实测回填。

## 验收（逐条贴真实 rc/输出）

1. 修复前后对照：12 例 ENV 在 rearm 协议下 **12/12 转 PASS**；全量 275 = PASS 275/FAIL 0（或 274 子集 274/274）。
2. **可达 FAIL**：去掉修复/注入旧行为 ⇒ 12 例 ENV 重现；还原回绿。
3. 40 例链 + 13 例慢例（600/300 s 预算）无退化；单例语义不变。
4. 若改 RTL/固件：`check-patch-tree`（私有源根）、`--source-state`、`check-tiny-hmon`、`check-idl`、`check-chipyard-decode` 全绿；新 bitstream 记录 md5/WNS。
5. 不改 spec 正文/不升版本号/不提交 git；板上不上下电、`--max-reburn 3`；完成区 ≤30 行。

## 约束

独立 `git worktree` + 私有源树；板级单通道；证据脚本固定「运行期证据目录内 `run.sh`」；禁 `git checkout/restore/stash` 还原、`git add -A`、`pkill -f`；临时件放任务目录。
