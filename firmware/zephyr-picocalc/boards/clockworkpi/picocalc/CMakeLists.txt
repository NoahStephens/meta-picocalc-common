# SPDX-License-Identifier: Apache-2.0

dt_prop(auto_mute PATH "/audio-control" PROPERTY "auto-mute")
if(auto_mute)
  zephyr_library()
  zephyr_library_sources(audio.c)
endif()
