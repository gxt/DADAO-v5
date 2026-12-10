# m20-testcases-044: S/U 故障处理程序不可取指（env 统一清源位）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（同文件 `tests/arch/common/env-{smon,umon}/env.S`，单写者）
**预估**：3–5 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

arch 的 S/U 载体 body 与故障处理程序都住在 `cfx_hmon` SRAM；同步异常进入 smon/umon 后当前 cfx 变 2/0，取指/写签名区/读 hmon cg4 按 cfx_hmon 对应模式行判权 ⇒ 不放开就 `CFXPERM`、失败路径自身死循环。`m20-testcases-034` 已按模式清源位修好 ptw，但 cache/time 等其它 S/U 载体仍有同类隐患。

## 范围（逐个失败例）

1. `ISS-m20-060`：S/U 故障处理程序不可取指的同类隐患——`tests/arch/ptw/ptw_carrier_tlb.py:_mode_prelude` 已修（`hmon_reset & ~src_bits`：smon `src_bits=(1<<0)|(1<<2)`、umon `1<<0`），但 `tests/arch/cache/`、`tests/arch/time/` 等其它 S/U 载体仍沿用旧式。现码证据：`tests/arch/common/env-{smon,umon}/env.S` 未统一清源位/放宽失败处理程序取指与签名区权限。

## 验收

1. 把「清源位/放宽失败处理程序取指与签名区权限」下沉到 `tests/arch/common/env-{smon,umon}/env.S`，使 cache/time（及同族其它 S/U 载体）的 smon+umon 故障处理路径可正常取指、写签名、读 hmon cg4。
2. 受影响 S/U 用例（cache-001..004、time-001/002 等，据现场枚举）在 qemu 上 smon+umon 全 PASS；gem5 atomic 同步核验，chipyard 腿不可跑则写明原因。
3. 注入：还原旧 env.S（不清源位）⇒ 对应 S/U 用例 `CFXPERM`/死循环红；`cp`+md5 还原 ⇒ 回绿（贴真实 rc）。
4. 范围对账：改动仅限 `tests/arch/common/env-{smon,umon}/env.S`（及必要的 per-carrier 调用点）与本任务书。

## 约束

独立 worktree（分支 `m20-testcases-044`）；不提交 git；不改 `spec/`/契约/引擎/RTL；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`；新 issue 用预留号段 `ISS-m20-350`–`359`（派单口径，收尾统一）。

## 完成区

**测试结果**：qemu S/U 全绿——ptw `--cfx 4` 20/20（smon、umon 各一轮；含 010/011/013 故障例；hmon 20/20 无回归）；cache-001/002（smon/umon；003/004 由 modes.yaml 显式 N/A）；time-001、umon-011、hart-002、pmem-002 各 smon+umon PASS；env fail-closed 探针（env/body 在 cfx_hmon SRAM）smon=`0xE1`、umon=`0xE0`。gem5（atomic）同批代表例 + 两个探针 PASS（ptw 全 20 例 smon/umon 另跑一轮亦 20/20）。注入-1（`ENV_HMON_SRC_OPEN`→0）：ptw-010 smon / ptw-011 umon rc=1、两探针 TIMEOUT；注入-2（`ENV_SMON_HV_MASK` 不清源位 0）：仅 smon 探针 TIMEOUT（umon 不受影响）；`cp`+md5 还原 ⇒ 全回绿。
**修改文件**：`tests/arch/common/env-smon/env.S`、`tests/arch/common/env-umon/env.S`（按模式清 cfx_hmon/cfx_smon 的源位 + 逐类回读校验）；`tests/arch/ptw/ptw_carrier_tlb.py`（删掉载体自带的同类放行，改由公共 env 承担）；`tests/arch/common/env-README.md`、`tests/arch/ptw/README.md`（文档同步，越界披露）；本任务书。证据 = 运行期证据目录内 `run.sh` + `probe_failclosed.py`。
**验收结果**（真实输出摘录，见 `run.sh` 的 46 条 `[PASS]`）：
- `[PASS] qemu-ptw-smon 期望 rc=0/qemu PASS=20 实际 rc=0 PASS=20 FAIL=0`（umon 同）
- `[PASS] run_arch --self-test 期望 rc=0 实际 rc=0`；`check-tests-index`、`check-knowledge-refs` 同（rc=0）
- `[PASS] inject-ptw-010-smon 期望 rc!=0 实际 rc=1`；`inject-ptw-011-umon` 同
- `[PASS] 还原-1 对账 期望 md5 与注入前一致 …`；`run.sh: PASS（全部检查通过）`
**新发现/坑**：① hart/pmem 的 S/U 载体**不走** common/env（自含 flat bin：body 在 PA RAM、模式切换由载体自理）⇒ 本修法对它们无行为影响，「至少 hart/pmem 各 1 例」只能作回归、不能作本修法的见证（见证 = ptw/cache/time/umon-011 + 探针）。② cache/time 的 S/U 用例在修前就是绿的：其 body/自装 handler 以 cfx_hmon **self**（源 3）跑；真正命中该掩码的是「env/body 住在 cfx3」的 ptw 与 env 自己的 fail-closed 处理程序。③ 只放 cfx_hmon 不够：`env_supv_fault` 在 hypv（当前 cfx = 0）把签名写进 **cfx_smon SRAM**，须再放 cfx_smon 的 hypv 行（撤掉 ⇒ TIMEOUT）。④ 探针镜像形态决定真假：env 放 PA RAM 时取指不经过 cfx 掩码（撤放行仍绿＝假绿），必须按 ptw 载体搬进 cfx3 才能验证。⑤【F1】新宏 `ENV_OPEN_SRC_RC/ROW` 在两个 `env.S` 各写一份，与 `env-README`「只留一份宏块（`cfx_perm.inc`）」口径冲突 ⇒ 后续收进共享 include（本轮为守范围未动）。⑥【F2】掩码为整值写而非 RMW：现固件不写这些 rc 故无丢失；将来固件预置会被覆盖 ⇒ 建议改 RMW 或在 README 注明前提。⑦【F3】一次 `qemu-ptw-smon` 在 `platform.py::_collect` 写 `run.log` 时 `FileNotFoundError`，实测另一会话（`m20-spec-005`）共用同一共享安装根与运行期用例产物树 ⇒ 重试 1 次即 20/20、与本次改动无关；建议该产物树按会话隔离或加锁。
**遗留问题**：待裁（spec）：monitor 上下文执行「别的 cfx 上的代码」是否需 spec 明确「异常入口不得破坏处理程序取指/取数」；当前只按掩码放行，未改 spec/契约。chipyard 腿不可跑：RTL 的 S/U 承载不走 common/env（`*_rtl.S` 自含），且 cfx4 在 Vast RTL 无 S/U 行（`DIV-09`）⇒ 本改动无 RTL 见证（`--platforms chipyard --mode smon` 按 DIV-09 记 GAP）。

## 审阅记录

#### 第 1 轮 engineer 自审

自主逐行审查了 `env-{smon,umon}/env.S` 的新增宏/调用点、`ptw_carrier_tlb.py` 的删改、`env-README.md` 的表格与证据脚本。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 宏把 `\rc` 传成数字 ⇒ `cfx2rd …, 3` 非法操作数（env 装配 rc=1） | ✅已修 | 宏加 `idx` 形参：寄存器名走 `\rc`、行/rc 编码走 `\idx` | 010/011 smon+umon rc=0 |
| F2 只回读 `rc1`/`rc3`、`rc2` 写了不校验（有写入无证据） | ✅已修 | 抽 `ENV_OPEN_SRC_RC` 逐类回读 rc1/rc2/rc3 | 全量 S/U 绿；gem5 同 |
| F3 误以为「写签名区」也归 cfx_hmon 行：`env_supv_fault` 实际写 **cfx_smon SRAM**（行 3、源 0）⇒ 只放 hmon 时 0xE1 仍死循环 | ✅已修 | 加 `ENV_SMON_HV_MASK` + `ENV_OPEN_SRC_ROW cfx_smon, 2, 3` | 探针 smon 0xE1；撤该位 ⇒ TIMEOUT |
| F4 `ENV_HMON_SRC_OPEN` 用 `.ifndef` 会变成驱动可 defsym 关掉的后门 | ✅已修 | 改普通 `.equ`（只有改源才能关，注入用 sed） | 注入-1/2 均 sed 命中且 md5 变化 |
| F5 探针最初用 `check_mode_env` 形态（env 在 PA RAM）⇒ 取指不过 cfx 掩码，撤放行仍绿（假绿） | ✅已修 | 改用 ptw 载体的拷贝 stub 形态（env/body 搬进 cfx3） | 撤 umon 放行 ⇒ umon 探针 TIMEOUT |
| F6 证据脚本把 `arch-umon-011` 的 gem5 腿算成红：驱动本就 fail-closed（只接 QEMU） | ✅已修 | 改为边界检查（直调驱动，期望 rc=2 + 具名消息） | `[PASS] gem5-umon-011 … rc=2` |
| F7 注释/文档仍写旧宏名与旧归属（`_mode_prelude`） | ✅已修 | 同步 env.S 头注释、env-README、ptw README | `grep -rn ENV_OPEN_HMON tests/` 无命中 |

#### 第 1 轮 reviewer 验收

**判决：Accepted**（大改档；本会话独立重跑证据脚本 46/46 PASS、独立注入两次均红、还原回绿；F1–F4 为非阻断）

**重跑记录**（本会话执行，分支 `m20-testcases-044`，未提交 git）
- 重跑运行期证据目录内 `run.sh` ⇒ `run.sh: PASS（全部检查通过）`，`[PASS]=46 [FAIL]=0`；与 engineer 的 `run.out` 46 条逐行一致（含 `qemu-ptw-smon … PASS=20 FAIL=0`）
- `run_arch --cfx 4 --mode smon --platforms qemu --cache-model off` ⇒ `PASS（20 case × 1 平台）` rc=0；`--mode hmon` ⇒ 20 case rc=0（完成区「hmon 20/20」属实）
- 探针（env/body 由 ptw 拷贝 stub 搬进 cfx3，`ENV_BASE=0xfff_0000_2000`，cfxha=3）⇒ smon `0xE1`、umon `0xE0`，rc=0
- 静态：`run_arch --self-test`、`check-tests-index`、`check-knowledge-refs` 均 rc=0
- **独立注入-1**：自行把两 env 的 `ENV_HMON_SRC_OPEN`→`0x0`（md5 `385b4aca→ec0f4d2c`、`78b9916f→bf93a01e`）后**重跑同一 `run.sh`** ⇒ `EXIT=1`、`[FAIL]=16`（qemu/gem5 的 ptw-010/011 全红、两平台探针 TIMEOUT、脚本自检「注入-1 未落地」亦红）；`cp` 还原 + `md5sum -c` OK ⇒ 回绿（smon 20/20、探针 `0xE1`/`0xE0`）
- **独立注入-2**：只撤 `ENV_SMON_HV_MASK` 清位 ⇒ smon 探针 `TIMEOUT`、umon 探针仍 `0xE0`（该项特异、非泛红）；还原后 smon `0xE1`

**语义核（对照 `spec/DADAO-12 §3.1/§3.3/§3.4`、`contract-see §3/§6.1`，逐行）**
- 行号与位序：`cg0`=user、`cg2`=supv、`cg3`=hypv；`rc0–rc3`=`cfxtrap/cfxmem/cfxreg/cfxexe`、位=源 cfx、`0=允许`、self 只绕 cfx 轴 ⇒ 与实现一致
- env-smon：`cfx_hmon` 行 2+3、`0x7FFF…F7 & ~0x5`（源 0/2）；env-umon：`cfx_hmon` 行 0+3、`& ~0x1`（源 0）——**与被删的 ptw `_mode_prelude` 行号+取值逐字等价**，「下沉」忠实、未另立口径
- `cfxtrap`（rc0）未放宽 ✓（收尾/回落均 self 或当前 cfx）
- 「只放 hmon 不够」成立：`env_supv_fault` 经 `cfx_umon cg2 rc14=3` 在 hypv 跑、当前 cfx=0，签名区缺省 `0x0bff_0000_1000` = cfx_smon SRAM ⇒ 必须放 `cfx_smon` 行 3 源 0（注入-2 实测红，见上）
- ptw 载体已无自带放行（`grep hmon_reset|src_bits|cfx2rc(3,` 零命中），只剩 umon 的 L1 HSJU 预置 ⇒ ptw 现在依赖 env（注入-1 下双平台 ptw-010/011 全红即证）

**范围/约束**：`git diff --name-only` = 6 项（两 `env.S`、两 README、ptw 载体、本任务书）；无 `components/**`/`spec/`/`contracts/`/`tests/arch.yaml`/`Makefile` ✓；完成区 13 行、无运行期路径 ✓；hart/pmem 载体 `grep` 无 `common/env` 引用、`ENTRY=0x0010_0000`（PA RAM）⇒「只作回归不作见证」成立且完成区已写清 ✓

**非阻断 finding**
- F1 `ENV_OPEN_SRC_RC/ROW` 在两个 `env.S` 各写一份，与 `env-README`「只留一份宏块（`cfx_perm.inc`）」的口径略冲突 ⇒ 建议后续收进共享 include（本轮为守任务书范围未动共享块）
- F2 掩码为**整值写**而非读-改-写：现固件不写这些 rc 故无丢失；将来若固件预置掩码会被覆盖 ⇒ 建议改 RMW 或在 README 注明前提
- F3 一次 `qemu-ptw-smon` 在 `platform.py::_collect` 写 `run.log` 时 `FileNotFoundError`（用例目录被清）⇒ **环境/并发干扰**：实测另一会话 `m20-spec-005` 的安装根软链指向**同一共享安装根**、正并行跑 `run_arch --cfx 4`（共用同一运行期用例产物树）；与本次改动无关（只改 `.S` 掩码），**重试 1 次即 20/20**；建议把该产物树按会话隔离或加锁
- F4 号段：任务书 `113`–`119` vs 派单 `350`–`359`；`issues-m20.yaml` 现最大 `ISS-m20-320`、两段均空 ⇒ **建议统一用 350–359**（派单口径 + 号段单调），architect 收尾时改任务书该行

**待裁**：monitor 上下文取指/取数是否需 spec 明确（本轮未改 spec/契约，按任务书登记）；chipyard 腿不可跑（`DIV-09` + RTL 自含载体）已在完成区写明。

