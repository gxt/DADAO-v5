# M20 llvm-test-suite 在 qemu-system + DADAO Linux 的分层对齐报告

- **生成时间**：2026-12-01T11:50:18+0800（`tests/ee-system/render_llvm_ts_report.py` 从运行期 JSON 现场生成；时间戳取首个 JSON 的 `generated_at`，连续两次渲染逐行相同）
- **判定口径**：qemu-system 每例的 PASS/非 PASS 与同一次 qemu-user 基线逐例比较；判定用**同一 oracle**（逐通道字节、fpcmp 容差、上游 md5、exit-only），差异逐条查因并分类（内核语义 / 镜像环境 / 用例本身不适用）并附 console 证据。
- **不改语料**：枚举、编译/链接命令行、RUN_OPTIONS、期望值全部来自 `tests/ee-user/run_llvm_ts_user.py`（本件 import 其 `discover` / `prepare_cases`，不复制口径）；本件只增加执行后端。

## 数据来源

- 运行期 JSON（`static-default-{A,B}.json`、`static-night-{A,B}.json`、`dynamic-A.json`、注入 JSON）与 guest console 日志；本报告由渲染器从这些文件现场生成，不改写数值。
- **机器指纹**（组件 commit 前 12 位）：见下节；QEMU `-M kaiwu-vast`，1 GiB PA RAM、64 KiB BootROM。
- **复现**：`bash <运行期证据目录>/run.sh --all`（user 基线 → static default A/B → static night A/B → dynamic SingleSource → 两个注入 → 门控 → 本报告；构建 `JOBS=32`，default/night 各 2–3 个 shard 进程并行）。

## 运行指纹

- `qemu`: `bb8eee986cfa`
- `linux`: `82d6cf6779eb`
- `musl`: `b20fa45843cd`
- `llvm-project`: `0d8f058392e3`
- `llvm-test-suite`: `2919e55176a5`
- `busybox`: `3390627edcb8`

## 枚举（现场派生，非手写）

- 发现 **222** 例 = 执行 **214** + 结构排除 **8**（任务书的「214 例」是**执行集**；本报告的 222 是含 8 条结构排除的发现集）；其中 SingleSource/Benchmarks **101** 例（103 个 .c 中 2 个无 main），MultiSource/Benchmarks **104** 例、MultiSource/Applications **17** 例。
- 与 qemu-user 基线逐项对账：基线 214 / 现场 214；用例集相等 **True**；排除集相等 **True**；census 自检 **True**。

### 结构排除（语料/平台原因，非本件跑挂）

- `MultiSource/Applications/siod`：siod's slibu.c:733 selects ``namlen = r->d_namlen`` in its BSD branch (``#if defined(sun) || defined(sgi) || defined(linux)`` is false) -- ``linux``/``unix`` are GCC/clang *host* predefines that this bare-metal target does not have (clang -target dadao-unknown-elf -dM: no linux/unix/__linux__), so the branch cannot be selected without adding a macro upstream never sets; musl's struct dirent (arch/generic/bits/dirent.h:5) has no ``d_namlen`` field at all.  Corpus and headers are read-only, so the case is excluded with this reason instead of patched.

- `MultiSource/Benchmarks/MallocBench/gawk`：upstream never builds this program directory: MultiSource/Benchmarks/MallocBench/CMakeLists.txt:1-4 adds exactly ``espresso`` (:1), ``gs`` (:2) and ``cfrac`` (:4, guarded at :3-5); there is no ``add_subdirectory(gawk)``.  The unit's own CMakeLists.txt is therefore a dead corpus entry.  Its bundled regex.c also fails on any bracket pattern on this 64-bit target ('Regular expression too big' for ``^[a]+$``, reproduced with a host gcc build of the unmodified corpus), i.e. a corpus defect that upstream's build never exercised.  Excluded with the upstream CMake source as evidence; no stub or diagnostic relaxation is added.

- `MultiSource/Benchmarks/MallocBench/make`：upstream never builds this program directory: MultiSource/Benchmarks/MallocBench/CMakeLists.txt:1-4 adds exactly ``espresso`` (:1), ``gs`` (:2) and ``cfrac`` (:4, guarded at :3-5); there is no ``add_subdirectory(make)``.  The unit's own CMakeLists.txt is a dead corpus entry, and the corpus lacks the ``glob/glob.h`` that read.c:30 includes on non-glibc systems (the directory is not shipped) and uses glibc-only ``sys_siglist`` (job.c:136, enabled by the CMake ``-DHAVE_SIGLIST``).  Excluded with the upstream CMake source as evidence; no fake header/stub is added.

- `MultiSource/Benchmarks/MallocBench/p2c`：upstream never builds this program directory: MultiSource/Benchmarks/MallocBench/CMakeLists.txt:1-4 adds exactly ``espresso`` (:1), ``gs`` (:2) and ``cfrac`` (:4, guarded at :3-5); there is no ``add_subdirectory(p2c)``.  The unit's own CMakeLists.txt is a dead corpus entry, and the corpus ships no ``p2crc``: p2c's initrc() (trans.c:92-113) zeroes every 'C' name, so FORNAME is empty and maketempvar (decl.c:5338) loops generating names forever (host gdb stack and a 300 s timeout reproduce it).  Excluded with the upstream CMake source as evidence; no config file or code patch is invented.

- `MultiSource/Benchmarks/MiBench/office-ispell`：office-ispell's term.c:91 includes <sgtty.h>, the BSD terminal interface header (sgtty/gtty).  musl has no such header and the locked corpus does not ship one either (no sgtty.h under MultiSource/Benchmarks/MiBench/office-ispell), so this is a missing *platform API*, not a missing include path: no -I can supply it.  The case is excluded with this reason; no shim header is added (corpus is patchless, task book forbids a fake header).

- `MultiSource/Benchmarks/Prolangs-C/archie-client`：upstream guards the target itself: Prolangs-C/archie-client/CMakeLists.txt:4 calls ``check_function_exists(re_comp HAVE_RE_COMP)`` and :15 wraps both ``llvm_multisource(archie)`` and the ``target_include_directories()`` providing <copyright.h> in ``if(HAVE_RE_COMP)``.  musl provides no re_comp/re_exec (the BSD regex API; absent from its headers and libc), so upstream's own configuration never builds this target for this libc -- the link stops at ``undefined symbol: re_comp`` only because the driver enumerates the program directory directly.  The corpus' regex.c implements re_comp only under NOREGEX, which pmachine.h defines for legacy platforms only (u3b2/hpux/ISC/CUTCP/OS2/MSDOS), not Linux.  Excluded with this CMake evidence; no stub is invented.

- `MultiSource/Benchmarks/Prolangs-C/plot2fig`：upstream guards the target itself: Prolangs-C/plot2fig/CMakeLists.txt:2 calls ``check_function_exists(re_comp HAVE_RE_COMP)`` and :5 wraps ``llvm_multisource(plot2fig)`` in ``if(HAVE_RE_COMP)``.  musl has no re_comp/re_exec (BSD regex API), so upstream's own configuration does not build this target on this libc.  The driver's program-directory enumeration still counts it, which is why the link reported ``undefined symbol: re_comp``.  Excluded with this CMake evidence; no stub is invented.

- `SingleSource/Benchmarks/Misc/aarch64-init-cpu-features`：AArch64-only runtime-feature probe, and upstream only builds it for ARCH=AArch64: SingleSource/Benchmarks/Misc/CMakeLists.txt:37 selects the branch with ``if(ARCH STREQUAL "AArch64")`` and :45-51 appends the source only after ``check_symbol_exists(__init_cpu_features ...)`` succeeds (Darwin: :38-44 ``__init_cpu_features_resolver``); for ARCH=Dadao upstream's own configuration never adds it to the target.  The unit itself is unimplementable off AArch64: aarch64-init-cpu-features.c:3-5 declares ``extern struct { ... } __aarch64_cpu_features;`` and :7-11 defines RUNTIME_INIT as ``__init_cpu_features_resolver``/``__init_cpu_features``, so at :13/:17-25 it calls that AArch64 libc entry point and reads the AArch64 feature word.  Neither the symbol nor the struct exists for dadao-unknown-elf (no AArch64 libc; musl/dadao has no __init_cpu_features), which is the recorded link failure ``ld.lld: error: undefined symbol: RUNTIME_INIT`` -- a missing *platform ABI*, not a missing path or a compiler defect.  Excluded with this reason instead of patched (corpus is patchless); the upstream reference output is not a verdict for this target.

## 分层（由 qemu-user 实测耗时现场派生）

规则：SingleSource/Benchmarks = default (all); MultiSource = default when the qemu-user run_seconds < 60 s, night otherwise。

- `default` **209** 例；`night` **5** 例。
- `night` 清单（user-mode `run_seconds` 取同一基线）：
  - `MultiSource/Applications/lua`（424.46 s）
  - `MultiSource/Benchmarks/DOE-ProxyApps-C/SimpleMOC`（98.28 s）
  - `MultiSource/Benchmarks/DOE-ProxyApps-C/XSBench`（187.42 s）
  - `MultiSource/Benchmarks/mafft`（518.46 s）
  - `MultiSource/Benchmarks/nbench`（104.43 s）

- `default` 成员（209 例）：
  `MultiSource/Applications/Burg`, `MultiSource/Applications/ClamAV`, `MultiSource/Applications/JM/ldecod`,
  `MultiSource/Applications/JM/lencod`, `MultiSource/Applications/SIBsim4`, `MultiSource/Applications/SPASS`,
  `MultiSource/Applications/aha`, `MultiSource/Applications/d`, `MultiSource/Applications/lemon`,
  `MultiSource/Applications/obsequi`, `MultiSource/Applications/oggenc`, `MultiSource/Applications/spiff`,
  `MultiSource/Applications/sqlite3`, `MultiSource/Applications/treecc`, `MultiSource/Applications/viterbi`,
  `MultiSource/Benchmarks/ASCI_Purple/SMG2000`, `MultiSource/Benchmarks/ASC_Sequoia/AMGmk`,
  `MultiSource/Benchmarks/ASC_Sequoia/CrystalMk`, `MultiSource/Benchmarks/ASC_Sequoia/IRSmk`,
  `MultiSource/Benchmarks/BitBench/drop3`, `MultiSource/Benchmarks/BitBench/five11`,
  `MultiSource/Benchmarks/BitBench/uudecode`, `MultiSource/Benchmarks/BitBench/uuencode`,
  `MultiSource/Benchmarks/DOE-ProxyApps-C/CoMD`, `MultiSource/Benchmarks/DOE-ProxyApps-C/Pathfinder`,
  `MultiSource/Benchmarks/DOE-ProxyApps-C/RSBench`, `MultiSource/Benchmarks/DOE-ProxyApps-C/miniAMR`,
  `MultiSource/Benchmarks/DOE-ProxyApps-C/miniGMG`, `MultiSource/Benchmarks/Fhourstones`,
  `MultiSource/Benchmarks/Fhourstones-3.1`, `MultiSource/Benchmarks/FreeBench/analyzer`,
  `MultiSource/Benchmarks/FreeBench/distray`, `MultiSource/Benchmarks/FreeBench/fourinarow`,
  `MultiSource/Benchmarks/FreeBench/mason`, `MultiSource/Benchmarks/FreeBench/neural`,
  `MultiSource/Benchmarks/FreeBench/pcompress2`, `MultiSource/Benchmarks/FreeBench/pifft`,
  `MultiSource/Benchmarks/MallocBench/cfrac`, `MultiSource/Benchmarks/McCat/01-qbsort`,
  `MultiSource/Benchmarks/McCat/03-testtrie`, `MultiSource/Benchmarks/McCat/04-bisect`,
  `MultiSource/Benchmarks/McCat/05-eks`, `MultiSource/Benchmarks/McCat/08-main`,
  `MultiSource/Benchmarks/McCat/09-vor`, `MultiSource/Benchmarks/McCat/12-IOtest`,
  `MultiSource/Benchmarks/McCat/15-trie`, `MultiSource/Benchmarks/McCat/17-bintr`,
  `MultiSource/Benchmarks/McCat/18-imp`, `MultiSource/Benchmarks/MiBench/automotive-basicmath`,
  `MultiSource/Benchmarks/MiBench/automotive-bitcount`, `MultiSource/Benchmarks/MiBench/consumer-jpeg`,
  `MultiSource/Benchmarks/MiBench/consumer-lame`, `MultiSource/Benchmarks/MiBench/consumer-typeset`,
  `MultiSource/Benchmarks/MiBench/network-dijkstra`, `MultiSource/Benchmarks/MiBench/network-patricia`,
  `MultiSource/Benchmarks/MiBench/security-blowfish`, `MultiSource/Benchmarks/MiBench/security-rijndael`,
  `MultiSource/Benchmarks/MiBench/security-sha`, `MultiSource/Benchmarks/MiBench/telecomm-CRC32`,
  `MultiSource/Benchmarks/MiBench/telecomm-FFT`, `MultiSource/Benchmarks/MiBench/telecomm-adpcm`,
  `MultiSource/Benchmarks/NPB-serial/dc`, `MultiSource/Benchmarks/NPB-serial/is`,
  `MultiSource/Benchmarks/Olden/bh`, `MultiSource/Benchmarks/Olden/bisort`, `MultiSource/Benchmarks/Olden/em3d`,
  `MultiSource/Benchmarks/Olden/health`, `MultiSource/Benchmarks/Olden/mst`,
  `MultiSource/Benchmarks/Olden/perimeter`, `MultiSource/Benchmarks/Olden/power`,
  `MultiSource/Benchmarks/Olden/treeadd`, `MultiSource/Benchmarks/Olden/tsp`,
  `MultiSource/Benchmarks/Olden/voronoi`, `MultiSource/Benchmarks/OptimizerEval`,
  `MultiSource/Benchmarks/Prolangs-C/TimberWolfMC`, `MultiSource/Benchmarks/Prolangs-C/agrep`,
  `MultiSource/Benchmarks/Prolangs-C/allroots`, `MultiSource/Benchmarks/Prolangs-C/assembler`,
  `MultiSource/Benchmarks/Prolangs-C/bison`, `MultiSource/Benchmarks/Prolangs-C/cdecl`,
  `MultiSource/Benchmarks/Prolangs-C/compiler`, `MultiSource/Benchmarks/Prolangs-C/fixoutput`,
  `MultiSource/Benchmarks/Prolangs-C/football`, `MultiSource/Benchmarks/Prolangs-C/gnugo`,
  `MultiSource/Benchmarks/Prolangs-C/loader`, `MultiSource/Benchmarks/Prolangs-C/simulator`,
  `MultiSource/Benchmarks/Prolangs-C/unix-smail`, `MultiSource/Benchmarks/Prolangs-C/unix-tbl`,
  `MultiSource/Benchmarks/Ptrdist/bc`, `MultiSource/Benchmarks/Ptrdist/ft`, `MultiSource/Benchmarks/Ptrdist/ks`,
  `MultiSource/Benchmarks/Ptrdist/yacr2`, `MultiSource/Benchmarks/Rodinia/backprop`,
  `MultiSource/Benchmarks/Rodinia/hotspot`, `MultiSource/Benchmarks/Rodinia/pathfinder`,
  `MultiSource/Benchmarks/Rodinia/srad`, `MultiSource/Benchmarks/SciMark2-C`,
  `MultiSource/Benchmarks/Trimaran/enc-3des`, `MultiSource/Benchmarks/Trimaran/enc-md5`,
  `MultiSource/Benchmarks/Trimaran/enc-rc4`, `MultiSource/Benchmarks/Trimaran/netbench-crc`,
  `MultiSource/Benchmarks/Trimaran/netbench-url`, `MultiSource/Benchmarks/VersaBench/8b10b`,
  `MultiSource/Benchmarks/VersaBench/beamformer`, `MultiSource/Benchmarks/VersaBench/bmm`,
  `MultiSource/Benchmarks/VersaBench/dbms`, `MultiSource/Benchmarks/llubenchmark`,
  `MultiSource/Benchmarks/mediabench/jpeg/jpeg-6a`, `MultiSource/Benchmarks/mediabench/mpeg2/mpeg2dec`,
  `SingleSource/Benchmarks/BenchmarkGame/Large/fasta`, `SingleSource/Benchmarks/BenchmarkGame/fannkuch`,
  `SingleSource/Benchmarks/BenchmarkGame/n-body`, `SingleSource/Benchmarks/BenchmarkGame/nsieve-bits`,
  `SingleSource/Benchmarks/BenchmarkGame/partialsums`, `SingleSource/Benchmarks/BenchmarkGame/puzzle`,
  `SingleSource/Benchmarks/BenchmarkGame/recursive`, `SingleSource/Benchmarks/BenchmarkGame/spectral-norm`,
  `SingleSource/Benchmarks/CoyoteBench/almabench`, `SingleSource/Benchmarks/CoyoteBench/huffbench`,
  `SingleSource/Benchmarks/CoyoteBench/lpbench`, `SingleSource/Benchmarks/Dhrystone/fldry`,
  `SingleSource/Benchmarks/Linpack/linpack-pc`, `SingleSource/Benchmarks/McGill/chomp`,
  `SingleSource/Benchmarks/McGill/exptree`, `SingleSource/Benchmarks/McGill/misr`,
  `SingleSource/Benchmarks/McGill/queens`, `SingleSource/Benchmarks/Misc/ReedSolomon`,
  `SingleSource/Benchmarks/Misc/dt`, `SingleSource/Benchmarks/Misc/evalloop`,
  `SingleSource/Benchmarks/Misc/fbench`, `SingleSource/Benchmarks/Misc/ffbench`,
  `SingleSource/Benchmarks/Misc/flops`, `SingleSource/Benchmarks/Misc/flops-1`,
  `SingleSource/Benchmarks/Misc/flops-2`, `SingleSource/Benchmarks/Misc/flops-3`,
  `SingleSource/Benchmarks/Misc/flops-4`, `SingleSource/Benchmarks/Misc/flops-5`,
  `SingleSource/Benchmarks/Misc/flops-6`, `SingleSource/Benchmarks/Misc/flops-7`,
  `SingleSource/Benchmarks/Misc/flops-8`, `SingleSource/Benchmarks/Misc/fp-convert`,
  `SingleSource/Benchmarks/Misc/himenobmtxpa`, `SingleSource/Benchmarks/Misc/lowercase`,
  `SingleSource/Benchmarks/Misc/mandel`, `SingleSource/Benchmarks/Misc/mandel-2`,
  `SingleSource/Benchmarks/Misc/matmul_f64_4x4`, `SingleSource/Benchmarks/Misc/oourafft`,
  `SingleSource/Benchmarks/Misc/perlin`, `SingleSource/Benchmarks/Misc/pi`,
  `SingleSource/Benchmarks/Misc/revertBits`, `SingleSource/Benchmarks/Misc/richards_benchmark`,
  `SingleSource/Benchmarks/Misc/salsa20`, `SingleSource/Benchmarks/Misc/whetstone`,
  `SingleSource/Benchmarks/Polybench/datamining/correlation/correlation`,
  `SingleSource/Benchmarks/Polybench/datamining/covariance/covariance`,
  `SingleSource/Benchmarks/Polybench/linear-algebra/blas/gemm/gemm`,
  `SingleSource/Benchmarks/Polybench/linear-algebra/blas/gemver/gemver`,
  `SingleSource/Benchmarks/Polybench/linear-algebra/blas/gesummv/gesummv`,
  `SingleSource/Benchmarks/Polybench/linear-algebra/blas/symm/symm`,
  `SingleSource/Benchmarks/Polybench/linear-algebra/blas/syr2k/syr2k`,
  `SingleSource/Benchmarks/Polybench/linear-algebra/blas/syrk/syrk`,
  `SingleSource/Benchmarks/Polybench/linear-algebra/blas/trmm/trmm`,
  `SingleSource/Benchmarks/Polybench/linear-algebra/kernels/2mm/2mm`,
  `SingleSource/Benchmarks/Polybench/linear-algebra/kernels/3mm/3mm`,
  `SingleSource/Benchmarks/Polybench/linear-algebra/kernels/atax/atax`,
  `SingleSource/Benchmarks/Polybench/linear-algebra/kernels/bicg/bicg`,
  `SingleSource/Benchmarks/Polybench/linear-algebra/kernels/doitgen/doitgen`,
  `SingleSource/Benchmarks/Polybench/linear-algebra/kernels/mvt/mvt`,
  `SingleSource/Benchmarks/Polybench/linear-algebra/solvers/cholesky/cholesky`,
  `SingleSource/Benchmarks/Polybench/linear-algebra/solvers/durbin/durbin`,
  `SingleSource/Benchmarks/Polybench/linear-algebra/solvers/gramschmidt/gramschmidt`,
  `SingleSource/Benchmarks/Polybench/linear-algebra/solvers/lu/lu`,
  `SingleSource/Benchmarks/Polybench/linear-algebra/solvers/ludcmp/ludcmp`,
  `SingleSource/Benchmarks/Polybench/linear-algebra/solvers/trisolv/trisolv`,
  `SingleSource/Benchmarks/Polybench/medley/deriche/deriche`,
  `SingleSource/Benchmarks/Polybench/medley/floyd-warshall/floyd-warshall`,
  `SingleSource/Benchmarks/Polybench/medley/nussinov/nussinov`,
  `SingleSource/Benchmarks/Polybench/stencils/adi/adi`,
  `SingleSource/Benchmarks/Polybench/stencils/fdtd-2d/fdtd-2d`,
  `SingleSource/Benchmarks/Polybench/stencils/heat-3d/heat-3d`,
  `SingleSource/Benchmarks/Polybench/stencils/jacobi-1d/jacobi-1d`,
  `SingleSource/Benchmarks/Polybench/stencils/jacobi-2d/jacobi-2d`,
  `SingleSource/Benchmarks/Polybench/stencils/seidel-2d/seidel-2d`,
  `SingleSource/Benchmarks/Polybench/utilities/template-for-new-benchmark`,
  `SingleSource/Benchmarks/Shootout/ackermann`, `SingleSource/Benchmarks/Shootout/ary3`,
  `SingleSource/Benchmarks/Shootout/fib2`, `SingleSource/Benchmarks/Shootout/hash`,
  `SingleSource/Benchmarks/Shootout/heapsort`, `SingleSource/Benchmarks/Shootout/hello`,
  `SingleSource/Benchmarks/Shootout/lists`, `SingleSource/Benchmarks/Shootout/matrix`,
  `SingleSource/Benchmarks/Shootout/methcall`, `SingleSource/Benchmarks/Shootout/nestedloop`,
  `SingleSource/Benchmarks/Shootout/objinst`, `SingleSource/Benchmarks/Shootout/random`,
  `SingleSource/Benchmarks/Shootout/sieve`, `SingleSource/Benchmarks/Shootout/strcat`,
  `SingleSource/Benchmarks/Stanford/Bubblesort`, `SingleSource/Benchmarks/Stanford/FloatMM`,
  `SingleSource/Benchmarks/Stanford/IntMM`, `SingleSource/Benchmarks/Stanford/Oscar`,
  `SingleSource/Benchmarks/Stanford/Perm`, `SingleSource/Benchmarks/Stanford/Puzzle`,
  `SingleSource/Benchmarks/Stanford/Queens`, `SingleSource/Benchmarks/Stanford/Quicksort`,
  `SingleSource/Benchmarks/Stanford/RealMM`, `SingleSource/Benchmarks/Stanford/Towers`,
  `SingleSource/Benchmarks/Stanford/Treesort`

## static · default（SingleSource 全量 + MultiSource user-mode < 60 s）

- A 轮：pass 201 / fail 0 / blocked 8 / missing 0；差异 **3** 条；宿主 watchdog 超时 4 条；墙钟 1587.7 s
- B 轮：pass 201 / fail 0 / blocked 8 / missing 0；差异 **3** 条；宿主 watchdog 超时 3 条；墙钟 1424.7 s
- A/B 逐例判定：硬差异 **0** 条，内核偶发（单侧 signal/host-timeout/blocked）**0** 条，两侧均非 PASS 仅失败模式不同 **1** 条
  - MODE `MultiSource/Applications/ClamAV`: ('blocked', 'host-timeout', None) -> ('blocked', 'exit', 0)

差异 **3** 条（逐例查因）：

| 用例 | 基线 | system | 分类 | 证据（首行） |
| --- | --- | --- | --- | --- |
| `MultiSource/Benchmarks/MiBench/consumer-typeset` | pass | blocked | 内核语义差异 | K4 umon->smon: frame_umon=0x2001093f800 frame_smon=0x2001093f000 cause=0x8000 ip=0xdc47c info=0xaaab4c0000 |
| `MultiSource/Benchmarks/VersaBench/dbms` | pass | blocked | 内核语义差异 | K2 async user: frame_ip=0x3557c cause_ip=0x3557c sp=0x1ffffd1d8d0 |
| `SingleSource/Benchmarks/Shootout/lists` | pass | blocked | 内核语义差异 | K4 umon->smon: frame_umon=0x20010bcf800 frame_smon=0x20010bcf000 cause=0x8000 ip=0x24e34 info=0xaaaaab0000 |

B 轮差异（逐例查因）：

差异 **3** 条（逐例查因）：

| 用例 | 基线 | system | 分类 | 证据（首行） |
| --- | --- | --- | --- | --- |
| `MultiSource/Benchmarks/MiBench/consumer-typeset` | pass | blocked | 内核语义差异 | K4 umon->smon: frame_umon=0x20010aff800 frame_smon=0x20010aff000 cause=0x8000 ip=0xdc47c info=0xaaab4c0000 |
| `MultiSource/Benchmarks/VersaBench/dbms` | pass | blocked | 内核语义差异 | K2 async user: frame_ip=0x30494 cause_ip=0x30494 sp=0x1ffff96da50 |
| `SingleSource/Benchmarks/Shootout/lists` | pass | blocked | 内核语义差异 | K4 umon->smon: frame_umon=0x20010bcf800 frame_smon=0x20010bcf000 cause=0x8000 ip=0x24e34 info=0xaaaaab0000 |

## static · night-run（MultiSource user-mode ≥ 60 s）

- A 轮：pass 0 / fail 0 / blocked 5 / missing 0；差异 **4** 条；宿主 watchdog 超时 5 条；墙钟 352.2 s
- B 轮：pass 0 / fail 0 / blocked 5 / missing 0；差异 **4** 条；宿主 watchdog 超时 5 条；墙钟 2720.9 s
- A/B 逐例判定：硬差异 **0** 条，内核偶发（单侧 signal/host-timeout/blocked）**0** 条，两侧均非 PASS 仅失败模式不同 **0** 条

逐例结果（A 轮全量）：

| 用例 | 基线 | system | 状态 | rc | 秒 | 说明 |
| --- | --- | --- | --- | --- | --- | --- |
| `MultiSource/Applications/lua` | pass | blocked | host-timeout | None | None | host watchdog fired (kernel wedge) |
| `MultiSource/Benchmarks/DOE-ProxyApps-C/SimpleMOC` | pass | blocked | host-timeout | None | None | kernel die (`dadao: die mode=`) |
| `MultiSource/Benchmarks/DOE-ProxyApps-C/XSBench` | pass | blocked | host-timeout | None | None | kernel die (`dadao: die mode=`) |
| `MultiSource/Benchmarks/mafft` | blocked | blocked | host-timeout | None | None | kernel die (`dadao: die mode=`) |
| `MultiSource/Benchmarks/nbench` | pass | blocked | host-timeout | None | None | kernel die (`dadao: die mode=`) |

差异 **4** 条（逐例查因）：

| 用例 | 基线 | system | 分类 | 证据（首行） |
| --- | --- | --- | --- | --- |
| `MultiSource/Applications/lua` | pass | blocked | 内核语义差异 | K2 async user: frame_ip=0x485cc cause_ip=0x485cc sp=0x1ffff9fdce0 |
| `MultiSource/Benchmarks/DOE-ProxyApps-C/SimpleMOC` | pass | blocked | 内核语义差异 | dadao: die mode=2 code=0x82 |
| `MultiSource/Benchmarks/DOE-ProxyApps-C/XSBench` | pass | blocked | 内核语义差异 | dadao: die mode=2 code=0x82 |
| `MultiSource/Benchmarks/nbench` | pass | blocked | 内核语义差异 | dadao: die mode=2 code=0x82 |

B 轮差异（逐例查因）：

差异 **4** 条（逐例查因）：

| 用例 | 基线 | system | 分类 | 证据（首行） |
| --- | --- | --- | --- | --- |
| `MultiSource/Applications/lua` | pass | blocked | 内核语义差异 | dadao: die mode=2 code=0x82 |
| `MultiSource/Benchmarks/DOE-ProxyApps-C/SimpleMOC` | pass | blocked | 内核语义差异 | dadao: die mode=2 code=0x82 |
| `MultiSource/Benchmarks/DOE-ProxyApps-C/XSBench` | pass | blocked | 内核语义差异 | dadao: die mode=2 code=0x82 |
| `MultiSource/Benchmarks/nbench` | pass | blocked | 内核语义差异 | K2 async user: frame_ip=0x2f9b4 cause_ip=0x2f9b4 sp=0x2001010f800 |

## dynamic · SingleSource/Benchmarks

- A 轮：pass 100 / fail 0 / blocked 0 / missing 0；差异 **0** 条；宿主 watchdog 超时 0 条；墙钟 689.3 s

差异 **0** 条。

## 注入（证据自检）

- 改坏 `Misc/pi` 的期望输出：driver rc 非零、差异 **1** 条（`SingleSource/Benchmarks/Misc/pi` 分类 注入（期望输出被改坏））
- `cp`+md5 还原后：差异 **0** 条，判定恢复一致
- 单例 hang 注入（n-body 2 s 预算）：该例 timeout/blocked；同批 canary `Misc/pi` = pass（整批继续）

## 耗时（运行期实测）

- static-default A：墙钟 1587.7 s；镜像 159856068 B；guest 启动轮 15
- static-default B：墙钟 1424.7 s；镜像 159856068 B；guest 启动轮 10
- static-night A：墙钟 352.2 s；镜像 62004404 B；guest 启动轮 10
- static-night B：墙钟 2720.9 s；镜像 62004404 B；guest 启动轮 10
- dynamic：墙钟 689.3 s；镜像 19331188 B；guest 启动轮 2
- 整套（基线 + 4 轮 + dynamic + 注入）墙钟跨度 6775.8 s

## 结论

- static default：209 例执行、missing 0；A 差异 3 / B 差异 3，全部为**内核对用户态计算负载的故障**（die / 页故障风暴 / 信号）；A/B 硬差异 0、内核偶发 0、两侧均非 PASS 仅状态不同 1（逐条见上）。
- static night：5 例（MultiSource/Applications/lua / MultiSource/Benchmarks/DOE-ProxyApps-C/SimpleMOC / MultiSource/Benchmarks/DOE-ProxyApps-C/XSBench / MultiSource/Benchmarks/mafft / MultiSource/Benchmarks/nbench）中 PASS 0、blocked 5；两轮差异 4/4，硬差异 0。**在 ISS-m20-110/111 修复前，night 档还不能作为绿色基线**；两轮差异是同一批内核签名。
- dynamic SingleSource：100/100 PASS、差异 0（loader + PIC 路径无回归）。
- 两个注入均按预期：改坏期望输出 ⇒ 1 条差异、还原后 0 条；2 s 预算的 n-body 只该例 timeout、同批 canary `Misc/pi` 仍 pass。

## 限制与说明

- **MultiSource dynamic 未跑**：要求只覆盖 SingleSource/Benchmarks；MultiSource 的 static 轮已覆盖其程序语义，dynamic 只差链接模式/loader，而 loader/PIC 路径已由 SingleSource 100 例 dynamic + 039 的 libc-test dynamic 全量覆盖。影响面：MultiSource 的 dynamic 链接/加载未被本轮直接验证；若后续需要，按同一 `--link-mode dynamic` 直接跑即可（枚举与基线口径不变）。
- guest 侧每例 stdout/stderr 重定向到 guest 文件（`/tmp/<id>.{out,err}`），supervisor 计算两通道 SHA-256 与非空通道的 `md5(通道 + exit N)`，并回传 1 KiB 头部；fpcmp/raw 用例额外全量回传实际字节，由宿主用与 user 驱动相同的 fpcmp 选项判定。大输出（如 `fasta` 50 MB）因此不需要经 console 回传。
- 捕获模式下 console 只在每例 BEGIN/END 与 5 s `SYS ALIVE` 心跳时有输出；宿主 no-progress watchdog 以 90.0 s 判内核卡死（内核打印 `dadao: die mode=` / `is not a page-table cause` 时立即杀 QEMU），命中后杀掉 QEMU 组、记该例 `host-timeout`、用剩余 plan 重启继续并重试一次。
- 内核在用户态定时器 tick 上每 tick 打印一行 `K2 async user`（`arch/dadao/kernel/entry_common.c`），本件不改内核；它使 console 按 100 行/s 增长，已计入日志体积，不影响逐例判定。
- 本任务不新增 `make check` 门控；复现入口为运行期证据目录内的 `run.sh`。

