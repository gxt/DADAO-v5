# m19-chipyard-038: 100M 前端控制族收敛（per-entry CE / valid+!qFull）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-029`（控制转移重排 v9，合入后作为 base）
**可并行分片**：否（与 `m19-chipyard-039` 同改 `WumingCore.scala.patch`，合并串行）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**派发条件**：`m19-chipyard-029` 合入

## 背景（用户 2026-12-06 裁定，方案 A）

029 v9 的 100 MHz 为 **WNS −0.702**、50 MHz +2.913；最坏路径是 **CE/控制锥**：

- `d_cfxHa_reg[5] → qData_2_reg[47]/CE`，10.181 ns（logic 1.777 / route 8.404 = **82.5%**），22 级、仅 3 个 CARRY4
- top-100 中 **96/100 同源**，端点为 `qData/qBeat/qDesc` 的写 CE
- 根因：`qData/qBeat/qDesc` 共约 900+ 触发器共享 `fifoPush && !fifoFlush`，且 flush 依赖译码字段与中断/flush 逻辑

## 范围边界（用户 2026-12-06）

038 只做队列写 CE/valid；**同步异常/异步中断入口族交 `m19-chipyard-041`**（+1 拍、先 mask），不要在 038 里混做。


> **数据口径（2026-12-06）**：029 v9 的 100M −0.702 / 50M +2.913 是 **pre-030** 参考值；本任务在**合并后的 RTL**（含 030）上重新测量，最终 timing 以本任务/后续测量为准。

## 目标

1. **方案 A：per-entry CE**（先做，语义零变化）
   - `CE(i) = fifoPush && !fifoFlush && (tail === i)`（或 one-hot tail 选择）
   - 900+ 扇出拆成 8×112；不改队列深度、不加 valid 位、不改状态机
2. **方案 B：`!qFull` + valid 位**（A 不足时）
   - `qBeat/qData` 在 tail 处按 `!qFull` 写（或 +1 项后无条件写），push 只置 `valid(tail)`、pop 清 `valid(head)`、flush 全清
   - 把 `d_cfxHa/flush` 从 CE 前面拿掉；读口按 valid 检查
3. **top-100 路径族统计**：按源族/目的族/CE-D/跨域、CARRY4、route 占比分类，给出 A/B 后下一族建议。
4. **本族收敛**：本任务只负责本族（CE 或 nextBeat/memData）；**总 100 MHz WNS ≥0 由 `m19-chipyard-044` 在合并后统一判定**；50 MHz 不退化（≥ +2.280）。
5. 若 A+B 仍差，记录下一族并交接（不得无界扩大本任务）。

## 验收（逐条贴真实 rc/输出）

1. 100 MHz routed WNS/TNS、worst path（源/目的/级数/CARRY4/route）、资源；50 MHz 不退化。
2. 功能：58/58、21 类 delta 表、`trap_semihosting` 5 槽、`trap_ciii_cfx` 8 槽、arch 4、`check_tiny_hmon` 306。
3. **可达 FAIL**：去掉 per-entry CE/valid 修复 ⇒ 100M 或功能红；还原回绿。
4. 周期表若变化按实测回填；`check_cycles` rc=0。
5. 补丁以 master 为 base 重导出；`check-patch-tree`/`--source-state`/changelog/index-blobs rc=0。
6. 不接板、不提交 git、完成区 ≤30 行；**禁止** MoreGlobalIterations/长时盲试后端；三节点并行但一节点一变体。

## 约束

独立 worktree + 私有源树；与 039 同文件，合并串行（同组件单写者）；证据脚本固定「运行期证据目录内 `run.sh`」；禁 `git checkout/restore/stash`、`git add -A`、`pkill -f`。
