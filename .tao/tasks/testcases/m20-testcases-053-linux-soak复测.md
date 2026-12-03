# m20-testcases-053: linux soak 复测（ISS-left-020/021/022 三态收口）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无硬执行依赖（知识依赖：`m20-linux-011/012/013/014/015` 已修多轮 Linux 链；`ISS-left-020/021/022` 为 M18 旧签名）
**可并行分片**：否（本地 QEMU 单机长跑 soak + 全量 suite，共享内核/initramfs 与 `.config`，单写者写面；不占节点）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（QEMU system `-M kaiwu-vast`，当前 master 最新内核/initramfs；`JOBS=48`（64×3/4）；长跑用后台 + 日志 + `*.EXIT`；不占节点）

## 用户裁定（2026-12-03）

> `ISS-left-020/021/022` 是 M18 时期（2026-11-29 前后）的低频问题；此后 Linux 链已修多轮（`m20-linux-011/012/013/014/015`），**这类小概率问题应重新测试**，不按旧样本继续挂 open。

## 背景

三者均为 M18 时期（`m18-linux-025/029` 前后）在旧 Linux 链上观测到的低频签名；此后 Linux 链已修多轮（`m20-linux-011` 页故障风暴卡死、`m20-linux-012` 内核 umon 主模型与异步上下半部、`m20-linux-013` 内核汇编 rd2/rd3/switch/ra0、`m20-linux-014` ra0 运行时回归、`m20-linux-015` Vast 用户 SP 与 MemRAS，均已合入 master）。本任务在**当前 master** 的最新内核/initramfs 上复测三者，按三态结论收口（关闭或保留 open + 现场）。

| issue | 签名 | 复测方式 | 复现抓证 |
| --- | --- | --- | --- |
| `ISS-left-020` | `--soak-strict` 极早停摆（`rc=124`、无 exit 行、无 probe-cases-done、无 irq 行、`kind=iss`；console 停在 `workingset(timestamp_bits)…` 之后、`M45 selftest begin` 之前） | `--soak-strict` 2000 启（或等价），逐启 console/rc 全归档 | QEMU monitor `info registers` + `cfx_smon`/`cfx_hart` 快照 |
| `ISS-left-021` | 全量 `run.sh` 中随机 case 的 `HOST_TIMEOUT`（用例名随机、形状一致；guest 无 `SUITE DONE`、`rc=None`、宿主 idle 120 s 才杀） | 全量 suite `run_suite.py` 至少 3 轮（或按频率 ≥6 轮） | QEMU monitor / `dadao_ticks`（是否推进） |
| `ISS-left-022` | `handle_softirqs` 内 `die=0xe4`/`pf-va=*`（`PTWMEM`，坏指针取数） | 随 soak 统计 `die=0xe4`/`pf-va=*` 样本 | `ip`/`rb4`/`va` + `handle_softirqs` 的 percpu 基址 |

## 范围

1. **020 复测**：`python3 tests/unit/linux/amb_window_probe.py --soak 2000 --soak-strict --jobs 48`（或等价入口）；`AMB_SCRATCH` 指向本任务运行期证据目录逐启归档 console、`M45_QEMU` 钉本机最新 QEMU 二进制（记 md5）。统计「极早停摆」次数（`kind=iss` 且 console 停在 `M45 selftest begin` 之前的 `rc=124` 启），与 `--soak-strict` 的静默自旋、`handle_softirqs die` 计数分开记。复现 ⇒ 抓 QEMU monitor `info registers` + `cfx_smon`/`cfx_hart` 快照。
2. **021 复测**：全量 `python3 tools/linux/suite/run_suite.py`（`--suite kselftest` 与 `--suite ltp` 均跑，或等价全量入口）至少 3 轮（若实测频率高则按频率 ≥6 轮）；统计随机 case 的 `HOST_TIMEOUT`（用例名、轮次、`stop_reason=idle`），逐轮 console 归档。复现 ⇒ 抓 QEMU monitor 快照 + `dadao_ticks` 是否推进。
3. **022 复测**：随上述 soak（与 020 同批或独立 soak）统计 `die=0xe4`/`pf-va=*` 样本（含 `pf-va=0x10`/`0x0`/`0x204002130f4` 等历史变体）。复现 ⇒ 抓 `ip`/`rb4`/`va` 与 `handle_softirqs` 的 percpu 基址。
4. **三态结论**（对每个 issue 独立给出）：
   - **关闭**：2000 启 + 3–6 轮全量**未复现** ⇒ `status: closed`、`closed_in: M20`、`resolved_by: m20-testcases-053`，结论注明「M18 旧签名，M20 Linux 修复后复测未复现」；
   - **保留 open**：复现 ⇒ 保持 `status: open`，附完整现场（monitor/console/寄存器），并给最小复现步骤与根因方向（非推测）。
5. **同步计数**：关闭 issue 后同步 `manifests/issues-counts.lock.toml`（`--update`）；`.tao/knowledge/issues-left.yaml` 的 `ISS-left-020/021/022` 条目按结论更新（`status`/`closed_in`/`resolved_by`，或追加复现现场）。

## 验收

1. 020：`--soak-strict` 2000 启真实 rc 与逐启 console 归档（红启逐启落盘）；「极早停摆」计数与 `--soak-strict` 的静默自旋、`handle_softirqs die` 分开统计，贴真实输出与退出码。
2. 021：全量 suite ≥3 轮（或按频率 ≥6 轮）真实 rc 与逐轮 console 归档；`HOST_TIMEOUT` 计数（用例名、轮次、`stop_reason`）贴真实输出。
3. 022：soak 内 `die=0xe4`/`pf-va=*` 样本计数（逐签名 `pf-va` 值）。
4. 三态结论逐 issue 落地，字段合法（关闭 ⇒ `status: closed`/`closed_in: M20`/`resolved_by: m20-testcases-053`；保留 ⇒ `status: open` + 现场）；`check_issues` rc=0（020/021/022 状态与字段合法）。
5. 复现时（若有）：monitor/console/寄存器快照完整落盘且结论写入任务书（非运行期路径则写结论 + 证据目录指针）；给最小复现命令与根因方向（非推测）。
6. 体例：不提交 git；证据脚本固定名 `run.sh` 落运行期证据目录（含复测命令、样本数、各签名计数、console 归档路径）；不改内核/测试语义；完成区 ≤30 行、无运行期路径；`git diff` 仅本任务书 + `issues-left.yaml` + 计数锁（若关闭）。

## 约束

- 独立 worktree（分支 `m20-testcases-053`）；不提交 git（本任务书由 architect 在开工分支提交，实现阶段不提交）；还原一律 `cp`+md5；证据脚本固定名 `run.sh` 在运行期证据目录内。
- 纯复测，**不改内核/测试语义**：不改 `components/linux/**`、`tests/**` 判据、`spec/`、`.tao/contracts/`、QEMU 模型；不改版本号；不套用 RISC-V/x86/ARM 经验（DADAO 页 64 KiB、大端）。
- 资源：本地 QEMU（不占节点）；`JOBS=48`（64×3/4，`free -g` 可用 <8 GiB 才降档并记次数）；长跑用后台 + 日志 + `*.EXIT` 标记，不在会话里干等；同一时刻一个长跑批。
- 逐启/逐轮 console 归档到**本任务运行期证据目录**（共享 scratch 会被并发会话覆盖）；QEMU 用本机最新安装根（记 md5），不覆盖共享安装根。
- 关闭 issue 属「台账 + 计数锁」变更，只动 `.tao/knowledge/issues-left.yaml` + `manifests/issues-counts.lock.toml`；合并后由主会话同步/冻结。
