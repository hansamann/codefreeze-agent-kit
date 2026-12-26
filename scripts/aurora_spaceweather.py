#!/usr/bin/env python3
"""aurora_spaceweather.py — cross-check what the camera claims.

The camera can be fooled by a lamp, a lens flare or a green LED. Space weather
cannot be fooled, but it also cannot see through clouds and says nothing about
your specific patch of sky. The two together are much stronger than either:

  camera says "bright thing" + Kp/Kp-forecast says the aurora oval reaches
  your latitude  →  wake the user
  camera says "bright thing" + space weather says nothing is happening
                  →  almost certainly not aurora; don't wake anyone

Source: NOAA SWPC, no API key, public JSON.

    https://services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json
    https://services.swpc.noaa.gov/json/ovation_aurora_latest.json

Usage:
    python3 scripts/aurora_spaceweather.py                       # Kiilopää default
    python3 scripts/aurora_spaceweather.py --lat 68.42 --lon 27.41
    python3 scripts/aurora_spaceweather.py --json                # machine readable

Exit 0 when aurora is plausible at that location, 1 when it is not, so a cron
job can gate on it.
"""
import argparse
import json
import math
import sys
import urllib.request

KP_URL = ("https://services.swpc.noaa.gov/products/"
          "noaa-planetary-k-index-forecast.json")
OVATION_URL = "https://services.swpc.noaa.gov/json/ovation_aurora_latest.json"

# Kiilopää fell centre, Inari, Finnish Lapland — Codefreeze venue
DEFAULT_LAT, DEFAULT_LON = 68.42, 27.41


def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "aurora-watch/1.0"})
    with urllib.request.urlopen(req, timeout=45) as r:
        return json.load(r)


def kp_forecast():
    """[(time_tag, kp, observed|estimated|predicted)] — newest entries last.

    The endpoint has been served both as a list of dicts and as a
    header-row + list-of-lists; handle both instead of assuming one.
    """
    data = fetch_json(KP_URL)
    out = []
    for row in data:
        if isinstance(row, dict):
            try:
                out.append((row["time_tag"], float(row["kp"]),
                            str(row.get("observed") or row.get("source") or "")))
            except (KeyError, TypeError, ValueError):
                continue
        elif isinstance(row, (list, tuple)) and len(row) >= 3:
            if str(row[0]).lower() == "time_tag":
                continue
            try:
                out.append((str(row[0]), float(row[1]), str(row[2])))
            except (TypeError, ValueError):
                continue
    return out


def ovation_at(lat, lon):
    """Aurora probability (%) at the nearest OVATION grid cell."""
    d = fetch_json(OVATION_URL)
    coords = d.get("coordinates", [])
    best = None
    best_d = 1e9
    for item in coords:
        try:
            glon, glat, val = item[0], item[1], item[2]
        except (TypeError, ValueError):
            continue
        if abs(glat - lat) > 3 or abs(glon - lon) > 6:   # cheap prefilter
            continue
        dist = (glat - lat) ** 2 + (glon - lon) ** 2
        if dist < best_d:
            best_d, best = dist, (glat, glon, val)
    return {"forecast_time": d.get("Forecast Time"), "observation_time": d.get("Observation Time"),
            "grid_lat": best[0] if best else None, "grid_lon": best[1] if best else None,
            "aurora_prob": best[2] if best else None}


def kp_threshold_for(lat):
    """Rough Kp needed for the oval to reach this latitude.

    Rule of thumb: Kp 5 reaches ~55°, Kp 7 ~50°, Kp 9 ~45° geomagnetic; in
    Scandinavia the magnetic latitude is ~8-10° higher than geographic, so
    Kiilopää (68.4°N) is inside the oval at very low Kp. Deliberately
    conservative; tune from what you actually see on the trip.
    """
    return max(1.0, min(9.0, (78.0 - lat) / 3.0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lat", type=float, default=DEFAULT_LAT)
    ap.add_argument("--lon", type=float, default=DEFAULT_LON)
    ap.add_argument("--json", action="store_true", help="print JSON only")
    args = ap.parse_args()

    try:
        kp = kp_forecast()
        ov = ovation_at(args.lat, args.lon)
    except Exception as e:
        print(json.dumps({"error": f"space weather unavailable: {e}"}))
        return 2

    # last observed + the next few predicted 3-hour blocks
    observed = [k for k in kp if "observed" in str(k[2]).lower()]
    predicted = [k for k in kp if "predicted" in str(k[2]).lower()]
    last_obs = observed[-1] if observed else None
    next_pred = predicted[:4]
    peak = max([p[1] for p in next_pred], default=None)
    need = kp_threshold_for(args.lat)
    prob = ov["aurora_prob"]

    plausible = bool(
        (prob is not None and prob >= 10)
        or (peak is not None and peak >= need)
    )

    out = {
        "location": {"lat": args.lat, "lon": args.lon},
        "kp_last_observed": last_obs,
        "kp_next_predicted": next_pred,
        "kp_peak_next_12h": peak,
        "kp_needed_here": round(need, 1),
        "ovation_prob_pct": prob,
        "ovation_forecast_time": ov["forecast_time"],
        "aurora_plausible": plausible,
    }

    if args.json:
        print(json.dumps(out))
        return 0 if plausible else 1

    print(f"Location     {args.lat:.2f}, {args.lon:.2f}")
    if last_obs:
        print(f"Kp observed  {last_obs[1]:.2f}  ({last_obs[0]})")
    if next_pred:
        print("Kp forecast  " + ", ".join(f"{p[0][5:16]}={p[1]:.1f}" for p in next_pred))
    print(f"Kp needed    {need:.1f} (rule of thumb for this latitude)")
    print(f"OVATION      {prob}% aurora probability in the nearest grid cell"
          f" (forecast {ov['forecast_time']})")
    print(f"Verdict      {'AURORA PLAUSIBLE' if plausible else 'no aurora expected'}")
    return 0 if plausible else 1


if __name__ == "__main__":
    sys.exit(main())
