# m20-linux-001: Linux/SEE cfx 访问与 PTW 迁移

**模块**：linux
**项目里程碑**：M20
**依赖**：W2（QEMU 实现稳定）；M16/M17 收口后派发
**可并行分片**：否（linux 内核写者）
**预估**：4–8 h
**档位**：大改（内核）
**状态**：已验证

## 背景

执行 `m20-spec-001` 已决口径：cfx 寄存器/原因/PTWFAULT/PTWACCERR/UART32/33、中断删除、每 cfx 五种原因。Linux 需要能读 `cfx_ptw cg8 rc4`（仅 smon 通过 delegation；hmon hypv 直读），并适配新编号。

## 范围

- `components/linux/patches/**` 的 `arch/dadao`：cfx 访问常量、cause 解码、PTW 故障、UART32/33、time=62、hart/power 变更；
- SEE/SBI 映射与内核头/uapi；相关 Linux 探针/单测；changelog/补丁序列。

## 验收

1. 内核使用新 cg/编号/原因；旧编号/旧名称残留 0；`cfx_ptw cg8 rc4` 只在允许的 monitor 路径读取。
2. `check-linux-k0/k1/k2/k5/k6`（按范围）真 rc；`check-patch-tree` linux 段 0 problem；K6/LTP 代表例不回归。
3. PTW 故障按 `PTWFAULT` + `cfx_ptw cg8 rc4` 解码；不新增专用 PTWFAULT/PTWACCERR 用例。
4. 至少一条可达 FAIL；证据落运行期证据目录内 `run.sh`。

## 约束

独立 worktree（分支 = `m20-linux-001`）；不提交 git；不改 `spec/`、契约、qemu/gem5/RTL/LLVM；组件补丁按 `docs/Process-01` 重导；内核优先走通用路径，DADAO 特有只做 arch 适配。

## 完成区

**测试结果**：私有内核构建 rc=0（K0/K1/K2/K5/K6 各自镜像均重建）。`check-linux-k0` 146/146、`check-linux-k1` 113/113、`check-linux-k2` 170/170、`check-linux-k5` 285/285，均 rc=0；`check-patch-tree` linux 段 0 problem（106 patches）。`check-linux-k6` rc=1、50/68：S 组 `/init` 启动行/busybox 横幅/PS1 缺失，C 组命令行回显缺失，E 组 guest 未执行 `exit N`；内核日志显示 shell 已执行命令但用户态 IP 落到内核 `mmap_region` 且异步入口捕获 `prev_run_mode=user`（见遗留）。
**修改文件**：`components/linux/patches/arch/dadao/**`（25 个补丁重导 + 新增 `include/asm/uart.h.patch`）、`components/linux/series`、`components/linux/README.md`、`components/linux/changelog.md`；`tests/ee-vast/{hmon_k0_vast.S,smon_k0_vast.S}`（cfx 槽迁移）；`tests/unit/linux/{check_k1.py,check_k2.py,check_k5.py,k2_trap_probe.py,k1_pt_probe.py}`（新 cause/细节期望）。
**验收结果**：运行期证据目录内 `run.sh` → `EVIDENCE: PASS (FAIL=0)`：residue=0、新解码常量在位、`check-patch-tree` 0 problem、K0/K1/K2/K5 全绿；注入 `cfx_smon, cg4, rc4` → `cg5, rc4` ⇒ residue 检查 FAIL，`cp`+md5 还原回 `fe47245e…` 后回绿。
**新发现/坑**：① scratch 只有 2 个保证槽（`cg7 rc63/rc62`），入口捕获从 4 槽改为 2 槽（rbtp 直存帧、栈标志重读全局）；② QEMU 的 `cfx_uart` 把 cg0–7 访问也送进 UART 专属面 ⇒ 返回 CFXREG，固件无法给 cfx61 开 supv 权限，内核因此只保留 `asm/uart.h` 定义、不在启动路径触碰 cfx_uart；③ K4/K3 等旧探针仍有旧 cause 名，未纳入本件门控。
**遗留问题**：K6 回归红（50/68）——需引擎侧确认异步入口 `prev_run_mode`/`escape` 原子性，或由 `m20-integ-002`/`m20-testcases-006` 定位；`cfx_uart` 的 QEMU 权限面缺陷需引擎任务修复后，Linux 才能启用 UART32/33 事件；`k4_cow_probe`/`k4_stack_probe`/`m18_*` 等非本件门控探针的旧 cause 期望未改，归后续测试迁移。
**裁定 1（K6 红归因）**：reviewer 复跑 master 48/68、本件 50/68、交集 18、本件独有红 0 ⇒ 非本件引入、红集未扩大。
**裁定 2（登记）**：QEMU `cfx_uart` cg0–cg7 访问返回 CFXREG 已登记 `ISS-m20-014`（归 qemu 后续任务）；`async_trap.S` 读序已登记 `ISS-m20-015`。

## 待裁定

- 无未决项：K6 红已由主会话裁定「非本件引入、红集未扩大」；`cfx_uart` 权限面与 `async_trap.S` 读序已分别登记 `ISS-m20-014`/`ISS-m20-015`。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 入口捕获原用 4 个 cg6 scratch 槽，新规范只保证 2 个 | ✅已修 | 改 `cg7 rc63/rc62` 两槽；rbtp 直存帧、栈标志重读 `dadao_user_stack_top` | K0/K1/K2/K5 全绿；K2 G 组帧/RAS 64/64 |
| F2 `cfx_uart` 在 QEMU 下 cg0–7 返回 CFXREG | ✅已规避+登记 | 移除固件/内核启动路径的 cfx_uart 访问，保留 `asm/uart.h` 定义 | 移除后 K2 166/166；复现：hmon 单读 cfx61 cg8 再 trap ⇒ guest rc=4 (CFXREG) |
| F3 K6 shell 启动红 | ❌不修（归引擎/后续任务，现场已记录） | 无内核改动 | K6 50/68，日志 `K2 async user: frame_ip=mmap_region`、`prev_run_mode=user`；K5 285/285 未受影响 |
| F4 旧探针 cause 名残留 | ❌不修（非本件门控，归测试迁移） | 只改本件门控使用的 5 个探针 | residue 扫描 arch/dadao=0；其余探针归后续测试任务 |

#### 第 1 轮 reviewer 验收

**重跑（本人执行，rc 取被检命令自身；未采信完成区转述）**
- 运行期证据目录内 `run.sh` → `EVIDENCE: PASS (FAIL=0)`、`EXIT=0`：`check-linux-k0` 146/146、`k1` 113/113、`k2` 170/170、`check_k5` 285/285、`check-patch-tree` linux 段 **0 problem（106 补丁，DADAO_SOURCE_ROOT 指 verify 私有树）**、residue=0、新解码常量在位。
- `make check-patch-tree`（默认共享源树）→ **50 problem、EXIT=2**：25×断言⑥ + 25×断言⑨，全部 `arch/dadao`，根因 = 共享源树仍是 master 补丁集而本分支未合入（合入前既有形态，非补丁集缺陷）；合入时主会话须 `replay_source.sh linux`。
- `check_k6`（本件内核）→ **50/68、18 FAILED、EXIT=1**，与完成区所报一致。

**K6 红归因（独立验证，非采信）**
- 干净 master 内核同条件（同 `.config` 除 `INITRAMFS_SOURCE` 路径、同 initramfs `sha256 dc942eb1…`、同 QEMU 安装根、K6 现场自建 BootROM）新建私有树全量重建 → **48/68、20 FAILED、EXIT=1**。
- 失败项按名比对：交集 18、**本件独有红 = 0**；master 多 2 项（`S 内核把 /init 当作 init 进程执行`、`E 不是超时 rc124`），E 同一项 actual `0` vs `124` ⇒ **K6 红非本件引入，红集未扩大**，与 engineer「引擎侧异步入口」归因一致。
- 限制：该轮是 master 内核 + 本件 BootROM（`check_k6` 现场 `build_firmware`），非全 master 基线；全 master 基线只会更红——旧 hmon 读 `cg5 rc4` 在 QEMU 0.8.1 走 `cfx_reg_ptr` case5 default ⇒ CFXREG，启动即败。

**独立注入（改被测产物 → 重跑同一脚本 → FAIL → `cp`+md5 还原 → 回绿）**
- 注入 `arch/dadao/include/asm/ptw.h` `PTW_RC_FAULT 4→5`（`b73fc2c7…`→`14a73dc5…`）→ 同一 `run.sh` → **`EVIDENCE: FAIL (FAIL=1)`、`EXIT=1`**，5 项红（新解码常量 / check-patch-tree / K0 / K1 / K2 / K5）。
- 还原前复查 md5 仍 `14a73dc5…` → `cp -p` → `md5sum -c` OK、mtime 回 `02:27:50` → `run.sh` → **`EVIDENCE: PASS (FAIL=0)`、`EXIT=0`**；`run.sh` 自带 cg5 注入亦实测 FAIL→还原回 `fe47245e…` 后回绿。

**约束核验**
- 范围：`git status -uall` 前后 36 行逐行一致 = 声明的 25 重导 + 1 新补丁 / `series` / README / changelog / 2 个 vast 汇编 / 5 个单测 / 任务书；**分支无提交**；无 `spec/`、契约、qemu/gem5/RTL/LLVM 改动（`git diff master` 多出的 6 个文件属 master 领先提交，工作树未改）；共享源树 `git status` 空、`async_trap.S`/`ptw.h` mtime 早于本任务 ⇒ **未被写**。
- 语义对 `DADAO-12 §3.5/§3.6/§3.8/§4.5/§4.9/§4.10` 与 `contract-see`：cg4 `rc0–rc5` 入口记录、cg5 `rc0–rc3` 出口意图、cg7 `rc63/rc62` scratch、`PTWFAULT=1<<15`、`cfx_ptw cg8 rc4` bit15 `PTWACCERR`、`cfx_time=62`、UART32/33 = `cg32/33` + `cg16` bit32/33 ⇒ **均一致**；`components/linux/**` 旧编号/旧名残留 0（`DGPTRAP|ADWBFAIL|PTWMEM|cfx_llc|UART0…`、`cg5 rc8-11`、`cg6` 全 0）。
- 证据脚本：每条断言有可达 FAIL、无恒真（K0–K5 四条 rc 现场捕获，两轮注入均实测翻转）；完成区 9 行 ≤30；任务书无运行期路径；`run.sh` 无绝对运行期路径。

**finding（不阻断，交 architect 定夺）**
- F1 `kernel/async_trap.S`：`frame.ip`/`frame.status`（读 `dadao_async_cause_ip`/`dadao_async_prev_mode`，第 109–117 行）落在第 4 步从 `cg15` 刷新这两个全局（第 133–157 行）**之前**，master 是先刷新后读。master 同条件仍红且红集为本件超集 ⇒ 非本次红因，但读序与 master 相反，建议后续任务复核。
- F2 QEMU `helper_cfx2rd`：`cfx_uart` 分支先于通用 `cfx_reg_ptr`，而 `dadao_uart_reg_read` 只认 cg8/rc1、cg16、cg32/33 ⇒ `cfx_uart` 的 cg0–cg5、cg7 一律 CFXREG，违反 `DADAO-12 §3` 与 `contract-see`「每个 cfx 提供 cg0–cg7 共有寄存器」⇒ **QEMU 实现缺陷**，请开 issue 归 qemu 后续任务；内核不触碰 `cfx_uart` 的规避成立。
- F3 文档级：`tests/unit/linux/k2_trap_probe.py:45` docstring 仍写「DGPTRAP bitmap bit of ADR-0062」；`tests/ee-vast/hmon_k0_vast.S` 第 128–132 行注释自相矛盾（先说 cfx61 未实现、又说 cfx61 是本机实现的 M20 源）。按文档级小错不阻断，随收尾改。

**判决：Accepted**
