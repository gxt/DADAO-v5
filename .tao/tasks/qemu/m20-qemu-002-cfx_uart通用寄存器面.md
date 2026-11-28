# m20-qemu-002: QEMU `cfx_uart` cg0–cg7 共有寄存器面

**模块**：qemu
**项目里程碑**：M20
**依赖**：`m20-qemu-001`（cfx_uart 寄存器面/编号/异步源已落地）、`m20-infra-003`/`m20-infra-004`（私有源树/私有安装根/模块级门控）
**可并行分片**：否（QEMU 组件写者）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

## 背景（ISS-m20-014，已登记）

`helper_cfx2rd`/`helper_cfx2rc` 里 `cfx_uart` 的专属分支写在通用 `cfx_reg_ptr` 之前，且其外层判据只有 `dadao_cfxha_map[ci] == DADAO_CFXHA_UART`（**没有 cg 约束**）——于是任何 `cfx_uart` 的 cg 访问都被它截获。`dadao_uart_reg_read/write` 内部只认 `cg8/rc1`（exist）、`cg16 rc16/17/18`（mask/pending/ack）、`cg32/33`（实例寄存器组），其余一律返回 `false` ⇒ `CFXREG`。

后果：访问 `cfx_uart cg0–cg5/cg7`（每个非 reserved cfx 都该有的共有寄存器面，`DADAO-12 §3` + `contract-see §3`）**全部报 CFXREG**，而不是落到通用 `cfx_reg_ptr`。实测（`m20-linux-001` 复核）：hmon 读 cfx61 `cg8` 正常，`cg0–5` 全 CFXREG ⇒ 内核/固件无法按通用面探测 `cfx_uart`，UART32/33 事件路径被绕开。

## 已核实的补丁/函数位置（事实，非推测）

- 补丁文件：`components/qemu/patches/target/dadao/helper.c.patch`（`series` 69 份不变，本任务只改这一份）。
- `cfx_reg_ptr`（通用共有面，已正确服务 cg0–2 模式寄存器、cg3、cg4 入口记录、cg5 出口意图、cg7 身份/计数/scratch）：约 2313 行起。
- `dadao_uart_reg_read`（约 2991 行）/`dadao_uart_reg_write`（约 3024 行）：内部逻辑正确，只认 cg8/cg16/cg32/33。
- `helper_cfx2rd`（约 3864 行起）的 `cfx_uart` 分支：约 4028–4042 行（`if (dadao_cfxha_map[ci] == DADAO_CFXHA_UART) { … dadao_uart_reg_read … return; }`），紧随其后是通用 `p = cfx_reg_ptr(env, ci, cg, rc, false);`（4043 行）。
- `helper_cfx2rc`（约 4056 行起）的 `cfx_uart` 分支：约 4201–4212 行（`if (dadao_cfxha_map[ci] == DADAO_CFXHA_UART) { … dadao_uart_reg_write … return; }`），紧随其后是通用 `p = cfx_reg_ptr(env, ci, cg, rc, true);`（4213 行）。
- 常量（`components/qemu/patches/target/dadao/cpu.h.patch`）：`DADAO_CFXHA_UART=61`（420 行）、`DADAO_UART_INSTANCES=2`（428 行）、`DADAO_UART_CG_BASE=32`（429 行）、`DADAO_UART_EXIST=0x3`（433 行）。
- 实现范围：cfx61 只在 Vast 实现（`cpu.c.patch` `DADAO_CFX_IMPL_VAST` 含 bit 61，`DADAO_CFX_IMPL_TINY` 不含）⇒ **探针必须跑 Vast（`-M kaiwu-vast`），Tiny 探针不适用**。
- 复位值：`cpu.c.patch` 约 319–388 行的 `for (i < DADAO_NUM_CFX)` 复位循环已对**所有 10 个 cfx 行**（含 cfx61）正确初始化 cg0–3 模式、cg4 入口记录、cg5 出口意图（rc3 复位全 1）、cg7 身份/计数/`scratch_regs_num=2`；故**复位值无需改动**，本任务纯属路由修复。
- 期望真源：`tests/data/cfx/cfx-register-matrix.tsv`（cfxha=61 段，484–542 / 738–748 行）为共有面 + UART 专属面的权威矩阵；语义正文 `spec/DADAO-12 §3` + `.tao/contracts/contract-see.md §3`。

## 目标

1. **收窄 `cfx_uart` 专属分支**（`helper_cfx2rd` 与 `helper_cfx2rc` 各一处）：外层判据由「`== DADAO_CFXHA_UART`」改为「`== DADAO_CFXHA_UART && (cg == 8 || cg == 16 || (cg >= DADAO_UART_CG_BASE && cg < DADAO_UART_CG_BASE + DADAO_UART_INSTANCES))`」——即只接管 `cg8/rc1`（exist）、`cg16`（mask/pending/ack）、`cg32/33`（实例寄存器组）；其余 cg（含 `cg0–5`、`cg7` 共有面）**回落到通用 `cfx_reg_ptr`**。`dadao_uart_reg_read/write` 内部逻辑不动（它本就只认这三组）。
2. **访问属性/复位值与矩阵、spec 一致**（修复后由通用 `cfx_reg_ptr` 天然保证）：`cg4` 入口记录 HW/RO（写 ⇒ CFXREG）、`cg5` 出口意图 HW/RW（rc0–3 可写、rc4+ ⇒ CFXREG）、`cg7` 配置+scratch（rc0–6 RO、`rc48–63` 按 `idx=63-rc<N` 的窗口 RW、窗口外与 rc7–47 ⇒ CFXREG）、`cg0–3` 模式寄存器与 `cg6` 内部空间描述不变（`cg6` 已有独立通用分支，位于 uart 分支之前，不受影响）。
3. **补单例探针**（Vast）：读 `cfx_uart cg4/cg5/cg7` 成功且值符合约定；读 `cg16 rc16/17/18`、`cg32/33` 仍走专属面；写只读槽（如 `cg4 rc0`、`cg7 rc0/rc6`、`cg16 rc17` pending）⇒ CFXREG。

## 验收（逐条贴真实 rc）

1. **私有 qemu 构建**（`m20-infra-003/004` 规则）：`tools/infra/private_source.sh qemu m20-qemu-002` → 改补丁 → 私有 build 目录构建 `build-qemu` rc=0；`check-qemu-forms` rc=0；`check-patch-tree` qemu 段 0 problem（判据取 qemu 段 assertion 数，不取全仓 rc，同 `m19-qemu-002`/`m20-qemu-001` 口径）；`check-component-changelog` rc=0；changelog 追加本任务一条。
2. **单例探针 rc=0**（Vast，`-M kaiwu-vast`）：断言① `cfx_uart cg4/cg5/cg7` 读成功、值符合 `cfx-register-matrix.tsv` + `DADAO-12 §3`（cg7 rc0=61、rc1=0x0001_0000、rc6=2、scratch 窗口；cg4 入口记录复位 0；cg5 rc3 复位全 1）；断言② `cg16`/`cg32/33` 读/写仍走专属面（与修复前一致）；断言③ 写 `cg4 rc0`/`cg7 rc0`/`cg16 rc17` 等只读槽 ⇒ CFXREG。期望值从 spec/矩阵**独立派生**，不从 QEMU 实现反推。
3. **注入→FAIL→还原→回绿**：注入「把 `cg4` 重新路由到 UART 专属面」（在收窄后的判据里加 `|| cg == 4`）⇒ 探针必红（`cfx_uart cg4` 读变 CFXREG）；`cp`+md5 还原补丁 + 重建 ⇒ 回绿（qemu md5 与注入前全等、探针 rc=0）。每条断言有可达 FAIL，禁恒真/禁同源自比。
4. **证据脚本** `run.sh` 落运行期证据目录，覆盖 1–3 全段、`SCRIPT_RC`/`PASS`/`FAIL` 现场统计；基线红逐行对照（若 `check-patch-tree` 全仓仍 52 problem 属共享源树并发态，须逐行 `diff` 证明与本任务无关、qemu 段 0）。
5. 不改 `spec/`、契约、矩阵、`Makefile`、其它组件；不升版本号。

## 约束

独立 worktree（分支 = `m20-qemu-002`）；不提交 git；只动 `components/qemu/**`（`helper.c.patch` + `changelog.md`）+ 探针资产 + 本任务书；私有源树/私有安装根纪律照 `m20-infra-003/004`（共享树只读、不拿共享 gate lock）；完成区不写具体 `.work/**`/运行期绝对路径；探针改动落在任务书范围并写进「修改文件」。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
