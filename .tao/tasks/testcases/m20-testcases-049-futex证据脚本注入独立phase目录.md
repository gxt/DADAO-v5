# m20-testcases-049: futex 证据脚本注入阶段独立 phase 目录（ISS-m20-161）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无（只改 `.opencode/agents/` 规则 + 示例脚本，不触碰 `components/**`/`tests/**` 生产代码）
**可并行分片**：否（单点规则 + 一份示例；独立 worktree 即可）
**预估**：0.5–1 h
**档位**：小改（复核 ≤20 min；规则两句 + 可达 FAIL 演示）
**状态**：待开始
**执行环境**：本地（规则改动 + 最小示例脚本，无需引擎/构建）

## 背景（ISS-m20-161，P3）

`m20-testcases-035` 的证据脚本 `run.sh`（futex EFAULT 探针）注入阶段（`--inject`）**复用**默认段的 `runN` tag/目录，把默认段 driver 日志覆盖。复核实测：默认段 `ISS-m20-004 runtime` 红一次（run2 `driver rc=1`），随后同 tag 的注入阶段把现场覆盖，只剩注入后的 20/20 日志——默认段失败**无从定位**。这是证据脚本结构的通病，不是单一脚本的一次性疏漏：规则层没有「注入阶段必须独立 phase 目录」的约束。

## 范围

1. `.opencode/agents/engineer.md`「证据脚本与还原纪律」的「一键证据脚本」条（现 L91）追加一条：**注入阶段（`--inject`/自检反例）必须用独立 phase 目录或 tag（如 `<默认段>/runN` 与 `<注入段>-inj/runN`，或 `futex/runN` 与 `futex-inj/runN`），不得复用默认段 tag/目录**；目的写清：保证默认段失败现场（driver 日志/断言行/退出码）在注入阶段跑完后仍可定位。措辞与 L93「仓库根按 cwd 推、遇主工作树拒绝」同级、一行式。
2. `.opencode/agents/reviewer.md`「证据脚本审核与独立注入」段（现 L96 起）同步一条：审核时核「注入阶段是否复用默认段 tag/目录」，复用即 Needs Revision（要求分 phase 目录）。
3. 可达 FAIL 演示（本任务自己的证据 `run.sh`，运行期证据目录内固定名）：构造一个最小两阶段示例——默认段故意写一个失败现场（红）→ 注入阶段跑——断言**默认段的失败现场在注入阶段跑完后仍存在且可定位**（新行为：分目录 ⇒ 现场保留 ⇒ PASS）；反向注入（把注入阶段目录改回与默认段同 tag ⇒ 现场被覆盖）⇒ 现场缺失 ⇒ FAIL；`cp`+md5 还原 ⇒ 回绿。

## 验收

1. `grep -n '注入阶段' .opencode/agents/engineer.md .opencode/agents/reviewer.md` 命中新增两句；措辞与既有条目风格一致（一行式、给出反例形态 `futex-inj/runN`）。
2. 证据 `run.sh` 含「默认段失败现场在注入阶段后仍可定位」断言，且该断言**有可达 FAIL**：把注入目录改回复用默认段 tag ⇒ 现场缺失、判 FAIL（贴真实 rc）；`cp`+md5 还原 ⇒ 现场可定位、回绿。
3. 不改任何生产代码 / `spec/` / 契约 / `components/**`；`git status -uall` 只含 `.opencode/agents/{engineer,reviewer}.md` + 本任务书。

## 约束

独立 worktree（分支 `m20-testcases-049`）；只改 `.opencode/agents/engineer.md`、`.opencode/agents/reviewer.md` + 本任务书；不提交 git；还原一律 `cp`+md5；证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、无运行期路径；新 issue 号段 `ISS-m20-522`–`529`（派单口径）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
