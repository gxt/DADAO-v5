# m20-infra-048: sync_node_repo 在脏节点上直接失败（pipefail + SIGPIPE）

**模块**：infra
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（单文件 `tools/infra/sync_node_repo.sh`）
**预估**：15 min
**档位**：小改（单点语义，复核 ≤20 min）
**状态**：已验证
**执行环境**：本地 + 节点

## 背景

**现象（2026-12-06 20:15 实测）**：`tools/infra/sync_node_repo.sh` 对 7 台节点同步，**只有 zzx202 成功**，其余 6 台全部 `[fail] <host>` 且无任何错误信息，节点 HEAD 停在旧提交。

**根因**：远端脚本 `set -euo pipefail`，脏节点分支里

```
git status --porcelain -uall | head -10 | sed 's/^/    /'
```

`head -10` 读够 10 行即关闭管道 ⇒ `git status` 收到 SIGPIPE（141）⇒ `pipefail` 让整条流水线返回非零 ⇒ `set -e` 在**打印完警告后立刻退出**，后面的 `git fetch`/`reset --hard`/`clean -fd` 全部没执行。zzx202 恰好干净（`dirty=0`）不走该分支，所以是唯一成功的节点。

**已核实**：手工在 ics180 复现原流程（fetch/reset/clean）本身正常；用 `bash -x` 跑远端块，trace 正好停在脏清单打印之后、`git fetch` 之前。

## 范围

1. 给该流水线加 `|| true`（并在注释里写明 pipefail + SIGPIPE 的成因）；
2. 不改同步语义（仍为 bundle + fetch + reset --hard + clean -fd，节点不承担仓库修改）。

## 验收

1. 脏节点（脏项 >10）同步成功：`ics170` 同步前 6630 项脏 → 同步后 `head=701ccf06ac dirty=0`；
2. 全节点同步 PASS：7 台全部 `head` 与主控机一致且工作树干净；
3. `bash -n` 语法检查通过；
4. 同步后节点带上 master 内容：`grep -c '__CHECK_RD   5' tests/inst/11-cfx/cfxtrap_deny_cfxperm.S` = 1、`expected.tsv` 该用例 5 行。

## 完成区

**结论**：单行修复（`|| true` + 成因注释），已实测通过。

**验证（本机重跑）**

- `bash -n tools/infra/sync_node_repo.sh` ⇒ 语法 OK；
- `sync_node_repo.sh ics170`（6630 项脏）⇒ `head=701ccf06ac dirty=0`、`sync-node-repo: PASS`；
- `sync_node_repo.sh server207,server208,ics150,ics160,ics170,ics180,zzx202` ⇒ `sync-node-repo: PASS`（7 台全部 `701ccf06ac`、`dirty=0`）；
- 节点核验：`ics150`/`server207`/`zzx202` 均 `HEAD=701ccf06ac`、`__CHECK_RD 5` 计数 = 1、`expected.tsv` 本用例 5 行。

**影响**：修复前一旦节点有未跟踪产物（跑过测试后必然如此），仓库同步就静默失败，节点会一直跑旧代码；这正是「前置绿但节点跑旧码」的成因之一。

## 审阅记录

#### 第 1 轮 主会话自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| pipefail + SIGPIPE 使脏节点同步静默失败 | ✅已修 | 流水线加 `|| true` + 注释 | ics170 脏 6630 项同步 PASS |
| 修复后是否影响干净节点路径 | ✅无影响 | 干净节点不走该分支 | zzx202 仍 PASS |
