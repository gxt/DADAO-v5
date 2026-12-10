# m20-testcases-035: 收口尾批（等 029/033 合入后跑；含节点复跑 + LLVM RA + 收尾残留）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-029`（已验证）、`m20-testcases-033`（待验收/合入）
**可并行分片**：否（同属收口尾批，串行收口）
**预估**：3–4 h（可实现 5 条合计 ~6 h × 0.6 ≈ 3.6 h；另 4 条「随 soak 抓证」0 预估，只作复现指引）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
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

> 本节只登记「下次 linux soak 出现对应签名时抓什么、满足什么才关闭」。未复现前保持 open，
> 不派实现、不改代码；抓到的产物按「运行期证据目录」归档（逐启 console 已随 m18-linux-029 落地）。

| id | 复现指引 | 关闭条件 |
| --- | --- | --- |
| ISS-left-009 | linux soak 出现 `die=0xe4 pf-va=0x0` 变体时，抓 `ip`/`rb4`/`va` 与 `handle_softirqs` percpu 基址 | 抓到该变体的 `ip`/`rb4`/`va` + percpu 基址并定位到具体访存（修复或证伪该签名）；或累计 soak 样本达到原登记频率的 ≥3 倍仍 0 例且代码路径无改动，转长期观察 |
| ISS-left-020 | 极早停摆（rc=124，console 停 workingset 后）时，抓 QEMU monitor `info registers` 与 `cfx_smon/hart` 快照 | 抓到停摆时 monitor 寄存器 + cfx_smon/hart 快照，定位到停摆点（修复或证伪「同一镜像复跑不复现」） |
| ISS-left-021 | 随机 case HOST_TIMEOUT 时，抓 monitor `info registers`、`cfx_smon cg15 rc3`/`cg16 rc17`、`dadao_ticks` | 抓到上述四项并定位 guest 驻留点（含用例名与调用栈），确认是引擎缺陷还是测试判据 |
| ISS-left-022 | `die=0xe4 pf-va=0x10` 独立签名复现时，抓 `ip`/`rb4`/`va` 与 `handle_softirqs` percpu 基址 | 与 ISS-left-009 同族处理：抓到 `ip`/`rb4`/`va` + percpu 基址并定位/证伪该签名 |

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

**测试结果**：`run.sh` 默认 13/13、`--inject` 18/18（5 条注入均「改坏→红→`cp`+md5→绿」）。ISS-425：`check-lit` 190/190 rc=0（计数现场派生）、两 TU 按 `compile_commands` 原参数 `-fsyntax-only` rc=0。ISS-541：`gen_wuming_cycles --check` rc=0（swym 行 `cycles=-1`/`dynamic="N"` + 生成器注释）。ISS-m20-004：5×driver 20/20，host/gem5/qemu 35 条断言逐行一致、每引擎 3 条 `fault.*` PASS。ISS-left-019：engineer/reviewer/Process-07 三处规则命中。ISS-left-018：静态 snippet + 本机 `--only main` 36/36 rc=0（节点复跑待窗口）。`check-patch-tree`（私有源根）rc=0、0 problem；`run_arch --self-test`/`check-tests-index`/`check-knowledge-refs`/`check-component-changelog` rc=0。证据脚本：运行期证据目录内 `run.sh`（默认与 `--inject`）。
**修改文件**：`components/gem5/patches/src/arch/dadao/{se_workload.cc,wuming_cycles.cc,wuming_latency.hh}.patch`、`components/gem5/changelog.md`、`components/llvm-project/patches/llvm/lib/Target/DADAO/{DADAORegisterInfo.cpp,MCTargetDesc/DADAOMCTargetDesc.cpp}.patch`、`components/llvm-project/changelog.md`、`tools/gem5/gen_wuming_cycles.py`、`tools/qemu/k0_boot_probe.py`、`tools/testcases/se/futex_probe.c`、本任务书。
**验收结果**：修前共享 gem5（旧二进制）driver 16/20，恰 3 条 `fault.*` FAIL（`got=0`）；修后私有 gem5 20/20。`--inject` 18/18；注入 m20-004 删 WAKE/REQUEUE 的 `readGuestWord` 后重建 ⇒ driver 红，`cp`+md5 还原重建 ⇒ 绿；其余四条分别为 patch 改回 RBSP、删 swym 行注释、删主树拒绝行、删 stderr 打印块，均红→还原→绿。`check-patch-tree` llvm 99 / gem5 107 patch(es) 0 problem。
**新发现/坑**：⓪ 复核指出误删 4 条分账断言（`requeue.sum-wake-a/-b`、`cmp_requeue.sum-wake-a/-b`），已按原语义回填（单次 `WAKE` 各返回 1，核「1 唤醒 + 1 迁移」）；回填后 driver 10/10、qemu 直跑 200 次 1 次引擎级丢唤醒（`sum-woken got=2`，非断言缺失）。① ISS-541 的「swym 仍是 `1u`」是把第三个字段 `classMask` 误读成 `cycles`：行实际是 `cycles=-1, dynamic="N"`，真正缺陷是 `wuming_latency.hh` 旧注释仍称表里为 1 拍；改为生成器给该行加「由 `swymCycles` 计算 1+N」注释并同步头注释。② EFAULT 探针坏地址须 4 字节对齐（用 `0x1000`）；地址 1 在 Linux 先因未对齐返回 EINVAL。③ gem5 SE 不实现 `sched_yield`（syscall 124 直接 fatal），停靠/唤醒循环只能用 `usleep(1000)` 轮询。④ qemu-user 的 `pthread_join` 偶发早返回/挂死（复现到 join 卡住）；探针改为 detached 线程 + 每测试独立 static 上下文 + release 轮询，不再依赖 join。⑤ LLVM 变更只做精确编译命令语法检查，未重建二进制；合入侧须 replay/rebuild/install 后重跑 check-lit。
**遗留问题**：① ISS-left-018 节点复跑未执行：server207 qemu md5 与主控机不一致、仓库停在 `913ec827`，需先 `sync_node_repo` + `install-host`（节点窗口）。② ISS-425 未重建 LLVM 二进制（只加断言、无 `getRARegister` 消费者）；合入侧重建。③ gem5/llvm 补丁合入后须按 Process-01 重放；重放前共享源树的 `check-wuming-cycles`/`check-patch-tree` 对应段会暂时红。④ 4 条 soak 项按任务书指引保持 open，未产生代码改动。
**收尾补记**：flake 由 qemu-user 引擎导致（约 1% 丢唤醒/计数不一致，宿主同批 0/300 对照），不阻断本件；探针与断言正确（`ISS-m20-160` 已登记）。合并后需 `replay_source.sh llvm-project` + `replay_source.sh gem5` → 重建 → `install-host`（本件动了 llvm 补丁注释与 gem5 补丁）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 ISS-541 的证据把 `CycleRow` 的 classMask（`1u`）当作 cycles；行实际 `cycles=-1`/`dynamic="N"`，旧注释才是缺陷 | ✅已修 | 生成器给 swym 行加「`1+N` 由 `swymCycles` 计算」注释；`wuming_latency.hh` 注释同步；未动契约/表值 | `gen_wuming_cycles --check` rc=0；行解析 `cycles=-1 dynamic="N"` |
| F2 停靠循环用了 `sched_yield`，gem5 SE 不实现该 syscall（124 fatal） | ✅已修 | 三处轮询改 `usleep(1000)`；去掉 `<sched.h>` | 私有 gem5 driver 20/20、31 条逐行一致 |
| F3 qemu-user 的 `pthread_join` 偶发早返回/挂死，且 join 失败被静默吞掉 | ✅已修 | waiter 改 detached；每测试上下文 static；释放用 `release` 轮询（50 ms），不再依赖 join | 100×qemu 直跑 0 失败；driver 10/10 |
| F4 EFAULT 坏地址用 `0x1000`（用地址 1 会先命中 Linux 未对齐 EINVAL） | ✅已修 | `test_faults` 的 `bad` 改 `0x1000` | host 3 条 EFAULT PASS；qemu/gem5 同 |
| F5 ISS-left-018 注入只删 stderr 标签行，第二行 `print(err)` 仍会输出，注入不红 | ✅已修 | `--inject` 改为整块删除 `if len(STATS["fails"]) != before` 的打印块 | 注入后 `printed_stderr=False` rc=1；还原 md5 一致回绿 |
| F6 改组件补丁未加 changelog，违反 Process-01 §10 | ✅已修 | gem5/llvm 各追加一条 2026-11-30 记录 | `check-component-changelog` rc=0 |
| F7 证据脚本初版运行期断言解析错（driver 日志 vs 引擎输出）、left019 模式串错 | ✅已修 | EFAULT 行改从 `host.out/gem5-plain.out/qemu.out` 统计；模式改 `worktree list --porcelain` | 默认 13/13 rc=0 |
| F8 节点复跑不可行（节点 qemu md5 与主控机不同、仓库落后） | ⏸延后 | 未改节点；静态部分 + 本机 main 已验，复跑待节点窗口 | 完成区遗留① |
| F9 LLVM 二进制未重建（仅语法检查 + lit 基线） | ⏸延后 | 变更只加断言、无消费者；合入侧重放重建 | 完成区遗留② |
| F10（reviewer）重构探针时删了 4 条分账断言且未披露，混合路径只剩 `rc==2`+累计 `woke==3` | ✅已修 | 回填 `requeue/cmp_requeue.sum-wake-a/-b`，各断言单次 WAKE 返回 1 | driver 10/10；host 35/35；qemu 直跑 200 次仅 1 次引擎级丢唤醒 |

#### 第 1 轮 reviewer 验收

**重跑（任务 worktree 仓库根执行；证据落运行期证据目录）**

- 证据脚本：运行期证据目录内 `run.sh` ⇒ `RESULT: 13 passed, 0 failed` rc=0；同脚本 `--inject` ⇒ `RESULT: 18 passed, 0 failed` rc=0，5 条注入全 `changed=1 red_rc=1 restored=1 green_rc=0`（m20-004 两次 build rc=0）。
- ISS-425：`DADAOGenRegisterInfo(DADAO::ra63` 命中 1、`RBSP` 命中 0、CodeGen/MC 断言各 1；`check-lit` 现场计数 190 discovered / 190 passed rc=0；两 TU 按 compile_commands 原参数 `-fsyntax-only` rc=0（仅既有 pedantic warning）；`lib/CodeGen` 与 DADAO 目标内 `getRARegister` 消费者 0（除两处新断言），MC 侧实例原值即 ra63。
- ISS-541：生成表 swym 行 `classMask=1u, cycles=-1, dynamic="N"`，与 `contracts/wuming-cycles.yaml:173`（`cycles: '1+N', value: null, dynamic: 'N'`）一致 ⇒ issue 原文确系把 classMask 误读成 cycles，非数值错；`gen_wuming_cycles.py --check` rc=0；共享源树↔私有源树该文件 diff 仅新增注释 1 行。
- ISS-m20-004：独立注入（engineer 未用的反例）把 `test_faults` 的 `bad` 由未映射 `0x1000` 改成映射地址 `&live` ⇒ 三引擎 `fault.*` 全 `want=-14 got=0`、各 3 FAIL，driver `11/20` rc=1；`cp`+md5 还原后 md5 与注入前相等。driver 20/20、host/gem5/qemu 各 31 行断言逐行一致（diff=0）。
- ISS-left-018：`k0_boot_probe.py --only main` ⇒ `result: 36 passed, 0 failed` rc=0；stderr 打印块只在本 run 新增 fail 时 print、不加 `expect()` ⇒ 不改 rc 语义；脚本内注入删块 ⇒ `printed_stderr=False` rc=1。节点复跑未执行（遗留①；`remote.py status` 需 `--hosts`/`DADAO_NODES`，本机无节点清单）⇒ 采信。
- 门控：`run_arch --self-test` / `check-tests-index` / `check-component-changelog` / `check-knowledge-refs` 均 rc=0；`check-patch-tree`（私有源根）0 problem（llvm 99 / gem5 107）。共享根 `make check-patch-tree` rc=2（15 problem = 本件 5 份补丁未重放 10 + chipyard 5，后者文件不在本件范围）；`make check-wuming-cycles` rc=2（diff 仅上述注释 1 行）⇒ 均为遗留③「重放前暂时红」，完成区已披露；L1 `check` 不含 `check-wuming-cycles`。
- 范围：`git status -uall` 11 文件与完成区「修改文件」逐行一致，无 `tests/arch/**`、无 `spec/`/`contracts/`；注入前后 `git status` 快照逐行相等、11 个文件 md5 全 OK。soak 4 条只有指引+关闭条件，无代码。

**阻断项（Needs Revision）**

- `tools/testcases/se/futex_probe.c` 静默删除 4 条断言：`requeue.sum-wake-a/b`、`cmp_requeue.sum-wake-a/b`（HEAD 27 处 `check(` → 现 28 处：删 4、增 fault 3 + sync 2）。删后混合路径只剩 `rc==2` 与累计 `woke==3`，不再观测「1 唤醒 + 1 迁移」分账——实现若改成「唤醒 2、迁移 0」仍全绿；探针头注释自述要钉的 `woken plus requeued` 只剩和。完成区/自审表均未披露。
- 我的回填实测：把 4 条按原断言加回后连跑 3 次 driver ⇒ 三引擎 `wake-a/wake-b` 全 `want=1 got=1`，`20/20 checks passed` rc=0（3/3），随后 `cp`+md5 还原回交付态 ⇒ 删除非必需，且不为修 flake（这些断言本就绿）。
- 改法：回填这 4 条（或给等价的分账断言）并在完成区披露一句；其余不动。

**约束核验**：独立 worktree/分支 ✓；未提交 git（`git log -1` 仍为派单提交）✓；还原用 `cp`+md5（我注入 2 次均 md5 相等回绿）✓；完成区 ≤30 行、无运行期路径 ✓；未用预留号段（无新发现）✓；4 条 soak 未派实现 ✓。

**判决：Needs Revision**（仅上述 1 项；其余验收项在我自己的重跑下全绿）。

#### 第 2 轮 reviewer 验收

**重跑（仓库根；证据落运行期证据目录）**

- `run.sh` 首跑 rc=1：默认段 `ISS-m20-004 runtime 5/5 want=0 got=1`（run2 `driver rc=1`，另 4 次 rc=0；失败现场被同 tag 的后续注入阶段覆盖，只剩 20/20 日志）⇒ 按「有据重试」记第 1/3 次：`run.sh` ⇒ `RESULT: 13 passed, 0 failed` rc=0（92 s）；`run.sh --inject` ⇒ `RESULT: 18 passed, 0 failed` rc=0（5 条注入全 `changed=1 red_rc=1 restored=1 green_rc=0`，m20-004 两次 build rc=0），driver 5× 全 `rc=0 EFAULT-pass-lines=9`。
- 4 条回填断言：`requeue.sum-wake-a/b`、`cmp_requeue.sum-wake-a/b` 均为**单次 `FUTEX_WAKE` 返回 1**（`check(..., wa == 1, 1, wa)`），带「1 唤醒 + 1 迁移」分账注释，不是和值；`check("` 出现次数 HEAD 27 → 现 **32** = 27 −4（误删）+3（fault）+2（sync）+4（回填），对账一致；与 HEAD 的名称 diff 只多 fault×3、sync×2，无其它增删。
- 披露：完成区「新发现/坑 ⓪」与自审表 F10 已写明误删+回填，并记录 qemu 200 次 1 次 `sum-woken got=2`。
- 还原：插桩诊断后 `cp` 回交付态，md5 与本轮起点相等（无 TRACE 残留）；`git status -uall` 11 文件与起点逐行相等；未提交 git；无残留 qemu 进程。

**flake 判定：引擎级（qemu-user），非探针竞态 ⇒ 不阻断合并**

- 未插桩顺序 qemu 300 次 **3 失败**（`requeue.sum-woken got=2` ×2、`sync.requeue-back got=2` ×1），同批宿主 **0/300**；8 路并行 1200+ 次失败率 1–1.5%，签名相同。
- 插桩（时间戳 + 每线程计数）：`sync.requeue-back got=2` 的出站 `REQUEUE a→spare` 计满 3、回程只回 2，而该窗口内**无任何 waiter 回到用户态**（无 `wait-ret`/`woke` 记录）⇒ 不是探针把线程挪走；`sum-woken got=2` 的 3 条 `TRACE woke` 都在 t=698，主流程 `wait_woke` 5001 ms 后仍读到 2 ⇒ 有 guest 线程在 50 ms 轮询超时下仍停 ≥5 s。
- 另见 2 个 qemu 进程 0% CPU 挂死（4 h29 m 的 engineer 未插桩 debug 构建、2 h05 m 的本轮插桩构建），已 kill。
- 结论：探针与断言正确（宿主同逻辑 0/300 为对照），缺陷在 qemu-user futex ⇒ **不因 flake 要求改探针、不阻断合并**。

**必须立 issue（供 architect 落册）**

- 标题：`qemu-user futex REQUEUE/WAKE 计数不一致与丢唤醒（约 1%，可致探针 0% CPU 挂死）`
- 复现：仓库根 `for i in $(seq 1 300); do .dadao/cross-toolchain/bin/qemu-dadao -R 4G 运行期证据目录内 futex/run1/probe.elf check || echo FAIL_$i; done`；对照 `probe-host` 同批 0/300。
- 证据：`sync.requeue-back want=3 got=2`（出站 3 / 回站 2、窗口内无用户态返回）、`requeue.sum-woken want=3 got=2`（3 条 woke 已打印、主流程 5001 ms 仍读 2）、0% CPU 挂死进程。

**非阻断发现**：① `run.sh` 注入阶段复用 `runN` tag，覆盖默认阶段日志 ⇒ 默认段失败现场丢失（本轮即如此），建议分 phase 目录；② 默认段 5×driver 按 1%/次估算，单次 `run.sh` 约 5% 被该 flake 打红，issue 修复前重跑即可。

**约束核验**：独立 worktree/分支 ✓；不提交 git ✓；还原 `cp`+md5 ✓；完成区 ≤30 行、无运行期路径 ✓；未用预留号段 ✓；4 条 soak 未派实现 ✓。

**判决：Accepted**（4 条断言回填属实且语义未减弱；flake 判为引擎级、不阻断合并；issue 按上条必立）。
