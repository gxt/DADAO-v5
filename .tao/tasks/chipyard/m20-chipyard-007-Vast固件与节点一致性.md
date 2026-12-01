# m20-chipyard-007: Vast 固件与节点一致性（ROM 80B 漂移 + testchipip 子模块）

**模块**：chipyard
**项目里程碑**：M20
**依赖**：无（本册为 `m20-chipyard-008`（power 超时判定）的前置）
**可并行分片**：否（chipyard 组件单写者）
**预估**：2–3 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地（回灌 hex + 重建两个 sim；节点子模块镜像同步）

## 背景

chipyard Vast 仿真器内嵌 ROM 与 canonical bootrom 在有效窗口内差 80 B（影响 power/hmon 载体启动），且节点 testchipip 子模块缺补丁集记录的 commit，导致私有树 tree 差 1 个 gitlink。两者都是 Vast 固件/节点一致性阻断项。

## 范围（逐个失败例）

1. `ISS-m20-200`：chipyard Vast 仿真器内嵌 ROM 与 canonical `bootrom_vast.bin` 在有效窗口 `[0,0xE048)` 内差 80 B（hmon/smon ELF 元数据；两 ELF PT_LOAD 段逐字节相同 ⇒ 行为等价、字节不等）；窗口外 7105 B 为 firtool 稀疏填充、硬件不读、重建不消失，不处理。现码证据：`components/chipyard/patches/**` 内 hex 与 canonical 比对；`m20-infra-016` 的 TLROM 守卫已按有效窗口比较。
2. `ISS-m20-201`：节点 `.cache/submodules/generators__testchipip.git` 缺补丁集记录的 `ca4f585`（主控镜像也缺），`private_source.sh` 只能 checkout 旧提交 ⇒ 私有树 tree 差该 1 个 gitlink（其余 632 项相同）。现码证据：`tools/infra/sync_cache.py` 未把该子模块镜像补到 `ca4f585`。

## 验收

1. `ISS-m20-200`：把有效窗口 `[0,0xE048)` 内 80 B 漂移回灌到 `components/chipyard/patches/**` hex，重建两个 sim；重建后内嵌 ROM 与 canonical 在有效窗口内逐字节一致（贴真实比对 rc），窗口外只打统计、不处理。
2. `ISS-m20-201`：`sync_cache.py` 把 `generators__testchipip.git` 镜像补到 `ca4f585`；私有树 tree 与补丁集记录逐项一致（0 差 gitlink）。
3. 注入：回灌前旧 hex（或镜像退回旧 commit）⇒ 窗口内漂移/差 gitlink 复现；还原 ⇒ 回绿（贴真实 rc）。
4. 范围对账：改动仅限 `components/chipyard/patches/**`（hex）与 `tools/infra/sync_cache.py` 与本任务书；合入时按 Process-01 重放 chipyard 源树并重建。

## 约束

独立 worktree（分支 `m20-chipyard-007`）；不提交 git；不改 `spec/`/契约；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`；新 issue 用预留号段 `ISS-m20-113`–`119`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
