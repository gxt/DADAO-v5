################################################################################
# DADAO-v5 external tree (ADR-0071 D4)
#
# Buildroot includes this file through its br2-external machinery.  Only
# package makefiles live below external/package/; the toolchain is an
# *external* toolchain (this repo's clang + musl sysroot), so there is no
# toolchain package here.
################################################################################

include $(sort $(wildcard $(BR2_EXTERNAL_DADAO_PATH)/package/*/*.mk))

################################################################################
# coremark: user-mode link flags (M23 end-to-end, m23-integ-001)
#
# Buildroot's coremark recipe passes TARGET_CFLAGS as PORT_CFLAGS for both the
# compile and the link, so the two flags below reach the final ld.lld call.  The
# task's load set must run on both user-mode engines: gem5 SE refuses an ET_DYN
# main program (only ET_EXEC, GEM5-014t §4), and a non-PIC program that prints
# needs an R_DADAO_COPY copy relocation, which lld refuses by design
# (contract-dynlink).  -fPIC forms the data address through the GOT and
# `-no-pie` keeps the image a dynamic ET_EXEC with
# PT_INTERP=/lib/ld-musl-dadao.so.1.  Same flags as tests/ee-user/* and
# package/{dadao-load,embench}.  Redefinition is safe: the package recipes
# expand their _BUILD_CMDS variable when the target runs, and br2-external
# makefiles are included after Buildroot's own packages.
################################################################################
COREMARK_BUILD_CMDS = \
	$(TARGET_MAKE_ENV) $(MAKE) CC="$(TARGET_CC)" -C $(@D) \
		PORT_CFLAGS="$(TARGET_CFLAGS) -fPIC -no-pie" \
		PORT_DIR=linux$(if $(BR2_ARCH_IS_64),64) EXE= link
