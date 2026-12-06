# Kindle 4 NT E-Ink Home Dashboard

A low-power, always-on e-ink home dashboard running on a jailbroken **Kindle 4 Non-Touch (K4 NT)**. It displays live Brentwood train departures, local weather bands, Intelligent Octopus Go (IOG) cheap-rate windows, and Hypervolt EV charger status.

---

## 🏗️ System Architecture

Because legacy Kindles (circa 2011) have limited RAM, minimal BusyBox shells, and outdated SSL/TLS root certificates, all data fetching and image rendering are offloaded to a Python backend:

```text
[APIs: Trains, Weather, Octopus, Hypervolt]
                     │
                     ▼
   [Python Backend (Poetry / Pillow)]  ──► Local Dev: tkinter E-Ink Previewer
   (Renders 800x600 / 600x800 Grayscale PNG)
                     │
                     ▼  (gcloud storage cp)
     [Google Cloud Storage (GCS) Bucket]
     (Public Read via Plain HTTP — no TLS)
                     │
                     ▼  (wget every 5 mins)
        [Kindle 4 NT (/mnt/us/dashboard.sh)]
        (Checks powerd sleep state → eips draw)
```

1. **Backend & Renderer (PC / GCP Free Tier):** A Python project managed with **Poetry** fetches live data, formats it for an e-ink display using **Pillow** (16-level grayscale `"L"` mode), and uploads the resulting PNG to Google Cloud Storage.
2. **Delivery (Google Cloud Storage):** Hosted in a publicly readable GCS bucket (`allUsers` with `roles/storage.objectViewer`) and fetched over **plain `http://`** (`http://storage.googleapis.com/<bucket>/dashboard.png`) to bypass broken TLS/SSL certificate validation on the Kindle 4.
3. **Client (Kindle 4 NT):** A lightweight shell script (`/mnt/us/dashboard.sh`) triggered on a schedule verifies the Kindle is asleep (screensaver active), downloads the image atomically, and renders it directly to the framebuffer via `eips`.

---

## 🛠️ Kindle 4 NT Setup & Troubleshooting Guide

Setting up a Kindle 4 NT on modern Windows 11 involves several well-known traps. Follow these steps and tips to avoid common roadblocks:

### 1. Jailbreak & USBNetwork Installation
1. **Jailbreak** the Kindle 4 NT and install **KUAL** / **USBNetwork** (`update_usbnetwork_*_k4_install.bin`).
2. **CRITICAL — Use "Update Your Kindle", NOT Restart:** Copy the `.bin` installer to the root of the Kindle USB drive, eject, and trigger installation via **Menu → Settings → Menu → Update Your Kindle**. Simply restarting the device will not execute the installer.
3. **Verify K4 Config (`/usbnet/etc/config`):** While in USB Mass Storage mode, ensure `/usbnet/etc/config` uses **UNIX (`LF`) line endings** (modern Windows 11 Notepad supports `LF` natively) and includes:
   ```sh
   HOST_IP=192.168.15.201
   KINDLE_IP=192.168.15.244
   USE_VOLUMD="true"   # Crucial on K4 to prevent USB enumeration freezes
   K3_WIFI="true"      # Legacy flag name; enables SSH over Wi-Fi on K4 too
   ```

### 2. Enabling Debug & USBNetwork Mode
On the Kindle Home screen, open the search bar (press the keyboard button) and enter these commands one by one:
1. `;debugOn` (press Enter)
2. `~usbNetwork` (press Enter — note the `~` prefix on FW 4.x)
3. `;debugOff` (when finished)

### 3. Windows 11 RNDIS Driver & Networking Workarounds
Windows 11 rarely auto-detects the Kindle's RNDIS USB gadget adapter.

* **Manual RNDIS Driver Force:**
  1. Plug in the Kindle in `usbNetwork` mode and open **Device Manager** (`Win + X`).
  2. Look under *Other devices* or *Universal Serial Bus controllers* for an **Unknown Device** / `USB\VID_0525&PID_A4A2` (with a yellow `!`).
  3. Right-click → **Update driver** → **Browse my computer** → **Let me pick from a list** → **Network adapters**.
  4. Select **Manufacturer:** `Microsoft` → **Model:** `Remote NDIS Compatible Device` (ignore unsigned driver warnings).
  5. Open `ncpa.cpl`, find the new adapter, open **IPv4 Properties**, and set a static IP:
     * **IP address:** `192.168.15.201`
     * **Subnet mask:** `255.255.255.0` (leave Gateway & DNS blank)
* **Workaround A — Windows 11 Mobile Hotspot (Recommended for Wi-Fi SSH & Internet):**
  * Windows Internet Connection Sharing (ICS) often fails to route internet over the RNDIS USB cable. Instead, enable **Settings → Network & Internet → Mobile hotspot** (set band to **2.4 GHz**—the K4 does not support 5 GHz), connect the Kindle to it, and SSH to the IP assigned in the hotspot connected-devices list (e.g., `192.168.137.x`).
* **Workaround B — Live Linux USB:**
  * If Windows refuses to load the RNDIS driver, boot an older laptop or Live Linux USB (e.g., Xubuntu), run `sudo ip a add 192.168.15.201/24 dev usb0 && sudo ip link set usb0 up`, and SSH straight in.

### 4. SSH Login & System Clock Fix
1. Generate your Kindle's root password from its serial number (using `kindletool` or the online Kindle root password calculator).
2. Connect via PowerShell/Terminal:
   ```bash
   ssh root@192.168.15.244   # or your Wi-Fi IP
   ```
3. Set the system date (`MMDDHHMMYYYY`) and write it to the hardware clock:
   ```bash
   date 120600002026
   hwclock -w
   ```

### 5. Kindle BusyBox & Script Quirks
* **No `tac` or `wget --no-check-certificate`:** The K4 BusyBox environment lacks `tac` and modern TLS flags in `wget`. Always use plain `http://` URLs and standard `grep` / `tail` pipelines.
* **Line Endings (`CRLF` vs `LF`):** Pasting scripts into `vi` over Windows SSH can introduce `\r` characters. Clean scripts with:
  ```bash
  sed -i 's/\r$//' /mnt/us/dashboard.sh
  ```
* **Inverted `powerd` Sleep Logs:** On the K4 NT, parsing `/var/log/messages` for `powerd` state transitions (`ACTIVE` vs `SAVER`) logs `ACTIVE` as the final keyword *after* entering screensaver sleep. Test `grep powerd /var/log/messages | grep -o 'ACTIVE\|SAVER' | tail -1` on your device before automating.
* **E-Ink Ghosting (`eips -c`):** Calling `/usr/sbin/eips -g` alone updates quickly without a jarring flash, while `/usr/sbin/eips -c` performs a full-screen flash clear. Split the two (e.g., full clear every ~60 minutes, plain draw every 5 minutes).

---

## 📜 Kindle Client Script (`/mnt/us/dashboard.sh`)

```sh
#!/bin/sh

IMAGE_URL="http://storage.googleapis.com/kindle-dashboard-480518-images/dashboard.png"
IMAGE_PATH="/mnt/us/dashboard.png"
TMP_PATH="/mnt/us/dashboard.tmp"
COUNT_FILE="/tmp/dash_cycles"

# Check powerd state (inverted on K4 NT: 'ACTIVE' = asleep/screensaver showing)
LAST_STATE=$(grep powerd /var/log/messages | grep -o 'ACTIVE\|SAVER' | tail -1)

if [ "$LAST_STATE" = "ACTIVE" ]; then
    # Atomic download: only replace image if wget succeeds and file is non-empty
    if wget -q -T 15 -O "$TMP_PATH" "$IMAGE_URL" && [ -s "$TMP_PATH" ]; then
        mv "$TMP_PATH" "$IMAGE_PATH"

        COUNT=0
        [ -f "$COUNT_FILE" ] && COUNT=$(cat "$COUNT_FILE")
        COUNT=$((COUNT + 1))

        # Full flash clear every 12 cycles (~1 hour at 5-min cadence) to remove ghosting
        if [ "$((COUNT % 12))" -eq 1 ]; then
            /usr/sbin/eips -c
        fi
        /usr/sbin/eips -g "$IMAGE_PATH"
        echo "$COUNT" > "$COUNT_FILE"
    else
        rm -f "$TMP_PATH"
    fi
fi
```

---

## 🔌 Proposed APIs & Data Sources

| Domain | Source / API | Notes & Rate Limits |
| :--- | :--- | :--- |
| **Energy Tariff & Smart Slots** | **Octopus Energy GraphQL & REST APIs** (`api.octopus.energy`) | Fetches **Intelligent Octopus Go (IOG)** dynamic smart-charging dispatches via GraphQL + fixed `23:30–05:30` off-peak window. **Limit:** 100 requests/hour across account. |
| **EV Charger State** | **Hypervolt Cloud API** (`api.hypervolt.co.uk`) | Unofficial cloud REST/WebSocket endpoints (referenced via `gndean/home-assistant-hypervolt-charger`). Detects active charging (kW / Boost mode) to flag unintended peak-rate charging. |
| **Train Departures** | **National Rail Darwin / OpenLDBWS** (or TransportAPI / Huxley2) | Live departures from **Brentwood** station (`BRE`), filtered for catchable trains (`>= 6 min` walk cutoff). |
| **Local Weather** | **Open-Meteo API** or **Met Office DataHub** | Brentwood forecast grouped into 2–3 hour bands (temperature, precipitation probability, weather icons). |
| **Image Hosting** | **Google Cloud Storage (GCS)** | Public bucket (`europe-west2` or `US`), served over plain `http://` with short `Cache-Control` headers. |