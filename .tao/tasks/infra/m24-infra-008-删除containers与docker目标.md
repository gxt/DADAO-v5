# m24-infra-008: 删除 containers/ 与开发容器目标

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否
**预估**：30 min
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-12：`containers` 目录可以删除。现目录只有 `containers/.gitkeep` 与 `containers/dev/Dockerfile`，被 `Makefile` 的 `docker-image`/`docker-shell` 与 `docs/repository-layout.md` 引用；开发实际都在主控机 native 路径，容器定义已无入口。

## 目标 / 范围

1. 删除 `containers/` 整个目录（含 `.gitkeep`、`dev/Dockerfile`）。
2. `Makefile`：删 `docker-image`、`docker-shell` 两个目标、`.PHONY` 条目、帮助文本、`DOCKER_TAG` 变量（确认无其它引用）。
3. `docs/repository-layout.md`：删 `containers/` 行；全仓非归档文档/脚本 grep `containers/`、`docker-image`、`docker-shell`、`DOCKER_TAG` 应为 0（`.tao/archive/**` 历史不改）。
4. `tools/infra/doctor.py` 原样保留（它只探测 docker 可用性，不依赖该目录）。
5. 不改 `.gitignore`、其它 Makefile 目标、CI/脚本。

## 验收标准

1. `git status` 显示 `containers/` 两个文件删除 + Makefile/docs 修改；无其它改动。
2. `make -n docker-image`、`make -n docker-shell` 均 `No rule to make target`（rc=2）。
3. 全仓（除 `.tao/archive/**`）grep `containers/|docker-image|docker-shell|DOCKER_TAG` = 0。
4. `make doctor` rc=0（docker 缺失时仍按 native 路径 PASS，行为不变）。
5. `make check` rc=0（`check-root-entries`/`check-dirs`/`check-manifests-guard` 绿）。
6. 证据脚本写「运行期证据目录内的 `run.sh`」：删除前后 grep/`make -n` 对比、主工作树 rc=2；完成区 ≤30 行、无运行期路径。

## 约束

- 只改 `containers/**`（删除）、`Makefile`、`docs/repository-layout.md`、本任务书。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
