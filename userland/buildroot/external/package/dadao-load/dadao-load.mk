################################################################################
# dadao-load: self-built C and C++ loads (ADR-0071 D5)
#
# The source is part of this external tree, so the local site method is a
# plain directory copy.  Both binaries are dynamic musl executables; their
# interpreter is /lib/ld-musl-dadao.so.1 (supplied by the target post-build
# step from the external toolchain's libc.so).
################################################################################

DADAO_LOAD_VERSION = 1
DADAO_LOAD_SITE = $(BR2_EXTERNAL_DADAO_PATH)/package/dadao-load/src
DADAO_LOAD_SITE_METHOD = local
DADAO_LOAD_LICENSE = MIT
DADAO_LOAD_REDISTRIBUTE = YES

define DADAO_LOAD_BUILD_CMDS
	$(TARGET_MAKE_ENV) $(TARGET_CC) $(TARGET_CFLAGS) \
		-o $(@D)/dadao-load-c $(@D)/dadao_load.c
	$(TARGET_MAKE_ENV) $(TARGET_CXX) $(TARGET_CXXFLAGS) \
		-fno-exceptions -fno-rtti \
		-o $(@D)/dadao-load-cxx $(@D)/dadao_load.cpp
endef

define DADAO_LOAD_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0755 $(@D)/dadao-load-c $(TARGET_DIR)/usr/bin/dadao-load-c
	$(INSTALL) -D -m 0755 $(@D)/dadao-load-cxx $(TARGET_DIR)/usr/bin/dadao-load-cxx
endef

$(eval $(generic-package))
