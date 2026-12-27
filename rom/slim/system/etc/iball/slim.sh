#!/system/bin/sh
# Once, on the first start of the small build, from defaults.sh. Everything here can be changed in Settings, except
# the location: its switch is there, but grey.
secure() { content insert --uri content://lineagesettings/secure --bind name:s:$1 --bind value:i:$2; }
lineage() { content insert --uri content://lineagesettings/system --bind name:s:$1 --bind value:i:$2; }

# dark, and no notices from LineageOS: not "Discover Trust", no security warnings from Trust
lineage berry_global_style 3
lineage trust_interface_hinted 1
secure trust_warnings 0

# faster
settings put global window_animation_scale 0.5
settings put global transition_animation_scale 0.5
settings put global animator_duration_scale 0.5

# quiet: vibrate instead of ringing, and no clicks; alarms, music and videos are not affected
service call audio 13 i32 1 s16 android # setRingerModeExternal(vibrate)
settings put system sound_effects_enabled 0
settings put system lockscreen_sounds_enabled 0
settings put system dtmf_tone 0
settings put global power_sounds_enabled 0
settings put global charging_sounds_enabled 0

# airplane mode switches off 3G only, and is on from the start; Wi-Fi and Bluetooth don't care
settings put global airplane_mode_radios cell
settings put global airplane_mode_on 1
am broadcast -a android.intent.action.AIRPLANE_MODE --ez state true
svc wifi enable
settings put global wifi_on 2 # "on, in airplane mode too"; with Android's 1 it would be off after the next start

# reading: five minutes until the screen goes dark; saving power starts by itself
settings put system screen_off_timeout 300000
settings put global low_power_trigger_level 15

# Cast is not included, but Settings lists it until it was opened once
pm disable 'com.android.settings/.Settings$WifiDisplaySettingsActivity'
# The page for backups crashes without the backup service; it isn't in the menu, but other apps could open it
pm disable 'com.android.settings/.Settings$PrivacySettingsActivity'

# no location, for any app
settings put secure location_mode 0
pm set-user-restriction no_share_location 1

# the switches under the clock
settings put secure sysui_qs_tiles wifi,bt,airplane,cell,rotation,battery,dnd,volume_panel,night,inversion
