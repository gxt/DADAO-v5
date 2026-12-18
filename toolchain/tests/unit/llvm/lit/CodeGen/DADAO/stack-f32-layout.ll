;
; RUN: %llc -march=dadao -O0 -filetype=asm %s -o - | %FileCheck %s
;
; A stack float occupies bytes 4..7 of its 8-byte slot (DADAO-21): caller stores at slot+4 and callee loads at slot+4.  Applies to
; named stack overflow and HFA float stack leaves.
;
%F3 = type { float, float, float }

declare void @sink_18f(float, float, float, float, float, float, float, float,
                       float, float, float, float, float, float, float, float,
                       float, float)

; 16 named floats fill rf16..rf31; the 17th/18th go to stack slots 0/1 and
; are stored at bytes 4..7 / 12..15.
; CHECK-LABEL: caller_named_f32_spill:
; CHECK-DAG: st.t {{(rf|rd)[0-9]+}}, [rb1, 4]
; CHECK-DAG: st.t {{(rf|rd)[0-9]+}}, [rb1, 12]
; CHECK-NOT: st.t {{(rf|rd)[0-9]+}}, [rb1, 0]
; CHECK-NOT: st.t {{(rf|rd)[0-9]+}}, [rb1, 8]
define void @caller_named_f32_spill() {
  call void @sink_18f(float 1.0, float 2.0, float 3.0, float 4.0,
                      float 5.0, float 6.0, float 7.0, float 8.0,
                      float 9.0, float 10.0, float 11.0, float 12.0,
                      float 13.0, float 14.0, float 15.0, float 16.0,
                      float 17.0, float 18.0)
  ret void
}

; CHECK-LABEL: callee_named_f32_spill:
; CHECK: ld.t {{(rf|rd)[0-9]+}}, [rb{{[0-9]+}}, 12]
define float @callee_named_f32_spill(float %a0, float %a1, float %a2, float %a3,
                                     float %a4, float %a5, float %a6, float %a7,
                                     float %a8, float %a9, float %a10, float %a11,
                                     float %a12, float %a13, float %a14, float %a15,
                                     float %a16, float %a17) {
  ret float %a17
}

declare void @sink_hfa(double, double, double, double, double, double, double,
                       double, double, double, double, double, double, double,
                       double, double, %F3)

; 16 doubles fill rf16..rf31; the HFA's three float leaves go to stack slots
; 0/1/2 and are stored at bytes 4..7 / 12..15 / 20..23.
; CHECK-LABEL: caller_hfa_f32_spill:
; CHECK-DAG: st.t {{(rf|rd)[0-9]+}}, [rb1, 4]
; CHECK-DAG: st.t {{(rf|rd)[0-9]+}}, [rb1, 12]
; CHECK-DAG: st.t {{(rf|rd)[0-9]+}}, [rb1, 20]
; CHECK-NOT: st.t {{(rf|rd)[0-9]+}}, [rb1, 0]
; CHECK-NOT: st.t {{(rf|rd)[0-9]+}}, [rb1, 8]
; CHECK-NOT: st.t {{(rf|rd)[0-9]+}}, [rb1, 16]
define void @caller_hfa_f32_spill() {
  call void @sink_hfa(double 0.0, double 1.0, double 2.0, double 3.0,
                      double 4.0, double 5.0, double 6.0, double 7.0,
                      double 8.0, double 9.0, double 10.0, double 11.0,
                      double 12.0, double 13.0, double 14.0, double 15.0,
                      %F3 { float 1.0, float 2.0, float 3.0 })
  ret void
}

; CHECK-LABEL: callee_hfa_f32_spill:
; CHECK: ld.t {{(rf|rd)[0-9]+}}, [rb{{[0-9]+}}, 20]
define float @callee_hfa_f32_spill(double %d0, double %d1, double %d2, double %d3,
                                   double %d4, double %d5, double %d6, double %d7,
                                   double %d8, double %d9, double %d10, double %d11,
                                   double %d12, double %d13, double %d14, double %d15,
                                   %F3 %s) {
  %c = extractvalue %F3 %s, 2
  ret float %c
}
