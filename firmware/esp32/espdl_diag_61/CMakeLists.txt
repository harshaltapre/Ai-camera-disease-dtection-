cmake_minimum_required(VERSION 3.16)

# The ESP-DL component and the storage helper are shared with espdl_test_3b so
# this build compiles the same kernel sources (including the applied
# negative-mac-shift patch) rather than a second divergent copy. Generated
# sources land in this project's own build directory.
get_filename_component(_ref_project "${CMAKE_CURRENT_LIST_DIR}/../espdl_test_3b" ABSOLUTE)
set(EXTRA_COMPONENT_DIRS
    "${_ref_project}/components"
    "${_ref_project}/managed_components")

include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(espdl_diag_61)
