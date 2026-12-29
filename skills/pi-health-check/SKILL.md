---
name: pi-health-check
description: Use when asked for a Pi health check or status.
version: 1.0.0
author: codefreez (Hermes agent)
license: MIT
metadata:
  hermes:
    tags: [pi, health, system-status, ops]
    related_skills: []
---

# Pi Health Check

One-screen health check for the Raspberry Pi 5 running Hermes headless (works on any
Linux box; Pi-only values degrade gracefully).

## When to use

- "Pi health check", "system status", "how is the Pi doing", "check the box"
- First thing after the Pi boots headless on new WiFi (e.g. arriving at Kiilopää)
- Before a demo, and after any reboot or power cut

## Steps (run as one batch, then summarise)

```bash
hostname; uptime -p 2>/dev/null || uptime
vcgencmd measure_temp 2>/dev/null || awk '{printf "%.1f C", $1/1000}' /sys/class/thermal/thermal_zone0/temp 2>/dev/null || echo "temp n/a"
cat /sys/class/hwmon/hwmon*/fan1_input 2>/dev/null | head -1 || echo "fan n/a"
df -h / | tail -1; df -h /opt/data 2>/dev/null | tail -1
hermes cron list 2>/dev/null | head -20 || cat ~/.hermes/cron/jobs.json 2>/dev/null | head -20
systemctl --user is-active hermes 2>/dev/null || (pgrep -f "hermes gateway" >/dev/null && echo "gateway running (no systemd unit)")
ollama ps 2>/dev/null | tail -2 || true
```

## Output format — 6 short lines, nothing else

```
Host: <hostname> · up <uptime>
Temp: <temp> °C · fan <rpm> RPM     (fan 0 RPM is normal below ~50 °C)
Disk: / <used/free>% · /opt/data <used/free>%   (skip line if path absent)
Crons: <n> jobs — <name1>, <name2>, …
Gateway: <active|inactive|running>
Models: <loaded model(s) or 'none'>
```

Then ONE flag line only if something is wrong: temp > 75 °C, disk < 10 % free, gateway
inactive, or a cron job in error state.

## Pitfalls

- `vcgencmd` exists only on Raspberry Pi — always fall back to the thermal zone file.
- **Fan 0 RPM at idle is correct**, not a fault: the Pi 5 curve starts around 50 °C. Only
alarm if temp > 75 °C and RPM stays 0.
- `/opt/data` is the *hosted* Hermes path; on the Pi it's `/home/<user>/.hermes`. Skip
the line when the path does not exist rather than inventing numbers.
- Keep it to 6 lines. This skill's job is a glance, not a report — the agent's own Day 9
tip: instructions, not essays.

## Notes

- Disk matters double on SD cards: below ~10 % free, writes slow down badly and SQLite
  (Hermes state) gets cranky. The SSD migration removes that cliff.
- If gateway is inactive, try `systemctl --user start hermes` and re-check once.