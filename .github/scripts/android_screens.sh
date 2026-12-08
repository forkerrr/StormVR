#!/usr/bin/env bash
# Roda dentro do emulador: instala o APK e fotografa cada tela do app. Saida: shots/*.png e shots/_log.txt
set -u
P=com.stormvr.app
mkdir -p shots; LOG=shots/_log.txt; : > "$LOG"
APK=$(ls apk/*.apk | head -1); echo "apk: $APK" | tee -a "$LOG"
adb root >/dev/null 2>&1; adb wait-for-device; sleep 2
adb install -r -g "$APK" 2>&1 | tee -a "$LOG"
adb shell settings put global hide_error_dialogs 1   # o emulador do CI e lento: sem os diálogos "X nao esta respondendo" por cima das telas
adb shell settings put global window_animation_scale 0; adb shell settings put global transition_animation_scale 0; adb shell settings put global animator_duration_scale 0
adb shell wm size 2>&1 | tee -a "$LOG"
adb shell settings put secure immersive_mode_confirmations confirmed   # sem o aviso "Viewing full screen" nas telas imersivas
adb shell pm grant $P android.permission.POST_NOTIFICATIONS 2>/dev/null
adb shell pm grant $P android.permission.CAMERA 2>/dev/null
shot() {   # shot <nome> <atividade> [extras do am start...]
  local name=$1 act=$2; shift 2
  adb logcat -c; adb shell am force-stop $P; sleep 1
  adb shell am start -W -n "$P/$act" "$@" 2>&1 | grep -E "Error|Exception|Status|Warning" | tee -a "$LOG"
  sleep 5
  adb exec-out screencap -p > "shots/$name.png"
  local crash; crash=$(adb logcat -d -b crash 2>/dev/null | head -25)
  if [ -n "$crash" ]; then { echo "== CRASH em $name"; echo "$crash"; } | tee -a "$LOG"; fi
  echo "ok: $name ($(stat -c %s "shots/$name.png") bytes)" | tee -a "$LOG"
}
shot main .MainActivity
for t in 0 1 2 3 4 5 6; do shot settings_tab$t .SettingsActivity --ei tab $t; done
shot controller .ControllerActivity
shot gamepad .GamepadMapActivity
shot moonlight .moonlight.MoonlightActivity
shot applauncher .applauncher.AppLauncherActivity
shot spen .SPenActivity
shot vrroom .vrroom.VrRoomActivity
shot saber .StormSaberActivity
echo "fim" | tee -a "$LOG"
