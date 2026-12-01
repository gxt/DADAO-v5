# m20-gem5-013: gem5 按 ADR-0065 重排 cfx 现场寄存器与进入屏蔽

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-spec-008`（ADR-0065 已合入）、`m20-llvm-009`（别名表已更新）
**可并行分片**：否（gem5 单写者）
**预估**：1–2 天
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（gem5 私有树）

## 目标（按 ADR-0065 D1–D6）

1. **寄存器布局**（`components/gem5/patches/src/arch/dadao/{node_cfx.cc,node_cfx.hh,faults*,fs_machine*}` 及相关）：
   - `cg4`：rc2 prev intr mask / rc3 excp cause ip；
   - `cg5`：rc2 escape intr mask / rc3 escape ip；
   - monitor `cg15 rc2` = async mask，rc3 保留读 0；
   - `cfx_hart cg15`：rc2 prev intr mask / rc3 async cause ip；
   - `cfx_hart cg8`：rc0 current run mode / rc1 current cfx / rc2 保留读 0 / rc3 hart id / rc4 cycle / rc5 insn；全 RO。
   - 所有按 rc 取字段的地方同步（trap/escape/async、DUMP、信号帧、cg6 不受影响）。
2. **进入即屏蔽**：同步异常/`trap`/异步进入时保存前模式 mask 到入口记录，把进入后模式 monitor `cg15 rc2` 全置 1；`escape` 按 cg5 rc2 恢复目标 mask，IP 取 cg5 rc3。
3. `cfx0` 无内部空间、power cg6 语义不动。

## 验收

1. 数值 cfx2rd/cfx2rc 探针：cg4/cg5/cg15/cg8 布局、cg8 RO/rc2 读 0、monitor mask rc2/rc3=0。
2. 进入屏蔽：sync fault、`trap`、异步（timer）各一次，进入后 mask 全 1、入口记录 rc2=前值；escape 恢复目标 mask、IP=cg5 rc3。
3. 注入：撤“置全 1”或 cg5 rc3↔rc2 ⇒ 红；`cp`+md5 还原 ⇒ 绿。
4. `run_arch --self-test`、私有 `check-patch-tree` gem5 段、`check-component-changelog` rc=0。
5. 不要求 `tests/arch`/Linux 全绿（后续任务）；gem5 自身探针/self-test 不能红。

## 约束

- 独立 worktree（分支 `m20-gem5-013`）；不提交 git；私有源树 `private_source.sh gem5 m20-gem5-013`；共享树只读；合入后主会话 replay/build/install。
- 不改 spec/契约/其它引擎/RTL/Linux/`tests/arch`/`tests/inst`（可新增 gem5 自身 unit 探针）。
- 还原 `cp`+md5；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。
- 新 issue `ISS-m20-460`–`469`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待填）
