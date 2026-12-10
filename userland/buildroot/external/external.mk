################################################################################
# DADAO-v5 external tree (ADR-0071 D4)
#
# Buildroot includes this file through its br2-external machinery.  Only
# package makefiles live below external/package/; the toolchain is an
# *external* toolchain (this repo's clang + musl sysroot), so there is no
# toolchain package here.
################################################################################

include $(sort $(wildcard $(BR2_EXTERNAL_DADAO_PATH)/package/*/*.mk))
