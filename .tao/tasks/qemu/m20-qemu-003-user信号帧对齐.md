# m20-qemu-003: QEMU user-mode 信号帧对齐（`target_sigcontext` → 四组 2080 B）

**模块**：qemu
**项目里程碑**：M20
**依赖**：`m20-linux-003`（pthread cancellation 回归定位，已定根因在 QEMU 信号帧）；`m20-infra-003`/`m20-infra-004`（私有源树/私有安装根/模块级门控）
**可并行分片**：否（QEMU 组件写者；同一 `signal.c.patch`）
**预估**：2–4 h（实现 + 局部验证；**不含全量回归时长，回归另计**，见「回归面」）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：
**ISS-left-015 处置**：（修复验证通过后在此写明可关闭，关闭动作由主会话执行）

## 审阅记录

#### 第 1 轮 engineer 自审

#### 第 1 轮 reviewer 验收
