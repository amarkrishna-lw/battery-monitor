# Battery monitor for Linux laptops

Find out where your battery goes, including how much it loses while the laptop
is **switched off**, and switch to a battery-saver mode automatically when you
unplug.

- **Logs** charge and power draw every 2 minutes.
- **`batreport`** shows: current draw and time left, battery health, average
  draw while on battery, and the % lost during each shutdown or sleep (flagged
  when it is draining abnormally).
- **Notifications** when the battery drained while off, when it is low (15 %),
  or when the laptop draws more than 20 W on battery.
- **Battery saver** (GNOME only): on battery it switches to the Power Saver
  profile, caps brightness at 60 % and blanks the screen after 5 idle minutes,
  then restores your own settings when you plug back in.

Everything runs as your user — no sudo, nothing installed system-wide.

## Install

```bash
git clone https://github.com/amarkrishna-lw/battery-monitor ~/battery-monitor
~/battery-monitor/install.sh
```

Options: `--no-saver` (logging and report only), `--uninstall`.

Requirements: Python 3 and systemd. The battery saver also needs GNOME with
`power-profiles-daemon` (default on Ubuntu 22.04+ and Fedora).

## Use

```bash
batreport
```

Example:

```
== Right now ==
  18%  (8.4 of 47.6 Wh)  status: Charging  charger: plugged in
  Battery health: 93% of original capacity, cycles: 46
  Charging at 37.1 W  →  full in about 1h 03m

== While in use on battery (last 7 days) ==
  Average draw 9.8 W  →  a full charge lasts about 4h 51m

== While switched off or asleep ==
  2026-12-09 07:10 → 2026-12-11 07:12  off  48.0 h   80% →  10%  lost 70% (1.46%/h)   ⚠ draining
  (A healthy laptop that is fully off loses under ~0.1%/h.)
```

The drain-while-off section fills in after your first shutdown. Readings are
kept in `battery.csv` in the install folder.

To change the battery-saver brightness, screen timeout or check interval, edit
the variables at the top of `power-mode.sh`, then
`systemctl --user restart power-mode`.

## Battery dies while the laptop is off?

If `batreport` shows more than ~0.1 %/h lost while off, something is still
drawing power after shutdown. Common causes, set in the BIOS/UEFI setup:

- **USB charging while off** — called *USB Legacy Port Charging* (HP),
  *PowerShare* (Dell), *Always On USB* (Lenovo). Disable it, or unplug USB
  devices before shutting down.
- **Wake On LAN** — keeps the network card powered. Disable unless your IT
  team wakes your machine remotely.

On HP laptops these are under **F10 → Advanced → Port Options /
Built-in Device Options**.

## Files

| File | Purpose |
|---|---|
| `batlog.py` | `log` saves a reading, `report` prints the report (`batreport`). |
| `power-mode.sh` | Battery saver service. |
| `install.sh` | Installs/uninstalls the user services and `batreport`. |
| `systemd/` | `battery-log.timer` (every 2 min) and `power-mode.service`. |

## License

[MIT](LICENSE)
