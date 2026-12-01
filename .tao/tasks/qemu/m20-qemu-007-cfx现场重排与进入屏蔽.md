# m20-qemu-007: QEMU 按 ADR-0065 重排 cfx 现场寄存器与进入屏蔽

**模块**：qemu
**项目里程碑**：M20
**依赖**：`m20-spec-008`（ADR-0065 已合入）、`m20-llvm-009`（别名表已更新）
**可并行分片**：否（qemu 单写者；system/user 同引擎）
**预估**：1–2 天
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（qemu 私有树）

## 目标（按 ADR-0065 D1–D6）

1. **寄存器布局**（`target/dadao/{cpu.h,cpu.c,helper.c}`）：
   - `cg4`：rc0 prev mode / rc1 prev cfx / **rc2 prev intr mask** / **rc3 excp cause ip** / rc4 cause id / rc5 cause info；
   - `cg5`：rc0 escape mode / rc1 escape cfx / **rc2 escape intr mask** / **rc3 escape ip**；
   - monitor（umon/jmon/smon/hmon）`cg15 rc2` = async mask；`cg15 rc3` 保留读 0；
   - `cfx_hart cg15`：rc0 prev mode / rc1 prev cfx / **rc2 prev intr mask** / **rc3 async cause ip** / rc4 src frame / rc5 src pending；
   - `cfx_hart cg8`：rc0 current run mode / rc1 current cfx / **rc2 保留读 0** / rc3 hart id / rc4 cycle / rc5 insn；全 RO（写 ⇒ `CFXREG`）。
   - 所有内部按 rc 偏移取字段的地方同步改（`cfx_reg_ptr`、escape/trap/async、`cfx2rd/cfx2rc` 表、DUMP/信号帧若取这些字段）。
2. **进入即屏蔽（D1）**：同步异常、`trap`、异步进入时，硬件模型在跳向量前：
   - 保存进入前模式 monitor 的 mask 进入口记录（cg4 rc2 / cg5 rc2 / cfx_hart cg15 rc2）；
   - 把**进入后运行模式 monitor 的 `cg15 rc2`** 全置 1；
   - `escape` 用 cg5 rc2 整字恢复目标模式 monitor 的 `cg15 rc2`，返回地址取 cg5 rc3。
3. `cfx0` 无内部空间、`cfx_power cg6` 等 spec-006 已定的语义**不动**。

## 验收

1. **布局探针**（qemu-system，数值 cfx2rd/cfx2rc，不依赖 `/tests/arch` 旧签名）：逐项读写 cg4/cg5/cg15/cg8；cg8 RO、rc2 读 0、写 ⇒ `CFXREG`；monitor cg15 rc2 mask、rc3 读 0。
2. **进入屏蔽**：分别触发 sync fault、`trap`、异步（timer），读 cfx_hart cg8 rc0/rc1 与对应 monitor cg15 rc2，确认进入后为全 1、入口记录 rc2 = 进入前值；`escape` 后恢复目标模式 mask，IP 取 cg5 rc3。
3. **注入**：撤掉“进入置全 1”或把 cg5 rc3 改回 rc2 ⇒ 探针红；`cp`+md5 还原 ⇒ 绿。
4. `make check-qemu-forms`、`check-index-blobs`、私有 `check-patch-tree` qemu 段、`check-component-changelog` rc=0。
5. **不要求** `tests/arch`/`tests/inst`/Linux 全绿（测试与内核迁移是后续任务）；但 qemu 自身 unit/forms 不能红。

## 约束

- 独立 worktree（分支 `m20-qemu-007`）；不提交 git；**私有源树** `private_source.sh qemu m20-qemu-007`；共享树只读；合入后由主会话 replay/build/install。
- 不改 spec/契约/其它引擎/RTL/Linux/`tests/arch`/`tests/inst`（允许新增 qemu 自身 unit 探针）。
- 还原 `cp`+md5；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。
- 新 issue `ISS-m20-450`–`459`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待填）
