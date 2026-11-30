# m20-gem5-010: gem5 FS 启动 Linux 探针（go/no-go，3–5 h）

**模块**：gem5
**项目里程碑**：M20
**依赖**：无（用现成 vmlinux + 现成 `configs/dadao/fs.py`）
**可并行分片**：否
**预估**：3–5 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景（用户 2026-11-30 裁定）

qemu-system 已能跑 DADAO Linux（`tests/unit/linux` 的 kselftest/LTP、K0–K6 门控）。用户问：**gem5 FS 是否也能启动 Linux 后做部分测试**。评审后确认「技术上可行但要先探针」，本件只做**可行性判定**，不实现移植。

已具备（现码证据，不要重复查证）：

- `configs/dadao/fs.py` 的 `vast` profile：64 KiB BootROM、**1 GiB PA RAM**、`kernel_base = 0x10_0000`、`kernel_reserved = 0`；`--cpu-type {atomic,timing}`；
- `src/arch/dadao/fs_workload.cc` 能识别 ELF 并按键装载，`kernel` 参数接受 vmlinux；
- `DadaoInterrupts` 存在，`node_cfx` 有 `kAsyncTimerBit = CfxhaHart` 与 `cfx_time`（ns 计数，gem5 tick = 1 ps）；
- semihosting 实现 24 个服务，含 `SYS_WRITEC`（内核 early console 正是用它，`early_console.c`）；
- 内核**自带 initramfs**（`CONFIG_INITRAMFS_SOURCE`），单 vmlinux 即可，无需额外 initrd 支持。

已知限制（写进结论，不许含糊）：gem5 FS 在 **timing 档的数据访问是 functional**（`fs.py` 注释第 1 条），即便跑通也**不能把周期数当证据**，只能做功能测试。

## 目标（只交结论，不交移植）

1. 用现成 `vmlinux`（`make linux-vmlinux` 产物）跑 `gem5.opt configs/dadao/fs.py --profile vast --kernel <vmlinux>`，**二分出最先失败点**，按下列顺序逐项给出「过/不过 + 证据」：
   ① ELF 装载与入口（e_entry、p_paddr、PC 是否与 qemu `-kernel` 等价）；
   ② 交接状态（Linux 期望的寄存器/ hart id / 启动参数；gem5 现在只设 PC 与 `rb1`）；
   ③ early console（`SYS_WRITEC` 是否真能出字节，第一行 printk 是什么）；
   ④ 定时器（`cfx_time` 读/写口径、tick 中断是否投递到 `cfxha` 异步位）；
   ⑤ 异常/页表（首次 `trap`、页故障、PTW/CFXPERM 在 guest 内核态下的行为）；
   ⑥ 性能（boot 到 `init` 或等效里程碑的墙钟时间）。
2. 给出 **go/no-go**：
   - go ⇒ 列出「移植到能跑 libc-test/ansibench 子集」的工作项与量级（改哪些文件、是否要动模型、预计时间）；
   - no-go ⇒ 写明**卡在哪一条**、需要改模型的哪一部分、工作量与风险，禁止用「太慢」「不兼容」这类无证据表述。
3. 记录**可复现命令**（含 `-d` 与 `-D` 限制窗口，禁裸 `-d cpu` 写满盘）与日志路径。

## 验收（逐条贴真实 rc/输出）

1. `run.sh` 一条命令跑完全部 ①–⑥ 探针，rc 与每项输出落日志；同一命令连跑两次结论一致（性能数字可不同，结论必须一致）。
2. 至少给出**一次 guest 侧真实输出**（printk 行、trap 记录或「无输出」的确定证据：例如 `--debug-flags` 限制窗口内 PC 停留位置）。
3. 若判定 no-go：给出「最先失败点」的最小复现（命令 + 关键日志行 + 触发条件），并说明该点在模型中对应哪个类/函数。
4. **不得改交付配置**：允许在私有源树里试改 `fs.py`/模型做实验，但必须导出 diff 作为「建议」列进结论，**不落 `components/**`**；`git status` 只能有任务书与新建探针脚本。
5. 证据脚本能失败：至少一条注入（例如把 `--kernel` 指向错误文件或把 profile 换 tiny）⇒ 判定段变红（明确报「装载失败/入口不符」），还原回绿。
6. 时间与资源：单次运行 >10 min 必须后台 + 落 PID/日志；跑前查磁盘与负载。

## 约束

独立 worktree（分支 = `m20-gem5-010`）；不提交 git；不改 spec/契约/RTL/引擎（`components/**` 零改动，实验改动只交 diff 建议）；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue 用 `ISS-m20-120`–`129`；`JOBS=16`。

## 完成区

**测试结果**：证据 `run.sh` **27/27 PASS（rc=0）**，连跑两次结论行逐行相同；`run.sh --inject`（① 换 PA flat `--kernel`）**rc=1**（`1-loader-signature` 红），去注入即回绿。判定见运行期证据目录 `CONCLUSION.md`：① 不过（最先失败，`fs_workload.cc:264 p_vaddr != p_paddr`）；② 不过（gem5 无 boot info，smon 以 `GEM5_EXIT_CODE=193`/0xC1 退出，console 0 B）；③ 不过（`callConsoleWriteC`→`readBlob(0x51f448)`，contract-semihosting §2 要求 PA、gem5 FS 用 `TranslatingPortProxy` 当 VA）；④⑤⑥ 在探针 workaround 下过（K1 ptw fault/自建表、`cfx_time`/`cfx_hart`、`K2/K5` 日志、20M 指令 14–15 s 到 devtmpfs；快照构建 **260,939,079 条指令 / host 186.23 s**、旧构建 **260,861,055 / 186.18 s** 均到 `dadao#` shell 并以 0 退出，console 52,928 B/202 条 K3 pf）。**GO（有条件）**：3 个 host 侧工作项（K0 ELF 装载、boot info、FS semihosting PA）+ 接线，boot 到 shell ≈3–5 天。
**修改文件**：本任务书 + `.tao/knowledge/issues-m20.yaml`（新增 ISS-m20-120/121）+ `manifests/issues-counts.lock.toml`（计数基线 --update）；探针/证据脚本全在运行期证据目录（不提交 git），`components/**`/spec/契约 0 改动。
**验收结果**：`run.sh` 两次 `SUMMARY checks=27 failures=0`、`VERDICT=GO-WITH-HOST-SIDE-WORK (first failure: 1 ELF loader, p_vaddr != p_paddr)`；注入 `SUMMARY checks=1 failures=1`、rc=1，还原 rc=0；真实 guest 输出含 `K1 bootinfo magic=0x4442494e` … `devtmpfs: initialized`；qemu 同 vmlinux+BootROM 过 K1 边界（快照版）/到 `dadao#`（旧版）。
**新发现/坑**：① 探针途中共享 vmlinux 被并行任务重建（`d6e3cc…`→`1bd0e79e…`，新构建带 `CONFIG_DADAO_K1_EARLY_STOP=y`）；证据必须用快照，补丁位置须由符号表派生。② gem5 `src/arch/dadao` 无任何 `boot_info/BOOTINFO` 代码（0 命中）；qemu 在 `dadao_k0_write_boot_info` 写 PA 0x10000。③ FS semihosting 的 `TranslatingPortProxy` 与 `contract-semihosting §2`「指针一律 PA、不经页表翻译」冲突；SYS_WRITEC/SYS_EXIT/SYS_READC 同根。④ `--trace-cpu` 无上限极危险（3M 指令 1.39 GB，寄存器转储放大）；须配 `--max-insts`。⑤ 计时只作参考：FS timing 档数据访问 functional。⑥ 探针曾把 gem5 outdir 落进共享源树（`Semihosting/` 未跟踪目录）导致主树 L1 `check-patch-tree` 红；已改为所有 gem5.opt 显式 `--outdir=<运行期证据目录>`、从证据目录起跑（不再 `cd` 进共享源树），run.sh 加 `shared-gem5-tree-clean` 断言（判据 = 跑完 `git -C <共享gem5源树> status --porcelain` 为空）。
**遗留问题**：④⑤⑥ 的「过」依赖探针 workaround（内核侧 VA 指针 + 外部补 boot info），移植后必须重跑回绿；用户态页故障风暴/SMP/timing 档/`--caches` 未测。已立 ISS-m20-120（FS semihosting 把参数当 VA 翻译，违反 contract-semihosting §2）/ ISS-m20-121（FS 无 boot info 交接），status=open。证据锁在 vmlinux 快照 `1bd0e79e0cd2beab8ea9df75f59cb162`（6,758,728 B）；合入后若共享 vmlinux 再变，① 的两条命令需复核，④⑤⑥ 仍是该快照下的 what-if。后续实现任务另立（K0 ELF 装载 / boot info 写入 / semihosting PA / BootROM 接线，boot 到 shell ≈3–5 天），不在本件。

## 审阅记录

#### 第 1 轮 engineer 自审

审查范围：`run.sh`、`make_probe_kernel.py`、`fs_k0probe.py`、`CONCLUSION.md`、`suggestions/*`；对照 `contract-semihosting §2`、`contract-linux-boot`、`spec/Kaiwu §6.3`、gem5 `fs_workload.cc`/`semihosting.hh` 与 qemu `dadao-machine.c`。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 共享 vmlinux 在探针中途被并行重建，硬编码补丁偏移打错（`0x1161ac` 断言失败） | ✅已修 | 快照 `vmlinux.snapshot`；补丁位置从 ELF 符号表 + 指令模式派生（`make_probe_kernel.py`），不再写死地址 | 新旧构建均 `patch … 5 处 + skip 2 处`；20M 跑到 `devtmpfs` |
| F2 新构建带 `CONFIG_DADAO_K1_EARLY_STOP=y`，K1 后即 `SYS_EXIT(0)` | ✅已修（探针口径） | `skip dadao_k1_early_stop` 入口改 `ret`（探针专用，交付内核不改） | console 越过 K1 到 `K2 setup_arch`/`devtmpfs`；qemu oracle 断言 K1 边界 |
| F3 ③ 的失败点最初只看到 `readBlob`，无类/函数归因 | ✅已修 | gdb 断点 `callConsoleWriteC` 条件 `arg.addr==0x51f448`，取 guest PC=`0x2000015083c`（`dadao_console_write` trap） | gdb 日志（运行期证据目录 `gdb-console-writec.log`）；`CONCLUSION.md §1③` 写明 `semihosting.cc:106`/`semihosting.hh:115` |
| F4 `run_gem5` 少传 config 脚本（`--profile` 报 unknown option） | ✅已修 | 函数内补 `"$FS"` | `1-elf-rc`/`2-raw` 由 rc=2 变 1/193 |
| F5 qemu oracle 断言 `devtmpfs` 在 early-stop 内核上不可达 | ✅已修 | 断言改为 `K1 ptw done` + `K1 done: semihosting SYS_EXIT(0)`；旧构建到 shell 的证据另存 | `run.sh` 23/23 PASS |
| F6 `make_probe_kernel.py` 符号→PA 索引两次少减偏置（bytearray 被撑长 4 B） | ✅已修 | 统一 `off = va - 0x20000000000 - KERNEL_BASE_PA` | 两镜像均 6,626,736 B；md5 现场打印 |

判决：F1–F6 全部修复并复验；交付配置 0 改动、git status 仅任务书。状态 `待验收`。

#### 第 1 轮 reviewer 验收（2026-11-30 21:05）

**判决：Accepted**。4 条指定核验全部由 reviewer 亲自重跑取证；下列 finding 属文档级/覆盖级，不阻断，交 architect 收尾改。

**审阅文件**：运行期证据目录内的 `run.sh`、`CONCLUSION.md`、`make_probe_kernel.py`、`fs_k0probe.py`、`suggestions/*`、两次连跑日志；判据源 `contract-semihosting §2`、`contract-linux-boot §4`；实现 gem5 `fs_workload.cc`/`semihosting.{hh,cc}`、qemu `dadao-machine.c`、guest `arch/dadao/kernel/early_console.c`。

**重跑记录（退出码均为 reviewer 实测）**
1. ① 两条命令复现：裸 `--profile vast --kernel <vmlinux> --cpu-type atomic` ⇒ `rc=1`、`fs_workload.cc:132 fatal: ... the Node profile requires --bootrom`；补 `--bootrom` ⇒ `rc=1`、`fs_workload.cc:264 ... segment 0 has p_vaddr 0x20000100000 != p_paddr 0x100000`，与完成区逐字一致。`--bootrom` 只是前置守卫，补上后仍撞装载 fatal ⇒ **非参数用错**；即便放宽该条，`nodeLoadable(eentry)`（line 325，只收 PA RAM/umon/smon/hmon）也拒 `0x20000100000` ⇒ ① 确为最先失败点。
2. ③ 模型 vs 契约：`contract-semihosting §2` 明写「指针一律为物理地址（PA）……实现不得经页表翻译」；gem5 `semihosting.hh:116-119` `portProxyImpl` 固定 `new TranslatingPortProxy(tc)`、`semihosting.cc:106` `portProxy(tc).read<char>(arg.addr)` ⇒ 把 PA 当 VA 翻译；guest `early_console.c:74` `DADAO_SEMIHOST_PA(s++)` 按契约传 PA。**reviewer 独立复现**：faithful PA 镜像 + `--k0-bootinfo` ⇒ `rc=1`、`src/mem/port_proxy.hh:185 fatal: readBlob(0x6c3f50, ...) failed`、console 0 B；qemu 同 vmlinux+BootROM 跑到 shell（oracle 2 项过）⇒ **模型偏离契约、非内核行为错**，须登记 issue（见末条）。
3. workaround 交付面：worktree `git status --porcelain -uall` **只有任务书**（审前/审后 md5 `1653fab18bc9d88f24fe9873d4386b67`），`components/` `spec/` `contracts/` 0 行；共享 gem5 源树 `semihosting.hh` md5 = HEAD（`96f25c73…`）、`git stash list` 空、`src/arch/dadao`+`configs/dadao` 无 diff；PA 镜像与内核补丁只落在运行期证据目录的副本、补丁点从符号表派生。**不作弊**：三处 workaround 各隔离一个已单独判「不过」的 host 侧缺口（② 有 `rc=193`/`GEM5_EXIT_CODE=193`/console 0 B 断言），④⑤⑥ 的「过」在 `CONCLUSION §2` 与遗留区显式标为 what-if、移植后须重跑回绿。
4. 证据强度：`run.sh` reviewer 实跑 ⇒ **`RC=0`、`SUMMARY checks=23 failures=0`、`VERDICT=GO-WITH-HOST-SIDE-WORK`**，判定行与 `final.log` 逐行相同；`run.sh --inject` ⇒ **`RC=1`**、`1-loader-signature` FAIL；再去注入重跑 ⇒ **`RC=0` 回绿**（注入→FAIL→还原→回绿齐全）；在主工作树执行 ⇒ **`RC=2`** `refusing to run in the main worktree`。`--trace-cpu` 全程未启用（各 run `config.ini` 均 `trace_cpu=` 空），`run.sh`/`run_long.sh`/`run_shell.sh` 全带 `--max-insts` ⇒ 无写爆盘风险。
5. 数字核：`simInsts=260,939,079`、`hostSeconds=186.23`、console 52,928 B、`K3 pf` 202 条、`GEM5_EXIT_CODE=0`；旧构建 `260,861,055 / 186.18`；20M 指令 reviewer 实测 **15 s**（INFO 行自带 reference only）；两次连跑仅墙钟 14/15 s 不同、判定行相同 ⇒ 与完成区一致；④⑤⑥ 的语义证据全是 console 标记行，计时未被当语义证据。
6. 共享 vmlinux 漂移：并行重建属实，且 **reviewer 审中已变第三次**（快照 `1bd0e79e…` vs 当前 `5e0546bf…`、6,825,664 B、`# CONFIG_DADAO_K1_EARLY_STOP is not set`）。证据锁在快照（仅缺快照才拷）；reviewer 对**当前** vmlinux 重跑① 两条 ⇒ 同样 `requires --bootrom` / `p_vaddr 0x20000100000 != p_paddr 0x100000`，`e_entry=0x20000100000 p_paddr=0x100000 bias=0x20000000000` ⇒ ① 不漂移；④⑤⑥ 保持快照口径并在结论中标注。

**约束核验**：分支 `m20-gem5-010`、engineer 未提交 ✓；`components/**`/spec/契约 0 改动 ✓；`git status` 仅任务书 ✓；完成区 8 行 ≤30 ✓；任务书无运行期路径（grep 0 命中）✓。

**Finding（不阻断）**：F-a `CONCLUSION §1③` 引 `semihosting.hh:115` 应为 **118**。F-b `run.sh` 23 项缺「③ as-is 必红」断言（只在 workaround 下断言出字节），建议补一条：faithful PA 镜像 + `--k0-bootinfo` ⇒ `rc=1` 且 stderr 含 `readBlob`、console 0 B（reviewer 已按此口径实跑）。F-c 验收第 6 条「跑前查磁盘与负载」无留痕，reviewer 当场补测：磁盘 56%（可用 43 G）、load 2.55/64 核，资源无阻塞。F-d 旧构建日志内 outdir 名与现存目录名不一致（后改名），溯源易混，建议留一行说明。

**建议登记 issue（由 architect/主会话落册，reviewer 不改共享台账）**：`ISS-m20-120 gem5 FS semihosting 将服务指针按 VA 翻译，违反 contract-semihosting §2` —— 证据行：`contract-semihosting.md §2`（指针一律 PA、不经页表翻译）、gem5 `src/arch/dadao/semihosting.hh:116-119`、`semihosting.cc:106`、guest `arch/dadao/kernel/early_console.c:74`、reviewer 复现 `src/mem/port_proxy.hh:185 readBlob(0x6c3f50)` + console 0 B、oracle qemu 同内核到 shell；修法 `suggestions/semihosting-pa.diff`（FS 用 physProxy、SE 保留翻译）。次条 `ISS-m20-121 gem5 FS FsWorkload 不写 contract-linux-boot 的 boot info` —— qemu `hw/dadao/dadao-machine.c:904 dadao_k0_write_boot_info` 写 PA `0x10000`，gem5 `src/arch/dadao` `boot_info` 命中 0，证据 ② `rc=193`/`GEM5_EXIT_CODE=193`/console 0 B。
