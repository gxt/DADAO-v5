# m20-testcases-053: linux soak 复测（ISS-left-020/021/022 三态收口）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无硬执行依赖（知识依赖：`m20-linux-011/012/013/014/015` 已修多轮 Linux 链；`ISS-left-020/021/022` 为 M18 旧签名）
**可并行分片**：否（本地 QEMU 单机长跑 soak + 全量 suite，共享内核/initramfs 与 `.config`，单写者写面；不占节点）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待验收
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

## 完成区

**测试结果**：`run.sh --check --rounds 3` **25/25 PASS、rc=0**；soak 2000 启逐启 console 全归档；soak probe 自评 3/4（唯一 FAIL = M45 E4 失配，见新发现）；suite 3 轮 kselftest（PASS=10 ×3）+ 3 轮 ltp（PASS=14 ×3）全 rc=0。
**修改文件**：本任务书；`.tao/knowledge/issues-left.yaml`；`manifests/issues-counts.lock.toml`。证据脚本 `run.sh`（+ `count_boots.py`/`count_suite.py`）在运行期证据目录。
**验收结果**（linux 源 `dd4a5c3de`、qemu md5 `8fb1d5bb…`）：
- 样本：soak 2000 启（`--soak-strict --jobs 48`，内核 #3039）；suite 6 轮 18 启（内核 #3041–#3058，同源）。
- `ISS-left-020`：极早停摆 0/2000、静默自旋 0/2000（probe 自报 `kind=iss`=0 与独立计数一致）⇒ 未复现、关闭。
- `ISS-left-021`：`HOST_TIMEOUT` 0/6 轮（18 启全 `SUITE DONE`、0 `dadao: die`）⇒ 未复现、关闭。
- `ISS-left-022`：`die=0xe4` 0/2000、pf-va 样本 0（`K3 pf` 直方图为空）；suite 18 启 0 die ⇒ 未复现、关闭。
- `check_issues.py` rc=0（58 open / 128 closed）；三件均 `closed_in: M20`、`resolved_by: m20-testcases-053`。
- `run.sh --inject`：植入 1 例极早停摆 ⇒ 计数 1；移除 ⇒ 0（计数分支可达 FAIL）。
**复核**：第 1 轮 Accepted（2026-12-03；25/25、count_boots/count_suite 独立重算、注入 1⇒红/移除⇒绿）。
**新发现/坑**：① M45 E4 `irq-from-kernel` 在当前模型结构性不可满足（ADR-0066 D5：supv 不收硬件异步，`m45_note_irq` 只由用户态异步上半部调用），soak 2000/2000 红使 probe rc=1；与 020/022 签名无关，建议另立任务重定 M45 探针期望。② 12:13 的 3 例 `HOST_TIMEOUT` 是 m20-linux-011 合入（12:28）前样本；合入后（12:29 + 本任务 6 轮，同为宿主空闲单 QEMU）连续 7 次全量 0 例。③ 逐启归档 2000 份 console 体积可观，归档须按任务目录管理。
**遗留问题**：M45 探针 E4 失配未修（纯复测不改测试语义），建议由 architect 立项；其余无。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 首版 `run.sh` 的 checks 段含未定义函数与非法 `read < <(...)`，真实计数会报错 | ✅已修 | 重写为 `count_boots.py`/`count_suite.py` 两个独立计数器 + `key=value` 解析 | `bash -n` 通过；`--check` 25/25 PASS、rc=0 |
| F2 inject 自检用 `awk '{print $1}'`，取到整行 `total=2`，判据 want=1 got=total=2 | ✅已修 | 改 `sed` 提取 `early_stop`，并加「移除植入例 ⇒ 0」反向 | `--inject`：植入 1 ⇒ got=1、移除 ⇒ got=0 |
| F3 首版把 probe 的 `spin_reds = reds-window-softirq` 当「静默自旋」，把 2000 例 E4 红也算进去 | ✅已修 | 独立判据：已过 `M45 selftest begin`、无结尾、无 die；probe 的 FAIL 原样保留并单列 | `silent_spin=0`、`e4_red=2000` 分开；020 断言 want=0 got=0 |
| F4 证据集里放了未使用、未验证的 `capture_stall.py` | ✅已修 | 删除该文件与完成区引用（无复现，抓证路径未触发） | `run.sh` 不引用；证据目录无该文件 |
| F5 inject 阶段目录可能残留 | ✅已修 | 脚本次段 `rm -rf` 清理 | 运行后 `inject/` 不存在 |

### 第 1 轮 reviewer 验收

**重跑记录**（本人在任务 worktree 执行，命令 + 真实输出/退出码；证据脚本 = 运行期证据目录内的 `run.sh`）
- `run.sh --check --rounds 3` ⇒ `run.sh: 25 checks passed, FAIL=0`，`rc=0`（`grep '^\[FAIL\]'` 0 行）。
- `python3 tools/infra/check_issues.py` ⇒ `check_issues: 58 open, 128 closed (186 entries in 3 ledgers)` + `resolved_by / closed_in 约束 OK`，`rc=0`。
- `count_boots.py <逐启归档>` ⇒ `total=2000 early_stop=0 silent_spin=0 ran_selftest_end=2000 died=0 e4_red=2000 e4_die=0 pf_va=-`，`rc=0`；三类签名分计（极早停摆 / 静默自旋 / `die=0xe4`）各自独立字段。
- `count_suite.py <各轮>` ⇒ 6 轮全 `host_timeout=0 console_missing=0 stop_reason_bad=0`（kselftest `boots=4` ×3、ltp `boots=2` ×3，合计 18 启），`rc=0`；`--detail` 明细 6 轮均 `HOST_TIMEOUT none`。
- **样本真实性**：逐启 console 2000 份、md5 全异（2000/2000 unique）、全含 `Linux version … #3039` 与 `(qemu)` 收尾、全含 `M45 selftest: FAIL mask=0x71` 结尾；`kind=` 直方 2000 全 `kind=other`（probe 判据 `rc==124 ⇒ kind=iss`，故 020 自报 0 与独立计数互证）；qemu 实测 md5 `8fb1d5bb…` 与归档记录一致；linux 源 `dd4a5c3de` = 源树 HEAD。suite 6 轮 `.EXIT` 全 `rc=0`，summary `PASS=10 ×3` / `PASS=14 ×3`，18 启 console 全 `SUITE DONE`、0 条 `dadao: die`，内核构建号 #3041–#3058（18 个、同源 `gdd4a5c3de`）。
- **注入可达 FAIL**（独立注入，改动被测产物）：植入 1 份「停于 `M45 selftest begin` 之前」的真实 console ⇒ `count_boots` `early_stop=1`；重跑 `run.sh --check` ⇒ 4 条 `[FAIL]`（含 `ISS-left-020: 极早停摆 want=0 got=1`）、`FAIL=1`、`rc=1`；移除后重跑 ⇒ `25 checks passed, FAIL=0`、`rc=0`，归档 md5 快照前后同值（`6577dc01…`）。
- `run.sh --inject` ⇒ 27/27 PASS、`rc=0`（植入 1 ⇒ 1、移除 ⇒ 0），`inject/` 无残留；在主工作树执行 `run.sh` ⇒ `refusing to run in the main worktree`、`rc=2`（仓库根判据成立）。

**约束核验**：`git status --porcelain -uall` 仅 3 项（本任务书 / `issues-left.yaml` / 计数锁），未动 `tests/**`、`components/**`、`spec/`、`contracts/` 与 probe 判据（probe 自评 3/4 的 E4 FAIL 原样保留、未放宽）；未提交 git；无 `pkill -f`、无 checkout/restore/stash；任务书与本记录无运行期证据/构建/临时目录的具体路径；完成区 ≤30 行。三件均 `status: closed`/`closed_in: M20`/`resolved_by: m20-testcases-053`，计数锁 `issues-left.yaml` 28→25 open、5→8 closed，与 `check_issues` 输出一致。
**新发现归属**：`e4-irq-from-kernel` 2000/2000 红已在完成区「新发现① / 遗留问题」披露并判为 ADR-0066 D5 下结构性不可满足，主会话已在 `issues-m20.yaml` 登记 `ISS-m20-551`（open），非本件应修；未借此放宽任何判据。
**发现（文档级、不阻断）**：完成区「内核 #3041–#3057」实测为 #3041–#3058（18 启 18 个构建号），数字笔误。
**门控**：`make check-knowledge-refs` rc=1（基线红，与本件无关）——6 处命中全在 `m20-infra-029` 任务书，该文件本任务未改（`git status` 仅 3 项）、分支 HEAD 继承旧版，master 侧已改为通配写法（master 上同门控 rc=0、具体路径 0）；本任务书 0 命中。`check_issues.py` rc=0。合并前请主会话合入最新 master 再复跑。
**判决：Accepted** —— 验收各项在本人重跑下全部通过，硬约束无违反。
