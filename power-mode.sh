#!/bin/bash
# Automatic battery saver: switches settings when the charger is unplugged / plugged in.
#   On battery : Power Saver profile, screen brightness 60%, screen blanks after 5 min idle
#   On charger : puts back whatever you had before you unplugged
# Change these to taste:
BATTERY_BRIGHTNESS=60      # percent
BATTERY_BLANK_SECS=300     # 0 = never blank
CHECK_EVERY=5              # seconds

STATE="$(dirname "$(realpath "$0")")/.power-mode-saved"
GSD=(--session --dest org.gnome.SettingsDaemon.Power --object-path /org/gnome/SettingsDaemon/Power)

on_ac() { cat /sys/class/power_supply/A*/online 2>/dev/null | grep -q 1; }
get_brightness() { gdbus call "${GSD[@]}" --method org.freedesktop.DBus.Properties.Get \
    org.gnome.SettingsDaemon.Power.Screen Brightness 2>/dev/null | tr -dc '0-9'; }
set_brightness() { gdbus call "${GSD[@]}" --method org.freedesktop.DBus.Properties.Set \
    org.gnome.SettingsDaemon.Power.Screen Brightness "<int32 $1>" >/dev/null 2>&1; }

to_battery() {
    # remember the charger-time settings so we can put them back
    printf 'profile=%s\nbrightness=%s\nidle=%s\n' \
        "$(powerprofilesctl get)" "$(get_brightness)" \
        "$(gsettings get org.gnome.desktop.session idle-delay | awk '{print $2}')" > "$STATE"
    powerprofilesctl set power-saver
    b=$(get_brightness); [ -n "$b" ] && [ "$b" -gt "$BATTERY_BRIGHTNESS" ] && set_brightness "$BATTERY_BRIGHTNESS"
    gsettings set org.gnome.desktop.session idle-delay "$BATTERY_BLANK_SECS"
    echo "$(date '+%F %T') on battery: power-saver, brightness<=$BATTERY_BRIGHTNESS%, blank ${BATTERY_BLANK_SECS}s"
}

to_ac() {
    [ -f "$STATE" ] || return
    . "$STATE"
    powerprofilesctl set "${profile:-balanced}"
    [ -n "$brightness" ] && set_brightness "$brightness"
    [ -n "$idle" ] && gsettings set org.gnome.desktop.session idle-delay "$idle"
    rm -f "$STATE"
    echo "$(date '+%F %T') on charger: restored profile=$profile brightness=$brightness idle=$idle"
}

last=""
while true; do
    if on_ac; then now=ac; else now=bat; fi
    if [ "$now" != "$last" ]; then
        if [ "$now" = bat ]; then
            [ -f "$STATE" ] || to_battery     # don't overwrite saved values after a restart
        else
            to_ac
        fi
        last=$now
    fi
    sleep "$CHECK_EVERY"
done
