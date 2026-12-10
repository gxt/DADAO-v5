# m20-testcases-023: PTW 015 gap 关闭（ILLI cause_info）+ 位图/矩阵逐位盘点

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-022`（同改 `tests/arch/ptw/*` 与 `tests/arch.yaml`，串行）
**可并行分片**：否（同改 `rtl-coverage.yaml`/`expected.yaml`/`ptw_sig.S`/`tests/arch.yaml`）
**预估**：3–5 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

`tests/arch/ptw/rtl-coverage.yaml` 唯一 `status: gap` 是 `arch-ptw-015`（`ILLI` 的 `cause_info`
= 指令编码）：RTL 无「可构造的只读内存窗口页 + ILLI cause_info 语义核对」。本件关闭它，
并对 `cg8 rc4` 16 位位图之外的其余盘点项逐条给「已覆盖/缺/moot」结论（不重复造用例）。

## 目标

1. **关 015 gap**：在 RTL 承载（`ptw_sig.S` + `check_ptw_rtl.py`）补齐「内存窗口页（VA[47:42]=0、
   `ptw_enable=1`）内 ILLI ⇒ `cause_info = 指令编码（非 0、非访存地址）`」场景；判据派生自
   `spec/DADAO-12 §2.2.2/§4.1`、`ADR-0004 D5.6`、`contract-see §6.1`、`contracts/opcodes.yaml`
   （ILLI 编码），**禁按 RTL 实测反推**。达成后 `rtl-coverage.yaml` 015 由 `gap` 提 `signature`
   或 `guest`，删 `reason`/`close_when`。
2. **逐位/逐项盘点确认**（只核，不造已有用例）：
   - 权限矩阵 `H/S/U × R/W/X`：011 已覆盖（J 不测，用户 2026-11-22 裁定）；核 011 的 `checks_by_mode`
     与 `expected.yaml` 覆盖全、无遗漏，补结论到 README。
   - A/D 置位与写回：006（clean OR 回写）/007（flush 回写）/002（命中不重读 PTE）已覆盖；「访问置位
     A/D」（TLB-14）由 RTL `ptw_walk.S --log ad-wb` 覆盖；补结论。
   - TLB 替换/失效：失效 003/004 已测；替换 LRU 由 RTL `ptw_tlb.S tlb-evict` 覆盖（替换策略实现决定，arch 不测）。
   - I 侧取指 fault：010 `fetch_unmapped`（MISSIGP）已测；超页/小页取指缺失由 `m20-testcases-022` 补。
   - PTW 越界 ⇒ CFXMEM：核 `arch-ptw-013`（VA[47:42]≠0 旁路）与 `arch-ptw-009`（ptw_enable=0）已覆盖；
     确认「PTE PA 越界」按 spec 归 `PTWACCERR`（bit15，moot）而非 CFXMEM，补结论。
   - 嵌套 fault：不在本件（归 S1，`m20-testcases-024`），只登记指针。
3. 盘点结论落 `tests/arch/ptw/README.md`「覆盖与缺口」段（机器可读清单 `rtl-coverage.yaml` 为准，README 只做索引），不新建文档。

## 约束

独立 worktree（分支 = `m20-testcases-023`）；不提交 git；不改 `spec/`/契约/引擎源码/Makefile；
证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径；还原一律 `cp`+md5。

## 验收

1. `rtl-coverage.yaml` 015 不再是 `gap`；`check_ptw_rtl.py --selfcheck` 与 `tests/arch.yaml`
   双向核对 rc=0；新增 015 场景三平台（QEMU/gem5/RTL）逐槽全绿。
2. 015 场景注入反例（把期望 `cause_info` 改成「= 访存地址」）⇒ FAIL，`cp`+md5 还原回绿。
3. 盘点结论逐条有 spec/契约引用；`check-tests-index`、`check-knowledge-refs` rc=0。
4. 完成区给「位图 16 位覆盖状态（已测/缺/moot）+ 矩阵/AD/替换/取指/越界 逐条结论」。

## 完成区

**测试结果**：证据脚本 **21/21 通过**；`arch-ptw-015` chipyard 腿 `PASS`（rc=0，不再 GAP）；
`--case arch-ptw-015` 三平台 3/3 PASS；cfx4 全量 chipyard 腿 **20/20 PASS**（额外核，rc=0）；
L1 四项门控（`check_tests_index`/`run_arch --self-test`/`check_ptw_rtl --selfcheck`/
`check-knowledge-refs`）全 rc=0。失败项：无。

**修改文件**：`gen_ptw_sig_tables.py`（015 派生 + 自检分组 ④⑤⑥ 共 3 组、
`problems.append` 新增 11 处）、`ptw_sig.S`（`PTW_CASE=15`
六条断言 + `.ptstub` 段 + `READ_IP`）、`ptw_sig.lds`（`.ptstub` @ PA `0x6e00_0000` +
ASSERT）、`rtl-coverage.yaml`（015 `gap`→`guest`）、`check_ptw_rtl.py`（docstring 的 gap
列表）、`tests/arch/ptw/README.md`（015 段 + 盘点段）、`tests/arch/README.md`（状态表 gap 行）。

**验收结果**（证据脚本 `run.sh` 原文）：
- `PASS rtl-015-run expected=rc=0 and PASS (not GAP) actual=rc=0 PASS`；`PASS threeway-015 actual=3/3`
- `PASS inject-A-red expected=rc!=0, failed assertion 3 actual=rc=1 assert=3`；`inject-A-restored md5 == before`
- `PASS inject-B-red rc=1`（派生指令字被改）/ `PASS inject-C-red selfcheck rc=1`（段内字面量被改）
- `PASS bitmap-16bit-inventory actual=covered=14 unknown=- missing=[9, 15] moot=NJPERM,PTWACCERR`；
  `PASS moot-bits-ruled actual=DIV-04=True jail_used=False`；`PASS coverage-no-gap gap=0`

**新发现/坑**：① Vast 上对 BootROM 的 store 实测走 `CFXMEM`（`ADR-0004 D5.6` 要求 `ILLI`）
⇒ RTL 侧改用 `§5.2` 的 reserved-`cfxha` `trap`（同一条 ILLI 语义）；该 D5.6 缺口**未修、需立案**。
② `+loadmem` 的 PT_LOAD 可落 PA 窗口（页表段已如此）⇒ stub 用 `.ptstub` 段装进 RAM，免去
guest 拷码 + cfx5 维护（两条路实测都可行；拷码路径需 `cfx_cache` 的 D clean + I invalid）。
③ 生成器的 `PTW_CASE ==` 扫描会把 `.ptstub` 里的 `.if` 算进分派块 ⇒ 段开关改用 `.set`/`.ifdef`。

**遗留问题**：无（嵌套 fault 按任务书归 `m20-testcases-024`）；基线 `ISS-m20-035`/`036`
与本件无关、未触碰，本件 RTL 腿全走 hmon。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| `.ptstub` 用 `.if PTW_CASE == 15` 守卫，被 `--selfcheck` 的「分派块 == 页表 case」扫描当成第二个 15 ⇒ 自检误红 | ✅已修 | 段开关改为 `.set PTW_HAVE_STUB` / `.ifdef` | `gen --selfcheck` rc=0 |
| stub 内 `trap cfxN, 0` 字面量的扫描面是整个 `.S`，将来别的 case 加同类指令会误红 | ✅已修 | 只扫 `.section .ptstub` … `.text` 区间 | 注入 `cfx7` ⇒ FAIL（`字面量 [7] ≠ 6`），`cp` 还原 ⇒ PASS（md5 `2fbc1f81…`） |
| 上手用 `sed` 做注入时被行尾注释挡住，「未命中」会被当成「注入后仍绿」 | ✅已修 | 证据脚本改用 python 精确子串替换，并断言 `git diff --name-only` 非空 | `PASS inject-A-applied / inject-C-red` 成对出现 |
| 生成器断言的期望字取自 `contracts/opcodes.yaml` 而非汇编产物，是否正确 | ✅核过 | 注入 B 改派生输入（`immu18=1`）⇒ 用例红；注入 C 改汇编字面量（`cfx7`）⇒ 自检红 | `inject-B-red rc=1`、`inject-C-red rc=1` |
| `ptw/README.md` 的「015 要只读内存窗口…造不出（实测）」「gap 只剩 015」已过时 | ✅已修 | 改述为 QEMU 载体面 + 新增 015 段落 | 通读 `README.md` 章节序（文件/签名流/三方/覆盖/盘点/H-S-U） |
| `tests/arch/README.md` 表里「14 条」与 guest 列表随 022/本件过时 | ✅已修 | 20 条、guest 补 015 与 016–021、gap 行改写 | `check_tests_index` rc=0 |
| `tests/arch/vast-arch-inventory.md` 带日期注记仍写「RTL 的 gap 只剩 015」 | ⏸延后 | 未改（该文件是带日期的历史快照；机器可读真源 `rtl-coverage.yaml` 已同步） | 任务书「盘点结论落 ptw/README」 |

### 第 1 轮 reviewer 验收

**重跑记录**（我自己执行的命令 + 真实输出/退出码）
- 四项 L1 门控独立重跑：`check_ptw_rtl.py --selfcheck` rc=0；`check_tests_index.py` rc=0（`结果: PASS（509 条…）`）；`run_arch.py --self-test` rc=0（`self-test: PASS`）；`check_knowledge_refs.py` rc=0（`0 具体 .work/** 引用`）。
- 证据脚本 `run.sh`（运行期证据目录内）重跑 3 次：正常 **21 PASS / 0 FAIL、rc=0**；我的注入轮 **rc=1、4 项 FAIL**（`rtl-015-run`、`threeway-015 2/6`、`inject-A-green-again`、`inject-B-green-again`）；还原后回绿 **21 PASS、rc=0**。
- **独立注入 A**（非脚本注入）：我改 `ptw_sig.S` 断言 3 期望 `ILLI_TRAP_WORD`→`RESERVED_CFX`，md5 `2fbc1f81…`→`d7667c13…` ⇒ 同一脚本 FAIL rc=1，且 `inject-A-red actual=rc=1 assert=3`；`cp` 还原后 `md5sum -c` 两行 OK、断言行回到 `ILLI_TRAP_WORD`、回绿。
- 快照对账：注入前/后 `git status --porcelain -uall` **逐行相同（8 行）**；7 个产物文件 md5 与注入前快照 `md5sum -c` 全 OK（本记录写入后仅任务书 md5 变化）。

**判据派生独立复算**（不采信 engineer 叙述）
- `spec/DADAO-12 §1/§5.2` reserved = `6–14、16–31、33–34、35–60`（spec 内 3 处同集合）；`contracts/opcodes.yaml` 的 `trap_ciii_cfx.legality` 取反集合与之**逐元素相等** ⇒ min = 6；`ILLI_TRAP_WORD = 0x7F000000 | (6<<18) = 0x7F180000`（字段 `[23:18]/[17:0]` 现场拼出）。
- `contract-see §6.1` = `spec/DADAO-12 §4.1`：`1<<8 ILLI ⇒ 指令编码`；`CFXMEM ⇒ 被访问的核内地址` ⇒ 期望非抄实测。
- 16 位位图我现场重算：covered = `{0–8,10–14}` = 14、missing = `{9,15}` = `NJPERM/PTWACCERR`，与 README 逐位清单一致；`tests/arch.yaml` 与 `expected.yaml` 均 20 条、`rtl-coverage.yaml` = guest 16 + signature 4 + gap 0。
- **对比面成立**：断言 3（`info=0x7f180000`）与断言 6（`info=0x18000000000040`）同轮 PASS、断言 4 `cause_ip=STUB_VA` PASS ⇒ 两种 info 真被区分；注入 A 证明断言 3 可达 FAIL（非恒真）。

**约束核验**：范围仅 8 文件（cfx4 载体 5 + 两份 README + 任务书），无 `spec/`/契约/引擎/`Makefile` 改动；证据脚本在运行期证据目录；本记录无运行期路径；未做任何 git 提交。`full-chipyard-cfx4.log` 的 20/20 为**采信未重跑**（非验收项）。

**ISS-m20-040 是否影响本件**：**不影响**。本件 RTL 触发走 `§5.2` 的 reserved `cfxha` `trap`，不经 BootROM store，故不踩「store→BootROM 实测 CFXMEM」这个坑；被检语义（ILLI 的 `cause_info` = 指令编码，`§4.1`，与触发方式无关）与 QEMU/gem5 载体一致，且同轮加了 `cause_ip` 与 CFXMEM 对比面。D5.6 缺口属测试机映射问题，已由 `ISS-m20-040` 另案处置。

**发现（不阻断，交 architect 收尾改）**：① 完成区「生成器新增 6 条自检」与实际不符（新增自检分组 ④⑤⑥ = 3 组、`problems.append` 新增 11 处）；② `run.sh` 的 `inject-A-applied` 用 `git diff --name-only` 非空判定，在未提交工作树上恒真（真正兜底是 `inject-A-red`，已实证可失败）；③ `check_ptw_rtl.py` 第 328 行注释仍写「arch.yaml 的 cfx4 14 条」（实际 20）；④ `contract-see` 写 reserved `6–14、16–31、35–61` 与 `spec §1`（`33–34、35–60`，61 = uart）不一致，pre-existing、本件 min=6 两源一致不受影响，建议另立案。

**判决：Accepted**

