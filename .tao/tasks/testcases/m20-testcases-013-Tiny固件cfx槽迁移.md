# m20-testcases-013: Tiny 固件 cfx 槽迁移（hmon 入口/出口现场 cg4/cg5）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-spec-002`（已合入：`spec/DADAO-12` §3.5–§3.6、`.tao/contracts/contract-cfx-aliases.md` §2.1 新口径）、`m20-idl-001`（IDL cfx 语义迁移，待验收；`check-idl` 新模型由它提供）
**可并行分片**：否（单一固件源文件 + 单构建路径，改动面 ≤1 源文件）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

## 背景

`m20-idl-001` 复核中发现 `make check-idl` 现为 265/274，根因是共享 Tiny hmon 固件 `tests/ee-tiny/cfx_hmon_tiny.S` 仍按旧口径访问 cfx 现场槽位。新模型（`m20-spec-002` 已决口径，`DADAO-12` §3.5–§3.6）下：入口记录与原因字段在 **cg4**（`rc0`–`rc5`，`rc6+` 保留），出口意图在 **cg5**（`rc0`–`rc3`，`rc4+` 保留）；任何保留位访问 ⇒ `CFXREG`。旧固件读 `cg5 rc4/rc2/rc5`、写 `cg5 rc10` 全部命中保留位 ⇒ 处理器反复陷入 `CFXREG` 死循环。idl-001 实测：新模型 + 私建新口径 bootrom ⇒ 265 绿。此固件不在 `m20-testcases-006` 范围内（006 只列 `tests/inst/11-cfx`、`tests/arch`），故需单独一件，且是 W2（qemu/gem5/chipyard）验证的前置。

## 范围

- `tests/ee-tiny/cfx_hmon_tiny.S`（主）：4 处 cfx 槽访问改新口径（见下表）；
- 同目录其它固件（`cfx_power_tiny.S` 等）经 grep 确认无同类旧槽访问 ⇒ **仅此一件**；
- 若固件改动影响 BootROM 二进制/哈希，按官方构建路径 `make build-bootrom` 重生成（需先 `install-host`）；
- 不改 `tests/inst/**`、`tests/arch/**`、`spec/`、契约、引擎、`Makefile`。

**旧→新映射（`cfx_hmon_tiny.S` 行号 70/72/74/77）**：

| 语义 | 旧口径 | 新口径 | 别名 |
| --- | --- | --- | --- |
| cause id | `cfx2rd cfx_hmon, cg5, rc4` | `cfx2rd cfx_hmon, cg4, rc4` | `cfx_hmon_excp_cause_id` |
| prev ip | `cfx2rd cfx_hmon, cg5, rc2` | `cfx2rd cfx_hmon, cg4, rc2` | `cfx_hmon_excp_cause_ip` |
| cause info | `cfx2rd cfx_hmon, cg5, rc5` | `cfx2rd cfx_hmon, cg4, rc5` | `cfx_hmon_excp_cause_info` |
| escape ip | `cfx2rc cfx_hmon, cg5, rc10` | `cfx2rc cfx_hmon, cg5, rc2` | `cfx_hmon_excp_escape_ip` |

## 验收

1. `tests/ee-tiny/**` 内旧槽（`cg5 rc4`/`rc5`/`rc10`、`cg5 rc8`–`rc11`）grep = 0；新口径 4 槽 grep = 上表 4 行，无一残留旧 `cg5 rc4/rc2/rc5/rc10`。
2. `make build-bootrom` rc=0（真实退出码，非 `tee` 吞码）；bootrom 二进制/hex 随改动重生成，哈希与改动前不同。
3. 用新 IDL 模型跑此前因 CFXREG 死循环失败的镜像集（engineer 现场盘点具体数量，写入完成区）⇒ 转绿；`make check-idl` 失败集只剩已知红（8 个 `stm.*` + `tests/inst/11-cfx` 旧向量，后者归 `m20-testcases-006`）。
4. 证据脚本落运行期证据目录内 `run.sh`，含「注入旧槽（如 `cg4 rc4` 改回 `cg5 rc4`）⇒ FAIL → `cp`+md5 还原 → 回绿」至少 1 路可达 FAIL。
5. 不改 `spec/`、契约、引擎、`Makefile`（除非 BootROM 构建路径必须，须最小改动并说明）。

## 约束

独立 worktree（分支 = `m20-testcases-013`）；不提交 git；术语 bank = 寄存器组；BootROM 生成物用官方脚本 `build_tiny_bootrom.py` 重生成，禁手改二进制/hex。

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
