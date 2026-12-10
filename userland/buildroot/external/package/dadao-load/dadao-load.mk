################################################################################
# dadao-load: self-built C and C++ loads (ADR-0071 D5)
#
# The source is part of this external tree, so the local site method is a
# plain directory copy.  Both binaries are dynamic musl executables; their
# interpreter is /lib/ld-musl-dadao.so.1 (supplied by the target post-build
# step from the external toolchain's libc.so).
#
# `-fPIC -no-pie` (M23 end-to-end, m23-integ-001): the same binaries must run
# under both user-mode engines.  gem5 SE loads only ET_EXEC (a PIE/ET_DYN main
# program is refused, GEM5-014t §4), while a non-PIC program that addresses a
# libc.so data object (stdout/stderr) needs an R_DADAO_COPY copy relocation,
# which lld refuses by design (contract-dynlink).  -fPIC forms the data address
# through the GOT and `-no-pie` keeps the image a dynamic ET_EXEC
# (PT_INTERP=/lib/ld-musl-dadao.so.1).  Same flags as tests/ee-user/*.
################################################################################

DADAO_LOAD_VERSION = 1
DADAO_LOAD_SITE = $(BR2_EXTERNAL_DADAO_PATH)/package/dadao-load/src
DADAO_LOAD_SITE_METHOD = local
DADAO_LOAD_LICENSE = MIT
DADAO_LOAD_REDISTRIBUTE = YES

define DADAO_LOAD_BUILD_CMDS
	$(TARGET_MAKE_ENV) $(TARGET_CC) $(TARGET_CFLAGS) -fPIC -no-pie \
		-o $(@D)/dadao-load-c $(@D)/dadao_load.c
	$(TARGET_MAKE_ENV) $(TARGET_CXX) $(TARGET_CXXFLAGS) -fPIC -no-pie \
		-fno-exceptions -fno-rtti \
		-o $(@D)/dadao-load-cxx $(@D)/dadao_load.cpp
endef

define DADAO_LOAD_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0755 $(@D)/dadao-load-c $(TARGET_DIR)/usr/bin/dadao-load-c
	$(INSTALL) -D -m 0755 $(@D)/dadao-load-cxx $(TARGET_DIR)/usr/bin/dadao-load-cxx
endef

$(eval $(generic-package))
