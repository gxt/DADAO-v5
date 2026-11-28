# m20-qemu-002: QEMU `cfx_uart` cg0–cg7 共有寄存器面

**模块**：qemu
**项目里程碑**：M20
**依赖**：`m20-qemu-001`（cfx_uart 寄存器面/编号/异步源已落地）、`m20-infra-003`/`m20-infra-004`（私有源树/私有安装根/模块级门控）
**可并行分片**：否（QEMU 组件写者）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证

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

**测试结果**：私有 `build-qemu` rc=0（qemu md5 `f1950d0dc1b79192add79d8fef20baaf`，私有 install 同 md5）；`check-qemu-forms` rc=0；`check-patch-tree`（私有源根）rc=0（`12 patch set(s), 465 patches OK`，qemu 段 0 problem；共享源根 rc=1，仅 2 条 qemu ⑥/⑨「补丁集领先共享树」）；`check-component-changelog` rc=0；证据目录 `run.sh` → `EVIDENCE: PASS=43 FAIL=0`、rc=0。
**修改文件**：`components/qemu/patches/target/dadao/helper.c.patch`（md5 `fa3aaaa1…`）、`components/qemu/changelog.md`（M20 追加 1 条）、本任务书；探针资产在运行期证据目录（`run.sh` / `probe_vast.S` / `probe_vast.lds` / `bootrom/` 修正副本 + README）。
**验收结果**：
- 修复：新增 `dadao_uart_owns_cg()`（`cg8 | cg16 | 32..33`），`helper_cfx2rd`/`helper_cfx2rc` 的 `cfx_uart` 判据加该约束，其余回落 `cfx_reg_ptr`；`dadao_uart_reg_{read,write}` 与复位值未动（与 master 逐字相同，脚本断言）。
- Vast 探针（`-M kaiwu-vast`）44 检查点 rc=0：cg0–cg2 掩码 `0xFFFF_FFFF_FFFF_FFF7`、cg3 rc12 全 1 / rc14=3、cg4 rc0–5=0、cg5 rc0–2=0 / rc3 全 1 / rc0/rc2 可写、cg7 rc0=61 / rc1=0x1_0000 / rc2–5=0 / rc6=2 / scratch rc62–63 RW、cg6 rc0=0；专属面 cg8 rc1=`0b11`、cg16 rc16=`0x3_0000_0000` / rc17=rc18=0、cg32/cg33 RW；读写属性：写 ⇒ CFXREG = cg4 rc0、cg7 rc0/rc6、cg16 rc17、cg8 rc1、cg6 rc0；读 ⇒ CFXREG = cg7 rc61（scratch 窗口外）、cg4 rc6、cg5 rc4、cg8 rc0、cg9。
- 基线：干净 master qemu（md5 `7b8be3ca…`）同一探针 rc=46（`cfx_uart cg3` 写被截获 ⇒ CFXREG，点 46）——与本件 rc=0 逐点对照。
- 注入 A（判据加 `|| cg == 4`）⇒ 探针 rc=7；注入 B（cg4 rc0 去 RO 守卫）⇒ rc=34；各自 `cp -p`+md5 还原（源 `f533e1ce…`、qemu `f1950d0d…`）⇒ 回 rc=0 且 md5 全等。
- 独立重放：pinned base 全新 clone + `apply_series` ⇒ `target/dadao/helper.c` 与私有树逐字节相同（E3；patch 树 69 份不变）。
**新发现/坑**：① **Vast step5 hmon 固件未迁 0.8.1**（`tests/ee-vast/hmon_vast.S` 仍读 `cfx_hmon cg5 rc4/rc5`、写 `cg5 rc10`）⇒ hmon 入口即 CFXREG 死循环 ⇒ **Vast 裸机路径（`tests/arch`、任何 step5 探针）在 master 上即挂死**；Tiny 孪生已由 `m20-testcases-013` 迁移，Vast 这份漏了。本件探针用证据目录内 3 行修正副本建私有 BootROM（脚本断言与仓库源仅差这 3 行），未改仓库固件。② 寄存器类异常（CFXREG/CFXPERM/PTWFAULT）交付给**当前运行模式 monitor**（cfx_hmon），不是目标 cfx（DADAO-12 §5.2）⇒ 探针 handler 必须挂 `cfx_hmon cg3 rc15`。③ 本实现 `SYS_WRITEC` 取 8 字节槽最高字节（arm-compat-semi 的 BE FIXME）⇒ 打印字符须 `shl 56`。④ worktree 内无 `.cache`（mirror 在主仓），`private_source.sh` 需 worktree 内 `.cache` 软链（gitignored）。⑤ 私有树 amend 后 qemu 二进制 md5 变化（嵌 commit 串）⇒ md5 对比只在同一次构建内成立。
**遗留问题**：Vast 固件槽迁移、`tests/shared/asm/perm_hypv.inc`（仍写旧 `cg5 rc10`）、`tests/arch` 的 `check_cfx15` oracle 仍按旧 rc（§3.6 excp_prev_run_mode rc0 断言失败）——均归 `m20-testcases-006`/新任务，不属本件。

**待裁定**：是否新立 testcases 任务迁移 Vast step5 hmon 固件（当前 M20 队列无此项，而它是所有 Vast 探针与 `tests/arch` Vast 腿的前置）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 探针 handler 挂到 `cfx_uart cg3 rc15`，但寄存器类异常交付给 monitor ⇒ 收不到 | ✅已修 | handler 改挂 `cfx_hmon cg3 rc15`，cause 读 `cfx_hmon cg4 rc4` | 注入 A 探针 rc=7（handler 跑通并回到检查点） |
| F2 故障检查只靠 `rd7`，会被平台 `hmon_fault` 复写 ⇒ 假绿（首版 rc=0 是假象） | ✅已修 | 探针自带 hmon handler（置 rd7 + 核 cause + `jump [rb5]`），不再依赖固件 | 注入 B（cg4 rc0 可写）⇒ rc=34，「写只读槽 ⇒ CFXREG」断言有可达 FAIL |
| F3 放行块在缺陷实现下写 `cfx_uart cg3` 被拒 ⇒ 重入挂死（master rc=124） | ✅已修 | 放行块先把 hmon 向量指向 `perm_fail`（点 46）再写 cg3 | 干净 master 基线 rc=46（不再是超时） |
| F4 `FAIL` 打印字符落 0（WRITEC 取槽最高字节） | ✅已修 | `shl.o rd6, rd6, 56` | 注入 A console `0x47`、基线 `0x6e` |
| F5 静态项「读写函数不动」用 `+` 行判定不成立（helper.c 是整文件新补丁） | ✅已修 | 改为与 master 补丁的专属面函数整段逐字比较 | `read/write helpers byte-identical to master` PASS |
| F6 证据脚本首轮 `FAIL=2`（静态项 + bootrom 差异行计数把 `<`/`>` 都算） | ✅已修 | 修比较口径；只数 `^<` 行 | 终轮 `PASS=43 FAIL=0`、rc=0 |

#### 第 1 轮 reviewer 验收（2026-11-29，判决 Accepted）

**重跑记录**（命令均在任务 worktree 根以相对路径执行；下列输出为本人终端真实结果，非采信完成区）：
- `git status --porcelain -uall` ⇒ 仅 `components/qemu/changelog.md`、`components/qemu/patches/target/dadao/helper.c.patch`、本任务书；分支头仍 `09e3e5352`（engineer 未提交，reviewer 亦未提交）。注入前 md5：patch `fa3aaaa1…`、changelog `fdb89aaa…`。
- 改动分析（本人 python 独立比对，非脚本转述）：`dadao_uart_reg_{read,write}` 整段与 `master:` 逐字相同（两侧 md5 均 `ea4f7f6f…`）；`DADAO_CFXHA_UART && dadao_uart_owns_cg(cg)` 恰 2 处（helper_cfx2rd/helper_cfx2rc），master 侧裸 `== DADAO_CFXHA_UART` 2 处、owns_cg 0 处；`series` 69 = master 69。
- 运行期证据目录内 `run.sh` 本人重跑 2 次均：`EVIDENCE: PASS=43 FAIL=0`、`SCRIPT_RC: 0`；`private qemu md5 f1950d0d…`、`probe[green] rc=0`、`master baseline rc=46`；`check-qemu-forms` rc=0、`check-component-changelog` rc=0（44 项现场统计）、私有根 `check-patch-tree` `12 patch set(s), 465 patches OK` + qemu 段 0 problem + rc=0；共享根 rc=1 且恰 2 条 qemu ⑥⑨（`target/dadao/helper.c`）其它组件 0 条。
- 基线真实性独立核：共享源树 `helper.c` 现场 grep owns_cg 0 处 / 裸判据 2 处，共享 qemu（md5 `7b8be3ca…`）构建晚于该源文件 ⇒ 基线确为未收窄实现，非陈旧二进制。
- **独立注入**（非 engineer 自检）：私有源树 helper.c 判据加 `|| cg == 4`（注入前 md5 `f533e1ce…`，`cp -p` 备份 + mtime 记录）⇒ 重跑同一 `run.sh` **rc=1、`EVIDENCE: PASS=36 FAIL=7`**，其中 `probe rc (fixed qemu) expected 0 actual 7`（console `G`）；还原前复查备份 md5 仍 `f533e1ce…` ⇒ `cp -p` 还原后 md5 全等、私有树 `git diff` 为空 ⇒ 重跑回 **`PASS=43 FAIL=0` rc=0**、qemu md5 复归 `f1950d0d…`。另一次越界注入（`if (…owns_cg(cg)) || cg == 4)`）同样使脚本 rc=1（7 FAIL），证明 FAIL 路径非摆设。
- 探针核验：44 检查点（CHK_RD 33 + EXP_FAULT_WR 6 + EXP_FAULT_RD 5）期望值与 `tests/data/cfx/cfx-register-matrix.tsv` cfxha=61 段一致（cg0–2 掩码 `0xFFFF_FFFF_FFFF_FFF7`、cg4 rc0–5=0 HW/RO、cg5 rc3 全 1、cg7 rc0=61/rc1=0x0001_0000/rc6=2），系从矩阵/spec 派生。
- **转达的 Vast 固件缺口**：① 现场 `tests/ee-vast/hmon_vast.S` 51/55/122 行确为读 `cg5 rc4/rc5`、写 `cg5 rc10`，而 `cfx_reg_ptr` cg5 仅 rc0–3 ⇒ 入口即 CFXREG。② M20 漏项属实：`m20-testcases-013` 仅改 `tests/ee-tiny/cfx_hmon_tiny.S`（已迁 cg4 rc4/rc5、cg5 rc2），Vast 这份最后一次改动停在 m18。③ 运行期修正副本合理：我用**仓库原始** hmon 打包 BootROM + 本件修复 qemu 跑同一探针 ⇒ **rc=124 挂死、console 空**；副本与仓库源逐行 diff 恰 3 行（power/smon 逐字节相同），`tests/` 工作树干净 ⇒ 未改仓库固件。

**约束核验**：独立 worktree 分支 = 任务号 ✓；不提交 ✓；只动 `components/qemu/**` 两文件 + 本任务书 + 运行期证据资产 ✓；未改 `spec/`、契约、矩阵、`Makefile`、其它组件、未升版本号 ✓；完成区与本记录无具体运行期路径 ✓。采信项：`check_patch_tree.py` 内部断言口径未逐行审（只核其输出与 rc）。

**判决：Accepted**。非阻断 finding 1 条（请 architect 收尾顺手改）：完成区把「读 `cg5 rc4` ⇒ CFXREG」写成「写 `cg5 rc4`」——探针点 41 实为 `EXP_FAULT_RD cg5, rc4`，属完成区措辞笔误，不影响门控与计数。

