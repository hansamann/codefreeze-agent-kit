---
name: pi-health-check
description: "Use when I ask for a Pi health check or system status."
version: 1.0.0
author: Hermes Agent + hansamann
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [raspberry-pi, health, disk, temperature, cron, headless]
---

# Pi Health Check

One-shot status of this Raspberry Pi: identity, uptime, thermal state, power
throttling, disk headroom and whether the scheduled jobs survive.

## When to use

- "Check the Pi", "is the Pi healthy", "status", or after any reboot.
- First thing after arriving somewhere the Pi has been offline (conference,
  new Wi-Fi, cold cabin) — before trusting any cron job to have run.
- Before/after a heavy job (Ollama load, long capture loop) when heat or disk
  is the suspected cause.

## Run these, in one batch

```bash
hostname; uptime -p; date
vcgencmd measure_temp
tm=$(vcgencmd measure_temp | tr -dc '0-9.'); awk -v t="$tm" 'BEGIN{if(t>=75)print "WARN: hot",t"C"; else print "ok:",t"C"}'
vcgencmd get_throttled
```

```bash
df -h / | tail -1
df -h --output=target,pcent,avail 2>/dev/null | awk 'NR>1 && $2+0>=80 {print "WARN mount",$0}'
```

```bash
hermes cron list
```

## Judge it

- **Temperature**: under 70 C fine; 75–80 C is where a Pi 5 starts throttling.
- **`get_throttled`**: `throttled=0x0` is clean. Anything non-zero means
  under-voltage or a past throttle event — read the hex, do not just repeat it.
  On the Lapland trip this is the number that catches a bad power supply.
- **Disk**: report free space on `/`. Warn at 80% used; at 90% say plainly that
  captures, models and `/var/log` need clearing before it fills.
- **Cron**: an empty list is a finding, not a non-answer — say so.

## Report

Four short lines: host + uptime + time, temperature (with judgement), disk free,
and the count of cron jobs with their names. Flag WARN items first. No essays,
no restating the commands.

## Not this host's paths

`/opt/data` does not exist on this Pi — root is the SD card. If a data mount
appears later (USB SSD migration, `docs/pi-storage-migration.md`), add it to the
`df` line rather than hardcoding a path that may be absent.
