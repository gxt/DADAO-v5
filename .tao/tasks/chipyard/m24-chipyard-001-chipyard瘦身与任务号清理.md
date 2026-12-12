# m24-chipyard-001: chipyard 瘦身与任务号清理（components/chipyard）

**模块**：chipyard
**项目里程碑**：M24
**依赖**：`m24-infra-001`；**阻塞：等 M21/M22 不再修改 chipyard 代码后再派**（用户 2026-12-12 裁定；当前 `m21-chipyard-043`、`m22-chipyard-004/005` 等仍在改 chipyard，避免补丁集/共享源树互相覆盖）
**可并行分片**：否（同一组件补丁集）
**预估**：6–10 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

`components/chipyard/patches/**` 任务号约 477 处（RTL、generator、decode、配置与测试 harness），部分注释是「为什么这样实现/与 wuming 一致」的论证。补丁禁手改，须私有树重导出。

## 目标 / 范围

1. `private_source.sh chipyard m24-chipyard-001` → 源码内清任务号 + 按判据瘦身注释 → `make_patch` 重导出。
2. 覆盖 `patches/**` 与 `series`；不改 RTL 逻辑、参数、配置类名、decode 表、内存映射、时序约束。
3. 补丁改动后：`check-patch-tree` 0 problem；主会话合并后 `replay_source.sh chipyard`；重建 WumingTiny/Vast（elaborate + Verilator 所需目标）；跑代表集冒烟（`tests/inst` 代表镜像或既有 chipyard 回归最小集）。

## 验收标准

1. `python3 tools/infra/check_task_number_refs.py --check components/chipyard/` rc=0；前后计数。
2. `make check-patch-tree` chipyard 段 0 problem；`series` 与补丁一一对应。
3. 重建：`make build-chipyard`（或本仓等价的 elaborate/Verilator 目标）rc=0；产物 mtime 新于改动。
4. 冒烟：代表集/最小回归 rc=0，PASS 数与改动前一致（记录命令与计数；慢例可抽代表集并说明）。
5. 语义零变化：`git diff` 仅注释/任务号与本任务书；`git diff -U0` 无 Scala/RTL 逻辑行变化（或逐条说明）。
6. 可达 FAIL：私有树临时改注释为代码改动 ⇒ 构建/冒烟红；`cp`+md5 还原后回绿。证据脚本正例/反例、主工作树 rc=2。
7. 完成区 ≤30 行、无运行期路径。

## 约束

- 只改 `components/chipyard/**` 与本任务书；不碰 `tools/`、`tests/`、其它组件、spec/契约。
- 共享源树只读；补丁必须 `make_patch` 导出；不 commit、不 push；临时目录按 `AGENTS.md` §8。
- RTL 改动只允许注释；任何逻辑变更立即停下返回主会话裁定。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
