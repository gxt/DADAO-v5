# toolchain/ — 工具链（LLVM/musl/picolibc）的补丁树、测试与脚本

本目录是**工具链层**的归属根：编译器（LLVM）、两个 C 库（musl、picolibc）的组件补丁树，
以及它们的单元测试、外部套件配置与专用脚本。上游源码不进本目录——一律由
`一级 .manifests.toml 的 [[component]] 段` 锁定的 checkout 提供（`.work/source/<name>`）。

`ADR-0071` D2/D3 把镜像层（busybox/Buildroot）划给 `userland/`；本目录（`m23-toolchain-001`）
把工具链层从 `components/`、`tests/`、`tools/` 三处收拢到一处。`components/` 此后只保留
chipyard/gem5/qemu/linux/ltp 这类**平台与系统**组件。

## 目录职责

| 目录 | 职责 |
| --- | --- |
| `llvm-project/` | LLVM 的树形补丁集（`patches/**` + `series`）+ README/changelog；后端 = `llvm/lib/Target/DADAO/**` |
| `musl/` | musl 的 DADAO 移植补丁集 + README/changelog（静态最小集 P1；`ldso` 同源） |
| `picolibc/` | picolibc 的裸机移植补丁集 + README/changelog（Tiny 布局、semihost stub） |
| `toolchain/tests/unit/llvm/` | LLVM 自身用例：`lit/{MC,CodeGen,tools}`、`codegen/`、`e2e/lit/`、`ir-lli/`（`check-lit`/`test-codegen`/`test-elf` 的资产） |
| `toolchain/tests/unit/picolibc/` | picolibc 上游自测入口（只在 picolibc 构建下跑） |
| `toolchain/tests/tset/libc-test/` | libc-test 套件的**补丁集**（`patches/**` + `series`）与说明；语料本体在 `.work/source/libc-test` |
| `toolchain/tests/tset/llvm-ts/` | llvm-test-suite 的补丁集、glue 与 `refs/` 索引；语料本体在 `.work/source/llvm-test-suite` |
| `toolchain/tools/llvm/` | 后端相关机械工具（`gen_isa_coverage.py`、`validate_instrinfo.py`、`gen_cfx_alias_table.py`、`check-width-sizes.py` 等）与覆盖矩阵 `llvm-isa-backend-matrix.{tsv,md}` |
| `toolchain/tools/infra/` | 工具链专用构建/新鲜度脚本：`build_musl.py`、`build_picolibc.py`、`check_musl_freshness.py`、`test_picolibc_smoke.py`（共用 `tools/infra/` 的 `paths.py`/`toolchain_id.py`） |

## 与 `一级 .manifests.toml` 的关系

- **补丁树位置**（`patch_dir`/`patch_series`）在本目录，**上游身份**（`repository`/`commit`/
  `shallow_ref`）只归 `一级 .manifests.toml 的 [[component]] 段`：`llvm-project`、`musl`、`picolibc`、
  `libc-test` 四条条目的补丁路径指向本目录。
- `components/.manifests.toml` 的 `subdirs` **不再**列出 llvm-project/musl/picolibc——
  本目录不受该清单约束（项目清单面仍只有 `spec/`、`.tao/`、`components/` 等已登记目录）。
- 组织/生成/应用/校验仍走同一套：`docs/Process-01`、`apply_series.py`、`make_patch.py`、
  `check_patch_tree.py`。补丁只由这些脚本**按 manifest 的路径**读写，脚本本身不认目录名。

## 构建入口（L1 可用；长构建另见 `docs/Process-07`）

| 目标 | 作用 |
| --- | --- |
| `make fetch apply-series` | 取上游 checkout 并按 manifest 应用三条组件补丁集（含 libc-test） |
| `make build-mc` / `build-lld` / `build-builtins` | LLVM 后端/链接器/builtins 构建 |
| `make build-musl` / `build-musl-shared` | musl 静态 `libc.a`+`crt1.o` / `libc.so` + `libc_pic.a` |
| `make build-picolibc` | picolibc 交叉构建并装入 picolibc sysroot |
| `make check-lit` / `test-codegen` / `test-elf` | `toolchain/tests/unit/llvm/` 下的 lit MC/CodeGen/E2E、执行向量与 ELF 向量 |
| `make check-musl-freshness` / `test-picolibc-smoke` | 构建产物新鲜度（sha256 戳记）/ picolibc 端到端冒烟 |
| `make check-instrinfo` / `check-isa-coverage` / `check-cfx-alias-table` | `toolchain/tools/llvm/` 的补丁↔契约一致性门控 |

## 规则

1. **补丁树只有一份**：组件源码的改动一律落本目录的 `patches/**`+`series`，由
   `apply_series` 施加；不得在 `.work/source/**` 手改后不回写。
2. **不存上游源码**：本目录只有补丁、测试资产与脚本；`series` 的条目路径是**上游**相对路径
   （如 `llvm/tools/llvm-mc/...`），不是本仓路径。
3. **测试资产随套件走**：`toolchain/tests/` 下的资产自指必须写**仓库根相对**全路径
   （`toolchain/tests/unit/llvm/...`），门控脚本按仓库根相对路径派生。
4. **脚本的仓库根**：本目录下的脚本用 `Path(__file__).resolve().parents[3]` 取仓库根（多一层
   `toolchain/`）；导入仓库公共模块写 `from tools.infra import paths`（`tools/` 仍是唯一实现）。
5. **目录迁入不改判据**：`m23-toolchain-001` 是纯迁移——补丁内容、测试判据、脚本逻辑除
   路径/导入外逐字节不变。
