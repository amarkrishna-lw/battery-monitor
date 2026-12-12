#!/usr/bin/env python3
"""Battery logger + report for Linux laptops.

  batlog.py log      append one reading to battery.csv (run by a systemd timer)
  batlog.py report   show current state, drain while in use, and drain while off
"""
import csv, glob, os, subprocess, sys, time
from datetime import datetime

BAT = (sorted(glob.glob("/sys/class/power_supply/BAT*")) or ["/sys/class/power_supply/BAT0"])[0]
DIR = os.path.dirname(os.path.realpath(__file__))
LOG = os.path.join(DIR, "battery.csv")
STATE = os.path.join(DIR, ".state")
GAP = 15 * 60          # readings further apart than this = laptop was off or asleep
LOW = 15               # warn at this % while discharging
HIGH_DRAW_W = 20       # warn if the laptop draws more than this on battery


def rd(name, default="0"):
    try:
        with open(os.path.join(BAT, name)) as f:
            return f.read().strip()
    except OSError:
        return default


def ac_online():
    import glob
    for p in glob.glob("/sys/class/power_supply/A*/online"):
        with open(p) as f:
            if f.read().strip() == "1":
                return 1
    return 0


def boot_id():
    with open("/proc/sys/kernel/random/boot_id") as f:
        return f.read().strip()


def notify(title, body):
    subprocess.run(["notify-send", "-a", "Battery monitor", "-i", "battery-caution", title, body],
                   stderr=subprocess.DEVNULL)


def read_rows():
    if not os.path.exists(LOG):
        return []
    with open(LOG) as f:
        return list(csv.DictReader(f))


def load_state():
    try:
        with open(STATE) as f:
            return dict(l.strip().split("=", 1) for l in f if "=" in l)
    except OSError:
        return {}


def save_state(s):
    with open(STATE, "w") as f:
        f.writelines(f"{k}={v}\n" for k, v in s.items())


def cmd_log():
    os.makedirs(DIR, exist_ok=True)
    rows = read_rows()
    now = int(time.time())
    row = {
        "epoch": now,
        "time": datetime.fromtimestamp(now).strftime("%Y-%m-%d %H:%M"),
        "boot": boot_id()[:8],
        "status": rd("status", "Unknown"),
        "pct": int(rd("capacity")),
        "wh": round(int(rd("energy_now")) / 1e6, 2),
        "watts": round(int(rd("power_now")) / 1e6, 2),
        "ac": ac_online(),
    }
    new = not os.path.exists(LOG)
    with open(LOG, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(row))
        if new:
            w.writeheader()
        w.writerow(row)

    st = load_state()
    # Drain while off: first reading of a new boot vs last reading of the previous one.
    if rows and rows[-1]["boot"] != row["boot"]:
        prev = rows[-1]
        lost = int(prev["pct"]) - row["pct"]
        hrs = (now - int(prev["epoch"])) / 3600
        if lost >= 3:
            notify("Battery drained while off",
                   f"Lost {lost}% in {hrs:.1f} h while switched off "
                   f"({prev['pct']}% → {row['pct']}%). Unplug USB devices before shutting down.")
    discharging = row["status"] == "Discharging"
    if discharging and row["pct"] <= LOW and st.get("low_warned") != row["boot"]:
        notify("Battery low", f"{row['pct']}% left — plug in the charger.")
        st["low_warned"] = row["boot"]
    if not discharging:
        st.pop("low_warned", None)
    if discharging and row["watts"] > HIGH_DRAW_W:
        if now - int(st.get("high_warned", 0)) > 3600:
            notify("High power use on battery",
                   f"Drawing {row['watts']} W — run 'batreport' to see what is using it.")
            st["high_warned"] = str(now)
    save_state(st)


def fmt_h(h):
    return f"{int(h)}h {int(round((h - int(h)) * 60)):02d}m"


def cmd_report():
    status = rd("status", "Unknown")
    pct = int(rd("capacity"))
    wh = int(rd("energy_now")) / 1e6
    full = int(rd("energy_full")) / 1e6
    design = int(rd("energy_full_design", "0")) / 1e6
    w = int(rd("power_now")) / 1e6
    print("== Right now ==")
    print(f"  {pct}%  ({wh:.1f} of {full:.1f} Wh)  status: {status}  charger: {'plugged in' if ac_online() else 'unplugged'}")
    if design:
        print(f"  Battery health: {full / design * 100:.0f}% of original capacity, cycles: {rd('cycle_count', '?')}")
    if w > 0:
        if status == "Discharging":
            print(f"  Using {w:.1f} W  →  about {fmt_h(wh / w)} left")
        elif status == "Charging":
            print(f"  Charging at {w:.1f} W  →  full in about {fmt_h((full - wh) / w)}")

    rows = read_rows()
    if len(rows) < 2:
        print("\nNot enough history yet — readings are taken every 2 minutes.")
        return
    for r in rows:
        r["epoch"] = int(r["epoch"]); r["pct"] = int(r["pct"]); r["watts"] = float(r["watts"])
        r["wh"] = float(r["wh"])

    day = time.time() - 7 * 86400
    # In-use drain: consecutive readings, same boot, both discharging, no big gap.
    used_wh = used_h = 0.0
    for a, b in zip(rows, rows[1:]):
        if a["epoch"] < day or a["boot"] != b["boot"] or b["epoch"] - a["epoch"] > GAP:
            continue
        if a["status"] == "Discharging" and b["status"] == "Discharging" and a["wh"] > b["wh"]:
            used_wh += a["wh"] - b["wh"]
            used_h += (b["epoch"] - a["epoch"]) / 3600
    print("\n== While in use on battery (last 7 days) ==")
    if used_h > 0.1:
        rate = used_wh / used_h
        print(f"  Average draw {rate:.1f} W  →  a full charge lasts about {fmt_h(full / rate)}")
    else:
        print("  No time on battery logged yet.")

    print("\n== While switched off or asleep ==")
    any_gap = False
    for a, b in zip(rows, rows[1:]):
        gap = b["epoch"] - a["epoch"]
        if gap <= GAP:
            continue
        any_gap = True
        hrs = gap / 3600
        lost = a["pct"] - b["pct"]
        kind = "off" if a["boot"] != b["boot"] else "asleep"
        per_h = lost / hrs if hrs else 0
        flag = "   ⚠ draining" if per_h >= 0.5 and lost > 0 else ""
        change = f"lost {lost}%" if lost > 0 else (f"gained {-lost}% (was charging)" if lost < 0 else "no change")
        print(f"  {a['time']} → {b['time']}  {kind} {hrs:5.1f} h  {a['pct']:3d}% → {b['pct']:3d}%  "
              f"{change} ({per_h:.2f}%/h){flag}")
    if not any_gap:
        print("  No shutdowns logged yet — check again after you next turn it off and on.")
    print("  (A healthy laptop that is fully off loses under ~0.1%/h.)")

    if status == "Discharging" and w > 12:
        print("\n== Top CPU users right now ==")
        out = subprocess.run(["ps", "-eo", "pcpu,comm", "--sort=-pcpu"], capture_output=True, text=True).stdout
        print("\n".join("  " + l for l in out.splitlines()[:8]))


if __name__ == "__main__":
    {"log": cmd_log, "report": cmd_report}.get(sys.argv[1] if len(sys.argv) > 1 else "report", cmd_report)()
