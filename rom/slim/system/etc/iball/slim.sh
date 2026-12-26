#!/system/bin/sh
# Once, on the first start of the small build, from defaults.sh. Everything here can be changed in Settings, except
# the location: its switch is there, but grey.

# faster
settings put global window_animation_scale 0.5
settings put global transition_animation_scale 0.5
settings put global animator_duration_scale 0.5

# quiet: vibrate instead of ringing, and no clicks; music and videos are not affected
service call audio 13 i32 1 s16 android # setRingerModeExternal(vibrate)
settings put system sound_effects_enabled 0
settings put system lockscreen_sounds_enabled 0
settings put system dtmf_tone 0
settings put global power_sounds_enabled 0
settings put global charging_sounds_enabled 0

# no location, for any app
settings put secure location_mode 0
pm set-user-restriction no_share_location 1

# developer options can be seen; USB debugging in there stays as it was built
settings put global development_settings_enabled 1
settings put secure sysui_qs_tiles wifi,bt,airplane,cell,rotation,battery,dnd,volume_panel,hotspot,inversion,usb_tether
