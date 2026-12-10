# m20-testcases-024: S1 异常连续/嵌套进入专门用例

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-023`（同改 `tests/arch.yaml`，串行）
**可并行分片**：否（同改 `tests/arch.yaml` + `tests/arch/{umon,ptw}/`；与 S2/S3 串行）
**预估**：3–5 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

`riscv-arch-test` 移植清单（M20 ACT 移植评估（原 `m20-riscv-arch-test-porting.md`，2026-12-04 按用户裁定删除，内容见 git 历史） S1）：
同步 cause/ip/info、返回精确、**连续/嵌套进入**。现覆盖：`11-cfx/escape` 37 点、`trap` 15 点、
`arch-umon-010`、`arch-ptw-*`、`arch-power-*`；**「monitor 处理中再次同步异常」「嵌套异常帧的
现场保存/恢复」未见专门用例**。本件先盘点 `arch-umon-*`/`arch-ptw-*` 已覆盖程度，只补缺。

## 目标

1. **盘点**（落任务书完成区，不新建文档）：`arch-umon-*`（含 `cfx02_regs`/`mode_entry` 的
   `excp_prev_*` 断言）、`arch-ptw-*`（010/011 的 PTWFAULT 路由）已覆盖的单次进入/返回精确
   程度；明确「连续/嵌套」缺口。
2. **补专门用例**（只补缺，不与 `m20-integ-001/002` 的 cfx/cg/rc 矩阵重复）：
   - 连续进入：monitor 处理中再次触发同步异常（如 hmon handler 内再 `CFXMEM`/`MALIGN`/`ILLI`），
     断言两次帧的 `excp_cause_ip`/`excp_cause_id`/`excp_prev_run_mode`/`excp_prev_cfx_code` 各次正确、`trap_num`/`excp_sync_num` 计数。
   - 嵌套进入：monitor 处理中触发 PTWFAULT（页表缺失/权限）或 CFXMEM，断言 `excp_prev_*` 链、
     返回精确（`escape` 逐层回、`excp_cause_ip` 精确）、无帧丢失。
   - 判据派生自 `spec/DADAO-12 §5.2/§5.3`（进入/退出步骤、`excp_prev_*`/`excp_cause_ip` 语义），
     禁按平台输出反推。
3. 新增 case 落 `tests/arch/{umon,ptw}/` 载体 + `expected.yaml` + `tests/arch.yaml`（`arch-*` 编号顺延）。

## 约束

独立 worktree（分支 = `m20-testcases-024`）；不提交 git；不改 `spec/`/契约/引擎源码/Makefile；
证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径；还原一律 `cp`+md5。

## 验收

1. 期望值现场派生（spec §5.2/§5.3 逐项），可 `--selfcheck`/`--self-test` 双向核对；每条断言有可达 FAIL。
2. `run.sh`：三平台逐槽全绿；注入反例（改某次帧的 `excp_prev_run_mode` 期望）⇒ FAIL，`cp`+md5 还原回绿。
3. `check-tests-index` rc=0；完成区给「盘点结论（已覆盖 X / 缺口 Y）+ 新增 case 列表 + 与矩阵不重复说明」。

## 完成区

**测试结果**：新增 2 例 × 3 平台全 PASS（`run_arch --case arch-ptw-022/023 --platforms qemu,gem5,chipyard`，各 PASS=3）；静态门控全绿：`check-tests-index` rc=0（arch 条目现场计数含新增 2 条）、`run_arch --self-test` rc=0、`ptw_carrier --selfcheck`/`gen_ptw_sig_tables --selfcheck`/`check_ptw_rtl --selfcheck` rc=0。**rebase 到 `03b97516b` 后重跑：ptw 全量 qemu 22/22 全绿（含 `arch-ptw-015`）**；022/023 的期望无需调整——spec-005 改的是 015 的触发方式（窗口页 `trap`/`CFXMEM` 对比面）与 BootROM store 语义，本件的 `§5.2` 帧/计数断言（`MALIGN`/`ILLI`/`PTWFAULT`/`CFXTRAP` 的 `cause_ip` = 触发指令地址）不受影响（`spec/DADAO-12 §5.2` 第 4 步未变）。
**修改文件**：`tests/arch/ptw/ptw_carrier_tlb.py`（case 22/23、帧记录与断言助手）、`tests/arch/ptw/ptw_sig.S`（`PTW_CASE=22/23`、自装 cfx_hmon hypv 向量的可重入处理程序、`FRAME_SAVE`）、`tests/arch/ptw/gen_ptw_sig_tables.py`（L2[2] 记录页、新增 `CAUSE_CFXTRAP`/`CAUSE_MALIGN` 发射）、`tests/arch/ptw/expected.yaml`、`tests/arch/ptw/rtl-coverage.yaml`、`tests/arch.yaml`、`tests/arch/modes.yaml`、`tests/arch/ptw/README.md`、`tests/arch/README.md`；证据 = 运行期证据目录内 `run.sh`。
**验收结果**（rebase 后）：`run.sh` 23 项全 PASS：两例三平台各 PASS=3；静态/自检 5 项 rc=0；索引接线 4 项现场计数=2。注入：A（QEMU 载体的 `1st frame prev_run_mode` 期望 −1）⇒ rc=1；B（`excp_sync_num advanced by 2` 改 1）⇒ rc=1；C（RTL `prev_run_mode` 3→2）⇒ rc=1；三份均 `cp`+md5 还原（md5 与注入前一致）后 rc=0。
**盘点结论**（已覆盖 / 缺口）：单次进入与返回精确已覆盖——`arch-umon-010`（`trap`⇒`CFXTRAP`、`escape` 回 `cause_ip+4`、`escape_num`=1）、`arch-ptw-010/011/013/016–021`（`PTWFAULT`/`CFXMEM` 路由 + cause/detail/info，处理程序读 `cg4 rc2/rc5` 后 `escape`）、`arch-ptw-002/006/007`（仅 TLB 语义）、RTL 未登记探针 `mode_entry.S`（H/S/U 单次帧的 `cg5 rc0–rc4`/`cause_ip`）。缺口——`excp_prev_run_mode`/`excp_prev_cfx_code`/`excp_prev_intr_mask` 从未被断言；`trap_num`/`excp_sync_num` 增量、连续两次进入、处理程序内再次进入（单帧覆盖 + 软件快照/LIFO 返回）无专门用例。
**新增 case**：`arch-ptw-022` 连续进入（`MALIGN`→`ILLI`；两次 `cg4 rc0–rc5`+`cg5 rc0–rc3` 逐项、`cause_ip` 精确、`excp_sync_num`+2 / `trap_num` 不变 / `escape_num`+2）；`arch-ptw-023` 嵌套进入（外层 `PTWFAULT` → 处理程序内 `trap cfx_hmon`⇒`CFXTRAP`；外层快照、内层覆盖单帧、逐层 `escape` 回 `cause_ip+4`、`sync`+1/`trap`+1/`escape`+2、外层落点见证"无帧丢失"）。
**与矩阵不重复**：未新增 cfx/cg/rc 寄存器矩阵或 TLB 语义项；两例只测 `DADAO-12 §5.2/§5.3` 的帧与计数语义，与 `m20-integ-001/002` 的 cfx/cg/rc 矩阵、`arch-ptw-*` 的 PTW 细节位不重复。`CFXMEM` 的 `cause_ip` 不作断言（`ISS-544` 三平台不一致，待 spec 裁定），首次触发改用三方一致的 `MALIGN`。
**新发现/坑**：① RTL BootROM 以 **cfx_power(63)** 交付 body（QEMU/gem5 为 cfx_hmon(3)）⇒ `excp_prev_cfx_code` 期望按载体取 `DELIVERY_CFX`（各载体注释给依据）；② 内层 `escape` 若按外层快照写 `cg5 rc1`，会提前把 cfx 改回 cfx_power，随后 `escape cfx_hmon`⇒`CFXESC` 死循环（RTL 才暴露）⇒ 内层只改 `rc2`；③ 同秒同长度源码编辑会命中 Python `.pyc`（mtime+size）缓存 ⇒ 证据脚本 purge `__pycache__` + `PYTHONDONTWRITEBYTECODE=1`（曾使注入 B 假绿）；④ 记录区基线必须在**换表之后**写（换表前 VA 走 step5 恒等超页，换表后是另一物理页）；⑤ 处理程序改过 `rb7`，回 body 后须重新装载。
**遗留问题**：S/U 下同一帧语义（cfx_smon/cfx_umon）未补（`modes.yaml` 已登记原因）；`ISS-544` 待 spec 裁定后补 `CFXMEM` 的 `cause_ip` 断言；handler 内嵌套目前只覆盖 trap 类（CFXTRAP），fault 类（handler 内再 PTWFAULT/MALIGN）尚无用例（连续进入的两次均在 body，非 handler 内）。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行审查了新增的 case 构建器、处理程序、RTL 分支、生成器常量与证据脚本，并把每处失败在 qemu/gem5/RTL 上复现定位。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `ip1`/`ip_outer` 记在地址装载指令之前 ⇒ `cause_ip` 偏 4/8 字节 | ✅已修 | 先发射 `load_rb`，再记 `ip`，再发射触发 `ld.o` | qemu 022/023 PASS |
| F2 RTL 基线写在换表前 ⇒ 记录区落到另一物理页，计数增量读 0 | ✅已修 | 023 先 `install_table`（L2[2]→`FRAME_PA`）再写基线 | qemu 023 PASS；RTL 023 PASS |
| F3 首次触发原用 `CFXMEM`：RTL 的 `cause_ip` = EA（`ISS-544`）⇒ RTL 必红 | ✅已修 | 改用 `MALIGN`（三方 `cause_ip` = 指令地址），并在用例/README 记原因 | 三平台 PASS |
| F4 RTL 交付 cfx = cfx_power(63)，`prev_cfx_code` 期望 3 必红 | ✅已修 | 两载体各设 `DELIVERY_CFX`（3 / 63，注释给依据） | 三平台 PASS |
| F5 内层 `escape` 写外层 `rc1` 导致 cfx 提前回 cfx_power ⇒ `CFXESC` 死循环 | ✅已修 | 内层只写 `cg5 rc2`（LIFO 恢复留给外层） | RTL 023 PASS（rc=0） |
| F6 处理程序改 `rb7` 后 body 仍按旧槽读计数器 ⇒ 断言红 | ✅已修 | 触发后重装 `rb7 = FRAME_REC` | RTL 022 PASS |
| F7 证据脚本同秒同长度注入命中 `.pyc` 缓存 ⇒ 注入 B 假绿 | ✅已修 | 脚本 purge `__pycache__` + `PYTHONDONTWRITEBYTECODE=1` | 注入 A/B/C 均 rc=1，还原后 rc=0 |

#### 第 1 轮 reviewer 验收

**重跑记录**（任务 worktree 仓库根，2026-12-01 22:10 起，命令均本人执行）：
1. 仓库根执行运行期证据目录内的 `run.sh` ⇒ `run.sh: PASS (all checks green)`，**23/23 PASS、rc=0**（332 s）：5 静态项 rc=0、4 项接线现场计数=2、`three-platforms-arch-ptw-022/023` rc=0 且 PASS=3、注入 A/B/C 均 rc=1 → md5 还原 → 还原后 rc=0。
2. `run_arch --cfx 4 --mode hmon --platforms qemu` ⇒ `run_arch: PASS（22 case × 1 平台）`，**22/22、FAIL 0、rc=0**（含 015）。
3. `run_arch --case arch-ptw-023 --mode hmon --platforms qemu,gem5,chipyard` ⇒ 三平台各 `PASS rc=0`、`PASS（1 case × 3 平台）`、rc=0（022 由 run.sh 同口径 PASS=3）。
4. `check_tests_index.py` ⇒ `PASS（511 条；… arch=47 … ID 唯一）` rc=0；`run_arch --self-test` ⇒ `self-test: PASS` rc=0；`gen_ptw_sig_tables` / `check_ptw_rtl` / `ptw_carrier_tlb` `--selfcheck` 三份 rc=0。
5. **在主工作树执行 `run.sh` ⇒ `refusing to run in the main worktree`，rc=2**（仓库根判据生效）。
6. **独立注入（本人自做，非脚本）**：载体 `1st frame prev_run_mode` 期望 `MODE_CODE[MODE]` → `-1`（唯一命中 1 处，md5 `92e8…fe15` → `b4c2…3e4d`）⇒ `run_arch --case arch-ptw-022 --mode hmon --platforms qemu` **rc=1 / FAIL**；`cp` 还原后 md5 回 `92e81115f3bbdf466fb871609726fe15`、重跑 **rc=0**；`git status` 与验收前快照逐行相同（10 文件 = 完成区声明）。

**rebase 合并核验**：载体同时含 spec-005 的 `_c015`（窗口页 `trap`⇒`ILLI` + 同站点 `CFXMEM` 对比面，`fault_handler(..., cause_ip=)` 两处）与本件 022/023 及帧助手（`_frame_store`/`_frame_baseline`/`_frame_restore`/`a_counter_delta`）；`expected.yaml` 保留 015 两条 checks（`illi_insn_word_window`/`reserved_cfx_mem_window`）+ 022/023；`tests/arch/README.md`、`modes.yaml` 两侧内容均在；`git diff` 删除行仅计数与占位更新，无语义丢失。

**期望派生抽核（022）**：按 `spec/DADAO-12 §5.2`（三）第 3 步伪代码 `cause==CFXTRAP ? trap_num+1 : excp_sync_num+1` ⇒ MALIGN、ILLI（reserved `trap`，§5.2（一）首行）两次均 sync+1 ⇒ **+2、trap_num+0**；第 4 步 `cg4 rc0–rc5` + `cg5 rc0–rc3` 复制 ⇒ 载体偏移 0x00–0x48 逐项对齐；`§5.3` 第 2 步 ⇒ `escape_num`+2；`prev_intr_mask` = 触发前写入的 `cg15 rc3`。均非按平台输出反推；`--selfcheck` 另做 expected.yaml ↔ 驱动 cause/subcause 双向核对（rc=0）。

**约束核验**：范围仅 `tests/arch/**` + `tests/arch.yaml` + 任务书（`git status` 10 文件），无 spec/契约/引擎/Makefile；任务书验收标准段未被改动；arch 条目 47 且 ID 唯一；本记录不含运行期路径。
**ISS-544**：完成区/遗留、`ptw/README.md`、载体注释三处写明「CFXMEM 的 `cause_ip` 三平台不一致 ⇒ 改用 MALIGN」，ISS-544 仍 open、未关闭未豁免 ⇒ 规避有据、未掩盖；RTL `DELIVERY_CFX=63` vs QEMU/gem5 `3` 已在完成区「新发现/坑①」如实说明。

**非阻断 finding**：
- F-a `tests/arch/ptw/rtl-coverage.yaml` 022 的 `note` 仍写「CFXMEM 后 ILLI」，与 F3 改后的 `MALIGN` 触发不符（描述字段、不进门控）⇒ 收尾改一行。
- F-b 载体 022 注释「两次非 trap ⇒ excp_sync_num +2」措辞不准（第二条是 `trap` 指令，判据为 cause≠CFXTRAP），断言值与 spec 一致。
- F-c 覆盖：022 两次进入都在 body；handler 内嵌套目前只覆盖 trap 类（CFXTRAP），fault 类（handler 内再 PTWFAULT/MALIGN）尚无用例；S/U 帧语义已按 `modes.yaml` 登记遗留。

**判决：Accepted** —— 验收命令块在我自己的重跑下全部通过、rebase 无取一边丢语义、注入 FAIL 路径可达且 `cp`+md5 还原回绿、约束无违反；F-a/b/c 交 architect 收尾。

#### 收尾（architect）

F-a/F-b 已修：`rtl-coverage.yaml` 022 `note` → `MALIGN 后 ILLI`；载体 022 计数注释措辞改准（`ptw_sig.S` 同注释一并改，断言值未动）；F-c 落「遗留问题」（fault 类嵌套 + S/U 帧语义 + ISS-544）。描述修正后 `check_ptw_rtl --selfcheck` / `ptw_carrier_tlb --selfcheck` / `check-tests-index` 三份 rc=0。文件集对账：显式 staging 10 文件，与完成区「修改文件」逐项一致，无越界。档位：正常提交（reviewer Accepted）。
