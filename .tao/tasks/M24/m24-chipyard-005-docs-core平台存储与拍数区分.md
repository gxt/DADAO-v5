# m24-chipyard-005: docs/core-* 平台存储与指令拍数区分

**模块**：chipyard
**项目里程碑**：M24
**依赖**：`m24-infra-014`、`m24-chipyard-003`、`m24-chipyard-004`
**可并行分片**：否（统一改 `docs/core-*`）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-18 提醒：`docs/core-*` 必须区分 **Kaiwu-Tiny / Kaiwu-Vast 两个平台的存储差异**，**实际指令拍数差别很大**。现状核查：`core-wuming-cycle-model.md` 标题/正文以 Tiny 探测为主，§5 多处把 Vast 写「同 RTL」，与 `core-wuming-latency-and-fmax.md` 实测的 Vast `ld`/`st`/`ldm`/`stm` 比 Tiny 多 3–9 拍不符；`core-wuqing-cycle-model.md` 只基于 `WuqingTinyTraceConfig`（Tiny 无 cache/MMU），Vast 仅在 `core-wuqing-microarch.md` 附录 F 提结构无拍数；`core-gewu-machine-state.md` 的存储/拍数说明未集中对照两平台；`core-implementation-tiers.md` 的平台能力与拍数关联不够明确。需统一更新 `docs/core-*`，明确平台存储组成、取指/访存路径、测量配置和拍数口径，避免把 Tiny 数字套到 Vast 或反之。

## 目标 / 范围

1. **平台存储差异事实表（至少覆盖所有 `docs/core-*` 相关册并互相引用）**：
   - **Kaiwu-Tiny**：无 cache/MMU/PTW/TLB；BootROM 8 KiB + 主 SRAM 256 KiB + hmon SRAM 8 KiB；取指/访存直连 SRAM（无 cache/TLB 维护语义）；wuqing/wuming Tiny 实测口径。
   - **Kaiwu-Vast**：BootROM 64 KiB + PA RAM 1 GiB（VA 经 PTW 访问）+ smon/hmon 各 64 KiB + 7×8 KiB cfx SRAM；每侧 64 KiB L1 I/D `GewuCache`（VPO 索引/PA tag，I 只读、D write-back+write-allocate，8 beat 行填充/回写）、共享 `GewuPtw`/TLB/PTE 缓存；取指四路径（BootROM、hmon/mode SRAM 旁路、内存窗口 TLB+I-cache 命中/缺失、A/D 等）、访存路径（TLB+D-cache 命中/缺失/写回、直接物理 beat 等）；写清各路径拍数证据与测量配置，不把 Tiny 表当 Vast 表。
2. **逐册更新（7 册按需）**：
   - `docs/core-wuming-cycle-model.md`：标题/状态/口径明确测量平台（Tiny）与 Vast 不适用；§3/§5 把「Vast 同 RTL」改为平台区分（Vast 访存/fetch 差异引用实测或明确未测，不用 Tiny 值冒充）；修正 `ld`/`st` 等与 `core-wuming-latency-and-fmax.md` 的口径差（含/不含 EXEC）说明；加平台对照摘要与读数指引。
   - `docs/core-wuming-latency-and-fmax.md`：确认 Tiny/Vast 分节与平台存储说明完整；Vast 节明确仅 hmon SRAM 路径实测，BootROM/内存窗口 I-cache 命中/缺失与「Gewu 结构重整后内存窗口拍数未重测/见机器状态册」；总拍表与 cycle-model 口径差保持显式；补平台存储差异与典型族对照摘要。
   - `docs/core-wuqing-cycle-model.md`：标题/口径明确数据来自 `WuqingTinyTraceConfig`（Tiny 无 cache/MMU/SRAM），Vast（PTW+L1 cache+PA RAM）不套用 Tiny 拍数；如无 Vast 实测，明确登记「未测/不得外推」，不伪造数值；交叉引用微架构附录 F。
   - `docs/core-wuqing-microarch.md`：前言/约束/附录 F 明确 Tiny/Vast 两套存储与流水行为；补平台存储能力对照表（Tiny SRAM 直连 vs Vast PA RAM + PTW + 64 KiB L1 I/D + 64 KiB mode SRAM 等）与拍数影响说明；确保 §1–§7 的 Tiny 口径不被误读为 Vast。
   - `docs/core-gewu-machine-state.md`：补/校正平台存储与拍数章节（Tiny vs Vast 存储、cache/PTW、取指/访存差异与实测引用；与 `core-wuming-*`、`core-wuqing-*` 一致；时间源待裁口径若 `m24-chipyard-004` 已改则随其口径）。
   - `docs/core-gewu-structure-rocket.md`：如涉及 Vast 约束/路径，明确平台范围与存储前提；补指针到平台对照，不改结构设计结论。
   - `docs/core-implementation-tiers.md`：把平台轴（Tiny/Vast）存储能力（cache/MMU/PTW/SRAM 几何）与拍数差异指向对应周期册，避免读者只看核型号不看平台；同时修正过时状态描述（gem5 现行为 `AtomicSimpleCPU` 功能参考 + `MinorCPU` 时序参考，`TimingSimpleCPU` 已退役；`wuqing` 已有 RTL，`wuxing` 尚无 RTL）。
3. **数值与真源纪律**：所有拍数只引用现有实测/文档来源（`docs/core-wuming-latency-and-fmax.md`、`docs/core-wuqing-cycle-model.md`、`docs/core-gewu-machine-state.md` 现有实测/任务证据）并标口径/平台；没有实测的（如 Wuqing Vast 逐指令周期、Gewu 重整后 Vast 内存窗口拍数）明确写「未测/不得外推」，不编造；若发现现有文档数值互相矛盾，按最强实测证据统一并在任务书列出修正。
4. **验证**：文档门控（`make check-knowledge-refs`、`check-index-blobs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`docs/check_gewu_rocket_structure.py` 如涉及）rc=0；证据脚本落运行期证据目录 `run.sh` 默认段 rc=0（检查各册平台存储/拍数锚点、关键矛盾词已清除如「Vast 同 RTL」、无任务号/运行期路径）、注入（删/改一处平台区分或恢复旧矛盾表述 ⇒ 检查红）`cp`+md5 还原回绿、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD`。

## 验收标准

1. 每册 `docs/core-*` 开头或专门章节可一眼区分 Kaiwu-Tiny 与 Kaiwu-Vast 的存储组成（cache/MMU/PTW/SRAM/PA RAM/BootROM）与受影响拍数口径；wuqing/wuming 周期册不再把 Tiny 表当 Vast 通用值。
2. 典型指令平台对照（至少 `add.si`、`shl.o`、`ld.o`、`st.o`、`ldm/stm`、`mul`、`div`、`ftadd`、`ftdiv` 等）在已有实测范围内列清 Tiny/Vast 取指/执行/总拍或明确「未测」；无编造数字。
3. 文档间无明显自相矛盾（口径差必须显式说明）；门控与证据脚本合规；完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书。

## 约束

- 只改 `docs/core-*.md` + 本任务书；不改 `sdd/spec`/`sdd/contracts`/`sdd/data`、RTL/补丁、测试、其它文档；不改语义/拍数契约；与 `m24-chipyard-003`/`004` 串行（同组件文档，避免冲突）；不 commit/push；临时目录按 `AGENTS.md` §8。不得把任务号/具体 `.work/**` 路径/宿主绝对路径写进文档正文。

## 完成区

（待填写）

## 审阅记录

（待填写）
