# Getting the Pi online in Finland (no WiFi password needed)

Written for THIS Pi as it is packed today: hostname `codefreeze`, user
`hansamann`, SSH enabled, NetworkManager with two autoconnect DHCP profiles
(`netplan-eth0` for the cable, `netplan-wlan0-FLAVOR` for the home WiFi).
Packed in the bag: micro-HDMI→TV cable, LAN cable + USB-C adapter (laptop
side; the Pi has a full-size port), Pi 5 + SSD.

The home WiFi profile (FLAVOR) stays configured — everything below is
additive and nothing needs the internet to configure. `sudo` prompts for
the Pi user password; nothing here is passwordless.

## Option 1 — hotel/room LAN port (try this first, zero config)

The Pi's eth0 profile is autoconnect + DHCP. If the room has a live LAN
port with DHCP and no captive portal, plugging the cable in is the whole
setup.

```bash
# on the Pi (TV console or ssh) — verify it worked:
nmcli dev status                 # eth0 should say "connected"
ip -4 addr show eth0             # should have a 10.x / 192.168.x address
ping -c3 1.1.1.1                 # internet reachable
```

If `nmcli dev status` shows eth0 as unavailable, check the port works with
the laptop instead (same cable, USB-C adapter) before blaming the Pi.

## Option 2 — direct laptop ⇄ Pi cable, then SSH (no room network needed)

For configuring WiFi, or as a fallback if the wall port is dead:

1. LAN cable: Pi ⇄ laptop (USB-C adapter on the laptop side).
2. Power the Pi, wait ~30 s. No DHCP server on a direct link → both ends
   fall back to link-local 169.254.x.x automatically.
3. From the laptop: `ssh hansamann@codefreeze.local`
   (mDNS works on Windows 10+, macOS, Linux — note the hostname is
   `codefreeze`, not `raspberrypi`).
   If `.local` doesn't resolve: `ping codefreeze.local`, or find the Pi's
   169.254 address with `arp -a` (laptop) after the link is up.
4. Then configure whichever network is available:

```bash
# rescan and list WiFi (works offline, it's just a radio scan):
nmcli dev wifi list

# connect to a WiFi network (password stays in your terminal, not in chat):
nmcli device wifi connect "SSID" password "the-password"

# or menu-driven, if you prefer:
nmtui
```

The new profile autoconnects from then on; the home WiFi is untouched.

## Option 3 — TV console (works with nothing but power)

micro-HDMI into the room TV + any USB keyboard → log in as `hansamann` →
`nmtui` → "Activate a connection". This is the fallback if SSH itself is
the problem.

## If there IS a captive portal after all

The Pi has no browser. The clean workaround: authenticate the portal on
the laptop or phone once, then share that authenticated connection to the
Pi as a hotspot (phone: Settings → Hotspot; laptop: mobile hotspot) and
connect the Pi to that with Option 2. Portals that are per-MAC-address
can also be defeated by cloning the laptop's MAC onto the Pi's wifi, but
the hotspot route is simpler — do that first.

## After any option: verify the stack came back

```bash
ping -c3 1.1.1.1                       # raw connectivity
systemctl --user status hermes-gateway # Matrix gateway (should be active)
rpi-connect status                     # remote shell back (needs internet)
cd ~/codefreeze-agent-kit && git pull  # repo up to date
```

The aurora watcher and its dry-run twin run 20:00–02:00 on their own once
the box is online. Note the space-weather gate needs the internet
(NOAA API): an offline Pi silently stays [SILENT] overnight — leave a
hotspot or the LAN port up on clear-sky nights.

## Before flying (optional, from home)

If a phone hotspot will be the fallback network, join the Pi to it once
now while it's convenient — the profile then autoconnects in Finland:

```bash
nmcli device wifi connect "YourHotspotSSID" password "..."
```
