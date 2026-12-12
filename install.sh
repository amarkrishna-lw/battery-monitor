#!/bin/bash
# Installs the battery monitor for the current user (no sudo needed).
#   ./install.sh             install battery logging + automatic battery saver
#   ./install.sh --no-saver  install battery logging only
#   ./install.sh --uninstall remove everything (keeps your battery.csv)
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
UNITS="$HOME/.config/systemd/user"
BIN="$HOME/.local/bin"

if [ "$1" = "--uninstall" ]; then
    systemctl --user disable --now battery-log.timer power-mode.service 2>/dev/null || true
    rm -f "$UNITS"/battery-log.{service,timer} "$UNITS"/power-mode.service "$BIN/batreport"
    systemctl --user daemon-reload
    echo "Uninstalled. Your readings are still in $DIR/battery.csv"
    exit 0
fi

ls /sys/class/power_supply/BAT* >/dev/null 2>&1 || { echo "No battery found — is this a laptop?"; exit 1; }
command -v python3 >/dev/null || { echo "python3 is required"; exit 1; }

mkdir -p "$UNITS" "$BIN"
chmod +x "$DIR/batlog.py" "$DIR/power-mode.sh"
ln -sf "$DIR/batlog.py" "$BIN/batreport"

# Point the units at wherever this folder was cloned
for u in battery-log.service battery-log.timer power-mode.service; do
    sed "s#%h/battery-monitor#$DIR#g" "$DIR/systemd/$u" > "$UNITS/$u"
done

systemctl --user daemon-reload
systemctl --user enable --now battery-log.timer
echo "✓ Battery logging every 2 minutes. Run 'batreport' to see the report."

if [ "$1" != "--no-saver" ]; then
    if command -v powerprofilesctl >/dev/null && command -v gsettings >/dev/null; then
        systemctl --user enable --now power-mode.service
        echo "✓ Battery saver: on battery → Power Saver, brightness ≤60%, screen off after 5 min."
    else
        echo "! Battery saver skipped: needs GNOME and power-profiles-daemon."
    fi
fi
case ":$PATH:" in *":$BIN:"*) ;; *) echo "! Add $BIN to your PATH to use 'batreport'." ;; esac
