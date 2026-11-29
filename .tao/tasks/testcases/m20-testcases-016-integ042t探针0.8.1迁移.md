# m20-testcases-016: integ042t 探针 0.8.1 迁移（cause cg5→cg4 / 删 NONPTW / 出口意图 cg5 rc8-11→rc0-3）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-spec-002`（已验证：cfx 规格正文与契约迁移 0.8.1；本件迁移目标即其对同步异常现场 cg4、退出意图 cg5 rc0-3、`excp_cause_id` 字段的重定义）
**可并行分片**：否（单文件 `tools/testcases/arch/min_rom_probe_integ042t.py`，26 用例共用一个 ROM/观测通道）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

## 背景

`m20-testcases-006`（cfx 向量与四方迁移）复核发现漏项：`tools/testcases/arch/min_rom_probe_integ042t.py` 仍是 **0.8.0 口径**（最后被 `m18-testcases-005`/`m16-qemu-001` 触碰，**未被 `m20-spec-002` 的 0.8.1 迁移覆盖**），在 0.8.1 树上 **18/26 FAIL**（reviewer 空闲机复跑，load 0.69，非负载抖动）。

该文件属 `tools/testcases/arch/`（Min ROM 探针），**不在 006 范围**（006 = `tests/inst/11-cfx` + `tests/arch`），故单列本件。共 26 用例（`--list` 现场确认）。

**旧口径清单（现场 grep，仓库根，`tools/testcases/arch/min_rom_probe_integ042t.py`）**：

**A. 同步异常现场 cause 坐标 cg5 → cg4**（`spec/DADAO-12` §3.5；handler 自己触发 CFXREG 故障环，转储实证 `CFX03 CID=4 CINFO=0x7a0c510b` = `cfx2rd(3,5,4,11)`）：
- 常量 `CG5_CAUSE_ID_RC, CG5_CAUSE_INFO_RC, CG5_CAUSE_IP_RC = 2, 4, 3`（L129）。
- 读点 `cfx2rd(..., 5, ...)`：L322-323 `PMEM_CFXREG_HANDLER`、L326-327 `HMON_CFXREG_HANDLER`、L332-334 `HMON_FRAME_HANDLER`、L756 `build_smon_handler`。
- **新坐标（§3.5 表）**：`cg4 rc2` = cause_ip、`rc4` = cause_id、`rc5` = cause_info（另有 `rc0`=prev_run_mode、`rc1`=prev_cfx_code、`rc3`=prev_intr_mask；本件只需 id/info/ip 三字段）。

**B. `NONPTW = 1 << 57` 已删**（§3.5：`excp_cause_id` `[63:32]` 保留**必须全 0**，删高位子原因位图）：
- `NONPTW = 1 << 57`（L123）、`CAUSE_WYDES = 0xFFFF_FFFF_0000_0000`（L121）。
- 使用点 `cause_id_expect(CAUSE_CFXMEM, NONPTW)`：L428、L441、L1062。
- `cause_id_expect`（L126-128）掩码同步：新口径 cause_id 仅 `[15:0]` one-hot 有意义，`[31:16]`/`[63:32]` 全 0（`CAUSE_CFXMEM = 1<<1`、`CAUSE_CFXREG = 1<<2` 本身不变）。

**C. smon 出口意图 cg5 rc8–rc11 → cg5 rc0–rc3**（§3.6：`cg5` 只承载出口意图 `rc0`–`rc3`，`rc4`+ 全部保留）：
- `cfx2rc(SMON_HA, 5, 8, 30)`（target run mode，L746）、`rc9`（target cfx_hart，L748）、`rc10`（resume ip，L750）；注释「cg5 rc8-rc11」（L738-741）。
- **新坐标（§3.6）**：`cg5 rc0`=escape run mode、`rc1`=escape cfx code、`rc2`=escape ip、`rc3`=escape intr mask。

**D. 依赖 fault handler 的用例**（handler 迁 cg4 后自愈，但须逐条核对无其它 0.8.0 残留）：
- `cfx5_cache_noop`（L1017）、`cfx6_reserved_cfxmem`（L1053）、`pmem_cg15_reserved_cfxreg`（L1066）。
- 这些用例的 cfx 编号本身在 0.8.1 均成立（`cfx_cache=5`、`cfx6` reserved、`cfx_pmem cg15 rc5` reserved；§4.6/§1/§4.8），失败根因是 handler 读 cg5 cause；迁移后逐条核对其 cfx 面坐标仍与 §4.6/§4.8 一致。

**载体已核无旧槽（不在本件范围）**：`node_probe_prelude.py`（`cfx_pmem cg15 rc0-4` DMA、`cfx_ptw cg9/8/12`、`cfx_hmon cg3 rc15` 均 0.8.1）与 `machine_profile.py`（几何/dump 布局，无 cfx 寄存器坐标）。同目录其它 integ 探针（如 `integ047t` L118、`integ050t` L133 仍 `CG5_CAUSE_*`）亦疑似 0.8.0，但**本件只覆盖 integ042t**，其余归后续任务。

## 范围

- 主：`tools/testcases/arch/min_rom_probe_integ042t.py`（上述 A/B/C/D 迁移 + 同步注释/docstring）。
- `node_probe_prelude.py`/`machine_profile.py`（carrier）已核无旧槽，不改；工程师若复核发现旧槽则披露并报主会话，不在本件擅自扩范围。
- **不改** `tests/arch/**`（归 006）、`spec/`、`contracts/`、`.tao/contracts/`、引擎、`Makefile`。

## 验收

1. `tools/testcases/arch/min_rom_probe_integ042t.py` 内旧槽 grep = 0：`cg5` 当 cause（`cfx2rd/cfx2rc` 到 `cg5` 读 cause 的残留 + `CG5_CAUSE_` 常量名）、`NONPTW`/`1 << 57`/`1<<57`、出口意图旧槽 `cfx2rc(SMON_HA, 5, 8/9/10/11, ...)` 及注释「cg5 rc8-rc11」（按现场实测旧槽清单，`grep -rn` rc=1）。
2. `python3 tools/testcases/arch/min_rom_probe_integ042t.py` rc=0，输出 `26/26 passed`（给出修前 18/26 FAIL 名单 + 修后 26/26；跑前先 `--list` 确认 26 用例）。
3. 证据脚本落运行期证据目录内 `run.sh`，含「注入旧槽（如 `cfx2rd(3, 4, CG4_CAUSE_ID_RC, ...)` 改回 `cfx2rd(3, 5, ...)`）⇒ FAIL → `cp`+md5 还原 → 回绿」≥1 路可达 FAIL（捕被检命令自身退出码，禁 `tee` 吞码）。
4. 不改 `tests/arch/**`、`spec/`、契约、引擎、`Makefile`；`git status` 变更集 == `min_rom_probe_integ042t.py` + 任务书（越界披露）。

## 约束

独立 worktree（分支 = `m20-testcases-016`）；不提交 git；术语 bank = 寄存器组；Spec-first（新坐标从 `spec/DADAO-12` §3.5/§3.6/§4.6/§4.8 派生，不从 QEMU 实现反推）；只动任务书列出的文件；运行期证据目录用 `/tmp/opencode/m20-testcases-016/`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
