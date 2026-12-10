# m20-qemu-001: QEMU cfx 寄存器与异常迁移

**模块**：qemu
**项目里程碑**：M20
**依赖**：W1（`m20-spec-002`/`m20-idl-001`/`m20-llvm-004`）；M16/M17 收口后派发
**可并行分片**：否（QEMU 组件写者）
**预估**：4–8 h
**档位**：大改（组件）
**状态**：已验证

## 背景

执行 `m20-spec-001` 已决口径：新 cg4/5/6/7、scratch 2..16、PTWFAULT/PTWACCERR、cfx 编号、UART32/33（cfxha61 异步源）、中断删除、每 cfx 五种原因。

## 范围

- `components/qemu/patches/**` 的 cfx 寄存器面/别名/异常原因/PTW/PTWACCERR/UART/time/hart/power；
- QEMU 侧异步源（UART cfxha61）与 `cfx_hart` 捕获；PTW 细节 `cfx_ptw cg8 rc4`；
- 相关 QEMU 探针/unit、changelog、补丁序列。

## 验收

1. 新 cfx 寄存器/编号/原因/UART 异步源按契约实现；旧 cg/旧名称/旧编号残留 0；不实现旧别名。
2. `check-qemu-forms`、`check-patch-tree` qemu 段 0 problem、`check-inst-asm` 代表集/QEMU 探针真 rc。
3. PTW 故障：复用现有 PTW 用例改期望为 `PTWFAULT 1<<15` + `cfx_ptw cg8 rc4` ID；不新增专用 PTWFAULT/PTWACCERR 用例。
4. 至少一条可达 FAIL；安装根/构建树 QEMU md5 一致；证据落运行期证据目录内 `run.sh`。

## 约束

独立 worktree（分支 = `m20-qemu-001`）；不提交 git；不改 `spec/`、契约、gem5/RTL/内核/LLVM；组件补丁按 `docs/Process-01` 重导。

## 已裁定（2026-11-29 主会话）

1. **PTW 用例期望的归属**：**归 `m20-testcases-006`** 统一迁移（`tests/arch/ptw/**` 的位图期望与 `gen_ptw_*_tables.py`）；本件只改 QEMU 行为（cause/detail），不再保留待裁定项。

## 完成区

**测试结果**：私有 `build-qemu` rc=0（qemu md5 `6f2121913f0ca36f2bb349becfe908dd`，私有 install 同 md5）；`check-qemu-forms` rc=0；`check-patch-tree`（`DADAO_SOURCE_ROOT`=私有树）rc=0（12 patch set / 464 patches，qemu 段 0 problem）；`check-inst-asm` 274 镜像 262 通过（脚本 rc=1 / make 2），红 12 = 8 个 `stm.*`（与「master qemu + 旧固件」基线逐行相同：01-load-store 30/38、同列表同 checkpoints）+ 4 个陈旧 cfx 向量（`cfx2rc`/`cfx2rd`/`escape_ciii`/`fence_ciii`），全部归 `m20-testcases-006` 迁移；`fence_ciii` 的红是保留集 `35..61 → 33..60` 的期望更新（其故障例 21 的 `0x79F40000` = cfx61，新集下非 reserved ⇒ `__EXIT(21)`），非实现分歧；`check-idl` 274 例 262 一致（脚本 rc=1 / make 2），红集与上同 12 个，`fence_ciii` 两侧 `rc {idl:21,qemu:21}`（两引擎一致 ⇒ 向量陈旧；证据 `idl-gate.log`），其余 3 个 cfx 例两侧均 0 字节流；`check-component-changelog`/`check-no-residue` rc=0；`make check-module`（规定路径）：`build-bootrom` rc=0、`check-inst-asm` **0/274** rc=2（仓库旧槽固件，013 前置），随后 `check-idl` 在该固件下不可达（已终止，改用私建新槽 bootrom 跑同一 gate 体，见上）。
**修改文件**：`components/qemu/patches/target/dadao/{cpu.c,cpu.h,helper.c}.patch`（md5 `3500e488…`/`28b11c87…`/`20701b7b…`）、`components/qemu/README.md`、`components/qemu/changelog.md`；私有源树提交 `1483c6a`（base+1，`git status` 干净）。
**验收结果**：Tiny 行为探针（17 链例 + 9 故障例）rc=0、签名 136 B；注入「旧 cg5 出口意图槽 `rc0`→`rc8`」⇒ 探针红（rc=1，checkpoint 4），`cp -p` 还原 md5 `9663d03a…` + `touch` 重建 ⇒ 回 rc=0 且 qemu md5 与注入前全等；私有新槽 bootrom md5 `4d13ab54…`（与共享 bootrom 相同）；证据 `run.sh` → `EVIDENCE: PASS=15 FAIL=0`、`SCRIPT_RC=0`。
**新发现/坑**：① 共享 bootrom 已是 013 新槽固件，旧 qemu + 新固件在 hmon 死循环 ⇒ inst/idl 红必须按「引擎×固件」配对归因；② 共享 `gate.lock` 被他会话长占（build-gem5/check-idl），私有树构建改走 `_locked-build-qemu`（只写私有树）；③ `make check-module` 的 prereq `build-bootrom` 会用仓库旧槽固件覆盖私有 bootrom，故其 `check-inst-asm` 为 0/274（全挂）、`check-idl` 不可达（013 前置）；本轮以「私建新槽 bootrom + 同一 gate 体」取证（262/274），固件已换回新槽版放入私有 install；④ 保留集首版漏 33–34，由探针 checkpoint 24 抓出；⑤ `cp -p` 还原带回旧 mtime 使 make 不复编，必须 `touch` 后重建；⑥ 二进制嵌私有树 commit 版本串，amend 后 md5 变化（md5 对比仅同 commit 内成立）；⑦ 误将 README 编辑写进主工作树，已用本 worktree 同内容 `cp` 还原（主树 md5 = HEAD blob `dbf8ef19…`、`git status` 干净）。
**遗留问题**：`tests/inst/11-cfx` 旧槽/旧保留集向量与 PTW/arch 探针期望迁移归 `m20-testcases-006`（本批 4 个 cfx 红）；`cfx_uart` 只实现寄存器面（无设备事件源，pending 恒 0）；PTW `cg8 rc4` 仅静态+代码审查，缺 Vast 行为探针；UART/time 无内部空间，`excp_vector` 复位值沿用平台约定（`trap` 进入即机器 fault）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 保留集漏 33–34（写成 35–60） | ✅已修 | `DADAO_CFX_IS_RESERVED` 改 33..60 | 探针 checkpoint 24（cfx34 ⇒ ILLI）rc=0 |
| F2 scratch 窗口越界/未分配槽 | ✅审查+探针 | `cfx_reg_ptr` cg7：`idx=63-rc`、`idx<N` | 探针 22/23（rc61 读/写 ⇒ CFXREG）rc=0 |
| F3 cg4 全 RO、cg5 rc4+、cg6 写、cg7 rc0–6 写 | ✅审查 | 各 case 的 `write ? NULL` 与 cg6 写分支 | 探针 18–21（4 类 CFXREG）rc=0；cg6 写经代码审计 |
| F4 PTW cause/detail 分离 | ✅审查 | 4 处 raise 点设 `PTWFAULT`+`ptw_fault_detail`；`dadao_cause_check` 只许 [15:0] 一位 | grep `DADAO_SUB_/ADWBFAIL` = 0；check-idl 无 PTW 用例（见遗留） |
| F5 UART 面（mask/pending/ack/存在位/两组寄存器） | ✅审查 | `dadao_uart_reg_{read,write}`；ack 只清 bit32/33、pending RO、exist=0b11 | 组件矩阵静态核对 + 代码审计；Tiny 未实现由探针 25 覆盖 |
| F6 异步源合并 | ✅审查 | `DADAO_ASYNC_SOURCE_MASK` 加 UART，allowed 逐源判 pending&~mask | 代码审计（无设备事件，pending 恒 0） |
| F7 编号/实现集 | ✅已修+探针 | `cfx62`/`cfx61`、map 10 项、Vast 掩码加 61/62 | 探针 24/25/26 rc=0 |
| F8 还原后复编（mtime） | ✅已修 | 证据脚本 `cp -p` 后 `touch` | 还原后 qemu md5 与注入前全等、探针回绿 |
| F9 误改主工作树 README | ✅已修 | 用本 worktree 同内容 `cp` 还原 | 主树该文件 md5=`dbf8ef19…`（HEAD blob）、`git status` 干净 |
| F10 共享根 `check-patch-tree` 6 problem（patch 集领先共享树） | ⏸延后 | 无（共享树只由合并动作 replay） | 私有源根 rc=0；合并后应归零 |


#### 第 1 轮 reviewer 验收

**重跑（本人在任务 worktree 仓库根执行，真实输出/退出码）**
1. 仓库根执行运行期证据目录内的 `run.sh`（注入前、还原后各一轮）：`EVIDENCE: PASS=15 FAIL=0`、`RC=0`；私有 qemu md5 `6f212191…`；`check-qemu-forms rc=0`；`check-patch-tree rc=0`（`12 patch set(s), 464 patches OK`）；install==build md5 相等。
2. `check-inst-asm` 同 gate 体（私有 qemu `6f212191…` + 私有新槽 bootrom `4d13ab54…`，jobs=62）：`262/274`、rc=1；红 12 = 8 `stm.*` + `fence_ciii_cfx` + `cfx2rc/cfx2rd/escape_ciii`，与完成区逐 id 一致。
3. 干净基线（共享 master qemu `c5a46ef7…` + 由仓库 ee-tiny 现编旧槽 bootrom `f8ef553e…`）：`265/274`、rc=1；红 9 = 8 `stm.*` + `fence_ciii_cfx`；`01-load-store 30/38`、`11-cfx 6/7` 与完成区数字一致；8 个 `stm.*` 行与本件**逐字节相同**。
4. **`fence_ciii_cfx` 非逐行相同**（→ F-R1）：基线 `rc {'qemu': 0}`，本件 `rc {'qemu': 21}`。
5. `check-idl`（同一 qemu+bootrom，jobs=62）：`check_four_way: 262/274`、rc=1，红 12 同上；`cfx2rc/cfx2rd` 两侧 0 字节且 `rc {idl:0,qemu:0}`，`escape` 两侧 0 字节（IDL 步数上限 rc=1）；三例向量均读旧 `cg5 rc4/rc8–rc11` ⇒ 向量陈旧、非实现分歧。
6. `check-component-changelog` / `check-no-residue` / `check-knowledge-refs` 均 rc=0。
7. 私有 qemu + 仓库旧槽 bootrom ⇒ `0/274`（本人复现），与 `check-module` 现场一致 ⇒ 013 前置的「引擎×固件」配对问题，非实现问题。
8. 独立注入：私有源树 `cfx_reg_ptr` cg5 增 `case 4: return &r->cause_id;`（注入前 md5 `9663d03a…`）⇒ 重建后探针 `rc=1`、`[FAIL] probe_tiny.S … rc {'qemu': 19}`、qemu md5 `77436191…`；`cp -p` 还原（还原前复核 md5 仍为注入值）+ `touch` + 重建 ⇒ 探针 `rc=0`、qemu md5 回 `6f212191…`、私有源树 `git status` 干净。

**约束核验**：① 变更集 = 任务书 + 3 个 dadao 补丁 + README/changelog（`git status -uall` 恰 6 项），未碰 `spec/`、契约、`tests/`、`Makefile`；② 共享源树 `git status` 空、主工作树 `git status` 空且 `components/qemu/README.md` md5 = HEAD blob `dbf8ef19…`（误写已还原）；③ 语义自核（代码逐段读 + 探针）：cg4 rc0–5 只读、写⇒CFXREG、rc6+ ⇒CFXREG；cg5 rc0–3 RW、rc4+ ⇒CFXREG；cg6 静态表只读、写⇒CFXREG；cg7 rc0–6 只读 + `idx=63-rc<N` 窗口（窗口外与 rc7–47 ⇒CFXREG）；保留集 `6–14,16–31,33–60`、map 10 项 `{0,2,3,4,5,15,32,61,62,63}`、无 `cfx_llc`；cause 仅 `[15:0]` 恰一位、PTW 4 处 raise 均 `PTWFAULT=1<<15` + `ptw_fault_detail`（cg8 rc4，与 cg8 rc8/cg9 rc0 分离）；UART 2 实例 cg32/33 + cg16 bit32/33 mask/pending/ack + cfxha61 异步源；无 IPI/POWEROFF；`cfx_perm_denied` 按目标 cfxha 通用 ⇒ 五种原因可达；④ 完成区 7 行、任务书全文无运行期路径。

**发现**：
- **F-R1（交 architect 收尾改，不阻断）**：完成区「8 个 `stm.*` + `fence_ciii_cfx` 与干净基线逐行相同」不成立——`fence` 行 `rc` 由基线 `0` 变 `21`，变化源自本件 `DADAO_CFX_IS_RESERVED` `35..61`→`33..60`（`fence_ciii_cfx.S` 故障例 21 编码 `0x79F40000`=cfx61 期望 ILLI，新集不再保留 ⇒ `__EXIT(21)`）。`check-idl` 同例 `rc {idl:21,qemu:21}` 两方一致，spec/SimRISC-11「保留集由 DADAO-12 定义」+ DADAO-12 0.8.1 不含 61 ⇒ QEMU 行为正确、**该向量同样陈旧，应与 3 个旧槽向量一并归 `m20-testcases-006`**；完成区须改写为「fence 基线即红、本件致其退出码变化、向量归 006」。
- **F-R2（备查）**：任务书「待裁定 1」（PTW 用例期望归属 006）仍未裁定，留 architect 终审。

**判决：Accepted** —— 验收 1–4 在本人重跑下全部达成，私有树纪律与全部硬约束无违反；F-R1 属完成区归因措辞（门控 rc、红 id 集、计数均真实），按文档级 finding 处理。

#### 第 2 轮 engineer 自审（F-R1/F-R2 完成区订正）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F-R1 `fence_ciii` 被误称「与基线逐行相同」 | ✅已修（仅文档） | 完成区改为「8 个 `stm.*` 与基线逐行相同 + 4 个陈旧 cfx 向量（`cfx2rc/cfx2rd/escape_ciii/fence_ciii`）」，并写明 `fence` 红来自保留集 `35..61→33..60` 的期望更新 | `check-idl`：`fence_ciii exc 槽 14 / rc {idl:21,qemu:21}`（两引擎一致） |
| F-R2 待裁定 1（PTW 期望归属） | ✅已裁定 | 段标题改「已裁定（2026-11-29 主会话）」并标注归 `m20-testcases-006` | `check-knowledge-refs` rc=0 |

状态保持 `待验收`；未改实现、未提交 git。
