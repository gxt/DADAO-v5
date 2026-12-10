################################################################################
# embench-iot: one benchmark (crc32) from the locked checkout
#
# D5 asks for an embench member in the first load set.  The suite is normally
# driven by SCons, which would add a host dependency for no benefit here: the
# benchmark is plain C, so the package compiles the four real translation
# units directly.  DADAO_EMBENCH_SRC must point at the locked embench-iot
# checkout (the build entry passes it from the manifest-resolved source tree).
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
	$(TARGET_MAKE_ENV) $(TARGET_CC) $(TARGET_CFLAGS) \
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
