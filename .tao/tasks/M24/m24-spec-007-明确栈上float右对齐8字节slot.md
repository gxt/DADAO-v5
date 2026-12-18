# m24-spec-007: 明确栈上 float 右对齐 8 字节 slot

**模块**：spec
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（改 spec/contract 文本）
**预估**：30–60 min
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #48 的「栈上 float 位置」项经用户 2026-12-18 裁定：**选 A（栈上 `float` 右对齐到 8 字节 slot 的 bytes 4..7，bytes 0..3 为填充/不作规定）**。`sdd/spec/DADAO-21-ABI-应用程序二进制接口.md` §3.2.2 / §3.2.4 / §3.3 目前只在可变参数 §3.3 给出「8 字节 slot 内 N 字节有效值右对齐（byte 8-N..7），低地址字节为扩展/填充位」的笼统表述，未明确普通命名栈溢出参数、HFA `float` 叶子栈槽及 `va_arg` 栈路径的 `float` 位置（现有 LLVM 实现在栈路径把 4 字节 `float` 放在 slot 起始 bytes 0..3，而 RF 寄存器保存区在 bytes 4..7）。需把用户裁定的 A 口径写成无歧义的 ABI 规范并同步投影。

## 目标 / 范围

1. 修改 `sdd/spec/DADAO-21-ABI-应用程序二进制接口.md`（§3.2.2 标量参数、§3.2.4 栈溢出规则、§3.3 可变参数/大端序 slot 布局及必要处）：明确规定 **8 字节栈参数/保存槽内 `float`（binary32）占低 32 位即第 4..7 字节（右对齐），第 0..3 字节为填充且不作规定**；与 RF 寄存器低 32 位经大端 `stm.o` 落到 bytes 4..7、以及 §3.3 的 N 字节值右对齐规则一致；明确同样适用于命名参数栈溢出、HFA 的 `float` 叶子栈槽、`va_arg` 栈溢出路径（C 默认实参提升的 `float→double` 规则不变）。
2. 同步归一化合约 `sdd/contracts/contract-abi.md` 的相关投影（§4.2/§4.3/§6.4 等如有 `float` 栈槽表述）与 `sdd/spec/.manifests.toml`（DADAO-21 sha256）；核对是否有其它 spec 分册/数据需要同义同步，做最小同步。
3. 版本号：用户未授权升版本号，**不得升 `sdd/spec`/`sdd/contracts` 版本号**；按变更记录惯例记事实。
4. 验证：`check-spec-drift`/`check-contract-spec-facts`/`check-spec-refs`/`check-contract-relocs`/`check-spec-numbering`/`check-spec-changelog`/`check-spec-purity`/`check-manifests-guard`/`check-knowledge-refs`/`check-dirs`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+至少 1 路文档断言/一致性注入红→`cp`+md5 还原→回绿、主工作树拒绝 rc=2、变更集=未提交∪`$BASE..HEAD` 仅声明文件。

## 验收标准

1. `DADAO-21` 明确规定栈上 `float` 在 8 字节 slot 右对齐 bytes 4..7、bytes 0..3 填充未规定，覆盖命名栈参数/HFA 栈叶/va_arg 栈路径；contract-abi 投影同步；版本号未升。
2. 不修改 LLVM/QEMU/gem5/RTL/内核/musl 实现代码（实现修复由 `m24-llvm-005` 等后续任务完成）；不改其它语义/测试判据。
3. 相关门控 rc=0；证据脚本可失败可回绿；主工作树拒绝 rc=2；完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 允许改：`sdd/spec/DADAO-21-ABI-应用程序二进制接口.md`、`sdd/contracts/contract-abi.md`、`sdd/spec/.manifests.toml`、必要同义文档/任务书；不改实现/RTL/组件补丁/测试判据；不改版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 文档遵循 `AGENTS.md` §9；不写运行期/宿主路径。

## 完成区

（待填写）

## 审阅记录

（待填写）
