# m19-spec-007: semihosting 限定 `trap cfx_hmon` + 交付机制（仿真短路 / FPGA 经 hmon）

**模块**：spec
**项目里程碑**：M19
**依赖**：`m19-spec-005`（tohost 协议）
**可并行分片**：否
**预估**：2–4 h
**档位**：中改
**状态**：待验收

## 背景（用户 2026-12-04 裁定）

原来 spec 规定 semihosting 判定「只看 `immu18`、与 cfxha 无关」，导致：
- 源码里普遍写 `trap cfx0, 0x3FFxx`（77 个文件）；
- FPGA 上无法实现（短路后的宿主应答者是 C++ DPI，综合不了）。

用户裁定 **方案 A**：**semihosting 的 trap 统一规定为 `trap cfx_hmon`**（cfxha=3）；并明确**交付机制两形态**：
- **仿真**：保持现状（译码短路 → 宿主应答者/DPI），行为不变；
- **FPGA**：**正常执行 trap**（进 hmon 向量），由 **`cfx_hmon` 检查 `immu18[17:8]`**：`== 0x3FF` ⇒ 用 `tohost` 与宿主通信；否则按正常 trap 流程处理。

## 目标

1. 改 `spec/Kaiwu-测试机运行环境.md` §5.1/§4.3：
   - semihosting 判定收紧为 **`cfxha == 3`（hmon）且 `immu18[17:8] == 0x3FF`**；`trap` 到其它 cfxha 且落在该窗口 ⇒ **不再是 semihosting**（按一般 trap 规则：Tiny 上为未实现 cfx ⇒ ILLI）。
   - 新增「交付机制」段：两种实现形态（短路/监视器转发），并规定 **FPGA 形态下 hmon 的职责**：读 `immu18[17:8]`、服务号取 `rd16`、参数指针取 `rb16`、结果写 `rd8`、`escape` 回 `trap+4`。
   - 说明与 `tohost/fromhost`（§6.4）的关系：hmon 转发沿用同一命令字/参数块协议。
2. 同步 `contracts/`（若有 semihosting 调用约定条目）与 `docs/`/`spec` 交叉引用；`spec/.manifests.toml` 哈希。
3. **不升版本号**（用户未认可）；**不改实现**。

## 验收（逐条贴真实 rc）

1. spec 中可 grep 到「cfx_hmon」「0x3FF」「交付机制」「hmon 转发四步」；旧表述「与 cfxha 无关」已删除或在「历史」语境。
2. `check-spec-refs`/`numbering`/`changelog`/`purity`/`codeblocks`、`check-contracts-*`、`check-knowledge-refs`、`check-manifests-guard` rc=0。
3. **可达 FAIL**：把判定改回「与 cfxha 无关」⇒ 断言红；还原回绿。
4. 不改 RTL/工具/测试源码；不升版本号；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**。

## 完成区

**测试结果**：证据脚本 PASS——内容断言 20 项全绿、10 个门控 rc=0、注入段断言 rc=1、cp+md5 还原后 rc=0。
**修改文件**：`spec/Kaiwu-测试机运行环境.md`、`spec/.manifests.toml`、`.tao/contracts/contract-semihosting.md`、`.tao/contracts/contract-see.md`、`docs/DDLN/D-运行平台/DD-D002-运行平台--测试机运行环境.md`、`docs/execution-environment-tiers.md`。
**验收结果**：
- `check-spec-refs`/`numbering`/`changelog`/`purity`/`codeblocks`、`check-contracts-dir`/`pending`、`check-knowledge-refs`/`manifests-guard`/`contract-spec-facts` 全部 rc=0（证据脚本内 10/10 PASS）。
- 可达 FAIL：§5.1 判定改回「与 `cfxha` 无关」⇒ 断言 rc=1（`cfxha == 3` missing、裸旧表述 1 处）；`cp`+md5 还原（md5 一致、变更集不变）⇒ 回绿。
- 证据脚本在主工作树运行 rc=2 且不写产物。
**新发现/坑**：新建 worktree 未带 `.work`/`.dadao` 软链，直接跑 make 会在任务树生成真实 `.dadao/gate.lock`；已按既有任务改成主工作树软链。`components/{gem5,chipyard}/README.md` 仍描述当前实现的「任意 cfxha 短路」，属实现现状，按「不改实现」未动，由 `m19-testcases-014`/`m19-chipyard-024` 收口。
**遗留问题**：无（77 处调用点迁移、RTL 开关与 hmon 转发分别由 `m19-testcases-014`/`m19-chipyard-024` 承担）。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-04）

- 逐行核对 spec §4.1/§4.3/§5/§5.1/§5.4/§6.4：判定在 §4.1 与 §5.1 一致，§4.3 表同步；「其它 cfxha 落在窗口内」三处均按一般 trap 处理；FPGA 转发四步与 §6.4 命令字/参数块一致。
- 合同 §1/§4/附录 A/附录 B 与 spec 同步；旧表述只出现在带「历史/旧口径」标记的行（证据脚本断言）。
- 证据脚本：失败即非零退出、注入用独立 `inj` phase 目录、`cp`+md5 还原、主工作树 rc=2。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 合同附录 A §4 仍写「无 escape」 | ✅已修 | 改为两形态返回 | 默认段断言 + `check-spec-refs` |
| 新 worktree 缺 `.work`/`.dadao` 软链 | ✅已修 | 建指向主工作树的软链 | `stat` 显示两个 symlink；主树 rc=2 |

### 第 1 轮 reviewer 验收（2026-12-04）

**重跑记录**（均为 reviewer 亲跑，仓库根执行）：
- 证据脚本「运行期证据目录内的 `run.sh`」：首跑 rc=0（20 项内容断言 + 10 门控全绿、脚本注入段红后回绿、RESULT: PASS）。
- 独立重跑 10 门控（不经证据脚本）：`check-spec-refs`/`numbering`/`changelog`/`purity`/`codeblocks`、`check-contracts-dir`/`pending`、`check-knowledge-refs`、`check-manifests-guard`、`check-contract-spec-facts` 全部 rc=0。
- 独立注入（`cp` 备份 md5 `ab6e947971cf64ed7f9ea9ba1d78d43a`，把 §5.1 判定改回「与 cfxha 无关」）后重跑同一脚本 rc=1：`spec §5.1 has cfxha == 3 actual=missing`、`old phrase only in history actual=1`、`manifest sha256` 不符、`check-manifests-guard rc=2`；`cp` 还原 md5 一致、`git status` 干净、重跑回绿 rc=0。
- 主工作树执行该脚本 rc=2（拒绝运行、未写产物）；`sha256sum` 实测 `729a04ee…8af47d` 与 `spec/.manifests.toml` 记录逐字一致。
- 工程师完成区数字与我的重跑逐项一致，无编造。

**约束核验**：
- 判定收紧：spec §1/§4.1/§4.3/§5/§5.1 与 contracts §1 均为 `cfxha == 3` **且** `immu18[17:8] == 0x3FF` 双条件；其它 cfxha 落窗口 ⇒ 一般 trap（Tiny 未实现 ⇒ ILLI、Vast 进该 cfx 向量）各处一致；旧「与 cfxha 无关」仅存「历史对照（已废止）」与变更记录（断言 0 裸露）。
- 交付机制两形态齐全；hmon 转发四步自洽：① `immu18 = info & 0x3FFFF` 与编码吻合（`ciii` 格式 immu18 = 指令字 [17:0]，cfxha 在 [23:18]；CFXTRAP info = 指令编码，DADAO-12 §4.1）；② `rd16`/`rb16` 同 §5.2；③ 命令字/参数块（word0=服务号、word1–7 入参、`tohost` device=0xFF/cmd=0、轮询 `fromhost`、返回值写 word0）与 §6.4 逐项一致；④ `rd8` + `escape_ip = cause_ip + 4` 回 `trap + 4`，与 §4.2/§5.4 一致。
- 版本未升：spec 仍 0.4.11、两合同仍 0.8.4；diff 无版本行改动。
- 范围：`git diff master...HEAD` 仅 7 文件（spec 2、contracts 2、docs 2、任务书 1），无 RTL/工具/测试源码；与完成区「修改文件」对账差 1 = 任务书自身。
- docs 两处仅同步判定口径指针，未引入新语义；注入阶段用独立输出目录，与默认段分离。

**判决：Accepted**
