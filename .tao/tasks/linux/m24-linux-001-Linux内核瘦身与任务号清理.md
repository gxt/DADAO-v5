# m24-linux-001: Linux 内核瘦身与任务号清理（kernel/）

**模块**：linux
**项目里程碑**：M24
**依赖**：`m24-infra-001`
**可并行分片**：否
**预估**：3–5 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

`kernel/linux/patches/**` 任务号约 72 处，`kernel/tests/` 128 处，`kernel/tools/` 38 处；补丁与脚本里均有解释性注释。补丁禁手改，须私有树重导出。

## 目标 / 范围

1. `kernel/linux/patches/**`：`private_source.sh linux m24-linux-001` → 源码内清任务号 + 按判据瘦身注释 → `make_patch` 重导出。
2. `kernel/tests/**`、`kernel/tools/**`：仓内文件直接清任务号 + 瘦身注释；不改测试判据/探针协议。
3. 不改内核行为、配置项、驱动接口、启动 ABI、`arch/dadao` 语义。
4. 补丁改动后：`check-patch-tree` 0 problem；`make linux-defconfig` → 重建 vmlinux；跑既有内核冒烟（如 minifs 启动/`check-linux-*` 最小目标）。

## 验收标准

1. `python3 tools/infra/check_task_number_refs.py --check kernel/` rc=0；前后计数。
2. `make check-patch-tree` linux 段 0 problem；`series` 与补丁一致。
3. `make linux-defconfig` + `make linux-vmlinux` rc=0；vmlinux 产物 mtime 新于本次改动（防假重建）。
4. 冒烟：本仓既有内核最小启动/测试目标 rc=0，结果与改动前一致（记录命令与计数）。
5. 语义零变化：`git diff` 仅注释/任务号与本任务书；`git diff -U0` 无 `case/if/for/return/static` 等代码行变化（或逐条说明）。
6. 可达 FAIL：私有树临时改注释为代码改动 ⇒ 构建/冒烟红；`cp`+md5 还原后回绿。证据脚本正例/反例、主工作树 rc=2。
7. 完成区 ≤30 行、无运行期路径。

## 约束

- 只改 `kernel/**` 与本任务书；不碰 `toolchain/ sim/ components/ userland/ firmware/ tools/ tests/`、spec/契约。
- 共享源树只读；补丁必须 `make_patch` 导出；不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
