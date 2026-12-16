# M21 里程碑回顾

> **达成日**：2026-12-16 ｜ **范围**：M21「流水线（gem5 Minor + rtl-wuqing）」 ｜ **任务**：107 册全部「已验证」，open issue 0

## 1 目标与结果

M21 的定位是**流水线**：gem5 Minor 与 rtl-wuqing 两条线并行推进；用户 2026-12-14 重定「以清晰的流水线划分为目标」，**100 MHz 不作目标**（时序数据只作记录），50 MHz 作为最终上板目标（`m21-fpga-002`）。

- **rtl-wuqing**：按 Rocket 结构重整为五级流水线（s0/s1/s2+fq+IBuf、ID 单拍/第三源显式读拍/三档前推/scoreboard、MEM 拆分、WB 唯一提交点与 wbq、MDU 统一写回、Gewu 复用与异步中断边界）；275/275 签名与 wuming golden 一致、40/40 trace 零差；最终 50 MHz **WNS +2.215 / TNS 0 / failing 0**，LUT 94064 / FF 62726 / BRAM36 64（tile 68）/ DSP 38；板上 275/275 + fuzz 30/30；周期模型独立成册（`docs/core-wuqing-cycle-model.md`，275 镜像 537679 指令、总 span 3507716、CPI≈6.524）。
- **gem5 Minor**：`DadaoMinorCPU`/`DadaoFsMinorCPU` 接入 SE/FS，单发射宽度对齐为 1（`m21-gem5-015`）；功能对拍与完整度收口：FS semihosting pending-store 读/写可见性、LR/SC 走 LSQ、`statvfs` 重试、SE 未对齐 MALIGN / 取指 IALIGN、SE `ppoll/pselect6/linkat`、fork/exec 内存模型、信号投递与 SE 信号帧 2376/2248/2080、SE Minor `forkprobe/execmem` 的 `holdFetch` 修复、激活线程集吞吐（n1/n64 1.00×）；SE libc 330/0、FS 275×3 各 275/275。
- **testcases**：随机指令流差分五腿（IDL/QEMU/gem5/RTL/board）与规则派生；`FAULT_NAMES`/`classify_exit` 全域收缩与共享分类收口；musl `signal.h` ucontext/mcontext ABI 修复与 sigframe 探针几何更新（2248/2080/2048/2376）；fuzz 上板 30/30。
- **fpga**：wuqing 上板通道 + `tdd/inst` 275/275、板锁下沉；50 MHz fresh bit 重建并完成最终上板 275/275 + fuzz 30/30。

## 2 关键决策、缺陷与修复（代表性）

- **wuqing 架构裁定**：1A 第三源显式读拍；2A wbq 只作 WB 写口缓冲、WB 唯一提交点；3A Gewu 架构写/异常迁 WB；4A MDU 统一写回 + WB 退休；5A RAS 架构状态；6A 保留 040/041/042/044/047/048、退出 036/046；7 `sdd/` 不改不升版本；057 Gewu 复用接口（组合读/寄存提交/单 addr 口/intr 协议）；059 取消（保留 Rocket 式单拍 ID、100 MHz 长锥只记录）；045/059 直接删除，不留 cancelled 归档；F1 登记 S9/S11 不同源（S8/S10 同源）。
- **wuqing RTL 修复与结构整改**：前端 s0/s1/s2+fq+IBuf（050）；ID/EX 主干与冒险 Rocket 化（051）；MEM 拆分单次访存/迭代器/异常汇总（052）；WB 提交边界/wbq/MDU 统一写回（053）；Gewu 复用接入与异步中断边界（054）；MEM 辅助读口寄存边界（058，旧 50 MHz 族 100→0、S18=(1,6,3)）；MDU 发射判定与 fpSlow 启动分拍（061，0 拍）；收尾断言/定向覆盖与文档清理（060，022–025 关闭）。
- **gem5 Minor 缺陷**：semihosting store 可见性（010/014/019，SE 写方向由 019 修并补待裁定）、LR/SC LSQ（011）、`statvfs` syscallRetry（012）、SE MALIGN/IALIGN（013/022）、SE syscall（016）、fork/exec 内存模型（017）、信号投递/SE 信号帧（021）、吞吐与激活线程集（020）、pending-store 辅助收敛/fieldTraceRetry（023）、clone `holdFetch` 修 `ILLI`（024）、README 信号帧与 `CANCEL_GOT`（025）。
- **测试与工具链**：fuzz 规则/五腿与 known-diff 窄口径（008–016）；`signature.py fault_name` 与 4 driver 分类收口（003–007/017/018/020）；musl ucontext/mcontext ABI 类型修复（019）与 sigframe 几何断言（021）；板锁下沉与上板 runner `ps` 检查/锁 inode（fpga-001/002）；周期模型独立成册（062）。
- **已记录的实现偏差（待裁定，未改 RTL/生成器）**：① `WuqingMdu` 的 FP 加减乘等待走 `fpDivLatency`（`fpAddMulLatency=9` 仅声明未使用），最终 275 镜像实测 `ftadd/ftsub/ftmul` 最小 34、`foadd/fosub/fomul` 最小 63，与 div/root 同值；已记入 `docs/core-wuqing-cycle-model.md` §2.5 与 `discussing.md`。② `docs/gem5-minor-cycle-layering.md` 机器生成块中的 wuqing 状态行仍由 `sim/tools/gem5/gen_wuming_cycles.py` 输出「未标定」，本次仅在 §1 行改指针并在生成块后加注，未改生成器；已记入 `discussing.md`。

## 3 数字

- 任务：**107**（chipyard 59 / gem5 25 / testcases 21 / fpga 2）；全部「已验证」；归档流水冻结 107 条。
- issue：`issues-m21.yaml` **26** 条全部 closed（`closed_in: M21`），open **0**；归档快照 `.tao/archive/M21/issues-closed.md`。
- 频率/资源：最终 50 MHz WNS `+2.215` / TNS `0.000` / failing `0/172775` / LUT `94064` / FF `62726` / BRAM36 `64`（tile `68`）/ DSP `38`；100 MHz 不作目标（最终 061 记录 WNS −2.040，只记录）。
- 周期：275 镜像、537679 解码指令、总 span `3507716`、平均 CPI≈`6.524`；逐镜像 CPI 最小 6.327 / 中位 6.459 / 最大 12.756；S5–S18 新结构表（S5 12 / S6 1 / S7 1 / S12 10 / S13 13 / S14 71（窄 15/23/39）/ S15 (34,63) / S16 15 / S17 12 / S18 (1,6,3)）。
- 验证：`m21-fpga-002` 板上 275/275 + fuzz 30/30；`m21-testcases-019` libc 337 例 `pass=335 / known-fail=2 / blocked=0`；`m21-chipyard-060` run.sh 默认段 pass=40/40、注入段 pass=39/39；`m21-chipyard-062` run.sh pass=23/23（doc_checks 94/94）；L1 门控与归档门控见 README §3。
- L3：最近一次 L3 报告为 2026-12-10T202319Z（M20 收口），本归档未重跑 L3；`make check-milestone` 的 `check-l3-report` 因该报告缺新增成员（`inst:gem5-fs-minor` / `arch:gem5-fs-minor` / `linux:k6-interactive`）而 FAIL，待后续在 master 重跑；M21 线的功能证据以各任务运行期证据与板上实测为准。

## 4 教训（可执行口径）

1. **周期口径以最终交付源实测为准**：结构整改会改变延迟（055→060 有 44 个 id 差异、总 span 3501073→3507716）；文档/参数/实测三方须同源校验，历史数值只作历史（`docs/core-wuqing-cycle-model.md` §5）。
2. **断言必须可达 FAIL**：恒真/冗余断言会被后续注入检查抓出（022–025）；定向例与独立计数才能证明 kill/keep 路径（060）。
3. **结构判据优先于频率数字**：长组合锥一律寄存边界或 MCP；50/100 MHz 长锥只登记不宣称通过，MDU 发射判定与 fpSlow 启动分拍可在 0 拍内吸收。
4. **gem5 Minor 语义缺陷必须三引擎/四侧对拍**：未对齐/信号帧/半主机等以 kernel uapi/musl/spec 为真源；FS/SE 的 pending-store 可见性分别覆盖，修一处不代表另一处（010/012/014/019/023）。
5. **板上批跑必须板锁 + 编程前 `ps` 净**：`m21-testcases-006` 曾撞板；盘满事故导致标准位置 EXIT 缺失，保留续跑证据与合并 JSON 闭环（`m21-fpga-002`）。
6. **文档分册与引用一致**：微架构保留结构/频率/同源表，周期模型独立成册；文档正文禁运行期路径与任务号，引用以真源为准。

## 5 移交

- 后续里程碑：**M22**（Gewu cfx 完善 + RTL/FPGA 验证 → Linux）、**M23**（userland）、**M24**（仓库整理）继续推进；M21 的周期模型/微架构文档作为实现口径留存。
- 遗留待裁定（见 `.tao/knowledge/discussing.md`）：① `WuqingMdu` FP 加减乘等待是否改用独立参数/修 RTL；② `gem5-minor-cycle-layering.md` 生成器文案同步（不改 Minor 口径）；另：062 新增的 50/100 MHz 长锥（WB 写口预译码/RAS 读口/ID-Frontend 单拍）已登记未立任务。
- 活台账：`.tao/knowledge/milestones-m22.md`、`milestones-m23.md`、`milestones-m24.md`；issue：`.tao/knowledge/issues-m22.yaml`；本期归档快照：`.tao/archive/M21/issues-closed.md`。

## 附录 A：issue 逐条判定表（归档前遗留台账梳理）

| id | 动作 | 依据 |
| --- | --- | --- |
| ISS-m21-001 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-010 |
| ISS-m21-002 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-011 |
| ISS-m21-003 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-012 |
| ISS-m21-004 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-013 |
| ISS-m21-005 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-016 |
| ISS-m21-006 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-017 |
| ISS-m21-007 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-testcases-019 |
| ISS-m21-008 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-testcases-003 |
| ISS-m21-009 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-020 |
| ISS-m21-010 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-testcases-004 |
| ISS-m21-011 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-014 |
| ISS-m21-012 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-testcases-005 |
| ISS-m21-013 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-testcases-006 |
| ISS-m21-014 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-021 |
| ISS-m21-015 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-022 |
| ISS-m21-016 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-023 |
| ISS-m21-017 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-testcases-007 |
| ISS-m21-018 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-testcases-017 |
| ISS-m21-019 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-testcases-018 |
| ISS-m21-020 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-015 |
| ISS-m21-021 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-019 |
| ISS-m21-022 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-chipyard-060 |
| ISS-m21-023 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-chipyard-060 |
| ISS-m21-024 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-chipyard-060 |
| ISS-m21-025 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-chipyard-060 |
| ISS-m21-026 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-024 |

