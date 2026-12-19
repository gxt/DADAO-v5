;
; RUN: %llc -march=dadao -O0 -stop-after=finalize-isel %s -o - | %FileCheck %s
;
; Aggregate returns fill each type's return bank independently from index 8 up
; to K=8 slots per bank (spec/DADAO-21 return values, contract-abi.md).  A
; return exceeding K=8 in any bank, or unable to fit the even/odd 16-byte pair
; rule, demotes as a whole to a hidden sret pointer in rb16.
;

%struct.Mixed96 = type { [4 x double], [4 x i64], [4 x ptr] }
@mixed96.g = global %struct.Mixed96 zeroinitializer
; 96 bytes, 4 slots in each bank (RF/RD/RB): all carried in registers.
; CHECK-LABEL: name:{{ +}}mixed96
; CHECK: RET_PSEUDO implicit $rf8, implicit $rf9, implicit $rf10, implicit $rf11, implicit $rd8, implicit $rd9, implicit $rd10, implicit $rd11, implicit $rb8, implicit $rb9, implicit $rb10, implicit $rb11
define %struct.Mixed96 @mixed96() {
  %v = load %struct.Mixed96, ptr @mixed96.g
  ret %struct.Mixed96 %v
}

%struct.Inter = type { i64, ptr, double, i64, ptr, double }
@inter.g = global %struct.Inter zeroinitializer
; Declaration order advances each bank independently.
; CHECK-LABEL: name:{{ +}}inter
; CHECK: RET_PSEUDO implicit $rd8, implicit $rb8, implicit $rf8, implicit $rd9, implicit $rb9, implicit $rf9
define %struct.Inter @inter() {
  %v = load %struct.Inter, ptr @inter.g
  ret %struct.Inter %v
}

%struct.Mix8 = type { [8 x double], [8 x i64], [8 x ptr] }
@mix8.g = global %struct.Mix8 zeroinitializer
; K=8 boundary in all three banks: rf8..rf15, rd8..rd15, rb8..rb15.
; CHECK-LABEL: name:{{ +}}mix8
; CHECK: RET_PSEUDO implicit $rf8, implicit $rf9, implicit $rf10, implicit $rf11, implicit $rf12, implicit $rf13, implicit $rf14, implicit $rf15, implicit $rd8, implicit $rd9, implicit $rd10, implicit $rd11, implicit $rd12, implicit $rd13, implicit $rd14, implicit $rd15, implicit $rb8, implicit $rb9, implicit $rb10, implicit $rb11, implicit $rb12, implicit $rb13, implicit $rb14, implicit $rb15
define %struct.Mix8 @mix8() {
  %v = load %struct.Mix8, ptr @mix8.g
  ret %struct.Mix8 %v
}

%struct.HPA8 = type { [8 x ptr] }
@hpa8.g = global %struct.HPA8 zeroinitializer
; HPA return: one RB slot per pointer leaf.
; CHECK-LABEL: name:{{ +}}hpa8
; CHECK: RET_PSEUDO implicit $rb8, implicit $rb9, implicit $rb10, implicit $rb11, implicit $rb12, implicit $rb13, implicit $rb14, implicit $rb15
define %struct.HPA8 @hpa8() {
  %v = load %struct.HPA8, ptr @hpa8.g
  ret %struct.HPA8 %v
}

%struct.Mix9RD = type { [8 x double], [9 x i64], [8 x ptr] }
@mix9rd.g = global %struct.Mix9RD zeroinitializer
; RD exceeds K=8: whole return goes to sret.
; CHECK-LABEL: name:{{ +}}mix9rd
; CHECK: RET_PSEUDO implicit $rb16
define %struct.Mix9RD @mix9rd() {
  %v = load %struct.Mix9RD, ptr @mix9rd.g
  ret %struct.Mix9RD %v
}

%struct.Mix9RF = type { [9 x double], [8 x i64] }
@mix9rf.g = global %struct.Mix9RF zeroinitializer
; RF exceeds K=8: sret.
; CHECK-LABEL: name:{{ +}}mix9rf
; CHECK: RET_PSEUDO implicit $rb16
define %struct.Mix9RF @mix9rf() {
  %v = load %struct.Mix9RF, ptr @mix9rf.g
  ret %struct.Mix9RF %v
}

%struct.Mix9RB = type { [9 x ptr] }
@mix9rb.g = global %struct.Mix9RB zeroinitializer
; RB exceeds K=8: sret.
; CHECK-LABEL: name:{{ +}}mix9rb
; CHECK: RET_PSEUDO implicit $rb16
define %struct.Mix9RB @mix9rb() {
  %v = load %struct.Mix9RB, ptr @mix9rb.g
  ret %struct.Mix9RB %v
}

%struct.PairMix = type { double, fp128, i64, i128 }
@pairmix.g = global %struct.PairMix zeroinitializer
; 16-byte values skip an odd cursor: rf8 then rf10/rf11, rd8 then rd10/rd11.
; CHECK-LABEL: name:{{ +}}pairmix
; CHECK: RET_PSEUDO implicit $rf8, implicit $rf10, implicit $rf11, implicit $rd8, implicit $rd10, implicit $rd11
define %struct.PairMix @pairmix() {
  %v = load %struct.PairMix, ptr @pairmix.g
  ret %struct.PairMix %v
}
