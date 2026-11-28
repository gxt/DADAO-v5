# m20-llvm-004: LLVM cfx 别名/汇编反汇编迁移

**模块**：llvm
**项目里程碑**：M20
**依赖**：`m20-spec-002`（cfx 别名/契约冻结）；M16/M17 收口后派发
**可并行分片**：否（LLVM 单写者）
**预估**：2–4 h
**档位**：中改
**状态**：已验证

## 背景

执行 `m20-spec-001` 已决口径：cfx 编号/别名（删 llc、33/34 reserved、time=62/uart=61）、新 cg4/5/6/7、PTW/UART 名称。LLVM 侧只涉及 cfx 别名、汇编/反汇编立即数与 lit，不实现引擎语义。

## 范围

- `components/llvm-project/**` 中 cfx 别名/表/汇编器/反汇编器相关；
- `tests/unit/llvm/lit/**` 与 `tests/inst` 中受影响的汇编立即数/别名；
- 组件补丁序列/changelog；`cfx-aliases` 生成物按契约。

## 验收

1. 新 cfx 代码/别名与契约一致；旧编号/旧名称残留 0；不引入旧别名。
2. `make check-lit`、`check-instrinfo`、`check-patch-tree` 的 llvm 段 0 problem；安装根/构建树 `llvm-mc`/`llvm-objdump` md5 一致。
3. 至少一条可达 FAIL（旧别名/旧编号注入 ⇒ 红；`cp`+md5 还原后回绿）。
4. 证据落运行期证据目录内 `run.sh`。

## 约束

独立 worktree（分支 = `m20-llvm-004`）；不提交 git；不改 `spec/`、契约、引擎、`Makefile`；组件补丁按 `docs/Process-01` 重导。

## 待裁定

- **`tests/inst` 的 cfx 载体迁归属 `m20-testcases-006`（其范围含 cfx 向量迁移）；本件只改 lit，`tests/inst` 零改动已核**：
  - `tests/inst/11-cfx/cfx2rc_crrr_cfx.S:108-109`：用例 16 用 `cfxha=61` 期望 `ILLI`；61 现为 `cfx_uart`（非 reserved），按 `spec/Kaiwu §3`（`cfx2rc` 到非 reserved 未实现 cfx ⇒ `CFXREG`）期望应改，注释「6/61 分属两个保留段」失效。
  - `cfx2rd_crrr_cfx.S:5`、`trap_ciii_cfx.S:7`、`fence_ciii_cfx.S:7/17`：reserved 集写死 `35–61`，应为 `33–34、35–60`（61 非保留）。
  - `fence_ciii_cfx.S:58`：注释「cfx62 = uart」（62 现为 `cfx_time`；代码用 `cfx_uart` 已是 61）。
- **`tests/arch/**` 的旧名/旧编号**（同属 006/arch 面）：`tests/arch/umon/m5_perm_unimpl_cfxreg.S:8/20/28/29` 与 `expected.yaml:154` 仍用已删 cfx 名/cfxha 33（33 现 reserved ⇒ `trap` 为 `ILLI`，原期望 `CFXREG`），需换已分配未实现 cfx；`tests/arch/time/{time.body.S:21,time_rtl.S:1/17/37,check_time*.py,time_oracle.py}` 注释仍写 `cfxha 34`。注：`tests/unit/llvm/codegen/m5` 是指向 `tests/arch/umon` 的符号链接，`grep -R tests/unit/llvm` 会看到同一批旧名（物理文件在 `tests/arch/`，不在本任务写权内）。
- **共享安装根 cfx 表刷新**属合并动作（`make install-host` 或 `install-cfx-aliases`）：当前共享根 `share/dadao/cfx-aliases.txt` md5 `426ed2f1…`（旧），契约源为 `b689506d…`；刷新前共享根 `check-lit` 的 cfx 用例为环境性红。

## 完成区

**测试结果**：证据脚本 30/30 PASS（rc=0，含 `check-case-ledger` 与新 known-red 判据）。`make check-module COMPONENT=llvm TASK_ID=m20-llvm-004` rc=2：`check-instrinfo`/`test-codegen`/`check-cfx-alias-table` rc=0，`check-lit` 184/188 —— 失败集 == 已登记基线 `ISS-m20-009`（`smoke_{add,arith,fp,jump}.test`，均 `Exit Code: 124`；登记集从 issues 册现场解析，越界即红），cfx 用例 8/8 绿。`make check-case-ledger` rc=0（5889 条 = 基线 5884 + 新增 lit pattern 5）。注入：表内 uart/time 换回旧编号、给 33 挂旧别名 ⇒ `cfx-codes.s` 红；`cp`+md5 还原 ⇒ 回绿。
**修改文件**：汇编器/反汇编器 C++ 0 改（别名是运行时数据）；`tests/unit/llvm/lit/MC/DADAO/cfx-codes.s`（新）、`cfx2-space-stride.s`、`README-m5.md`、`tools/llvm/gen_cfx_alias_table.py`（docstring）、`components/llvm-project/changelog.md`（M20 条目）、`tests/case-ledger.tsv`（`--write` 重生成，恰好 +5 行 lit pattern）。补丁 0 份改，`series` 99 不变；证据脚本为运行期证据目录内的 `run.sh`。
**验收结果**：私有根 `llvm-mc` md5 `3c9a9ea9…`、`llvm-objdump` `77c91d47…`（构建树 == 安装根）；cfx 表源/构建副本/安装副本同为 `b689506d…`；`check-patch-tree` llvm-project 99 patch、0 problem（rc=0）；LLVM/lit 面旧名/旧编号 grep 0；`check-cfx-vectors` 36/36；`check-case-ledger` rc=0（diff 恰好 +5 行 lit pattern）；注入后 md5 对账还原一致。
**新发现/坑**：① `cfx2-space-stride.s` 的 `cg7 rc63` 在 0.8.1 下已无别名（space 数组移 cg6、cg7 改为配置/计数 + scratch），反汇编回退裸 `cfx0`——`m20-spec-002` 收尾未覆盖此例；② lit 测试子进程环境被 lit 过滤，不能靠 ambient `DADAO_CFX_ALIAS_FILE` 注入，改用安装根表副本；③ `install-host-private` 需要 `bin/lld`，`build-mc` 不含，须补 `make build-lld`；④ 共享根表仍旧（见待裁定），合并后须刷新。
**遗留问题**：共享根表刷新与 `tests/inst`/`tests/arch` 向量迁移（待裁定，交 006）；`ISS-m20-009` 4 例 e2e 基线红未动；`check-interface` 仍 KNOWN-RED `ISS-left-030`（gap 17 不变：HEAD 295/312，工作树 300/317）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| `cfx-codes.s` 依赖默认安装表，而共享根本轮仍旧 ⇒ 共享根 `check-lit` 会红 | ❌不修（设计使然） | — | 私有根 lit 通过；共享根红 = 表数据过期（待裁定），非代码缺陷；合并后 `install-host` 刷新即绿 |
| 新 lit 的 `cmp` 等价断言若表错但别名/数字碰巧同错 | ✅已修（加固） | 另用 `@enc` 字节逐条钉 61/62/63 | lit `cfx-codes.s` PASS；注入旧编号 ⇒ 红 |
| 证据脚本注入用 ambient env 会失效（lit 过滤环境） | ✅已修 | 改为篡改私有安装根表副本 | `--inject` 两路 红→还原绿，md5 对账 |
| 证据脚本 `DADAO_INSTALL_ROOT` 未取 realpath，`make` 的 MODULE 根校验拒绝 | ✅已修 | `PRIV=$(cd ... && pwd -P)` | `make check-lit`/`test-codegen` 在脚本内跑通 |
| 证据脚本 label 拼写 `$num_raw` 触发 unbound | ✅已修 | 改 `${num}_raw` 等 | `bash -n` + 29/29 PASS |
| `cfx2-space-stride.s` 期望未随表迁移，是真实新红 | ✅已修 | cg7 rc63 改裸 `cfx0` 回显 + 注释 | 该 lit PASS；check-lit 从 5 红降回 4 基线红 |
| **（reviewer R1）新增 lit pattern 未重生成 `tests/case-ledger.tsv` ⇒ `check-case-ledger` 红（自审漏检：未跑该门控）** | ✅已修 | `python3 tools/infra/check_case_ledger.py --write`（恰好 +5 行，无其它漂移）；run.sh 增加 `check-case-ledger` 断言 | `git diff --numstat` = `5 0`；`make check-case-ledger` rc=0（5889 = 基线 5884 + 5）；run.sh 30/30 |
| **（reviewer finding 1）run.sh 的 known-red 名单写死、`known_124` 只打印不断言** | ✅已修 | 改为从 `.tao/knowledge/issues-m20.yaml` 的 `ISS-m20-009` **现场解析登记集**；失败集越界、块缺失或任一非 `Exit Code: 124` ⇒ 红 | `make_check-lit_known_red_subset_and_124` rc=0：`registered=4 failed=4 unexpected=- bad124=-` |
| **（reviewer finding 2）任务书引用不存在的「重叠时只改 lit」措辞** | ✅已修 | 待裁定改为「`tests/inst` 迁归属 `m20-testcases-006`；本件只改 lit、零改动已核」 | 任务书 §待裁定 |

#### 第 1 轮 reviewer 验收

**重跑记录（仓库根执行；证据 = 运行期证据目录内的 `run.sh`）**
- `run.sh --inject` → **29/29 PASS、rc=0**（两路注入：表内 61/62 对调、给 33 挂旧名 ⇒ lit 红，`cp`+md5 还原回绿）；`run.sh` 默认 25/25 PASS rc=0。
- **独立注入**（改被测 `cfx-codes.s` 的 `cfx_power` 期望字节 `7f fc`→`7f f0`，注入前 md5 `90b41714…`+mtime 22:00）→ 同一脚本 **rc=1、23/25**：`lit_cfx_codes_green` FAIL、`make_check-lit` cfx=7/8 unexpected=1；`cp` 还原后 md5 相等 → **25/25 PASS rc=0**。
- **`make check-case-ledger` → FAIL rc=2**：缺 5 行，全为 `lit tests/unit/llvm/lit/MC/DADAO/cfx-codes.s` 的 `7f840000/7f880000/7ff40000/7ff80000/7ffc0000 trap`；**干净 master 同命令 PASS（现场 5884 条）** ⇒ 判**本件漏重生成、非基线红**。实测 `check_case_ledger.py --write` → +5 行、5889 条、**PASS rc=0**；已 `cp`+md5 还原（`50fbb3bb…`），门控回到原 FAIL，留 engineer 修。
- `make check-lit`（私有根）→ **184 PASS / 4 FAIL = 188**；4 红 = `smoke_{fp,jump,arith,add}.test` 全 `Exit Code: 124`（qemu signal 15），与 `ISS-m20-009` 名称+退出码一致，`tests/unit/llvm/e2e` 相对 master **0 改动**；cfx **8/8 PASS**（含 `cfx-codes.s`）。
- 其余：`test-codegen` rc=0、`check-instrinfo` rc=0（0 errors）、`check-cfx-alias-table` rc=0（11 scalars）、`check-cfx-vectors` **36/36 错误 0**、`check-patch-tree`（共享源）rc=0 llvm 99 patch、`check-source-state` rc=0（llvm `clean=True`）、`check-component-changelog` rc=0、`check-knowledge-refs` rc=0（写入本记录后已复跑 rc=0）。
- 别名/编号独立复验（私有安装根 `llvm-mc`/`llvm-objdump`）：`cfx_uart/cfx_time/cfx_power` → `7f f4/f8/fc 00 00`，数字形 `cfx61/62/63` 回显同名同码；`cfx33/cfx34` 裸回显 `7f 84/88 00 00`；`cfx_llc`、`cfx_uart0/1`、`cfx_timer`、`cfx_llc2` 全部 `rc=1`（不存在）；`cfx2rd cfx_umon, cg7, rc63` 仍出 `7a 00 7f c1`，反汇编回退裸 `cfx0` ⇒ `cfx2-space-stride.s` 新期望语义成立（编码不变、仅回显名变）。
- `make check`（L1 `-k`）红 6 项：`check-index-blobs`(3 chipyard)、`check-arch-self-test`(6 驱动)、`check-run-artifacts`(675)、`check-interface`(1) 在干净 master **逐行相同**；`check-milestones-fresh` 红源于**分支落后 master 的派单提交**（分支台账仍「待开始」，master 已「进行中」，master rc=0、合并后即绿）；`check-case-ledger` = 本件真红（上）。
- L2 `make check-inst-asm` → 266/274，8 红全为 `stm.*_rrri_*`，与 master 红集**逐行相同**；`tests/inst`、`tests/arch` 本件 0 改动，cfx 7 例全 PASS ⇒ 非本件引入。
- `check-cfx-alias-install`：私有根 rc=0；共享根 FAIL（build/install 副本 `426ed2f1…`，11-26 旧于源 `b689506d…` 11-28）⇒ **环境滞后**，合入后 `install-host` 刷新即绿。`check-interface`：master `295/312` vs 分支 `300/317`，唯一 FAIL 同项、gap 均 17 ⇒ `ISS-left-030` 不变。

**约束核验**：零 C++/补丁改动属实（`git status` 与 `git diff master -- components/llvm-project/patches` 均空；共享与私有源树 `clean=True`）；行为确由表驱动（注入表即红、还原即绿）；共享源树未写；改动仅私有树 + 6 个入库文件，与完成区「修改文件」对账一致；验收前后 `git status -uall` 快照逐行相同、目标文件 md5 全 OK、无注入残留；未提交 git。

**判决：Needs Revision**
1. **`make check-case-ledger` 红（缺上述 5 行）**：本件新增 lit 未重生成台账 —— 请执行 `python3 tools/infra/check_case_ledger.py --write`，把 `tests/case-ledger.tsv` 纳入本件「修改文件」随件提交，并把该门控加进证据脚本（现 `run.sh` 未覆盖，故自审未发现）。
2. 非阻断 findings：① `run.sh` 的 check-lit 判据把 4 个已知红**名单写死**、`known_124` 只打印不断言，建议改为「失败集 ⊆ 登记集 且 4 例均 `Exit 124`」；② 归 006 的理由引了任务书里不存在的「重叠时只改 lit」措辞（两册范围确有重叠，归 006 与 `m20-testcases-006` 范围一致，口径请 architect 定）；③ 分支落后 master 的派单提交所致 `check-milestones-fresh` 红，合并时自然消解。

#### 第 2 轮 reviewer 验收

**重跑记录（仓库根执行；证据 = 运行期证据目录内的 `run.sh`）**
- **台账（R1 阻断项消解）**：`git diff --numstat tests/case-ledger.tsv` = `5 0`，新增 5 行全为 `cfx-codes.s` 的 `7f840000/7f880000/7ff40000/7ff80000/7ffc0000 trap`；`make check-case-ledger` → **PASS rc=0**，现场 **5889（asm 5326 / lit 563）** = 基线 5884 + 5；文件 md5 `400008dd…` 与生成器 `--write` 产物逐字节相同。
- **证据脚本**：`run.sh --inject` → **30/30 PASS、rc=0**（R1 为 29，新增项即 `check-case-ledger` 断言，实测 rc=0）；默认档 26/26 PASS。
- **新 known-red 判据（读脚本 + 实测）**：登记集从 `.tao/knowledge/issues-m20.yaml` 的 `ISS-m20-009` **现场解析**（brace 展开 + `smoke_*.test` 兜底，解析不到即 rc=2），断言「失败集 ⊆ 登记集」且「每个失败块 `Exit Code: 124`」；旧的写死名单与「`known_124` 只打印」已删除。
- **独立注入 A（非 124 路径）**：给 `tests/unit/llvm/e2e/lit/smoke_add.test` 首行加 `RUN /bin/sh -c "exit 9"`（注入前 md5 `56e2a5f2…`、mtime 21:57）→ 同一脚本 **rc=1、25/26**，`bad124=smoke_add.test:9`；`cp`+md5 还原 → 回绿。
- **独立注入 B（失败集多一项）**：把登记集改成 `smoke_{arith,add,fp}`（注入前 md5 `00a70bc0…`）→ 同一脚本 **rc=1、25/26**，`unexpected=smoke_jump.test`；反向还原、md5 相等 → 回绿。
- **收尾**：`run.sh --inject` → **30/30 PASS rc=0**；`check-lit` **184/188**，4 红 = `smoke_{add,arith,fp,jump}.test` 与登记集**逐一同名**、**全 `Exit Code: 124`**，`unexpected=- bad124=-`，cfx **8/8** 绿。
- 其余重跑：`check-cfx-vectors` **36/36、错误 0、rc=0**；`check-cfx-alias-table` rc=0（11 scalars / 1218 regs）；`check-patch-tree` rc=0（12 patch set / 464 patches，llvm **99 patch、0 problem**）；`check-source-state` rc=0（共享树 14 组件全 `clean=True`，llvm `HEAD=727aaeac1f8f`）。
- **范围对账**：`git status -uall` 7 条 = 完成区 6 个内容文件（含 `tests/case-ledger.tsv`）+ 任务书自身；无 `.work`/运行期文件入库；`git diff master -- components/llvm-project/patches` 空；验收前后快照逐行相同、被注入的 2 个文件 md5 全还原；未提交 git。
- **合入后动作确认（仍正确）**：共享 build 副本与共享安装根副本同为旧 `426ed2f1…`（11-26），契约源 `b689506d…`；`install-cfx-aliases` 为 data-only，把契约表 atomic-install 到 **build 树 + 安装根**两处（正是这两份陈旧副本），且已是 `install-host` 的前置 ⇒ 合入后执行 `make install-cfx-aliases`（或 `make install-host`）即刷新，共享根 `check-cfx-alias-install` 与 cfx lit 转绿；属环境滞后、非本件代码问题。

**约束核验**：R1 两条 finding 均已修（台账重生成并纳入「修改文件」；known-red 改现场解析 + 双判据，经两路注入证伪可达）；零 C++/补丁改动、共享源树未写、私有树纪律、改动范围与完成区一致，均复核无违反。

**判决：Accepted** —— 验收命令块在我的独立重跑下全部通过、两路注入均真红并还原回绿；遗留（共享根表刷新、`tests/inst`/`tests/arch` 归 006、`ISS-m20-009` 4 例、`ISS-left-030`、分支落后 master 派单提交）均为已披露的环境/他册事项，不阻断本件。
