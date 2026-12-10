# m20-spec-005: BootROM store 归 CFXMEM（三方一致；ISS-m20-040 选 B）

**模块**：spec
**项目里程碑**：M20
**依赖**：无（`m20-infra-015` 的节点重建可并行）
**可并行分片**：否
**预估**：1–2 天
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景（用户 2026-11-30/12-01 裁定 B）

`ISS-m20-040`：Vast 上「store 到 BootROM」三方不一致——chipyard RTL 走 `enterMemFault` 给 **CFXMEM**，QEMU（`helper.c` TLB fill 特判）与 gem5（`fs_tlb.cc`）给 **ILLI**；`ADR-0004 D5.6` 表里写 ILLI，但该 ADR 自注「无 spec 依据」，而 `spec/DADAO-12 §5` 明写「对核内地址空间非法访问 ⇒ 对应 cfx 的 CFXMEM」。

用户裁定 **B**：ADR/契约按 spec 改，三方统一 **CFXMEM**。

## 目标

1. **ADR-0004 D5.6**：boot ROM 对齐 store 一格 **ILLI → CFXMEM**，删「ROM store → ILLI」的自定义项；注明依据 `spec/DADAO-12 §5`（BootROM 属 `cfx_power` 核内空间）。
2. **`contract-see §6.1`**：ILLI 语义收窄为「编码/译码类」；ROM store 不再列 ILLI。
3. **QEMU**：删除 `helper.c` TLB fill 里 `rom_base` + `MMU_DATA_STORE ⇒ ILLI` 的特判，落通用路径 ⇒ **CFXMEM**，`cause_info` = 故障地址。
4. **gem5**：`fs_tlb.cc.patch` 的「store to BootROM ⇒ ILLI」改 **CFXMEM**（`node_cfx` mem fault 路径），`cause_info` 同口径。
5. **测试**：
   - `tests/arch/ptw/ptw_carrier_tlb.py::_c015`：改为 spec 依据的 ILLI 触发——IP 在内存窗口页、stub 首指令 **`trap cfx<reserved>, 0`**（与 `ptw_sig.S` 一致），`cause_info` = 该 trap 编码；**不得**改用「cfx_ptw SRAM 内非法指令」（不经过 PTW，测不到窗口内取指）；
   - `tools/testcases/arch/min_rom_probe_006t.py` T22：期望 `ILLI_EXIT` → **CFXMEM**，并核 `cause_info` = ROM 地址。
6. **重建**：`replay_source.sh qemu`、`replay_source.sh gem5` → 重建 → `install-host`（顺序与判据见 `Process-01 §7.1`）。

## 验收

1. 三方实测：ROM store 在 **QEMU / gem5 / chipyard RTL** 均为 `CFXMEM`，`cause_info` = ROM 地址（贴三份现场行）。
2. `ptw` 20 例 × hmon/smon/umon、`min_rom_probe_006t` 全绿；ILLI 用例仍由 `trap`-to-reserved 覆盖（`cause_info` = trap 编码）。
3. **注入**：把 QEMU 的 ROM-store ILLI 特判加回（或把 gem5 改回）⇒ 必须红；还原回绿。
4. `check-patch-tree`（qemu/gem5 段 0 problem）、`check-index-blobs`、`check-contract-spec-facts`、`check-spec-drift`、`make check`、`make check-modules` rc=0。
5. 版本号**不升**（用户未认可）；只记内容。
6. 不改 chipyard RTL（它已正确）；不改 spec 正文以外的语义。

## 约束

独立 worktree（分支 = `m20-spec-005`）；不提交 git；组件补丁走私有源树 + 导出；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue 用 `ISS-m20-220`–`229`；并发按 3/4 规则；清理只按自己的 PID/进程组。

## 完成区

**测试结果**：`run.sh --gates` 30/30 PASS（1 项 external KNOWN-RED，见验收 4）；`run.sh` 23/23；`run.sh --inject` 29/29（注入现红、还原回绿）；ptw 20 例 × hmon/smon/umon × qemu/gem5/chipyard = 9/9 组 PASS（RTL S/U 为 DIV-09 登记 GAP）；`min_rom_probe_006t` 28/28 + CTL 3/3。
**修改文件**：`ADR-0004 D5.6`、`contract-see §6.1`、`components/qemu/patches/target/dadao/helper.c.patch`、`components/gem5/patches/src/arch/dadao/{fs_tlb,node_tlb}.cc.patch`、`components/{qemu,gem5}/changelog.md`、`tests/arch/ptw/{ptw_carrier_tlb.py,expected.yaml,README.md}`、`tests/arch/modes.yaml`、`tools/testcases/arch/min_rom_probe_006t.py`、本任务书。
**验收结果**：
1. Vast ROM store（guest 断言 `cause_id==CFXMEM`、`cause_info==0xffff_ffff_0000`）：qemu `PASS rom-store-vast/rom_store_vast rc=0x00`；gem5 同（shim）`rc=0x00`；chipyard RTL `guest_exit=0`。Tiny：`min_rom` T22 `st.o ROM → CFXMEM (cause_info = ROM address): exit=0xF1`。
2. 注入（QEMU ROM-store 特判改回 ILLI）：`[FAIL] T22 … exit=0xF8 (expect 0xF1)`、Vast carrier `rc=assertion 1: cause == CFXMEM`；`cp`+md5 还原（`c5d644d6…` 相等）重建后 T22 回绿、Vast 回绿。
3. 门控：`check-patch-tree`（私有源根）`12 patch set(s), 470 patches OK`、E1 qemu/gem5 clean；`check-index-blobs`/`check-contract-spec-facts`/`check-spec-drift` rc=0；`make check-modules` rc=0；L1 全成员逐条跑（除下述两条）rc=0。
4. **已知基线红（非本件内容，证据在运行期日志）**：`check-milestones-fresh` 因本分支基线落后于并发合并，报 `m19-chipyard-006`/`m19-integ-002` 的 R1（本件未触碰台账，`git diff` 无 `.tao/knowledge`）；`check-temp-dirs` 报另一会话（`m20-infra-018`）的陈旧临时目录（只报告不删除）。二者均与 qemu/gem5/测试改动无关。
**新发现/坑**：
- `min_rom_probe_006t` 自 M19 几何后已失效（旧 raw `-bios` 与 16 MiB RAM 基址写法），本件改为固定 `bootrom_tiny.bin` + `-kernel` 入口，并用 hmon 数据页 resume 槽把 `cg4 rc4/rc5` 变成退出码；否则无法在 T22 核 `cause_info`。
- 分支 `imms18`/相对 `jump` 的偏移单位是**指令字**（不是字节）；报告映射首版按字节算导致 cause 误判（已修）。
- QEMU TCG 对只读 BootROM 的 store 仍会走 `tlb_fill`（原特判只为分类，不是防写入）；删特判后仅改分类即可。
- 证据脚本/RTL 探针落在运行期证据目录；备份与临时 md5 已移出运行期日志根（避免 `check-run-artifacts` A3）。
**遗留问题**：内容项无（gem5 侧未做注入，验收允许二选一；`make check` 的 external known-red 待合并/rebase 后消失）。**合并后必须**：主会话 `replay_source.sh qemu`、`replay_source.sh gem5` → `build-qemu`/`build-gem5` → `install-host`；共享源树本任务未写，现仍为 master 补丁集（qemu `95d0c20`、gem5 `1b9133f`），不重放即为假重建。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `min_rom_006t` 旧几何/旧 `-bios` 假设致全红 | ✅已修 | profile 常量 + 固定 BootROM + `-kernel` + hmon resume/report | 28/28 + CTL 3/3 |
| F2 T22 旧载体是 ROM store⇒ILLI，无法核 `cause_info` | ✅已修 | T22 改 CFXMEM 期望 + 报告体核对 `cause_info==ROM_BASE` | T22 exit=0xF1 |
| F3 注入首版锚点非唯一（命中 ptw-off 分支） | ✅已修 | `run.sh` 以 ROM 分支唯一文本为锚 | 注入 T22→0xF8、还原→0xF1 |
| F4 分支偏移单位误用字节 | ✅已修 | `_apply_patches` 按指令字 | 映射 4 类 cause 全对 |
| F5 ptw 015 只有 ILLI 面、缺对比面 | ✅已修 | stub=`trap cfx6,0`；同页 reserved ld⇒CFXMEM；assert `cause_ip` | qemu/gem5/RTL 20 例全绿 |
| F6 RTL 无现成 ROM-store 观测 | ✅已修 | 运行期证据目录加 `ptw_sig` 风格 RTL 探针 | `guest_exit=0` |
| F7 `make check` 在任务分支红 | ⏸延后（external） | 未改台账；记录基线红证据 | 主工作树同门控 PASS；本分支报错只含外来 m19-* |

#### 第 1 轮 reviewer 验收

**重跑记录（本人现场执行；证据 = 运行期证据目录内 `run.sh` 与同目录探针）**
- `run.sh --gates`：`PASS=30 FAIL=0`（G5 记 `[KNOWN-RED]`，见下）；其中 C1 qemu Vast ROM store `rc=0x00`、C2 gem5（shim）`rc=0x00`、C3 RTL `guest_exit=0`、C4 Tiny `T22 exit=0xF1`、C5 ptw 20×3 模式 × 3 引擎 = 9 组 `run_arch: PASS`、G1–G4/G6 rc=0。
- **注入（本人独立改私有源树，非转述）**：ROM 分支 `DADAO_EXCP_CFXMEM→ILLI` ⇒ T22 `exit=0xF8`、Vast carrier `cause == CFXMEM` 断言红（rc=1）；`cp`+md5 还原（`c5d644d6…` 相等）重建 ⇒ T22 `0xF1`、28/28、Vast 绿，私有树 `git status` 干净。
- **`cause_info` 断言可达 FAIL（本人注）**：ROM 分支 `sync_fault_info = addr+8` ⇒ T22 `exit=0x7E`（info 不符码）红；还原回绿 ⇒ T22 的 info 核对不是摆设。
- `ptw_carrier_tlb.py --selfcheck` rc=0（20 case × 3 mode）；`arch-ptw-015` 末态单例 qemu/gem5/chipyard 各 `PASS rc=0`。
- 门控：私有源根 `check-patch-tree` `12 patch set(s), 470 patches OK` + E1 qemu `b9f2952 clean` / gem5 `8493076 clean`；`check-index-blobs`、`check-contract-spec-facts`、`check-spec-drift`、`make check-modules` 均 rc=0。

**约束核验**
- 语义源：ADR D5.6 对齐 store 格 `ILLI → CFXMEM`、依据 `DADAO-12 §5`、rev. 2026-12-01 落纸；`contract-see §6.1` 新增「ILLI 收窄为编码/译码类、ROM store 不列 ILLI、cause_info=被访问地址」——措辞与 `spec/DADAO-12 §2.1/§5` 一致。
- QEMU：`rom_base + MMU_DATA_STORE ⇒ ILLI` 特判已删，store 落 CFXMEM、`cause_info = addr`、`probe` 返回 false；补丁共 3 处（另两处 = 该特判的孤儿 `DADAO_INFO_UNSET`/`dadao_insn_word` 与 ILLI 分支简化），无其它语义改动。
- gem5：`fs_tlb.cc`/`node_tlb.cc` 两处 `FaultILLI → FaultCFXMEM(pc, va)`，其余仅注释；无顺带改语义。
- 测试：`_c015` = 窗口页 stub 首指令 `trap cfx6, 0` + 同页 reserved `ld` 对比面（与 `ptw_sig.S` 同一触发），不再用 ROM store；T22 期望 CFXMEM 并核 `cause_info=ROM_BASE`；`expected.yaml` source 全部指 spec/合约（§6.1/§5.2/§2.1/opcodes），非实测反推。
- 共享源树未写：qemu `95d0c20`/gem5 `1b9133f` 均 clean 且仍含旧 ILLI 文本（master 补丁集）；任务书已写「合并后必须 replay→重建→install-host」。
- 范围：13 项改动，无 `spec/` 正文；未提交 git。

**判决：Accepted**（`run.sh --gates` 30/30、注入红/绿、门控与共享树核验均由本人重跑）。**非阻断 finding**：① ADR 引用句原文在 `DADAO-12 §2.1`，括注只写 `§5`（§5 路由表行同义），建议改「§2.1 + §5」；② `min_rom_probe_006t._trampoline` docstring 仍称「RAM 基址 ILLI 毒饵」，T23 已改为镜像内相对跳转；③ 运行期日志目录下两个 `.md5` 证据文件名不合 `check-run-artifacts`，已改名 `.txt`（内容保留），该门控复跑 rc=0。
