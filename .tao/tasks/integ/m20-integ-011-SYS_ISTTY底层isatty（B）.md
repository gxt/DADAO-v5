# m20-integ-011: SYS_ISTTY 底层 isatty（裁定 B，ISS-m20-281）

**模块**：integ
**项目里程碑**：M20
**依赖**：无（落实 `ISS-m20-281`；spec/契约先行，引擎随之）
**可并行分片**：否（跨 spec + qemu/gem5 两引擎共用同一期望值与证据 `run.sh` 收口；chipyard 只测试确认）
**预估**：6–8 h（spec/契约文本小改 + qemu 20–40 行 + gem5 ~10 行 + 三平台×两环境冒烟）
**档位**：大改（跨组件 spec+2 引擎；复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（组件补丁在私有树 apply/导出/构建，共享树只读；三平台冒烟按需派节点）

## 背景（用户 2026-12-03 裁定 B）

`ISS-m20-281`：semihosting 未打开标准句柄的 `SYS_ISTTY(1/2)` 三平台不一致——QEMU 对 `GuestFDConsole` 硬编码返回 1；chipyard RTL 用 `isatty(fileno(console))`（`+semiout=<file>` 时为 0）；QEMU 自己 `SYS_OPEN(":tt")` 后的句柄走 `host_isatty`。契约 `contract-semihosting §3` 现只规定「有效句柄」返回 `1/0`，未规定标准句柄 0/1/2 未打开时的取值，属契约缺口。

用户裁定（B）：**未打开的标准句柄 0/1/2 应返回底层设备/宿主 tty 的真实 isatty 结果**（不硬编码 1）。批准 `DADAO-22` **0.8.2 → 0.8.3**、`contract-semihosting` 同步 **0.8.3**。

## 范围

1. **spec/契约**：
   - `spec/Kaiwu-测试机运行环境.md §5.3` 服务表 `SYS_ISTTY (0x09)` 行补语义：有效句柄 → 该文件 isatty；**未打开的标准句柄 0/1/2 → 底层设备（宿主控制台/chardev）的真实 isatty**；已打开普通文件恒 0；句柄无效/未打开标准句柄时按底层设备判定。（注：semihosting 服务表在 `Kaiwu §5.3`，不在 `DADAO-22 §1`；`DADAO-22` 只承担版本锚。）
   - `contract-semihosting.md §3` `SYS_ISTTY (0x09)` 行同步上述语义。
   - 版本 **0.8.3**：`spec/DADAO-22` 头 + 附录新 `0.8.3` 段；`contract-semihosting` 头 + 附录 B 新条目。**SEE↔SBI 互锁**与 `Kaiwu` 册自身版本见「待裁定」。
   - `spec/.manifests.toml` 重算 `DADAO-22`、`Kaiwu`（及互锁涉及册，见待裁定）的 sha256。

2. **qemu**：`components/qemu/patches/semihosting/arm-compat-semi.c.patch`（或等价）把 `SYS_ISTTY` 接到 console chardev 的 `host_isatty`（20–40 行），去掉 `common_semi_std_out(1/2)` 的硬编码 `1`（现补丁第 245–254 行）。

3. **gem5**：`components/gem5/patches/src/arch/dadao/semihosting.{cc,hh}.patch` 或 `se_workload` 里按句柄映射宿主 fd，标准句柄 0/1/2 返回 `isatty(0/1/2)`（~10 行）。

4. **chipyard**：`WumingSemi.cc` 已是 `::isatty(::fileno(f))`，**0 改动**；只需测试确认。

5. **测试确定性**：钉死两种环境——pty（`script`/`openpty`，isatty=1）与普通文件重定向（isatty=0），三平台都按环境给确定结果，不依赖「当前终端碰巧是什么」。

## 验收

1. 三平台在 pty / 普通文件两种环境下的 `SYS_ISTTY(0/1/2)` 真值（pty ⇒ 1、普通文件 ⇒ 0；已打开普通文件句柄 ⇒ 0）。
2. 注入：把某平台改回硬编码/常量 ⇒ 对应环境红；`cp`+md5 还原 ⇒ 绿。
3. `check-contract-spec-facts` / `check-spec-drift` / `check-spec-changelog` / `check-manifests-guard` rc=0。
4. 证据 `run.sh`（固定写「运行期证据目录内的 run.sh」，自带注入→FAIL→还原→回绿并对账 md5）。

## 约束

跨组件（spec + qemu/gem5 引擎）：改 `components/**` 补丁在私有树 apply/导出/构建（`tools/infra/private_source.sh`）；独立 worktree（分支 `m20-integ-011`）、**不提交 git**（由 architect 收尾显式 staging 提交）；还原 `cp`+md5；完成区 ≤30 行、审阅记录每轮 ≤40 行；无运行期路径；新 issue 用 `ISS-m20-700`–`709`。

## 待裁定（由主会话转达用户）

1. **服务表位置**：父会话范围写「`DADAO-22 §1` 服务表」，但 semihosting 服务表实际在 `spec/Kaiwu-测试机运行环境.md §5.3`（`SYS_ISTTY 0x09` 行）。本件按事实落 `Kaiwu §5.3` + `contract-semihosting §3`。
2. **SEE↔SBI 互锁**：根 `README.md`「当前版本号」要求「SEE ↔ SBI 组内版本必须一致」；`check-spec-drift` 校验 `contract-semihosting`/`contract-see` 版本头 == README「SEE / SBI」已发布版本（现 0.8.2）。仅升 `DADAO-22`+`contract-semihosting` 到 0.8.3 会打破互锁、`check-spec-drift` 红。**需确认是否整组升 0.8.3**：`spec/DADAO-12`、`spec/DADAO-22`、`contract-see.md`、`contract-semihosting.md`、根 `README.md`「SEE / SBI」列（本件推荐此方案，保证门控全绿）。
3. **Kaiwu 册自身版本**：语义变更落在 `Kaiwu §5.3`（该册 0.4.8-rc，Machine 组）。按册内「有影响的小改 z+1」应升 0.4.9-rc 并记附录；用户未提及，待确认。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待 engineer 自审 / reviewer 验收后按轮次追加）
