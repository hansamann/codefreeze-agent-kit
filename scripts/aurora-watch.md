# Aurora watch — the cron job

The ready-made watcher job for `aurora_capture.py`. Two ways to install it: let the
Pi's own Hermes create it (recommended — it can do the vision check), or a plain
crontab entry (no agent involved, script-only).

## Option A — ask the Pi's Hermes (recommended, includes the vision check)

Paste this into the Pi agent's Telegram or Matrix chat:

> Create a cron job called "aurora watch": run every 10 minutes between 20:00 and
> 02:00 (Europe/Helsinki). Each run: execute
> `python3 $HOME/codefreeze-agent-kit/scripts/aurora_capture.py`.
> If the exit code is 0, look at the captured image and decide whether it is really
> the aurora (not clouds lit by lamps or sensor noise). If yes, send me the image plus
> "AURORA OVER KIILOPÄÄ — look north". Otherwise reply with just "no aurora".
> Deliver to my Telegram.

What you get:

- **Tier 1 (script, every 10 min)**: cheap green-dominance + brightness screen. Fires
  only at night, exits 0 only on a *possible* aurora.
- **Tier 2 (the agent, on demand)**: when tier 1 fires, the agent looks at the actual
  image with a vision model and rejects clouds, lamp glow and sensor noise.
- **Delivery**: only real aurora reaches your phone — the agent stays silent otherwise,
  so the job doesn't spam you at 01:40 on a cloudy night.

Adjust the window to your latitude/season; `20:00–02:00` fits Lapland in January
(dark from ~15:00, aurora peak usually 21:00–01:00).

## Option B — plain crontab (no agent, no vision check)

```bash
crontab -e
```

```cron
# Aurora watch: capture every 10 min 20:00–02:00, log verdicts
*/10 20-23,0-2 * * * /usr/bin/python3 $HOME/codefreeze-agent-kit/scripts/aurora_capture.py --out $HOME/aurora/sky.jpg >> $HOME/aurora/watch.log 2>&1

# Then alert yourself on a positive verdict (edit the URL/hook to your own)
*/10 20-23,0-2 * * * grep -q '"verdict": "aurora"' $HOME/aurora/watch.log && curl -s "https://api.telegram.org/bot<TOKEN>/sendMessage?chat_id=<CHAT_ID>&text=AURORA%20OVER%20KIILOP%C3%84%C3%84"
```

Caveats for the plain route: `%` inside crontab lines must be escaped as `\%`; the
log-grep alert can double-fire (grep sees the whole file, not just the latest line);
and there is no cloud/noise rejection — expect false positives on moonlit nights.
That is exactly the work tier 2 does for you in Option A.

## Tuning after the first nights

`aurora_capture.py` keeps its thresholds at the top of the file:

| Constant | Default | Raise it if | Lower it if |
|---|---|---|---|
| `GREEN_RATIO_MIN` | 1.25 | you get alerts on plain night sky (noise) | faint auroras are being missed |
| `BRIGHT_MIN` | 6.0 | too many "dark" verdicts on real aurora | the script never leaves "dark" |
| `MOONLIT_MAX` | 60.0 | moonlit clouds keep landing in "too_bright" | bright auroras are rejected |
| `SKY_FRACTION` | 0.66 | trees/buildings fill the top of the frame | horizon glow matters in your window |

Log the JSON nightly for a week, then set thresholds from what you actually saw —
no default survives contact with a real sky.
