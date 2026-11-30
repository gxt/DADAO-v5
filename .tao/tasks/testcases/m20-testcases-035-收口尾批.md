# m20-testcases-035: 收口尾批（等 029/033 合入后跑；含节点复跑 + LLVM RA + 收尾残留）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-029`（已验证）、`m20-testcases-033`（待验收/合入）
**可并行分片**：否（同属收口尾批，串行收口）
**预估**：3–4 h（可实现 5 条合计 ~6 h × 0.6 ≈ 3.6 h；另 4 条「随 soak 抓证」0 预估，只作复现指引）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（主控机；ISS-left-018 需节点窗口重跑）

## 背景

`m20-integ-007` 可自动处理项的收口尾批：必须等 `m20-testcases-029`/`033` 合入后跑（ISS-left-018 的节点 k0_boot_probe 复跑、以及任何与 arch 载体/探针相关的残留）。另收 3 条未归入 A/B/C 批的自动处理项（LLVM RA 统一、证据脚本根规则、gem5 futex EFAULT、gem5 周期表），以及 4 条「随 soak 抓证、不产生代码改动」的 linux soak 复现指引项。

## 接口规范（逐条）

**可实现（5 条）**

| id | 现码证据（file:line） | 要改 | 验收命令 |
| --- | --- | --- | --- |
| ISS-left-018 | `nodes.md §3.1` 记 2026-11-13 重装 8 步 rc=0、此后未复跑该探针；`tools/qemu/k0_boot_probe.py` 正例现丢弃 stderr | 节点窗口重跑 k0_boot_probe 正例并**保留 stderr** | 节点 `python3 tools/qemu/k0_boot_probe.py …` rc=0（绿则关）；红则贴 stderr 定位（贴节点日志） |
| ISS-425 | `components/llvm-project/patches/llvm/lib/Target/DADAO/DADAORegisterInfo.cpp.patch:44` 仍传 `DADAO::RBSP`；`.../MCTargetDesc/DADAOMCTargetDesc.cpp.patch:92` 已用 ra63（DWARF 255）；无 getRARegister 消费者 | 统一为 ra63 并加断言 | `grep -n 'RBSP' components/llvm-project/patches/llvm/lib/Target/DADAO/DADAORegisterInfo.cpp.patch` 统一；check-lit 不回退 |
| ISS-left-019 | `.opencode/agents/engineer.md`、`docs/Process-0*.md` 无「证据脚本按 git rev-parse --show-toplevel 推根、等于主工作树则拒绝」规则 | engineer/reviewer 规范各加一条 + 模板自带自检 | `grep -rn 'show-toplevel' .opencode/agents docs/Process-0*.md` 命中 |
| ISS-541 | `components/gem5/patches/src/arch/dadao/wuming_cycles.cc.patch:278` swym 仍 1u，`contracts/wuming-cycles.yaml:173` 为 1+N；gen_wuming_cycles --check 只比生成物↔yaml | 生成器按动态 N 落表（或该行加「被 swymCycles() 覆盖」注释）后重派生 | `grep -n swym components/gem5/**/wuming_cycles.cc.patch` 一致；`gen_wuming_cycles.py --check` rc=0 |
| ISS-m20-004 | `components/gem5/patches/src/arch/dadao/se_workload.cc.patch:4287-4297`(WAKE)、`:4299-4310`(REQUEUE) 不校验 uaddr（对比 WAIT:4265/LOCK_PI:4328 有 readGuestWord⇒EFAULT）；探针 requeue.neg-wake-woken 仍依赖 100 ms 停靠窗 | WAKE/REQUEUE 先 readGuestWord 判 EFAULT + 探针改确定性同步 | 未映射 uaddr 的 WAKE/REQUEUE ⇒ EFAULT（可达 FAIL）；探针不依赖时间窗 5/5 绿 |

**随 soak 抓证（0 预估，仅复现指引，不产生代码改动）**

| id | 复现指引 |
| --- | --- |
| ISS-left-009 | linux soak 出现 `die=0xe4 pf-va=0x0` 变体时，抓 `ip`/`rb4`/`va` 与 `handle_softirqs` percpu 基址 |
| ISS-left-020 | 极早停摆（rc=124，console 停 workingset 后）时，抓 QEMU monitor `info registers` 与 `cfx_smon/hart` 快照 |
| ISS-left-021 | 随机 case HOST_TIMEOUT 时，抓 monitor `info registers`、`cfx_smon cg15 rc3`/`cg16 rc17`、`dadao_ticks` |
| ISS-left-022 | `die=0xe4 pf-va=0x10` 独立签名复现时，抓 `ip`/`rb4`/`va` 与 `handle_softirqs` percpu 基址 |

## 协作与写者

- **等 `m20-testcases-029`/`033` 合入 master 后开工**（ISS-left-018 依赖 033 后的 k0_boot_probe 形态；029 已合入）。
- ISS-425 与 ISS-m20-004、ISS-541 落点涉 `components/llvm-project`、`components/gem5` 补丁：**与 M19 chipyard 会话及 B/C 批无同文件冲突**（llvm/gem5 补丁，非 chipyard），但组件补丁改动须按 `docs/Process-01` 重放/重建、跑 `check-patch-tree`。
- 4 条 soak 项不派实现，只随后续 linux soak 复现时按指引抓证，避免空转。

## 验收标准

1. 可实现 5 条逐条跑通「验收命令」，贴真实 rc；每条有可达 FAIL 自证（改坏 → 红 → `cp`+md5 还原 → 绿），证据 `run.sh`。
2. 组件补丁改动（425/m20-004/541）跑 `check-patch-tree` 对应组件段 0 problem + `make check-lit`/相关门控不回退。
3. 4 条 soak 项：任务书只记「复现指引 + 关闭条件」，不产生代码改动、不计预估。
4. 范围对账：`git status -uall` 只含列文件 + 任务书。

## 约束

独立 worktree（分支 = `m20-testcases-035`）；不提交 git；还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径；**新发现只能用预留号段 `ISS-m20-070`–`ISS-m20-079`（本件专用，按出现顺序取用；不得越段、不得与其它任务撞号）**。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
