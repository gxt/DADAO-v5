# m24-qemu-001: QEMU 瘦身与任务号清理（sim/qemu + sim/tools/qemu）

**模块**：qemu
**项目里程碑**：M24
**依赖**：`m24-infra-001`
**可并行分片**：否
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

`sim/qemu/patches/**` 任务号约 288 处，`sim/tools/qemu/` 约 32 处；补丁内含较多「为什么这样改合理」的注释。补丁禁手改，须私有树重导出。

## 目标 / 范围

1. `sim/qemu/patches/**`：`private_source.sh qemu m24-qemu-001` → 源码内清任务号 + 按判据瘦身注释 → `make_patch` 重导出。
2. `sim/tools/qemu/**`：仓内脚本直接清任务号 + 瘦身注释。
3. 不改 QEMU 行为、机器类型、寄存器/异常/内存语义、探针输出。
4. 补丁改动后：`check-patch-tree` 0 problem；主会话合并后 `replay_source.sh qemu`；重建 QEMU + `install-host`；跑最小冒烟。

## 验收标准

1. `python3 tools/infra/check_task_number_refs.py --check sim/qemu/ sim/tools/qemu/` rc=0；前后计数。
2. `make check-patch-tree` qemu 段 0 problem；`series` 与补丁一致。
3. `make build-qemu` rc=0 + `make install-host` rc=0；`qemu-system-dadao -M help` 仍只有 `kaiwu-tiny`/`kaiwu-vast`。
4. 冒烟：本仓既有 QEMU 侧目标（如 `make check-inst-asm` 的单平台段或 `check-qemu-forms`）rc=0，PASS 数与改动前一致。
5. 语义零变化：`git diff` 仅注释/任务号与本任务书；抽查补丁 hunk 行数自洽。
6. 可达 FAIL：私有树临时改注释为代码改动 ⇒ 构建/冒烟红；`cp`+md5 还原后回绿。证据脚本正例/反例、主工作树 rc=2。
7. 完成区 ≤30 行、无运行期路径。

## 约束

- 只改 `sim/qemu/**`、`sim/tools/qemu/**` 与本任务书；不碰 gem5、其它组件、`tools/`、`tests/`、spec/契约。
- 共享源树只读；补丁必须 `make_patch` 导出；不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
