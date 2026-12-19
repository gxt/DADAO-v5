# m24-chipyard-012: RTL 页表物理访问失败按 PTWFAULT+PTWACCERR

**模块**：chipyard
**项目里程碑**：M24
**依赖**：`m24-chipyard-011`（同组件 RTL 单写者；串行）
**可并行分片**：否（同组件 RTL 单写者）
**预估**：2–3 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-19 裁定复审 #24：**按现行 spec（DADAO-12）修 RTL**（不改 QEMU/gem5），并且**不要在 RTL 中保留此类论证/ADR 决策注释**。

- RTL `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuWalker.scala.patch`：
  - L1/L2 页表地址 `addrReg` 不在 `inPtwMemory` 窗口（patch 行 345–348、390–391）或读 PTE 返回 `memRespError`（362–363、405–406）时调用 `respond(0.U, true.B, 0.U(16.W), walkCtx.va)` → 当前 `detail=0` 被 `WumingCore` 特例映射为普通 `CFXMEM`（`cause_info=VA`），注释 33–34/347 引用 `ADR-0062 D3` 论证「非 PTW core-internal fault」。
- 现行 `DADAO-12`（§2.2/§3.5/§4.5/§5.2）与 QEMU/gem5 已有实现：PTW 步进/读取页表项失败（含 PTE PA 越出允许物理窗口/物理访问失败）统一同步 cause `PTWFAULT`（`1<<15`）+ `cfx_ptw cg8 rc4` bit15 `PTWACCERR`，`cause_info` = **失败的 PTE 物理地址**（L1/L2 各自失败 PTE PA），不是 `CFXMEM`，不是 VA。
- 需同步检查 `WumingCore.scala.patch` 对 walker `r.detail === 0` 的特例分支（约 2770–2780）：改后 walker 的 PTW 故障不应再有 detail 0→CFXMEM 的路径；`enterMemFault` 仅用于真正非 PTW 路径（核内/路由拒绝/`ptw_enable=0`/翻译后物理地址不被 backing 等）。
- 注释清理：删除 GewuWalker/WumingCore 涉及本路径的论证型注释/`ADR-0062 D3` 决策引用（如「A page-table page outside ... plain CFXMEM (detail 0, ADR-0062 D3)」「A walker fault with detail 0 is the non-PTW class ... plain CFXMEM」）；注释只保留规范/契约事实、不变量与硬件约束，不写辩解/论证/§数字或 ADR 决策点。更大范围 RTL 注释清理见 `m24-chipyard-013`。

## 目标 / 范围

1. 等 `m24-chipyard-011` 合入后，用 `sdd/flow/private_source.sh chipyard m24-chipyard-012` 私有源/构建（不写共享源/构建/安装根）；先写失败复现（构造 PTBR/PTE 页 PA 落在允许窗口外、PTE 读总线错误场景，旧 RTL 产 `CFXMEM`/detail0/info=VA），确认失败。
2. 修改 RTL：`GewuWalker` 的 L1/L2 越窗与 `memRespError` 分支输出 `fault=true`、`detail=GewuPtwDetail.bit(PTWACCERR)`、`info=对应失败 PTE 物理地址`（L1 用 `addrReg`/对应 PA，L2 用 `addrReg`；注意 `addrReg` 在 `sL1Decide`/`sL2Decide`/wait 状态值稳定性），并核对 `GewuPtw`/`WumingCore` 处理把 `PTWFAULT`/`PTWACCERR`/cause_info=PTE PA/`excp_cause_ip`=指令地址正确写入；移除 `WumingCore` walker detail0→CFXMEM 特例（若其他路径仍可能 detail0 则明确防御/断言并披露）。`make_patch.py` 重导出补丁（禁手改），更新 `hdl/chipyard/changelog.md`；`series` 不变。
3. 更新/新增 RTL/arch 测试探针（复用/扩展 `hdl/tools` 或 `tdd/arch/ptw`）：PTE 页 PA 越窗（L1/L2）与读错误均断言 `PTWFAULT`+`PTWACCERR`+`cause_info=PTE PA`；既有 PTW 缺失/权限/A-D 回写失败/`CFXMEM` 非 PTW 路径不回归；私有 RTL 构建/单元仿真验证（日志/EXIT 真实，不只读代码）；注入红→`cp`+md5 还原重建回绿（禁 git checkout/restore/stash）。
4. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；门控 `check-chipyard-decode`/`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（共享源未 replay/并发基线红逐行归因；勿用裸 flock 包 make）。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；不干扰 longrace/其它任务。

## 验收标准

1. RTL 页表物理访问失败（L1/L2 越窗与 memRespError）按现行 DADAO-12 输出 `PTWFAULT`+`cfx_ptw cg8 rc4` bit15 `PTWACCERR`，`cause_info`=对应 PTE PA；非 PTW 的 `CFXMEM` 路径不回归；相关注释已删除/改为仅事实/契约指针。
2. 新测试覆盖双向不对称（旧 RTL 红→新绿），注入红→还原回绿；补丁非手改、`series`/版本未升、无 spec/contracts 越界；证据脚本与门控合规。

## 约束

- 允许改：`hdl/chipyard/patches/**`（私有树导出）、`hdl/chipyard/changelog.md`、必要 RTL/arch 测试资产、本任务书；不改 spec/contracts/QEMU/gem5/LLVM/内核；不升版本号；不 commit/push；不写共享源/构建/安装根。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
