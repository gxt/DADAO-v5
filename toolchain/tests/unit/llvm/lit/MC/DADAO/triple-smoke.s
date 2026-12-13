@@ RUN: %llvm_mc --version > %t.out
@@ RUN: %FileCheck --check-prefix=CHECK-VERSION --input-file=%t.out %s

@@ Verify that the DADAO target is registered in llvm-mc --version.
@@ This is the degraded-path smoke test (AsmParser not yet implemented).
@@ Full assembly tests are covered by the other MC vectors (AsmParser).

@@ CHECK-VERSION: dadao - DADAO SimRISC
