# Finnish maps: symbols and getting a GPX

Reference for planning routes in Urho Kekkonen NP — what the symbols mean, and the three
verified ways to get a route out as a file.

## 1. Reading the map (Maanmittauslaitos maastokartta, retkikartta.fi, Luontoon.fi)

| Symbol | Meaning |
|---|---|
| **Dark filled triangles** — scattered | *louhikko* — boulder / block field |
| **Dark filled triangles** — dense | *kivikko* — rock field / rocky ground |
| **Grey shaded area** | *avokallio* — exposed bedrock |
| **Brown numbers** (405, 410, …) | contour **elevation labels** in metres (index contours). Water-surface heights print in blue |
| **Brown contour lines** | elevation; the interval depends on scale |
| **Blue line** | water; rapids (*koski*) use the same water symbol — not a warning |
| **Dashed line** | path / boundary |

**The triangles are terrain, not danger.** The official legend groups them as
*"avokallio, louhikko, kivikko, hietikko"* (exposed bedrock, boulder field, rock field, bare
sand). A row of them along a river corridor is simply the rocky bank of a gorge — normal in
Lapland.

**Finnish maastokartta carries no hazard symbols at all.** The only "VAROITUS" in the legend is
a legal disclaimer ("not for navigation"). Danger symbols live in **orienteering maps** (ISOM):
*jyrkänne* (unclimbable cliff), *kallionkolo / luola* (pit, cave), *ylipääsemätön suo* (impassable
marsh), *irtomaarinne* (loose earth bank), and purple **out-of-bounds / restricted areas**. Real
warnings about weak ice, currents or avalanche terrain come as Metsähallitus notices and signs,
not as map symbols.

Sources: MML maastokartta symbol legend; the retkikartta legend PDF; Luontoon.fi map pages;
ISOM 2017 orienteering spec for the hazard list (which is where the word "dangerous" actually
appears).

## 2. Getting a GPX — three verified paths

### A. Official trail, one click (best for a known route)
`luontoon.fi` → Urho Kekkonen NP → activity page → the trail → **Download GPX**.
Verified: "Latu Kiilopää–Rautulampi" (23 km) → 31 KB GPX 1.1, author "Exported from Luontoon.fi".
Trail pages look like `/fi/reitit/<slug>-<municipality>-<id>`; the English site works too.
How-to: `luontoon.fi/fi/artikkelit/lataa-gpx-jalki-ja-pysyt-reitilla`.

### B. Your own line, drawn in retkikartta (the trick worth knowing)
English UI: **`excursionmap.fi`** (FI: retkikartta.fi, SV: utflyktskarta.fi).

1. Map tools → **Measure distance**
2. Click the waypoints (running distance is shown)
3. **Double-click the last point** to finish the line
4. The **GPX** button (next to Undo / Quit) becomes active → click it → `measurement.gpx`
5. Do this *before* pressing Quit — quitting clears the drawn geometry

Only the measure tool exports: the **"Add your own markings"** tool has no GPX button at all,
and route (LineString) features in the info panel have none either. The line is freehand — it
does not snap to trails, so trace carefully or start from an official GPX.

### C. Whole network, scripted (for building our own card routes)

```bash
# 1. find winter routes: bbox = minX,minY,maxX,maxY in ETRS-TM35FIN
curl "https://retkikartta-api.anderscloud.com/api/search/?q=&lang=fi&ngsw-bypass=1&categories=99201,99202,99203&bbox=505000,7570000,525000,7590000&page_size=50&page=1"
# 2. download a route as GPX (feature_id comes from the search result)
curl -O "https://retkikartta-api.anderscloud.com/downloads/gpx/routes/192153?lang=fi"
```

Categories: `99201` winter excursion route, `99202` ski trail (classic style), `99203` ski trail
(free style). Verified: route 192153 "Kiilopää–Rumakuru–Luulampi latukierros, perinteinen
hiihtotapa" → 35 KB, 444 track points, valid GPX 1.1.

**Do not use the host printed in the website's own GPX link**
(`retkikartta-qa-api.anderscloud.com`) — that staging host is dead (504) and the download fails.
Use `retkikartta-api.anderscloud.com`.

## 3. Other sources

- **Polkuopas.fi** — per-route and per-collection GPX download (Metsähallitus data, free, no
  login); some trails have no GPX. UI is Finnish-only.
- **LIPAS open data** (CC BY 4.0, University of Jyväskylä): WFS at
  `lipas.cc.jyu.fi/geoserver/lipas/ows`, layers `lipas:lipas_4402_latu` (ski trails) and
  `lipas:retkikartta_reitit`. Geometry arrives in EPSG:3067 as many short segments — reproject
  to WGS84 and merge.
- **Karttaselain** (app, FI/SV/EN) — the only option here that also *plans* a new route and
  imports/exports GPX; offline maps need the paid Plus tier.
- **Attribution**: Metsähallitus / MML / LIPAS — name the source on the card when you re-publish
  a track.
