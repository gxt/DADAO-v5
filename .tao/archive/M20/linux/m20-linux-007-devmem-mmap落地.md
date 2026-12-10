# m20-linux-007: /dev/mem 与 devmem mmap 落地（mm-pfnmap 转 PASS）

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-linux-006`（定位结论；本件按 006 结论调整范围与预估）
**可并行分片**：否（linux 组件写者 + 套件镜像/台账，单写者）
**预估**：2–4 天（按 006 结论调整；含内核语义补齐 + 镜像 + 全量回归）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 linux 源树 + `run_suite.py` + `make check-linux-k6` + `check_suite.py`）

## 背景

006 已定位卡死根因并给出落点清单；本件把 `mm-pfnmap` 从 SKIP 拉到 PASS。`triage.yaml:44-46`（SUITE_ENV/SKIP）与 `suite.yaml:38-42`（expect: SKIP）须在跑通后删除/改 PASS，否则 `check_suite.py` S3c「PASS 用例不得留在台账」判红。

## 范围（按 006 结论；内核 devmem 路径已排除，不再列）

1. **后端窄原子零扩展**（`components/llvm-project/patches/llvm/lib/Target/DADAO/DADAOISelLowering.cpp.patch`）：
   - `EmitInstrWithCustomInserter()` 的 `ATOMIC_CMP_SWAP_PSEUDO_{B,W,T}`：`lr` 后、`br_ne_rd`/`SETEQ` 前补 `ext.uo dst,dst,8*w-1`（或让伪指令输出已零扩展的旧值）；
   - `LowerATOMIC_CMP_SWAP_WITH_SUCCESS()` 的成功比较同步；审计所有窄 `lr` 结果进入 64 位比较的 `__atomic_*` 内建路径（kselftest harness 的 `__atomic_test_and_set` 即触发点；musl 走内联汇编 `lr.o`，不在该路径）；
   - 本件须在同一补丁内订正该函数注释的过期引用（`SimRISC-11 §4.2`/`gen_lr masks` → `SimRISC-12 §1.1` 的「窄读保持高位」）；006 不做组件改动，保持纯定位；合入时按 Process-01 对 llvm-project 执行 `replay_source.sh` 并重建。
2. **trap 入口帧**（`components/linux/patches/**`，`arch/dadao/kernel/trap.S`/`entry_common.c`，006 的 R2）：入口帧不得落在未映射页（先探测/映射，或改用 task 内核栈）；入口内二次异常须显式机器故障而非静默递归（登记/承接 ISS-m20-081；可拆独立任务，但不得与本件验收混淆）。
3. **initramfs**：`tools/linux/suite/make_image.py` `DEVICES` 增 `dev/mem`（major 1 minor 1，静态 chardev；0600 root；`CONFIG_DEVTMPFS` 未开，只能静态 mknod）。
4. **台账**：跑通后删 `triage.yaml` 的 SUITE_ENV 行、`suite.yaml` expect 改 PASS（`check_suite.py` S3c 抓 stale 行）。

## 验收（逐条贴真实 rc）

1. `mm-pfnmap` 在 qemu `-M kaiwu-vast` 上 **PASS**：贴 TAP 输出（`ok N`），`/proc/self/maps` 见 `pf` 标志、`force_read_pages` 通过。
2. 跑全量 `run_suite.py`（非 `--only`）后 `check_suite.py --latest` rc=0：S1/S2/S3 全绿、无 stale 行。
3. `make check-linux-k6` 不回归（rc=0）。
4. **安全边界**：`/dev/mem` 只允许 System RAM 窗口（`asm/io.h` 的 `ARCH_HAS_VALID_PHYS_ADDR_RANGE` → `dadao_valid_phys_addr_range()`，覆盖 read/write/mmap 三条路径）。**写口径（已闭合）**：窗口内*可写*（devmem 语义；节点 0600 root、只存在于测试 initramfs），但本件证据**不写 RAM**（会覆盖运行中的内核）；写路径的反证用 `/dev/mem` 的 `write()` 越窗必被拒（`EFAULT`）给出，泄漏方向由 mmap 反证（去掉窗口规则 ⇒ `LEAKED`）承担；越窗读在被证明可达后不再尝试写（避免碰到设备寄存器）。
5. 注入/还原：去掉节点（或回退 devmem 路径）⇒ 回到 SKIP（`check_suite` 对应 S2 按 SKIP 判绿）；恢复 ⇒ PASS。
6. 范围对账：`git status -uall` 只含下列 16 项 + 本任务书（共 17 行；其余为运行期证据目录）：

   - 窄原子零扩展：`components/llvm-project/patches/llvm/lib/Target/DADAO/DADAOISelLowering.cpp.patch`
   - 入口帧 + `/dev/mem` 窗口：`components/linux/patches/arch/dadao/Kconfig.debug.patch`、`.../include/asm/io.h.patch`、`.../kernel/{asm-offsets.c,setup.c,trap.S,traps.c}.patch`、`.../mm/k4_stack_selftest.c.patch`
   - 回归用例：`tests/unit/linux/k4_stack_probe.py`（S7 + `--inject no-entry-guard`）、`tests/unit/llvm/lit/CodeGen/DADAO/atomics-cas-narrow-sext.ll`、`tests/unit/llvm/lit/CodeGen/DADAO/atomics-cas.ll`、`tests/unit/llvm/e2e/atomics_e2e.c`、`tests/unit/llvm/e2e/lit/atomics_e2e.test`
   - 套件台账/镜像：`tests/unit/linux/suite/suite.yaml`、`tests/unit/linux/suite/triage.yaml`、`tools/linux/suite/make_image.py`

   证据 `run.sh`（运行期证据目录）。

## 约束

独立 worktree（分支 = `m20-linux-007`）；不提交 git；**不得改 `spec/`/`.tao/contracts/`**；若发现需改 `spec/Kaiwu`（如 1:1 `/dev/mem` 的设备约定）**只登记「待裁定」、不实现**；私有 linux 源树；还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`；**新发现只能用预留号段 `ISS-m20-085`–`ISS-m20-089`（本件专用，按出现顺序取用；不得越段、不得与其它任务撞号）**。

## 完成区

**测试结果**：证据脚本 `run.sh` 分 9 段（setup / r1-static / r1-lit / r1-e2e / r2 / devmem / devmem-range / suite / gates，另有 `--self-test` 静态半段），逐条带 FAIL 路径。R1：`r1-static` 6/6（`-O2 -S` 每条窄 `lr` 后必须紧跟 `ext.uo rd,raw,8w-1`、再 `br.ne` 读扩展值；删 `ext.uo` 注入 ⇒ 红、`cp`+md5 还原后回绿）；`r1-lit` 3/3（llc+FileCheck 两个 CodeGen 用例；把 CHECK 的宽度改成 63 ⇒ 红）；`r1-e2e` 5/5（`atomics_e2e` 24 条 C11 断言 rc=0；把 `ext.uo` 全部剥掉的同源程序 ⇒ **rc=124 死转**＝修复前现象）。R2：`k4_stack_probe --cases 7` 15/15（具名终止 `supv entry frame off the kernel stack`、`die mode=2 code=0xef`，只有 1 次不递归）；`--inject no-entry-guard` 4/4（去掉守卫 ⇒ 无具名终止、rc=124 自陷环；`cp`+md5 还原 ⇒ 具名终止回来）。**R2 取法**（三选一的说明）：不改帧大小（`pt_regs` 是 ABI 的 2048 B）、不做入口前探测（探测本身就在同一处自陷），而是「SP 相对帧仅在落在本任务内核栈的同一 `THREAD_SIZE` 块时使用，否则落到 `task_pt_regs` 下方的固定应急槽」——即『临时安全帧』但保持**每任务**且不牺牲嵌套（更外层帧仍在 `SP-2048`），并在 C 半把这种入口**具名终止**。devmem：`mm-pfnmap` rc=0 `PASS`；`pfnmap_init()` 通过（首条 `#  RUN`）+ `tap_check` = `OK n=6/6`（每条 `#  RUN pfnmap.X` 都有配对 `ok N`）+ `ok` 计数 6；去掉节点 ⇒ `SKIP`、`#  RUN`/`ok` 两条断言同时 absent（证明 TAP 判据有牙）、`suite_checks` S2 判红；还原 ⇒ PASS。全量 `run_suite`（8 例）8/8 PASS、`suite_checks` 24/24（S1/S2/S3 全绿、S3c 无 stale 行）。devmem-range：窗口内 map 成功、越窗 mmap `EINVAL`/read `EFAULT`/**write `EFAULT`**（`O_RDWR` 打开后越窗写被同一个 range hook 拒；「mmap 已泄漏」时跳过写，避免碰设备寄存器）；把 `dadao_valid_phys_addr_range()` 改成恒真 ⇒ `LEAKED`，还原回绿。
**修改文件**：见验收 6 的 16 项枚举，逐项：`components/llvm-project/patches/llvm/lib/Target/DADAO/DADAOISelLowering.cpp.patch`；`components/linux/patches/arch/dadao/{Kconfig.debug,include/asm/io.h,kernel/{asm-offsets.c,setup.c,trap.S,traps.c},mm/k4_stack_selftest.c}.patch`；`tests/unit/llvm/{lit/CodeGen/DADAO/atomics-cas-narrow-sext.ll,lit/CodeGen/DADAO/atomics-cas.ll,e2e/atomics_e2e.c,e2e/lit/atomics_e2e.test}`；`tests/unit/linux/{k4_stack_probe.py,suite/suite.yaml,suite/triage.yaml}`；`tools/linux/suite/make_image.py`；本任务书。
**验收结果**：**同一 worktree 连续两次全段 `run.sh` 均 `PASS=67 FAIL=0` rc=0**（A `rcA=0`、B `rcB=0`），分段项数：setup 9、r1-static 6、r1-lit 3、r1-e2e 5、r2 6（内含探针 15/15 + inject 4/4）、devmem 16、devmem-range 14、suite 4、gates 4；`run.sh --self-test` 23/23 rc=0。`check-linux-k6` 105/105（一次 E 组 flake 后复跑全绿）。`mm-pfnmap`：`#  RUN pfnmap.*`→`ok`，`SUITE CASE END mm-pfnmap rc=0 status=exit`；全量套件 `verdicts: PASS=8`、`suite_checks` 24/24。`check_index_blobs.py` rc=0；私有源根 `check_patch_tree.py` rc=0（12 set / 470 patch）；`check_config_pins.py` PASS（25 脚本 / 22 符号 / 42 镜像 / 109 项）。
**新发现/坑**：
1. 手改「new file」补丁必须重算 `@@ -0,0 +1,N @@`：`git apply` 不报错而是**静默截断**（`asm/io.h` 停在注释中间、`trap.S` 被截到 1880 行丢光新增代码）；改完再 `check_index_blobs.py --fix`（拟登记 ISS-m20-085）。
2. 入口的栈块判据要用 `(top-1) >> THREAD_SHIFT`：`top` 本身是 THREAD_SIZE 对齐的**下一块首字节**，按 `top>>16` 比会让所有内核态中断都落到应急槽、与 umon→smon 委托帧同址，`load_elf_binary` 的 `rb32` 被覆写成 0（拟登记 ISS-m20-086）。
3. 汇编器不接受 `add.si rd,-(2*PT_REGS_SIZE)` 这种表达式，须在 asm-offsets 里 `DEFINE` 常量；`rd2rb`/`rb2rd` 方向极易写反（拟登记 ISS-m20-086）。
4. `run_suite` 的读守卫快照在构建**之前**：只要该轮还要重建内核（含 stall 用例的第二张镜像使记录只能存一张）就必判「binary replaced」；全量跑因此拿不到 rc=0，但每 boot 的 `cpio_sha256` 都在 results.json 里，用例与判词仍可归因（拟登记 ISS-m20-087）。
5. 私有 build root 跑 `check-linux-k6` 需要 `busybox/applets.txt`（共享 build 产物），须软链而非重建（拟登记 ISS-m20-088）。
6. `%#x` 对 0 打印 `0` 而不是 `0x0`，断言别写死前缀；k4 探针镜像跑在首次任务切换之前，`dadao_user_stack_top==0`，用例须自己声明切换后的不变式。
7. `CONFIG_DADAO_K6_SHELL` 声明在 `arch/dadao/Kconfig`（不是 `Kconfig.debug`），所以 `check-config-pins` 覆盖不到它，`k4_*` 探针必须像 `k4_fork_probe` 那样**显式**追加 `K6_SHELL_OFF`——否则上一段（suite/gates）把它留成 `y` 后，探针镜像会被 `dadao_k4_boundary()` 的早退短路，整段"看起来莫名全红"（第 1 轮复核 B1）。
8. 探针的越窗 `write()` 必须用 `O_RDWR` 的 fd（`O_RDONLY` 会先吃 `EBADF`，把"窗口拒绝"伪装成"fd 不可写"）。
**遗留问题**：① 006 R2 的**首因**（`PREVM=2` 却在用户 IP 上执行，即「用户代码以 supv 运行」的退出意图类缺陷）本次只做成**具名停机**（不再静默自陷），mode-switch 本身未修 → 拟登记 ISS-m20-086，待主会话立任务；② 应急帧槽在内核栈溢出时报废（与活着的更外层帧同址），已在 trap.S 注释写明；③ 全量 `run_suite` 的守卫红（拟登记 ISS-m20-087）属既有工具行为，未改；④ 运行时夹具无法**必然**把 `lr` 目标寄存器高位弄脏，确定性红由汇编门控 + 剥 `ext.uo` 的同源二进制承担（后者真死转）。

**合并后必须**：合入后按顺序重放与重建——`replay_source.sh llvm-project` → `build-mc` → `replay_source.sh linux` → `make linux-defconfig`（本件动了 `Kconfig`/`defconfig`，必须重跑 defconfig）→ `make linux-initramfs`（重建含 `/dev/mem` 节点的镜像）→ `make linux-vmlinux` → `make install-host`；**只重建不重放、或不重跑 defconfig，都会产生假重建**（补丁/配置未真正生效，产物与补丁集不一致）。

## 审阅记录

#### 第 1 轮 engineer 自审

自主逐行审查了三处实现（LLVM 窄原子展开、入口帧守卫 + C 半具名、/dev/mem 窗口）与证据脚本，逐条处置如下：

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| 手改 new-file 补丁的 hunk 计数过期 ⇒ `git apply` 静默截断（`asm/io.h` 只剩 16 行、`trap.S` 截到 1880 行丢光新增代码） | ✅已修 | 按补丁 body 重算 `@@` 计数，再 `check_index_blobs.py --fix` | `wc -l` = 44 / 1937；`check_patch_tree` 12 set/470 patch 0 problem |
| `add.si rd3, -(2 * PT_REGS_SIZE)` 汇编器拒收（表达式形） | ✅已修 | asm-offsets 增 `PT_REGS_EMERGENCY_OFF`，改用它 | vmlinux 构建 rc=0 |
| `rd2rb rd3, rb3, 1` 方向写反（rb→rd 应 `rb2rd`） | ✅已修 | 改 `rb2rd` | 构建 rc=0 + 启动 |
| 栈块判据用 `top>>THREAD_SHIFT`：`top` 是下一块首字节，判据恒不等 ⇒ 所有内核态中断都走应急槽、与 umon→smon 委托帧同址（`load_elf_binary` 的 `rb32` 被写成 0 而死） | ✅已修 | 改判 `(top-1)>>THREAD_SHIFT` | 同一内核实测：修前 `die code=0xef`，修后全量套件 8/8 PASS |
| LLVM 里 `Width` 不在 `EmitInstrWithCustomInserter` 作用域 | ✅已修 | 从伪指令 opcode 派生 `ExtBits`（7/15/31/0） | `build-mc` PASS + `r1-static` 6/6 |
| k4 S7 用 `ST_VA(5)`，地址超出用户窗口（mmap ENOMEM） | ✅已修 | 改 `ST_VA(3)` | 15/15 |
| k4 S7 镜像跑在首次任务切换之前（`dadao_user_stack_top==0`），走 boot 帧、覆盖不到守卫 | ✅已修 | 用例内写入与 `__switch_to()` 完全相同的一行不变式（并注释） | 15/15，命中的正是「SP 在内核栈之外」分支 |
| 探针解析 `stack=[lo,hi)` 括号失败 | ✅已修 | 内核改打 `stack_lo`/`stack_hi` 两个键 | 15/15 |
| `boot_console` 在 EOF（qemu 退出）时误判 guest-done | ✅已修 | 记录 marker 是否命中，未命中判 `eof` | range 段 boot rc=0/124 可区分 |
| 证据脚本用 Tiny bootrom 启 Vast 机型（QEMU 直接拒绝） | ✅已修 | `bootrom()` 改调 `run_suite.firmware()` | devmem-range 段 boot rc=0 |
| 运行时夹具无法**必然**把 `lr` 目标寄存器高位弄脏（干净构建下无确定的失败路径） | ❌不修（已说明） | 保留「哨兵脏寄存器」+ 以汇编门控为准；另加「剥掉 `ext.uo` 的同源二进制」作为可达的运行时 FAIL | `r1-e2e INJECT` rc=124；`r1-static`/`r1-lit` 注入均红 |
| R2 的**首因**（用户 IP 以 supv 运行 ⇒ `PREVM=2` + 用户 SP）不在本件范围 | ⏸延后 | 只做成具名停机、不再静默自陷 | 完成区「遗留问题」①（拟登记 ISS-m20-086） |

判决：可修 finding 已全部修完并复验；状态 → `待验收`。

#### 第 1 轮 engineer 返工（响应第 1 轮 reviewer 的三条阻断）

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| B1 证据脚本不可重跑：`k4_stack_probe` 的切片不含 `CONFIG_DADAO_K6_SHELL`，上一段的 `K6_SHELL=y` 被 case-7 镜像继承 ⇒ `dadao_k4_boundary()` 早退、r2 全红 | ✅已修 | `k4_stack_probe.py` 增 `K6_SHELL_OFF = "CONFIG_DADAO_K6_SHELL=n"` 并追加到每个 case 镜像的切片。**不**放进 `CONFIG_PINS`：`CONFIG_DADAO_K6_SHELL` 声明在 `arch/dadao/Kconfig` 而非 `Kconfig.debug`，进 pin 表会被 `check-config-pins` C3 判 unknown symbol；照 `k4_fork_probe.py`/`k4_kthread_probe.py` 的 `K6_SHELL_OFF` 先例（同一个 `config_lines(...) + [K6_SHELL_OFF]` 形状） | 先把 `.config` 置 `CONFIG_DADAO_K6_SHELL=y` 再跑 `--cases 7` ⇒ 切片自行写回 `# CONFIG_DADAO_K6_SHELL is not set`、**15/15**；`check_config_pins` 109 项 PASS；同一 worktree **连续两次** `run.sh` 全段 0 FAIL（见下） |
| B2 恒真断言：`expect_contains … "pf" …`（控制台必含 `K3 pf:`） | ✅已修 | 删除该断言，改为三条现场派生判据：① `pfnmap_init()` 通过（首条 `#  RUN pfnmap.madvise_disallowed`：init 在 harness 之前做 mmap+`pf`+读两页，m20-linux-006 §1）；② 新增 `tap_check.py`——每条 `#  RUN pfnmap.X` 必须有配对 `ok N pfnmap.X`（不写死用例名）；③ `ok N pfnmap.` 计数 ≥6；④ 在 SKIP 注入臂同时断言「`#  RUN`/`ok` 都没有」（证明①②有牙） | PASS 臂 `tap_check` = `OK n=6/6`、`pfnmap_init()` present；SKIP 臂两条均 absent；`--self-test` 里 `tap_check` 三态（配对绿 / 缺 `ok` 红 / 无启动红）全 PASS |
| B3a 验收 4 写口径未闭合 | ✅已修 | 任务书验收 4 改为：窗口内**可写**（devmem 语义、节点 0600 root、只存在于测试 initramfs），但证据**不写 RAM**（会覆盖运行中的内核）；写路径反证 = `O_RDWR` 打开后越窗 `write()` 必被拒（`EFAULT`，同一个 range hook）；探针新增该臂，并在「mmap 已泄漏」时跳过写（避免碰设备寄存器） | `range: write() past the window refused (EFAULT)` PASS（控制台 `RANGE past-window write: refused errno=14`）；注入臂 mmap `LEAKED` 不变 |
| B3b 验收 6 文件清单漏 5 项 | ✅已修 | 验收 6 改为逐项枚举 16 个文件 + 本任务书（补 `tests/unit/linux/k4_stack_probe.py` 与 `tests/unit/llvm/**` 4 件），与 `git status -uall` 的 17 行对齐 | `git status -uall` 17 行逐项一致 |

`run.sh` 新增 `--self-test`（静态半段 + 全部注入，无内核构建/无启动）：setup + r1-static + r1-lit + `k4_stack_probe --selfcheck` + `tap_check` 三态。

判决：三条阻断已修并复验；状态保持 `待验收`。

#### 第 1 轮 reviewer 验收

**判决：Needs Revision**（R2 段在我方重跑下红；验收 4 的写路径条款未闭合）。大改档，实耗约 40 min。以下全部为本人执行的命令与本人终端输出，不采信完成区。

**重跑记录**
1. 运行期证据目录内 `run.sh`（全段，9 段）⇒ `run.sh: PASS=58 FAIL=4`，rc=1；4 条 FAIL 全在 r2：`[FAIL] r2: K4 stack case S7 (supv entry, SP off the kernel stack) (rc) expected=0 actual=1`、`S7 named by the entry … actual=absent`、`S7 dies with the §7.1 monitor code … actual=absent`、`r2 INJECT: guard removed goes red and restores (rc) actual=1`。
2. r2 根因（本人定位，非并发干扰）：`k4_stack_probe.py` 的 `CONFIG_PINS` 22 行切片**不含 `CONFIG_DADAO_K6_SHELL=n`**（同仓 `k4_fork_probe.py` 有 `K6_SHELL_OFF` 先例；`Kconfig` 该项 `default n`、defconfig 未列，故只能是继承）。上一轮 `run.sh` 的 devmem/suite/gates 段把镜像 `.config` 写成 `CONFIG_DADAO_K6_SHELL=y`，重跑时 case-7 镜像继承该符号 ⇒ `setup.c:393` 的 `#ifdef CONFIG_DADAO_K6_SHELL return;` 在自检之前返回。S7 探针日志实证：开机打印 `Run /init as init process`（K6 生产镜像形态），`K4 stack s7:` 0 次、`supv entry frame off the kernel stack` 0 次、qemu rc=124、探针 0/3。⇒ 证据脚本不可重跑。
3. R1 独立注入（改被测产物、重跑同一脚本，非采信工程师自检）：私有源树 `DADAOISelLowering.cpp` 删去 `ext.uo` 发射 ⇒ `build-mc` rc=0 ⇒ `run.sh --section r1-static` **rc=1**（门控 BAD，4 处 `lr.{b,w,t}.an rdN → br.ne {rdN,…}` 直读裸寄存器）、`--section r1-e2e` **rc=1**（24 条 C11 断言 rc=24）；`cp`+md5 还原（`1951279f75e57641370e80c580dc2bdf` 前后相等）→ 重建 ⇒ `r1-static` rc=0、`r1-e2e` rc=0 回绿。
4. `mm-pfnmap` 本人跑：TAP `TAP version 13` / `1..6` / `ok 1..6 pfnmap.*` / `# PASSED: 6 / 6 tests passed`、`SUITE CASE END mm-pfnmap rc=0`；全量 `run_suite.py` ⇒ `verdicts: PASS=8`；`check_suite.py --latest` **rc=0**（24/24，S3c stale=`[]`）。
5. devmem 段 12/12（分段实测 PASS/FAIL = setup 9/0、r1-static 6/0、r1-lit 3/0、r1-e2e 5/0、r2 2/4、devmem 12/0、devmem-range 13/0、suite 4/0、gates 4/0，合计 58/4）：去 `DEVICES` 节点 ⇒ `SKIP` 且 `suite_checks` **rc=1**，还原（md5 `416b079bd4948e3f5a0fde08d81b4da9` 相等）⇒ PASS。devmem-range 13/13：窗口内 map 成功、越窗 mmap `errno=22`、越窗 read `errno=14`；`dadao_valid_phys_addr_range()` 改恒真 ⇒ `RANGE past-window mmap: LEAKED`，还原回 `refused errno=22`。
6. 门控：`check-index-blobs` rc=0（362 new-file OK）、私有源根 `check-patch-tree` rc=0、`check-config-pins` rc=0、`check-linux-k6` **rc=0（105/105）**。
7. `make check` **rc=2**：唯一红 = `check-patch-tree` 16 problem，恰好是本件改的 8 个补丁 × 断言⑥⑨，根因共享源树未 replay（合入前形态，与 m20-linux-001 记录同款；合入时须 `replay_source.sh linux`），**非实现缺陷**；其前的 manifest / vectors / spec-drift / contracts 段全 PASS。

**约束核验**：独立 worktree+分支 ✓、未提交 ✓（`git status -uall` 17 文件，与开工快照逐行一致）、未改 `spec/` 与 `.tao/contracts/` ✓、私有源树 ✓、还原一律 `cp`+md5 ✓、证据脚本固定名 `run.sh` ✓、号段 085–089 内且 `issues-m20.yaml` 无撞号 ✓、完成区 ≤30 行 ✓。范围：实际多出 `tests/unit/linux/k4_stack_probe.py` 与 `tests/unit/llvm/**` 4 件（完成区已如实声明、无 `tests/arch/**`），但**任务书「验收 6」的枚举漏列这 5 件**。自曝两条 ISS-m20-086（R2 首因）、ISS-m20-087（读守卫）均已写入遗留问题、未掩盖；R2 首因按 006 定位属独立缺陷，本次只做具名停机不视为掩盖，但须在立任务时写明验收口径。

**其他 finding**：① `run.sh` 的 `expect_contains … "pf" …` **恒真**（控制台必含 `K3 pf:` 行）⇒ 该断言无牙（真正有牙的是用例自身 `pfnmap.madvise_disallowed`）；② 验收 4「若内核路径允许写，须在任务书写明并给注入反证」未闭合——`CONFIG_STRICT_DEVMEM` 未开（`page_is_allowed()` 恒 1）、`write_mem` 只过 `valid_phys_addr_range`，即**窗口内可写**，任务书与探针均未写明、也无写路径反证（本人判断：测试 initramfs + 0600 root 下窗口内可写可接受，但必须按验收写明）。

**返工要求**：① `k4_stack_probe.py` 的 `CONFIG_PINS` 增 `CONFIG_DADAO_K6_SHELL: "n"`（或 r2 段先复位 defconfig），重跑运行期证据目录内 `run.sh` 使 r2 段 15/15 + inject 4/4、全段 0 FAIL；② 修 `pf` 恒真断言；③ 任务书验收 4 补写写路径口径（或改只读并给反证）、验收 6 补列 5 个测试文件。

#### 第 2 轮 reviewer 验收

**判决：Accepted**（第 1 轮三条阻断与全部 finding 均在我自己的重跑下闭合）。大改档，实耗约 40 min；以下全为本人命令与本人终端输出，不采信完成区。

**重跑记录（证据运行期目录内 `run.sh`）**
1. **可重跑**：同一 worktree 连续两次全段 ⇒ A `run.sh: PASS=67 FAIL=0` rc=0、B `run.sh: PASS=67 FAIL=0` rc=0（分段 setup 9 / r1-static 6 / r1-lit 3 / r1-e2e 5 / r2 6 / devmem 16 / devmem-range 14 / suite 4 / gates 4，与完成区一致）；`--self-test` rc=0 `PASS=23 FAIL=0`。
2. **脏配置实测**：把镜像 `.config` 置 `CONFIG_DADAO_K6_SHELL=y`（第 1 轮红的条件）⇒ `k4_stack_probe --cases 7` rc=0、**15/15**、`.config` 被切片回写 `# CONFIG_DADAO_K6_SHELL is not set`；run B 收尾（gates 又把 `.config` 置 `=y`）后紧接着跑 `run.sh --section r2` ⇒ rc=0（6/6）并同样回写 not set。
3. **独立注入（改被测产物，非采信自检）**：删掉切片里的 `K6_SHELL_OFF`（`cp`+md5 `66387d88c93c4a6057304dcc9428e8f0`）+ 脏 `.config` ⇒ `run.sh --section r2` **rc=1（PASS=2 FAIL=4：`S7 named … absent`、`§7.1 die … absent`、`INJECT rc=1`）**，`.config` 停在 `=y` 不再回写；`cp` 还原（md5 相等）⇒ `--section r2` rc=0（6/6）回绿。
4. **不进 `CONFIG_PINS` 的理由成立**：`check_config_pins` 的 Kconfig 真源 = `components/linux/patches/arch/dadao/Kconfig.debug.patch`，C3 对 base 镜像判 `set(pins) − expected` ⇒「多出不存在符号」；`DADAO_K6_SHELL` 只声明在 `arch/dadao/Kconfig` ⇒ 进钉子表必红；命名常量 `+ [K6_SHELL_OFF]` 不落 C4 字面量判据，形状与 `k4_fork_probe.py` 先例一致（实测 `check-config-pins` rc=0：25 脚本 / 22 符号 / 42 镜像 / 109 项）。
5. **恒真断言已除**：`tap_check.py` 从控制台现场配对（`#\s+RUN <前缀>\S+` ↔ `ok \d+ <前缀>\S+`，不写死用例名，前缀仅 `pfnmap.`）；三态由 `--self-test` 覆盖（配对绿 / 缺 `ok` 红 / 无启动红）全 PASS；SKIP 注入臂同时断言 `# RUN` 与 `ok` 皆 absent；`pfnmap_init()` 失败走 `ksft_exit_skip` 且在 `test_harness_run` 之前 ⇒ 首条 `# RUN` present 真证明 init（mmap+`pf`+读两页）通过。PASS 臂 `tap_check = OK n=6/6`、`ok` 计数 6。
6. **写路径反证可复现、口径接受**：控制台 `RANGE past-window write: refused errno=14` + `RANGE DONE rc=0`，断言 PASS；可达 FAIL 实证——注入臂（窗口规则恒真）控制台为 `RANGE past-window write: skipped (mmap leaked)` + `RANGE DONE rc=1`，该断言在此必红。「窗口内可写（devmem 语义 / 0600 root / 仅测试 initramfs / 证据不写 RAM）」**接受**。
7. **清单对齐**：验收 6 展开 16 项 + 本任务书 = 17，与 `git status -uall` 17 行逐项相等（差集仅任务书本身）。
8. **其余回归**：`check_suite.py --latest` rc=0（24/24，S3c stale=`[]`）；全量 `verdicts: PASS=8`、mm-pfnmap TAP `1..6 / ok 1..6 pfnmap.* / # PASSED: 6 / 6`、`SUITE CASE END mm-pfnmap rc=0`；`check-linux-k6` 105/105；`check-index-blobs` rc=0（362 new-file）；私有源根 `check-patch-tree` rc=0。
9. **pkill 事故影响**：证据脚本与日志中无 `pkill`/`kill`/`Killed`/`SIGKILL`/`rc=137|143`；正向断言一律要求 marker + rc=0（外部杀 ⇒ 必红，不产生假绿）；仅两处 `!=0` 注入臂可能被误绿，实测其值为 `124`（r1-e2e INJECT、r2 INJECT `rc=124 fatal=None`）与基线 `rc=239(0xef)`，非 137/143 ⇒ **本件证据无假绿/假红**；本人两次全段均在并行负载下 0 FAIL，无需按无负载重跑。
10. `make check` rc=2，红项与第 1 轮**逐条相同**（共享源树 `check-patch-tree` 16 problem = 本件 8 个补丁 × 断言⑥⑨，合入前形态，合入时 `replay_source.sh linux`），本轮无新增红。

**约束核验**：独立 worktree+分支 ✓ 未提交 ✓ 未改 `spec/`/`.tao/contracts/` ✓ 私有源树 ✓ 还原一律 `cp`+md5 ✓ 证据脚本固定名 ✓ 号段 085–089 内 ✓ 完成区 ≤30 行 ✓ 审阅记录无运行期路径 ✓。

**Accepted**。
