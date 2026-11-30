# m20-gem5-010: gem5 FS 启动 Linux 探针（go/no-go，3–5 h）

**模块**：gem5
**项目里程碑**：M20
**依赖**：无（用现成 vmlinux + 现成 `configs/dadao/fs.py`）
**可并行分片**：否
**预估**：3–5 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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
