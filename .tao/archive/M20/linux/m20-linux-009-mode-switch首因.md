# m20-linux-009: mode-switch 首因（用户 IP 以 supv 运行）

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-linux-008`（wedge 定位会先厘清 supv 通道；086 是 110 `die mode=2` 的候选首因，二者共享异常入口路径）
**可并行分片**：否（linux 组件单写者；与 008 同源树，串行）
**预估**：1–2 天
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 linux 源树）

## 背景

`m20-linux-007` 已把「用户 IP 以 supv 运行」从静默自陷改成具名停机（`die mode=2 code=0xef`），但 mode-switch 本身未修。这是退出意图类 mode-switch 缺陷的首因，也是 `ISS-m20-110`（die mode=2 code=0x82）的候选根源。

## 范围（逐个失败例）

1. `ISS-m20-086`：用户 IP 以 supv 运行（`PREVM=2` + 用户 SP，退出意图类 mode-switch 缺陷）；`m20-linux-007` 只把「静默入口自陷」改成「具名停机」（trap.S `.Lsupv_emergency_frame` 应急帧 + traps.c `dadao_dump_and_exit("supv entry frame off the kernel stack")`），mode-switch 本身未修。证据：`k4_stack_probe S7` 命中「SP 在内核栈之外」分支（`die mode=2 code=0xef`）。现码证据：`components/linux/patches/arch/dadao/kernel/{trap.S,traps.c}.patch` 应急帧路径。

## 验收

1. 定位恢复寄存器文件后 `escape cfx_umon` / `dadao_umon_enter` 的退出意图路径，修复用户态返回时的模式切换（用户 IP 不再以 supv 运行）。
2. 修后该场景不再具名停机、不再复现原静默死锁；`k4_stack_probe S7` 及新增的 mode-switch 探针 PASS。
3. 若与 `ISS-m20-110`（die mode=2 code=0x82）同根，说明并验证 110 的 die 随之消解；若不同根，明确二者边界（禁互相掩盖）。
4. 注入：还原 mode-switch 修复 ⇒ 具名停机/静默死锁复现；`cp`+md5 还原 ⇒ 回绿（贴真实 rc）。
5. 范围对账：改动仅限 `components/linux/patches/arch/dadao/kernel/**` 与本任务书；合入时 `replay_source.sh linux` → 重建 → `install-host`。

## 约束

独立 worktree（分支 `m20-linux-009`）；不提交 git；不改 `spec/`/契约/其它引擎；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`；新 issue 用预留号段 `ISS-m20-113`–`119`。

## 完成区

**测试结果**：`mode_switch_probe.py --inject` **24/24 PASS**（基线 9 + 注入红 6 + `cp`+md5 还原绿 9）；`k4_stack_probe --cases 7` **15/15**；`check-linux-k0` 146/146、`k2` 88/88、`k5` 149/149、`k6` 107/107、`switch-last` rc=0、`memras` rc=0、`check-config-pins` 84/84（均 rc=0；证据脚本 `run.sh` 汇总见「验收结果」）。
**修改文件**：`components/linux/patches/arch/dadao/{Kconfig.debug,kernel/process.c,kernel/trap.S,mm/k4_stack_selftest.c}.patch`、`components/linux/changelog.md`、`tests/unit/linux/mode_switch_probe.py`（新）、本任务书；运行期证据目录 `run.sh` 与 `logs/`。
**验收结果**：注入＝删掉 `dadao_umon_enter_user` 的 cfx 再建立后重建 ⇒ `dadao: supv entry frame off the kernel stack cause=CFXESC(0x8) … sp=<用户 SP>` + `dadao: die mode=2 code=0x82`，整机 rc=**0x82/130**；`cp`+md5 还原后重建 ⇒ 用户态 trap 回报 `prev_mode=0x0`、`K4 modesw done`、rc=**0**。证据脚本 `run.sh`（运行期证据目录）全量：**`summary: checks=9 fails=0`、`evidence: PASS`、rc=0**；`mode-switch-probe`、`k4-stack-s7`、`check-config-pins`、`check-linux-k0/k2/k5/k6/switch-last/memras` 的检查名/期望/实际/rc 逐项在 `logs/`。
**新发现/坑**：① 根因是 hart 的 `inner_cfx_code` 非按任务：睡在 S-mode handler（页故障取 `mmap_read_lock`/`GFP_KERNEL`）的任务把 hart 留在 `cfx_smon`，下一个返回用户的任务在恢复用户现场后被 `escape cfx_umon` 以 CFXESC 拒绝，supv 入口只能具名（`die mode=2 code=0x82`）——与 `ISS-m20-110` 的现场形态**同根**（其用户返回实例）。修复在写出口意图前读 `cfx_hart cg8 rc1`；smon/hart 先以 supv→supv `escape` 回 `cfx_umon`（与一次性的 `dadao_umon_bootstrap` 同一转移），再恢复现场并 `escape cfx_umon`。② 同根的另一实例（睡在 smon 的任务在别的任务把 hart 移到 umon 后恢复自身的 `escape cfx_smon`）**本次未修**：本修复会把 hart 从 smon 移回 umon，因而该实例会在 `escape cfx_smon` 处 CFXESC；其 SP 在内核栈、不会出现「off the kernel stack」，与 110 的现场可区分。建议立 `ISS-m20-114` 由后续承接（不在本件掩盖）。③ 私有树跑门控需 `DADAO_SOURCE_ROOT` 指到含 `linux` + 其它组件软链的私有 root，且**不得**把 DADAO 工具链放进 PATH（`check_toolchain` 的宿主 clang 对照会取到 target clang 而误红）。
**遗留问题**：②的 smon 恢复实例（建议 `ISS-m20-114`，P2）；生产路径未改 `trap` 返回，ADR-0066 D1/D2 不变。
**复核**：第 1 轮 Accepted（2026-12-03；24/24、15/15、注入 rc=130/还原绿）

## 审阅记录

#### 第 1 轮 engineer 自审

**审查范围**：`trap.S` 的 cfx 再建立分支与 S8 探针、`k4_stack_selftest.c` S8、`process.c` 钩子、`mode_switch_probe.py`、`run.sh`。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 出口意图写进 `cfx_umon cg5`，但 current cfx 可能是 `cfx_smon`：CFXESC 发生在用户 SP 已恢复之后 | ✅已修 | `dadao_umon_enter_user` 先读 `cfx_hart cg8 rc1`；smon/hart 以 supv→supv `escape` 回 umon 再写意图 | probe 24/24；注入红 `0x82` → 还原绿 |
| 未知 current cfx 若静默继续会掩盖错误 | ✅已修（保持响亮） | 未知分支跳回原路径，`escape cfx_umon` 必以 CFXESC 具名；不加兼容桩 | 代码审查（未知 cfx 超出模型，不构造） |
| 修复改写共享 `cfx_smon cg5`，可能破坏睡着的 smon 任务 | ❌不修（有据安全） | smon 任务在 `DADAO_TRAP_RESTORE_AND_ESCAPE` 先从自身帧重写四字意图 | 同根另一实例（内核 SP）登记遗留，避免混同 |
| probe 的 revert 只按文本定位，源码漂移会静默假绿 | ✅已修 | `FIX_START` 计数必 ==1；revert 后 md5 必变；restore 后 md5 必回原 | 注入段逐项 PASS；还原 md5 回 `ccf52773…` |
| `check_toolchain` 在我方 PATH（DADAO clang）下把宿主对照测成 target | ✅已修（环境） | 证据脚本/环境不把 DADAO 工具链加进 PATH | `check-linux-k0` 146/146（重跑） |

#### 第 1 轮 reviewer 验收

**重跑（仓库根执行运行期证据目录内的 `run.sh`，全量，不采信完成区）**：`summary: checks=9 fails=0`、`evidence: PASS`、**rc=0**（17:24:57→17:28:34；还原后再跑 17:35:10→17:38:41 同为 rc=0）。逐项真实输出：
- `mode-switch-probe` rc=0 ⇒ `mode_switch_probe: PASS (24 checks)`（=镜像构建 3 + 绿判 8×2 + 红判 5）；`k4-stack-s7` rc=0 ⇒ `k4_stack_probe: 15/15 checks passed, 0 failed`。
- 回归（现场计数，全跑非抽 3 项）：`check-linux-k0 146/146`、`k2 88/88`（B8/E15/X4/R7/G54）、`k5 149/149`、`k6 107/107`、`switch-last 4/4`、`memras 136/136`、`check-config-pins 检查 84 项失败 0`，各 rc=0。
- **注入现场（本人运行期日志）**：删 `dadao_umon_enter_user` 的 cfx 再建立块后重建 ⇒ `dadao: supv entry frame off the kernel stack cause=CFXESC(0x8) … sp=0x30000010000` → `dadao: die mode=2 code=0x82`，探针 `inject: whole boot rc == 0x82: want=130 got=130`；`cp`+md5 还原重建 ⇒ `K4 modesw report: prev_mode=0x0`、`K4 check modesw-prev-mode-user want=0x0 got=0x0 ok`、`K4 modesw done`、rc=0，md5 回 `ccf52773a018e7eb5339fad3e5f43359`。
- **证据脚本能失败（独立注入，非 engineer 自检）**：我先 `cp` 备份私有源树 trap.S 并记 md5 → 删修复块（md5 变 `eddc14ac705bfee59e1ee8834012d90e`）→ 重跑**同一** `run.sh` ⇒ `[FAIL] mode-switch-probe 期望rc=0 实际rc=1`（S8 六条红 + `inject: FIX_START count=0`）、`[FAIL] check-linux-k0`（K12 `apply-series … worktree is dirty; refusing (E1/E2)`）、`[FAIL] check-linux-k2`、`summary: checks=9 fails=3`、`evidence: FAIL`、**rc=1**；`cp` 还原 + md5 相等后复跑 ⇒ `checks=9 fails=0 / evidence: PASS / rc=0`。另：主工作树里执行 ⇒ `run.sh: refusing to run in the main worktree`、**rc=2**。
- 机器检查：`check_patch_tree --source-state linux` ⇒ `OK HEAD=d5ca3e9e8685 count=1 clean=True` rc=0；`check_patch_tree`（私有源根）⇒ `12 patch set(s), 476 patches OK` rc=0；`check-component-changelog` rc=0。

**约束核验**：① 根因/设计——读 `cfx_hart cg8 rc1`（ADR-0065 D5 规定的只读 current-cfx 视图；引擎侧同为 RO，仅作存在性佐证、非设计来源），以 supv→supv `escape cfx_smon`/`escape cfx_hart` 回 `cfx_umon`，与既有 `dadao_umon_bootstrap` 同一转移；对 `DADAO-12 §5.1`（`cfxha` 必须 == 当前 cfx、目标不得升权）、`§5.2` 步 4–5、`§5.3` 步 0–3 逐条吻合，**非照引擎调、无兼容桩**（未知 cfx 落回原路径，由 `escape cfx_umon` 具名 CFXESC）；ADR-0066 D1/D2 未改，未新增其它 cfx 入口（D6）。② S8 判据真钉 user——读 `cfx_umon cg4 rc0`（`excp_prev_run_mode`）`&0x3` 对 `DADAO_MODE_USER=0`；回退时 `got` 变 2 ⇒ 内核 `st_fail`，探针 6 条红（可达 FAIL，已实测）。③ 范围——`git status -uall` 仅 4 内核补丁 + `components/linux/changelog.md` + `tests/unit/linux/mode_switch_probe.py` + 本任务书；无 spec/契约/引擎/RTL；私有树 base+1 clean。④ 110 边界——完成区如实写「110 用户返回实例同根消解、另一 smon 睡眠实例本次未修」，未整体关 110（未动 issues 台账）。

**判决：Accepted**（验收命令块在本人重跑下全绿、约束无违反）。随附两条 finding：
1. **【阻断合入】分支基线停在 010 回退前**：本分支 `components/linux/series` 108 条（含 `arch/dadao/include/uapi/asm/ipcbuf.h.patch`，第 51 行），010 最新与 master 均 107 条、`grep -c ipcbuf` = 0；`merge-base(本分支, master)=aa0beca10`（早于引入 ipcbuf 的 `362c7bebc`）。**合入前必须 rebase 到 010 最新**，否则 squash 合入会把用户 2026-12-03 方案 B 已回退的 ipcbuf 重新带回 master；私有源树亦按 108 补丁建。
2. **【文档小错，收尾改】**遗留实例建议号写 `ISS-m20-113`，但 113 已被 `m20-chipyard-008` 的 verilator 孤儿占用；master `02a6cf7d0` 已按本件登记 **`ISS-m20-114`**（描述与完成区 ② 一致）。任务书第 37/38 行 `ISS-m20-113` ⇒ 改 `ISS-m20-114`。
