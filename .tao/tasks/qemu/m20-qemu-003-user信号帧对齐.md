# m20-qemu-003: QEMU user-mode 信号帧对齐（`target_sigcontext` → 四组 2080 B）

**模块**：qemu
**项目里程碑**：M20
**依赖**：`m20-linux-003`（pthread cancellation 回归定位，已定根因在 QEMU 信号帧）；`m20-infra-003`/`m20-infra-004`（私有源树/私有安装根/模块级门控）
**可并行分片**：否（QEMU 组件写者；同一 `signal.c.patch`）
**预估**：2–4 h（实现 + 局部验证；**不含全量回归时长，回归另计**，见「回归面」）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有源树 `private_source.sh qemu` + 私有安装根 + 对应门控）

## 背景（ISS-left-015，`m20-linux-003` 定位结论）

`check-tset-libc-smoke` 单例 `regression/pthread_cond_wait-cancel_ignored` 稳定红（`guest exit 1, expected 0`，`pthread_cond_wait did not act on cancellation`）。`m20-linux-003` 定位：根因在 **QEMU user-mode 信号帧**，不在 musl / 内核 / 测试自身。

**机制**（取消丢失链条）：QEMU 投递 `SIGCANCEL` 时在 guest 栈上写 `rt_sigframe`，其 `uc_mcontext` 是 `struct target_sigcontext`。该结构**仍是旧形态 `{pc, rd[64], rb[64]}`**（三字段，无 `ra`/`rf`、无保留字），而 musl（自 `m14-infra-005`）与内核 uapi（`m14-linux-046`）已统一为四组 `{rd[64], rb[64], ra[64], rf[64]}` + 4 保留字（2080 B）。musl 的 `MC_PC` 是 `rb[0]`，它通过 `uc_mcontext` 读「中断地址」时，在旧布局里读到的却是 `rd`/`rb` 错位槽 ⇒ `pthread_cancel.c` 的取消区间 `[__cp_begin, __cp_end)` 恒假 ⇒ 取消永远不生效（cleanup 不跑 ⇒ `waiting` 不清零 ⇒ join 得非 `PTHREAD_CANCELED`）。

**三处真源**（仓库规范位置，均为补丁文件）：
1. QEMU 帧结构：`components/qemu/patches/linux-user/dadao/signal.c.patch` —— `struct target_sigcontext`（约 41–45 行）仍是 `{abi_ulong pc; abi_ulong rd[64]; abi_ulong rb[64];}`。
2. musl `MC_PC`：`components/musl/patches/arch/dadao/pthread_arch.h.patch` —— `#define MC_PC rb[0]`（`rb[0]` 即「中断地址」槽）。
3. 内核 uapi：`components/linux/patches/arch/dadao/include/uapi/asm/sigcontext.h.patch` —— `struct sigcontext { struct user_regs_struct regs; unsigned long __unused[4]; }`；`user_regs_struct` 定义于 `components/linux/patches/arch/dadao/include/uapi/asm/ptrace.h.patch`（四组 `rd/rb/ra/rf`，2048 B）。musl 侧同形佐证：`components/musl/patches/arch/dadao/bits/signal.h.patch`（`mcontext_t = {rd[64], rb[64], ra[64], rf[64]}`；`struct sigcontext { mcontext_t regs; unsigned long __unused[4]; }`）。

## 结构体布局与偏移（新旧对照，事实）

**旧（现 QEMU `signal.c.patch`，需改）**：
```c
struct target_sigcontext {
    abi_ulong pc;      // 独立 PC 槽（off 0）
    abi_ulong rd[64];  // off 8..519
    abi_ulong rb[64];  // off 520..1031
};  // sizeof = 1032 B；无 ra/rf、无保留字
```

**新（musl / 内核 uapi 统一，`m14-infra-005` / `m14-linux-046`）**：
```c
struct target_sigcontext {          // 对齐 kernel struct sigcontext
    abi_ulong rd[64];               // off 0..511    rd[0] = status（软件容器）
    abi_ulong rb[64];               // off 512..1023 rb[0] = ip（中断地址 / PC）
    abi_ulong ra[64];               // off 1024..1535 ra[0] = {RACNT, MRPTR}
    abi_ulong rf[64];               // off 1536..2047 rf[0] = FCSR
    abi_ulong __unused[4];          // off 2048..2079（保留字）
};  // sizeof = 2080 B
```

关键常量与偏移（用于断言，现场派生、不写死结论）：
- `sizeof(sigcontext) = 2080 B`（2048 B 寄存器文件 + 4×8 保留字）。
- `uc_mcontext` 在 `ucontext_t` 内偏移 **168**：`uc_flags(8) + uc_link(8) + uc_stack(24) + uc_sigmask(128)`。现有 `target_ucontext` 用 `__unused[1024/8 - sizeof(target_sigset_t)]` 补齐到 128 B 的写法不变，但 `uc_mcontext` 类型变大后整体偏移仍须落 168。
- musl `MINSIGSTKSZ = 2376` = 128 B `siginfo` + 2248 B `ucontext`（168 头 + 2080 sigcontext），即恰好一帧；改动后帧大小必须仍 ≤ 该下界（musl `sigaltstack()` 以 2376 为 `_SC_MINSIGSTKSZ` 地板，见 `bits/signal.h.patch`）。

## 修复要点（engineer 已验证方案，需在补丁内落实）

1. `struct target_sigcontext` 改为上述四组 + 4 保留字（2080 B）；`struct target_ucontext` 的 `uc_mcontext` 类型随之变大，偏移保持 168（`__unused` 补齐逻辑不变）。
2. `setup_sigcontext`：存四组（`rd`/`rb`/`ra`/`rf` 各 64 槽）后，**用 `env->pc` 覆写 `sc->rb[0]`**。**不能用 `env->rb[0]`**：`rb[0]` 是 IP 别名，只在异常入口刷新，信号投递时是陈旧的，会丢中断地址。
3. `restore_sigcontext`：取四组后 **`env->pc = sc->rb[0]`**，并同步 `env->rb[0] = env->pc`（别名一致性，见现补丁 122–123 行原逻辑）。
4. 顺带恢复 `ra`/`rf`：现状 `sigreturn` 不恢复 MemRAS / FCSR；新形态下四组整体往返（`ra`/`rf` 各 64 槽）后由 `do_rt_sigreturn` 写回 `env`（含 `env->ra`/`env->rf` 对应状态），恢复中断现场位对位。
5. 帧大小 `sizeof(target_rt_sigframe)` 随之由 1032 B 级变为 2080 B 级；`get_sigframe` 的 `framesize` 参数自动取 `sizeof(*frame)`，无需改，但须确认不破 altstack 下界（见上 2376）。
6. 本文件顶部「Scope note」注释须更新：去掉「M8 无 kernel、`mcontext_t.__gregs[129] = {pc, rd, rb}` provisional、不保存 RAS」的旧表述，改为与 musl/内核四组 uapi 对齐的说明（含 `rb[0]`=ip 语义）。

## 范围

- `components/qemu/patches/linux-user/dadao/signal.c.patch`（主改动；如结构拆分需要，可新增/拆分子补丁，但 `series` 增删必须自证且写进「修改文件」）。
- `components/qemu/changelog.md`（M20 追加本任务一条）。
- **不改** musl / linux / spec / 契约 / 其它组件；不升版本号。

## 验收（逐条贴真实 rc）

1. **单例 PASS**：`regression/pthread_cond_wait-cancel_ignored` 由 `exit 1` 变 `exit 0`（修前须先复现红、留 rc/log）。
2. **smoke 双档 rc=0**：`run_libc_test_smoke_user.py --link-mode static` 与 `--link-mode dynamic` 均 rc=0；失败集**只允许已登记 KNOWN-FAIL** `ISS-251`（strptime `%s`）/ `ISS-255`（flockfile-list），此例与其它用例不得新增红。
3. **`make check-tset-libc-smoke` rc=0**（`_locked-` 私有树入口，`DADAO_TEST_PROFILE=tiny`、static 档）。
4. **`regression/raise-race` 重复 100 次 0 丢信号**（每次 rc=0；现场计数 100/100，禁写死）。
5. **可达 FAIL 注入**：把存帧处「`env->pc` 覆写 `sc->rb[0]`」改成「用 `env->rb[0]` 代替 `env->pc`」⇒ 取消区间再次恒假、单例 `pthread_cond_wait-cancel_ignored`（或等价最小重放）**复现丢信号**；`cp`+md5 还原补丁 + 重建 ⇒ 回绿且 qemu 二进制 md5 与注入前全等。
6. **私有门控**：私有 `check-patch-tree` **qemu 段 0 problem**（判据取 qemu 段 assertion 数，不取全仓 rc，同 `m19-qemu-002`/`m20-qemu-001/002` 口径）；`check-component-changelog` rc=0；`check-qemu-forms` rc=0。
7. **证据 `run.sh`** 落运行期证据目录，覆盖 1–6 全段、`SCRIPT_RC`/`PASS`/`FAIL` 现场统计、注入/还原（`cp`+md5，还原后重建并回绿）。每条断言有可达 FAIL，禁恒真/禁同源自比。

## 回归面（另计时长，按主会话节点/预算安排，非本任务 2–4 h 内）

- **dynamic 档**：`run_libc_test_smoke_user.py --link-mode dynamic`（验收 2 已含，全量 dynamic 套件另计）。
- **`make check-idl`**（L2：IDL + QEMU 两方基线；qemu 为四方之一，需私有 qemu 腿）——QEMU 信号帧改动不影响 inst 签名/退出码，跑以证明无越界。
- **`make check-arch-smoke`**（L2：`tests/arch.yaml` level=smoke 代表集 + 25 svc + ptw/tlb carrier；qemu 腿）——证明裸机/异常路径未受信号帧改动影响。

以上三项回归时长取决于池深/节点，**不并入本任务预估**，由主会话在收尾时安排并另计。

## 约束

独立 worktree（分支 = `m20-qemu-003`）；不提交 git；只动 `components/qemu/**`（`signal.c.patch` + `changelog.md`）+ 运行期证据资产 + 本任务书；私有源树/私有安装根纪律照 `m20-infra-003/004`（共享树只读、不拿共享 gate lock）；完成区不写具体 `.work/**`/运行期绝对路径；还原一律 `cp`+md5；`series` 增删须自证。

## 完成区

**测试结果**：运行期证据 `run.sh` → `EVIDENCE: PASS=35 FAIL=0`、`SCRIPT_RC: 0`；私有 `build-qemu` rc=0（qemu md5 注入前/还原后同为 `63b978f6…`）；单例 shared 未修 qemu rc=1（复现红）→ 私有修复 qemu rc=0；smoke static rc=0（total 337：pass 335 / known-fail 2 = ISS-251+ISS-255 / fail 0 / blocked 0）；dynamic rc=1，错误集 = 基线（shared 未修）错误集去掉 `pthread_cond_wait-cancel_ignored` 后的子集（仅基线红 `malloc-brk-fail`）；`make check-tset-libc-smoke` rc=0（静态档）；raise-race 100/100 rc=0（现场计数）；私有 `check-patch-tree` qemu 段 0 problem（`12 patch set(s), 466 patches OK`）、`check-component-changelog` rc=0、`check-qemu-forms` rc=0。
**修改文件**：`components/qemu/patches/linux-user/dadao/signal.c.patch`、`components/qemu/changelog.md`（M20 追加一条）、本任务书；运行期证据目录内 `run.sh` / `sigframe-ip/minreplay.c` / `raise-race/run100.sh`（不入库）。
**验收结果**：
- 结构：`target_sigcontext = {rd[64], rb[64], ra[64], rf[64], __unused[4]}`（2080 B；`rb[0]`@512）；`setup_sigcontext` 存四组后用 `env->pc` 覆写 `sc->rb[0]`，`restore_sigcontext` 取四组后 `env->pc = sc->rb[0]` 并同步 `env->rb[0]`，`ra`/`rf` 一并往返；顶部 Scope note 改为四组 uapi 说明（`uc_mcontext` 仍 168、整帧 2376 B）。
- 可达 FAIL：注入「`env->pc`→`env->rb[0]`」后重建，等价最小重放（两个 pending 信号叠帧，第二帧 MC_PC 应为第一 handler 入口）rc=1；`cp` 还原 + md5 对账 + `touch` 重建后 qemu md5 与注入前全等，重放 rc=0、单例 rc=0。
- 基线红（非本件引入）：dynamic `regression/malloc-brk-fail` 在未修 shared qemu 上同样失败（与当前 libc.so 构建相关，TESTCASES-104t 有同类结论）；修复后错误集严格为基线子集，记 KNOWN-RED。
**新发现/坑**：① 本实现 `env->rb[0]` 在 SIGCANCEL 投递点与 `env->pc` 同步（TB 退出与 `restore_state_to_opc` 都写 rb0），单例改前红纯由布局错位；「用 rb[0] 丢信号」只在 `setup_rt_frame` 改写 `env->pc` 后未同步 rb0、紧接着再叠一帧时可达 ⇒ 注入用等价最小重放验证。② `cp -p` 还原会回退 mtime，ninja 会跳过重建导致二进制 md5 对不上；还原后须 `touch` 再重建。③ 证据目录位于共享 work root 软链下，`git -C <脚本目录>` 会解析到主仓；脚本必须以调用者 cwd 为任务根。④ 直接调驱动会撞其它会话的共享 writer guard（rc=75），需退避重试并记录次数。
**遗留问题**：dynamic smoke 的 `regression/malloc-brk-fail` 基线红（非本件、与 libc.so 构建相关）；`check-tset-libc-smoke` 代表集失效（`ISS-m20-034`）按任务要求未修。
**ISS-left-015 处置**：修复验证通过，可关闭（关闭动作由主会话执行）。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行审查 `signal.c` 的存/取四组、`rb[0]` 覆写与恢复路径（无未测分支）；`__unused` 清零；帧几何（2080 B / `rb[0]`@512 / `uc_mcontext`@168）由补丁文本重算 + 最小重放双重断言。发现与处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 证据脚本以脚本文档路径求仓库根，`.work` 软链把它解析到主仓（master 旧补丁）⇒ 首轮 5 项假 FAIL | ✅已修 | `ROOT=$(pwd)` + 任务根存在性 guard | static 段 15 项全 PASS；`466 patches OK`；几何 2080/512 PASS |
| F2 `cp -p` 还原回退 mtime ⇒ ninja 跳过重建，md5 对不上（实测 `4d40af2c…≠63b978f6…`） | ✅已修 | 还原后 `touch` 源文件再重建 | `restored qemu md5 equals pre-injection` PASS；前后均 `63b978f6…` |
| F3 其它会话 `install-host` 持共享 writer guard ⇒ 单例/smoke rc=75 | ✅已修 | 驱动调用统一 `retry75`（≤6 次、20 s 退避），raise-race 同 | 重试后 `EVIDENCE: PASS=35 FAIL=0` |
| F4 任务书假定注入单例必红；实测本实现 rb0 在该路径同步，单例仍 PASS | ✅已证实并记录 | 保留 `env->pc` 覆写（正确语义）；改用等价最小重放验证 | 注入后重放 rc=1、单例 rc=0；还原后重放 rc=0 |
| F5 dynamic smoke rc=1（`malloc-brk-fail`） | ❌不修（基线红） | 无 | 未修 shared qemu 同样失败；`dynamic introduces no new error` PASS |

#### 第 1 轮 reviewer 验收

**重跑（仓库根执行运行期证据目录内的 `run.sh`，我本人执行）**：`EVIDENCE: PASS=35 FAIL=0`、`SCRIPT_RC: 0`（rc=0，13 m21 s）。逐项：单例 shared 未修 rc=1 → 私有修复 rc=0；smoke static rc=0（337 = pass 335 + known-fail 2，fail/blocked 空，known-fail 基 `ISS-251,ISS-255`）；dynamic fixed rc=1 / baseline rc=1，错误集 fixed=`{malloc-brk-fail}` ⊂ baseline=`{malloc-brk-fail, pthread_cond_wait-cancel_ignored}`，`comm -23` 空 ⇒ 无新增红；`make check-tset-libc-smoke` rc=0；raise-race `ok=100 bad=0`，我另按 `rc-*.txt` 现场数行 = 100 行 / 非 0 行 0；注入段 `injected minreplay rc=1` → 还原 `source md5`、qemu md5 全等 `63b978f6…` → `restored minreplay rc=0`、`restored single rc=0`。
**私有门控**：`check-patch-tree` rc=0、stderr 0 行、`12 patch set(s), 466 patches OK`（`qemu: 69 patch(es)`，无 skip）；`check-component-changelog` rc=0；`check-qemu-forms` rc=0（PASS）。
**结构自算（不看注释）**：`rb@512 / ra@1024 / rf@1536 / __unused@2048`、`sigcontext=2080`、`target_stack_t=24`、`uc_sigmask+pad=128` ⇒ `uc_mcontext@168`、`ucontext=2248`、`frame=128+2248=2376`、`MC_PC@帧680`；与内核 `kernel/signal.c` 三条 `_Static_assert`（168 / 2048+32 / 128+2248）、`ptrace.h` 五条（0/512/1024/1536）、musl `pthread_arch.h` `MC_PC rb[0]` 逐项相等。
**代码核**：`setup_sigcontext` 四组后 `__put_user(env->pc,&sc->rb[0])`（确非 `env->rb[0]`）；`restore_sigcontext` `__get_user(env->pc,&sc->rb[0])` + `env->rb[0]=env->pc`；`ra`/`rf` 各 64 槽存取成对、`helper_ras_push` 在存帧之后 ⇒ 往返成立（代码核，无运行时观测，非验收项）。**交付物 == 被测物**：补丁正文 279 行与私有源树 `signal.c` 逐字节相同。
**独立注入（非 engineer 自检）**：`cp`+md5 备份补丁 → `target_sigcontext` 改回旧三字段 `{pc, rd[64], rb[64]}` → 重跑同一 `run.sh` → **7 条 FAIL**（`patch adds ra[64]/rf[64]/4 reserved words`、`old pc slot removed`、`geometry …`、`check-patch-tree rc/problems`），FAIL 段确认后我截停脚本；`cp` 还原 md5=`e8b74ca3…` 相等、`git status` 回到验收前快照三行；回绿见上条全量重跑。追加：同一 `minreplay.elf` 在**未修 shared qemu** rc=1、私有修复 qemu rc=0 ⇒ 该重放既能复现原布局缺陷、也能复现注入缺陷。
**engineer 第 2 点判定（成立）**：`setup_rt_frame` 存帧后才写 `env->pc=handler`，叠第二帧时 `env->rb[0]` 未同步 ⇒ 二者确有可观测差异；minreplay 读的正是 musl `MC_PC` 同一槽（帧偏移 680），属任务书明许的「等价最小重放」，**非绕判据**。同时如实记：该注入下单例仍 rc=0（投递点二者同步），验收 5 只由最小重放满足——完成区已如实写明，未粉饰。
**约束核验**：分支 `m20-qemu-003`、未提交 ✓；`git status -uall` 仅 3 行（`signal.c.patch` / `changelog.md` / 本任务书）✓；无 musl/linux/spec/契约改动 ✓；`series` 69 行且 diff 空 ✓；完成区 13 行 ≤30 ✓、无 `.work/**`/绝对路径 ✓；`make check-knowledge-refs` rc=0（0 具体 `.work/**` 引用）；验收前后快照 md5 对账一致（仅本任务书因本记录变动）。
**非阻断 finding（交 architect）**：① dynamic 唯一红 `regression/malloc-brk-fail` 已证为基线子集（未修 shared qemu 同样 exit 1、报错行同为 `[292/340] FAIL`），但按 AGENTS §4「完成区记 KNOWN-RED + issue」未见新登记 issue（现仅指向 `TESTCASES-104t` 既有归因）——收尾时补登记或明确豁免。② 验收 2 字面要求 dynamic rc=0，实际 rc=1（基线红），本判以基线子集口径放行。
**判决：Accepted**
