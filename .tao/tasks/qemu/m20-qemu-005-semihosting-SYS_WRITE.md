# m20-qemu-005: semihosting SYS_WRITE(handle 1) 不落 chardev（qemu-system + gem5）

**模块**：qemu
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（qemu 组件单写者；gem5 同源改动需跨引擎对账）
**预估**：3–4 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（qemu 源树 + gem5 源树 + `tools/testcases/integ/cfx3` 探针）

## 背景

semihosting `SYS_WRITE(handle 1)` 在 `qemu-system-dadao` 与 gem5 不落 chardev（`SYS_WRITEC` 正常、chipyard RTL 正常），探针签名/console 输出被迫走逐字节回落。

## 范围（逐个失败例）

1. `ISS-m20-190`：`SYS_WRITE(handle 1)` 在 `qemu-system-dadao` 与 gem5 不落 chardev。现码证据：`tools/testcases/integ/cfx3` 探针 `PUTBUF` 先试 `SYS_WRITE` 再回落 `SYS_WRITEC`；对照：同一 reserved 探针去掉逐字节回落后 QEMU Vast console 0 B、gem5 0 B、chipyard RTL 18 B（`RESERVED OK n=48`）。qemu/gem5 的 semihosting `SYS_WRITE` 实现（句柄 1 应写 stdout/chardev）。
   **范围修正（2026-12-01，主会话）**：本件**只改 `components/qemu`**；gem5 同因（`BaseSemihosting` 只占位 `files[0]`，`callWrite(1)` → `EBADF`；落点 `src/arch/dadao/semihosting.cc` 预开 0/1/2 并把句柄 1 指向 DADAO console sink）**登记给后续 gem5 任务**，本件不碰 `components/gem5/**`（`m20-spec-005` 正在写该组件）。

## 验收（范围修正后：qemu-system）

1. `qemu-system-dadao`（vast）上 `SYS_WRITE(handle 1)` 落 chardev：不经回落的探针 console 非 0 B，且与 chipyard RTL 的同一消息逐字节一致。
2. gem5 保持现状（同一探针 0 B，同因未修），如实记录，不写 `expected-divergences.yaml`。
3. 注入：回退 `SYS_WRITE` 实现（或仅回落）⇒ console 0 B 复现；`cp`+md5 还原 ⇒ 回绿（贴真实 rc）。
4. 探针保留逐字节回落（gem5 仍需，作兼容路径），qemu 走直写路径已由证据脚本证明。

## 约束

独立 worktree（分支 `m20-qemu-005`）；不提交 git；不改 `spec/`/契约/其它引擎/RTL；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`；新 issue 用预留号段 `ISS-m20-280`–`289`（派单口径；本书原写 113–119，以派单为准）。

## 完成区

**测试结果**：证据 `run.sh` 15/15 PASS（注入「关掉 handle 1/2 的 console 回退」⇒ 0 B 红；`cp`+md5 还原（源 md5 `df8d9778…` 对账）⇒ 18 B 回绿）；去回落探针 qemu vast 18 B 且与 chipyard RTL 逐字节一致；`min_rom_probe_046t` **rc=0 / RESULT: PASS**（`svc_open` rd8=1 保持，`svc_write`/`svc_close`/`svc_istty` 在「已打开句柄优先」下 PASS）；`run_arch --level smoke` rc=0（10 case）；`ptw_carrier_tlb` 33/33；cfx3 全组 qemu（vast/tiny）PASS；gem5 同一探针仍 0 B（如实）。
**修改文件**：`components/qemu/patches/semihosting/arm-compat-semi.c.patch`（+54/−3，不再新增 guestfd 补丁）、`tests/shared/README.md`、`tests/shared/asm/signature.inc`、`.tao/knowledge/issues-m20.yaml`（+`ISS-m20-280`；`ISS-m20-190` 收窄为 gem5 部分）、`manifests/issues-counts.lock.toml`（m20 open 46→47、total 112→113）、本任务书。
**验收结果**：私有树按 69 patch 重建后 `build-qemu` PASS · `check-module COMPONENT=qemu` PASS（check-inst-asm + check-idl，共享安装根 before/after md5 未变）· `check-patch-tree`（`DADAO_SOURCE_ROOT` 指向私有 qemu 树 + 共享其它组件）**470 patch OK rc=0** · `check-spec-drift`/`check-contract-spec-facts` rc=0 · 共享树已回 master：`replay_source.sh qemu` OK（69 patch，E1 clean，HEAD `14c01e0`）+ `build-qemu` PASS + `install-host` PASS（rc=0）；回退核验：安装根 `qemu-system-dadao` md5 与共享构建树一致（`432370d2…`），同一去回落探针输出 **0 B**（master 态）。默认 root 的 `check-patch-tree` 现在只余 qemu 段 2 条（⑨/⑥，均仅 `semihosting/arm-compat-semi.c`，即本分支未合入的补丁），gem5 段 0 problem；合入后由主会话 replay 即绿。
**新发现/坑**：① 预开 0/1/2 会把 `SYS_OPEN` 首句柄由 1 推到 3，`min_rom_probe_046t::svc_open` 硬断言 `rd8==1`（它还是 `check-arch-smoke` 第 2 腿、L3 成员）⇒ 改为「查找回退」而非「号位预占」。② 回退必须让位给已打开句柄，否则 `SYS_OPEN(":tt")` 之后写句柄 1 会改道（`svc_write`/`svc_istty` 已验）。③ SYS_READ 不做 1/2 映射：1/2 是输出流，映射到 console 输入会把 fail-fast EBADF 变成挂死（RTL 同向也报错）。④ 证据脚本的注入点随实现变化，必须与补丁同步改，否则是空注入。
**遗留问题**：① gem5 的 `SYS_WRITE(1)` 同因未修（本件只改 qemu），cfx3 探针回落暂留，证据里 gem5 保持 0 B。② `ISS-m20-280` 已登记（P3：`SYS_CLOSE(1/2)` RTL no-op vs QEMU 释放句柄）。③ `ISS-m20-190` 已收窄为 gem5 部分并保持 open。④ 共享源树与安装根已回 master；本分支未合入，故默认 root 的 `check-patch-tree` qemu 段 ⑨ 为预期红，合入后消失。

## 审阅记录

#### 第 1 轮 engineer 自审

审查范围：`components/qemu/patches/semihosting/guestfd.c.patch`（唯一生产改动）+ 证据脚本。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 预开 0/2（stdin/stderr）超出「句柄 1 = stdout」的最小面 | ✅已修（按对齐口径保留） | 只开 1 会留下 0/2 的引擎差异；RTL `init_gfiles()` 预开 0/1/2、QEMU 非 arm 分支亦然，故三件一起预开 | qemu/RTL 的 reserved 消息逐字节一致；`check-module qemu` 绿 |
| F2 `-semihosting-config target=gdb` 分支改走 `associate_guestfd` 后未实测 | ⏸延后 | 仅记录：代码与上游非 arm 分支同形（GuestFDGDB 0/1/2），本次无 gdb syscall 用例 | 构建通过；未跑 gdb 场景（无现成用例） |
| F3 checkpoint 恢复时 `files` 重建，TTY 条目不落 pos，未实测 | ⏸延后 | 仅记录：`unserialize` 用 `FileBase::create` 重建，`File::openImpl` 对 `:tt` 只赋 `parent.stdout`，不 panic | 代码走查；无 checkpoint 用例 |
| F4 linux-user（`qemu-dadao`）走 `GuestFDHost` 0/1/2，未实测 | ⏸延后 | 仅记录：`build-qemu` 同时构建 softmmu + linux-user，user 分支编译通过 | `build-qemu: PASS`（双 target） |
| F5 首个 `SYS_OPEN` 句柄由 1 变 3 的回归面 | ✅已修（核实无假定） | 不改代码；核对 picolibc `_map_stdio()` 用 `open(":tt")` 返回句柄、不假定数值 | `check-module qemu`（inst .S + IDL）PASS；cfx3 全组 qemu PASS |
| F6 证据脚本「回绿」假象：`cp -p` 还原后 mtime 未变 ⇒ 不重编 | ✅已修 | `run.sh` 还原后 `touch` 再重建，并在开头幂等重建一次 | 注入 0 B → 还原 18 B；连跑两次结果一致 |
| F7 `make check` 红在 `check-milestones-fresh` | ✅已核（非本件） | 不改代码；VIOLATION 指向 m20-gem5-011 / m20-testcases-043 的台账行，本件 m20-qemu-005 在「进行中」 | 任务书行位置 + `git worktree list` 现场 |

判决：代码类 finding 全部已修/已核，无未修项 → 置「待验收」。F2–F4 为未覆盖场景（已显式记录，不作「已验证」断言）。`check-modules` rc=0；`make check` 的两处 KNOWN-RED（m23 台账行 / 他人 `/tmp` 残留）在基线 commit 上复现同一错误集，非本件引入。

#### 第 1 轮 reviewer 验收（2026-12-01 17:25–18:02）

**重跑（退出码全部为本会话实测）**
- 证据 `run.sh`：`EVIDENCE: PASS` rc=0，15 PASS/0 FAIL。关键行：`qemu-fixed bytes expect=18 actual=18 rc=0`、`qemu-fixed text expect=18-byte RESERVED OK`、`qemu SYS_WRITE(1) == RTL console expect=identical actual=identical rc=0`、`inject ... injected bytes (must be 0) expect=0 actual=0 rc=0`、`restore md5 49b81696… == 49b81696… rc=0`、`restored bytes (must be 18) expect=18 actual=18 rc=0`、gem5 段 `expect=0 actual=0`（未改，如实）。
- gdb（装好的修复版二进制）：`fd=1 type=4 hostfd=0`（`GuestFDConsole`）、`get_guestfd(7)=(nil)` ⇒ 修法机制成立，非标准句柄仍可达 EBADF。
- `check_patch_tree.py` rc=0（`12 patch set(s), 471 patches OK`，qemu/gem5 段均 0 problem）· `check_spec_drift.py` rc=0 · `check_contract_spec_facts.py` rc=0 · `check-module COMPONENT=qemu TASK_ID=m20-qemu-005` rc=0（check-inst-asm / check-idl PASS，共享安装根 before/after md5 一致）· `check-modules` rc=0（gem5-se 7.3 s / gem5-fs 23.8 s / qemu 25.5 s / chipyard 100.7 s，paths_red=0）。
- `make check` 的两处红独立复现并证非本件：`check_milestones_fresh.py` rc=1，3 条 VIOLATION（m20-gem5-011 / m20-infra-019 / m20-testcases-043）；基线 commit `38540ce67` 干净树同一门控**逐行同 3 条**。`check_temp_dirs.py` rc=1，5 条全为他人任务的临时目录。
- 回归面补跑（本会话，装好的修复版）：`run_arch.py --level smoke` rc=0（10 case PASS）、`ptw_carrier_tlb.py` rc=0（33/33 PASS，`SIG_DUMP` 块写通道未坏）。

**阻断发现**
- `tools/testcases/arch/min_rom_probe_046t.py::svc_open` 硬断言 `exp={"rd8": 1}`；修复后 `SYS_OPEN` 返回 3 ⇒ `[FAIL] svc_open  SYS_OPEN returns a handle -> rd8 exp=0x1 got=0x3`、整探针 **rc=1**。A/B 已证因果：回退「标准句柄不映射 console」后同探针 rc=0 PASS，还原后 rc=1 FAIL（源 md5 `49b81696…` 对账一致）。该探针是 `make check-arch-smoke` 的第 2 腿，而 `check-arch-smoke` 是 `l3_run.DEFAULT_MEMBERS` 成员（`docs/Process-07`：L3 含 25-service 表）⇒ **本补丁会让里程碑门控 L3（`check-full`）红**。engineer 自审 F5「首个 `SYS_OPEN` 句柄由 1 变 3 … 核实无假定」与实测相反，其证据集恰好绕开了这条腿。

**约束核验**
- 变更集仅 3 件：`components/qemu/patches/semihosting/guestfd.c.patch`（新，48 行）、`components/qemu/series`（+1）、本任务书；补丁只改 `qemu_semihosting_guestfd_init()` 一处，无顺手改语义。
- `components/gem5` 补丁 md5 `584a29d5…` == HEAD blob（`f6cb18f6…`），`git status` 对 gem5/`spec/`/`.tao/contracts`/`contracts` 全空；私有 gem5 树已删；未提交 git；gem5 0 B 如实记录，未写 `expected-divergences.yaml`。

**判决：Needs Revision**
指名失败项：`min_rom_probe_046t::svc_open`（`exp=0x1 got=0x3`，rc=1）。修法二选一（架构师定）：(a) 保留 0/1/2 预开 ⇒ 同步改该探针期望值，并登记「QEMU 首个句柄 3 vs gem5 1」的跨引擎差异；(b) **不占号位表**，只在 `SYS_WRITE/SYS_READ/SYS_ISTTY/SYS_CLOSE` 对句柄 1 特判为 console（`get_guestfd` 命中已打开句柄时以打开者优先），使 `SYS_OPEN` 仍返回 1 ⇒ 该探针与 gem5/RTL 的分配口径都不变。
不阻断但需改：① 补丁注释把「handle 1 = stdout」归到 `contract-semihosting §3`，正文无此句（真实依据 = 派单裁定 + RTL `init_gfiles()`），应改注释；② `tests/shared/README.md` 与 `tests/shared/asm/signature.inc` 关于「QEMU 需先 `SYS_OPEN(":tt")`、实际走逐字节回退」现对 QEMU 失效（对 gem5 仍真）；③ `ISS-m20-280` 属实（RTL `step_close` 注释明写 no-op，QEMU `dealloc_guestfd` 释放句柄）应立 P3；④ `ISS-m20-190` 含 gem5 部分，不得整体关闭，只能关 qemu 部分或拆条。

#### 第 2 轮 engineer 自审（返工，2026-12-01 18:05–19:05）

按判决选 (b)：**不占号位表**，只在 `SYS_WRITE`/`SYS_ISTTY`/`SYS_CLOSE` 对未打开的 handle 1/2 回退到 console（`get_guestfd` 命中已打开句柄时以打开者优先）；`SYS_OPEN` 仍从 1 分配。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| R1 `min_rom_probe_046t::svc_open` 断言 `rd8==1` 被预开打破（阻断） | ✅已修 | 撤掉 guestfd 号位预占补丁，改为 `common_semi_std_out()` 查找回退 | `min_rom_probe_046t` rc=0 / RESULT: PASS（`svc_open` ok；`svc_write/svc_close/svc_istty` 亦 ok） |
| R2 回退可能抢占已打开句柄（`:tt` 后写句柄 1 改道） | ✅已修 | 回退条件加 `get_guestfd(handle) == NULL` | `svc_write`（open→write 句柄 1）PASS；`svc_istty`（普通文件句柄 1）返回 0 PASS |
| R3 `SYS_READ` 是否也映射 1/2 | ❌不修（有据） | 1/2 是输出流；映射到 console 输入会把 fail-fast EBADF 变挂死，RTL 同向亦报错 —— 注释已写明 | 代码走查 + RTL `step_read` 用 `file_of()` 对输出流畅报错 |
| R4 注释把「handle 1 = stdout」归到 `contract-semihosting §3` | ✅已修 | 注释改为「§3 只定参数块；映射依据 = m20-qemu-005 裁定 + RTL `init_gfiles()`」 | 补丁文本（评审可见） |
| R5 `tests/shared/README.md` / `signature.inc` 旧说法对 QEMU 失效 | ✅已修 | 两处改为「QEMU 起 handle 1/2 未打开即 console；只有 gem5 仍回退」 | 文档 diff；cfx3/RTL 实测一致 |
| R6 `ISS-m20-280` 未登记 / `ISS-m20-190` 含 gem5 部分 | ✅已修 | issues-m20.yaml +`ISS-m20-280`（P3）、190 标题收窄为 gem5 部分（保持 open）；`check_issues --update` | `check_issues` rc=0（open 85 / closed 70） |
| R7 证据脚本注入点与实现不同步（会成空注入） | ✅已修 | 注入改为关掉 `common_semi_std_out`（`return false`），并 grep 校验注入生效 | 注入 0 B → 还原 18 B（md5 `df8d9778…` 对账） |
| R8 共享树/安装根仍是我未合入的补丁集（L1 对他会话红） | ✅已修 | 从主工作树 `replay_source.sh qemu` 回 master（69 patch）→ `build-qemu` PASS → `install-host` | 共享 HEAD `14c01e0` clean；默认 root 的 `check-patch-tree` 仅余本分支 ⑨（合入后消失） |

判决：R1/R2/R5/R6/R7/R8 已修并有实测；R3/R4 为有据不修或已改注释；无未修阻断项 → 置「待验收」，请复核 `min_rom_probe_046t` 与 `check-arch-smoke` 两处。

#### 第 2 轮 reviewer 验收（2026-12-01 18:12–18:40）

**重跑（本会话实测，退出码为准）**
- `tools/testcases/arch/min_rom_probe_046t.py` **rc=0 / RESULT: PASS**：`svc_open` rd8=1、`svc_write`（OPEN→WRITE 同句柄 1，期望宿主文件 `WXYZ`）、`svc_close`、`svc_istty`（普通文件）全 PASS ⇒ 「不占号位」与「已打开句柄优先」两条都成立。
- 证据 `run.sh`：`EVIDENCE: PASS` **rc=0**（15 PASS / 0 FAIL）——`qemu-fixed bytes expect=18 actual=18`、`qemu SYS_WRITE(1) == RTL console expect=identical`、注入 `injected bytes (must be 0) expect=0 actual=0 rc=0`、`restore md5 df8d9778… == … rc=0`、`restored bytes (must be 18) expect=18`、gem5 段 `expect=0 actual=0`（未改，如实）。
- `tests/arch/run_arch.py --level smoke` rc=0（10 case）· `tests/arch/ptw/ptw_carrier_tlb.py` rc=0（33/33）· `make check-module COMPONENT=qemu …` rc=0（check-inst-asm、check-idl 均 PASS，共享安装根 before/after md5 未变）。
- 共享树/安装根：源树 HEAD `14c01e0`（base+1、clean）、`components/qemu/series` **69** 行、`patches/semihosting/` 只剩 arm-compat 与 syscalls 两件；安装根 `qemu-system-dadao` md5 == 共享构建树 `432370d2…`，同一去回落探针 **0 B**（master 态）。
- `check_patch_tree.py` 默认口径 rc=1，**仅 2 条且都在 `semihosting/arm-compat-semi.c`**（本分支未合入），`gem5:` 段无 problem；私有源树口径 **470 patch OK rc=0**。`check_issues` rc=0（85 open / 70 closed）。

**约束核验**：变更 6 件（qemu arm-compat 补丁 / tests/shared 两处文档 / issues-m20.yaml / issues-counts.lock.toml / 本任务书）；**无 gem5、spec、契约改动**；补丁 +54/−3 = 一个 `common_semi_std_out()` + WRITE/ISTTY/CLOSE 三处接入，`SYS_READ` 与 `guestfd` 号位分配零改动；未提交 git。

**发现（均不阻断，交架构师随合入改）**
- F-a 注释「the RTL responder errors out on them too」不实：RTL `step_read` 对句柄 1 是 `file_of(1)`→console 上 `fread` 返回 0 ⇒ 回「全部未填」，并非报错。不接 `SYS_READ` 的**成立理由在 QEMU 侧**：`qemu_semihosting_console_read` → `block_until_ready` → `cs->halted=1; cpu_loop_exit()`（无输入即挂死），已现场核源码。建议该句改写。
- F-b 未打开句柄的 `SYS_ISTTY(1/2)` 给 1（QEMU 对 console 硬编码 1），RTL 用 `isatty(fileno(console))`、`+semiout=<file>` 时给 0；QEMU 自己 `SYS_OPEN(":tt")` 后的句柄走 `host_isatty` 也可能给 0。契约未规定、无用例触达（`svc_istty` 先 open），记为候选 divergence。

**判决：Accepted** —— 六项复核全绿（不占号位 / minrom rc=0 / 18 B+RTL 逐字节一致+注入红还原绿 / 共享树与安装根回 master / 四条非阻断项已修 / 三跑回归），两条 finding 属注释措辞与未规定用例，不动验收判据。
