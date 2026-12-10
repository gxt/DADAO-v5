################################################################################
# embench-iot: one benchmark (crc32) from the locked checkout
#
# D5 asks for an embench member in the first load set.  The suite is normally
# driven by SCons, which would add a host dependency for no benefit here: the
# benchmark is plain C, so the package compiles the four real translation
# units directly.  DADAO_EMBENCH_SRC must point at the locked embench-iot
# checkout (the build entry passes it from the manifest-resolved source tree).
#
# `-fPIC -no-pie` (M23 end-to-end, m23-integ-001): the benchmark must run under
# both user-mode engines; gem5 SE refuses an ET_DYN main program, and a non-PIC
# program that prints needs an R_DADAO_COPY copy relocation (refused by lld,
# contract-dynlink).  -fPIC + no PIE keeps a dynamic ET_EXEC with
# PT_INTERP=/lib/ld-musl-dadao.so.1.  See package/dadao-load for the same pair.
################################################################################

ifeq ($(BR2_PACKAGE_EMBENCH),y)

ifeq ($(DADAO_EMBENCH_SRC),)
$(error DADAO_EMBENCH_SRC is not set; point it at the locked embench-iot checkout)
endif

EMBENCH_VERSION = 1
EMBENCH_SITE = $(DADAO_EMBENCH_SRC)
EMBENCH_SITE_METHOD = local
EMBENCH_LICENSE = GPL-3.0-or-later
EMBENCH_REDISTRIBUTE = YES

EMBENCH_GLUE = $(BR2_EXTERNAL_DADAO_PATH)/package/embench

define EMBENCH_BUILD_CMDS
	$(TARGET_MAKE_ENV) $(TARGET_CC) $(TARGET_CFLAGS) -fPIC -no-pie \
		-DWARMUP_HEAT=1 -DGLOBAL_SCALE_FACTOR=1 \
		-I$(@D)/support -I$(EMBENCH_GLUE) \
		$(@D)/support/main.c \
		$(@D)/support/beebsc.c \
		$(EMBENCH_GLUE)/boardsupport.c \
		$(@D)/src/crc32/crc_32.c \
		-o $(@D)/embench-crc32
endef

define EMBENCH_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0755 $(@D)/embench-crc32 $(TARGET_DIR)/usr/bin/embench-crc32
endef

$(eval $(generic-package))

endif
