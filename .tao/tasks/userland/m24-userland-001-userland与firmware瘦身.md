# m24-userland-001: userland 与 firmware 瘦身、任务号清理

**模块**：userland
**项目里程碑**：M24
**依赖**：`m24-infra-001`
**可并行分片**：否
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

`userland/` 任务号约 99 处（含 Buildroot external、busybox 补丁、镜像配方），`firmware/` 约 31 处（BootROM/hmon 源与构建脚本）。补丁（buildroot/busybox）禁手改，须私有树重导出；firmware 为仓内源码直接改。

## 目标 / 范围

1. `userland/**`：脚本/配方/文档清任务号 + 按判据瘦身注释；`userland/buildroot/patches`、`userland/busybox/patches` 走 `private_source.sh <comp> m24-userland-001` + `make_patch` 重导出。
2. `firmware/**`：清任务号 + 瘦身注释；不改 BootROM 布局、地址、权限、启动 ABI。
3. 不改包清单、镜像配方语义、`defconfig`、SD 布局。
4. 补丁改动后：`check-patch-tree` 0 problem；重建受影响组件/镜像；跑最小冒烟（minifs 启动或既有 userland 检查目标）。

## 验收标准

1. `python3 tools/infra/check_task_number_refs.py --check userland/ firmware/` rc=0；前后计数。
2. `make check-patch-tree` buildroot/busybox 段 0 problem；`series` 与补丁一致。
3. 重建：受影响镜像/固件构建目标 rc=0；`firmware` 构建产物与改动前一致（布局/大小在既有约束内）。
4. 冒烟：既有 minifs/userland 最小目标 rc=0，PASS 数与改动前一致。
5. 语义零变化：`git diff` 仅注释/任务号与本任务书；`git diff -U0` 无配方/地址/权限行变化（或逐条说明）。
6. 可达 FAIL：临时改错 1 处期望/地址 ⇒ 冒烟红；`cp`+md5 还原后回绿。证据脚本正例/反例、主工作树 rc=2。
7. 完成区 ≤30 行、无运行期路径。

## 约束

- 只改 `userland/**`、`firmware/**` 与本任务书；不碰 `toolchain/ sim/ kernel/ components/ tools/ tests/ docs/`、spec/契约。
- 共享源树只读；补丁必须 `make_patch` 导出；不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
