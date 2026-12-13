# m22-chipyard-012: wuming 评测与定频报告（简单指令延迟 + 实测 Fmax）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-011`（已验证：重整后 RTL 稳定）
**可并行分片**：否（综合/板上链路单写者）
**预估**：8–16 h
**档位**：中改（测量 + 报告，复核 ≤40 min）
**状态**：已验证
**派发条件**：`m22-chipyard-011` 已验证

## 背景

- 用户 2026-12-12 裁定：**先重整再测，按实测定频率**；不预设 50 MHz，也不以旧周期表反推。
- 重整后 wuming 的形态：取指 + 执行/写回 1 拍（简单指令）、访存 `MemUnit` MCP、乘除/FP 多周期 `start/done`、`rd` 端口按规格（默认 3R2W）。
- 本任务只测量与报告，**不改频率配置、不改 RTL 语义**；定频由用户据报告裁定。

## 目标

1. **指令级延迟测量**（RTL trace，Tiny/Vast 分别）：
   - 简单整数：`add.si`、逻辑/比较、移位、分支/`jump`、`cs.*`、`rrrr`；
   - 访存：`ld`/`st` hit、`ldm`/`stm`、越界/异常路径；
   - 多周期：`mul`、`div` 各宽度、FP 加减乘、`ftfma`、FP 慢路径；
   - 取指：顺序、分支后首条、Vast I-cache hit/miss。
   给出每类「取指拍数 + 执行拍数 + 总拍数」，注明是 MCP 还是固定拍。
2. **综合实测**：重整后 RTL 做一次标准流综合/实现（50 MHz 约束），从时序报告给出 **实测 Fmax**（用 WNS/路径延迟折算，不靠猜）；记录 LUT/FF/BRAM/DSP。
3. **定频报告**：给 20/40/50 MHz 三档的建议（余量、资源、板上可达性），并明确指出「简单指令实际执行延迟」与「整条指令拍数」的区别。
4. **对照**：与重整前（M21 切段终值、`docs/core-wuming-cycle-model.md` 旧表）逐族对比，说明增减原因。
5. **可达 FAIL ≥1 路**：报告仍引用旧拍数（如 `add.si` 3 拍）而不引用本次 trace ⇒ 对账检查红；改为实测值后绿。

## 验收（逐条贴真实 rc/输出）

1. trace 证据：每类至少 1 条真实相邻指令拍差（贴 cycle 与指令），Tiny/Vast 分开。
2. 综合：`EXIT=0`/`FLOW_OK`；WNS/TNS、失败端点、Fmax 折算过程、资源。
3. 报告：20/40/50 MHz 建议与依据；简单指令「执行 1 拍 / 整条 N 拍」写清。
4. 对照表与差异原因；旧表未被静默沿用。
5. 可达 FAIL（见目标 5），注入/还原 `cp`+md5。
6. 门控：`check-knowledge-refs`、`check-dirs`、`check-no-residue`、`check-tasks` rc=0。
7. 不改频率配置、不改 RTL 语义；不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；测量脚本放既有测试框架，不新建运行期路径约定。
- 综合只跑一次标准流；若 WNS 为负，只报告，不再加实现轮次（用户口径）。
- 板级如需上板验证，遵循 `sdd/process/Process-07`（烧录/JTAG 可远程自动；上下电/拔插/复位须用户确认）。
- 完成区不写运行期路径。

## 待裁定

- Fmax 折算口径：按最差路径延迟直接取倒数，还是留 10–20% 余量给板级/温度；默认两者都报。
- 是否需要同时给 100 MHz 的“若切段”对照；默认只给实测，不展开假设。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` rc=0（pass=30 fail=0）；`run.sh --inject` rc=0（pass=36 fail=0 inject=1；A/B 均真实红→`cp`+md5 还原→绿）；清空 work/logs 后 `run.sh measure` rc=0（pass=5；`jump taken` 19 样本）。`check-patch-tree` chipyard 段 0 problem、`--source-state` content=OK。
**修改文件**：`docs/core-wuming-latency-and-fmax.md`（新增）；`docs/README.md`（索引一行）；本任务书。
**验收结果**：
- 逐族（取指/执行/总拍，主峰）：Tiny `add.si` 4/1/5、`cs.n` 4/2/6、`ld.o` 4/7/11、`st.o` 4/8/12、`mul.uo` 4/7/11、`div.ub/uw/ut/uo` 4/9|17|33|65、`ftadd` 4/7/11、`ftfma` 4/11/15、`ftdiv` 4/31/35；Vast hmon 8/9/17/18/14/16|24|40|72/14/18/38，Vast BootROM 6，Vast I-cache 命中 7（两条线各填充 57 拍，hit 616 / miss 2）。
- 综合（50 MHz 标准流一次）：WNS +1.515 / TNS 0 / 0 failing、`Routed`、bitstream 6.4 MB；Fmax_raw = 1000/(20−1.515) = 54.098 MHz，10%/20% 余量 49.18/45.08 MHz；LUT 68349 / FF 36044 / BRAM 68 / DSP 38；关键路径 `state_reg[3]→memData_reg[37]` 28 级、route 86.6%。
- 定频：50 MHz 余量 7.6% 可达；40 MHz 折算 +6.515 ns（26.1%）；20 MHz +31.515 ns（63.0%）；20/40 需放开 build.sh 频率白名单（MMCM 参数支持，不改 RTL）。
- 2/3：执行/写回 1 拍达成；差额全在取指（Tiny 4、Vast 5/7，内存窗口另 3 拍 TLB）；接受 5/6 成本 0；1 项缓冲预估 Tiny 2–3 / Vast 4（约 70 FF / 100 LUT + 冲刷验证）；2 项预估 2–3。供用户裁定。
- 对照：M21/010/011 逐族表与增减来源（去切段、端口面、三条取指路径）见报告第 8 节。
- 可达 FAIL：注入 A（报告写回 `add.si` 总拍 6）⇒ 对账红；注入 B（measurement 改 6）⇒ 红；均 `cp`+md5 还原后绿。
- 门控 rc=0：patch-tree / source-state / index-blobs / component-changelog / dirs / no-residue / knowledge-refs / tasks / manifests-guard / run-artifacts / task-number-refs。
**新发现/坑**：① Vast 三取指路径（BootROM 4 / hmon 6 / 内存窗口 2 + TLB 3）——「Vast 6」只在 BootROM 成立；② I-cache 命中 2 拍但有 3 拍 TLB 串行，仅比 hmon 省 1 拍；③ 011 册 C 类 6/7 不含 EXEC 拍，本次统一含 EXEC 拍（7/8）；④ 去切段后 WNS 由 +3.165 降到 +1.515（余量换拍数），关键路径 route 占 86.6%；⑤ 板级频率白名单只放 50/100，MMCM 参数本身支持 20/40。
**遗留问题**：① 20/40 MHz 未实现/未上板；② Vast FPGA 配置（PTW/cache）未综合，仅 Tiny；③ 1/2 项 fetch-word 缓冲未实现（仅估计）；④ 综合数字为 candidate，合并后由主会话取 canonical；⑤ 本 worktree 基线早于派单提交，`check-milestones-fresh` 的 A1/R1 指向台账行仍在「待开始」（master 已是「进行中」），rebase 后消解。

## 审阅记录

### 第 1 轮 engineer 自审（自主逐行）

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 报告未对齐任务背景的「取指 3/4 + 气泡」措辞，读者可能把 4/5/7 当成矛盾 | ✅已修 | §5 增一条：Tiny 取指主峰 4、Vast 5/7，气泡 = 提交后下一拍才发请求，含在首请求拍 | `report_check` PASS；`run.sh` pass=30 |
| F2 `add.uo` 的样本分布初写成 6/7 拍，与 `exec_hist` 不符 | ✅已修 | 改为「15 个执行 2 拍、2 个执行 1 拍」 | `measured.json` tiny.add.uo exec_hist |
| F3 对照表 `ldm N=1` 的 M21 值初写 10 | ✅已修 | 查 011 前册改为 8 | `git show be901712c^:docs/core-wuming-cycle-model.md` |
| F4 Vast `ftdiv` 主峰落在特殊操作数（4/12），与表格「取定长」口径不一致 | ✅已修 | 探针定长样本 2→8，主峰 31（38 总拍） | `measured.json` vast.ftdiv exec_hist {31:8,5:4} |
| F5 Tiny 的 generic `jump` 只有 2 个样本且与 taken 重复 | ✅已修 | 新增 `control_latency`（`ctrl`/`br` 行 → 目标 exec），删 generic jump，保留 `jump taken`/`br.n taken` | `measured.json` 两平台 jump taken 8/19 样本 |
| F6 Vast I-cache 探针首版在 hmon 取指（旁路 I-cache，latency 恒 6） | ✅已修 | 改翻译后循环（PTBR + 超页 + `.ptstub`），命中 2 拍/线路填充 57 拍 | `vast_icache` hit=616 / miss=2 / fill=57 |
| F7 注入必须真红且不碰默认件 | ✅已验 | A/B 各自 `inj/` 相位目录；默认报告/measured 前后 md5 相同 | `run.sh --inject` pass=36；A/B red→green |
| F8 证据脚本计数/守卫 | ✅已验 | 计数现场累加、`set -u`、主工作树 rc=2、`cp`+md5 还原、`bash -n` rc=0 | 两次全量跑 pass=30 / 36，无 FAIL |
| F9 `check-milestones-fresh` 因本树基线早于派单提交而红（台账行仍在待开始） | ⏸延后 | 非本任务可改（台账由主会话写） | 披露到完成区遗留⑤；master 的该行已是「进行中」 |

**判决**：F1–F8 已修/已验且有复验证据；F9 已披露（rebase 后消解）。状态置 `待验收`。

### 第 1 轮 reviewer 验收（独立重跑，不采信完成区）

1. 运行期证据目录内 `run.sh`（仓库根执行）：`rc=0`、`SUMMARY: pass=30 fail=0 inject=0`，墙钟 4:52，27 Tiny + 2 Vast 仿真现场重跑。
2. `run.sh --inject`：`rc=0`、`pass=36 fail=0 inject=1`，A/B 红→还原→绿，全程 0 FAIL。
3. `run.sh report` 在主工作树执行：`rc=2`、`refusing to run in the main worktree`（仓库根守卫生效）。
4. 逐门控亲跑 rc=0：`check-patch-tree`（chipyard 64 patch OK）、`--source-state` `content=OK`、`check-index-blobs`、`check-component-changelog`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks`、`check-manifests-guard`、`check-run-artifacts`、`check-task-number-refs`。
5. `check-milestones-fresh` rc=2（A1/R1：台账行仍「待开始」）＝完成区遗留⑤所披露；master 该行已「进行中」，rebase 后消解。
6. `check-temp-dirs`/`check-private-dirs` rc=2，违规项全部是他人陈旧目录，非本任务产物（本任务目录按在用豁免）。
7. 综合证据亲核：`EXIT=0`、`FLOW_OK freq=50`、ERROR 0 行；WNS 1.515 / TNS 0.000 / 0 failing、`Design State: Routed`；LUT 68349 / FF 36044 / BRAM 68 / DSP 38；关键路径 `state_reg[3]→memData_reg[37]` 28 级、data 18.393 ns、route 15.927 ns（86.593%）。
8. 折算现场重算：1000/(20−1.515)=54.098、/1.10=49.18、/1.20=45.08；50 MHz 余量 7.6%、40 MHz +6.515（26.1%）、20 MHz +31.515（63.0%）；`build.sh` 白名单 `50|100` 与报告一致。
9. 测量方法：三组数取自 RTL `+verbose` trace（Tiny/Vast 分开），取指/执行/总拍分列、`total = fetch + exec` 全族成立，未用表值反推。
10. reviewer 自选族独立复算（直接读原始 trace + 反汇编，不走 `measure.py`/`trace_family.py`）：Tiny `ld.o` 4/7/11（n=44）、`st.o` 4/8/12（n=67）、`div.uw` 4/17/21（n=17）、`ftadd` 4/7/11（n=27）、`add.si` 4/1/5（n=30）。
11. Vast hmon `add.si` 7/1/8（n=8）、`ld.o` 7/10/17（n=8，1 例 14/21）；BootROM 顺序 1642 样本、总拍主峰 6（992）、取指 5；I-cache `hit 616 / miss 2 / fill-done 2`、两线各 57 拍、首访 {58:2, 2:13}、重复 {2:603}——与报告逐字一致。
12. 报告 27+29 行的取指/执行/总拍/样本列与 `measured.json` 全量对账（仅 R1 一处不符）；分布注释（`add.uo` 15+2、`ftdiv` 13+8、`mul.uo` 16+2、`stm N=3` 22/23）逐条与直方图相符。
13. reviewer 独立注入 A（改被测报告 `add.si` 总拍 5→6）⇒ `run.sh report` `rc=1`、`FAIL TINY: 'add.si' report=(4,1,6) measured=(4,1,5)`；`cp` 还原后 md5 复原、`rc=0`。
14. reviewer 独立注入 B（改 `measured.json` 的 `vast.ld.o.total_mode=99`）⇒ `rc=1`、`FAIL VAST: 'ld.o' report=(7,10,17) measured=(7,10,99)`；`cp` 还原后 md5 复原、`rc=0`。
15. 快照对账：验收前后 `git status --porcelain -uall` 均为 3 项（报告新增 / `docs/README.md` 索引一行 / 本任务书），`$BASE..HEAD` 为空 ⇒ 未提交；RTL、`hdl/board-genesys2/build.sh`、`sdd/` 零改动；完成区 12 行 ≤30；报告正文无运行期绝对路径、无任务号。
16. 合并风险：master 领先 1 笔（仅台账移「进行中」），`merge-base --is-ancestor master HEAD` 不成立 ⇒ 须先提交再 rebase；`docs/` 与索引文件与 master 无差异、无他人改动，冲突面仅在索引表相邻行，rebase 后重跑 `check-knowledge-refs` 即可。
17. findings（文档级/覆盖缺口，不阻断，交 architect 收尾改）：R1 §3 Vast `ftdiv` 样本列写 6，实测与本节注释均为 12 ⇒ 改 12。
18. R2 §8 M21 `移位（shl.o）` 写 2，旧周期册 M21 实测为 4（2 是 M19 起点 / R1=C 设计值），增减来源同误。
19. R3 证据脚本 `measure` 不重建 Tiny `jump` 的反汇编与 trace（该 id 已移出列表），干净日志目录下会因缺 `jump taken` 判红；本次该行经 reviewer 用当前仿真重跑同镜像、过滤环境行后与存档逐字节一致 ⇒ 数值有效，建议脚本补建。
20. R4 §4 I-cache「取指 6」含 3 拍 TLB，与 `measured.json` 的 `fetch_mode=3` 口径不同（报告已注明）；`br.n taken`/`jump taken` 两行「取指延迟」列在 `measured.json` 无对应字段，属手工填（与同路径族一致）。
21. R5 探针源文件注释「32 轮 × 17 条」实为 19 条（报告 §4 写 19 正确）。
22. **判决：Accepted** —— 快检查全量亲跑、长跑类（综合）按输入绑定 + 独立抽样 + 双路注入核过；R1–R5 按文档级小错处置，主会话可置 `已验证`。

### 合并前修项（reviewer Accepted 后）

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| R1 Vast `ftdiv` 样本列写 6 | ✅已修 | 报告 §3 样本 6→12 | `measured.json` vast.ftdiv samples=12 |
| R2 §8 `shl.o` 的 M21 值写 2 | ✅已修 | 改 4，并写明「4 = R1=C 的 2 拍 + 写回/译码各 1」；本次总拍 6/9 | 011 前册 `04 移位` 行 = 4 |
| R3 干净日志目录下 `jump` 无 dis/trace ⇒ `jump taken` 判红 | ✅已修 | `measure.py` 增 `CONTROL` 镜像表：构建/运行/反汇编 `jump_iiii_rb`（slug `jump`），与其它 id 同路径 | 清空 work/logs 后 `run.sh measure` pass=5 fail=0；jump taken 19 样本 |
| R5 探针注释「32 轮 × 17 条」 | ✅已修 | `vast_icache.S` 注释 17→19（16 体 + 计数 + cmp + 分支） | `grep '32 轮'` = 19 条 |
| 重跑 | ✅已验 | — | `run.sh` pass=30 / `--inject` pass=36，均 rc=0 |
