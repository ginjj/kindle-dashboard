# Project Specification & TODO Roadmap

## 1. Functional Specification

### Display & Rendering Target
* **Hardware:** Kindle 4 Non-Touch (K4 NT), 600 × 800 native panel (configured for **800 × 600 landscape** dashboard layout with `16px` outer margin).
* **Color Depth:** 8-bit Grayscale (`"L"` mode in Pillow), quantized/designed for 16-level e-ink contrast (`#FFFFFF` background, high-contrast dark text/icons).
* **Refresh Cadence:** Every **5 minutes** (backend renders & uploads at `:00` seconds; Kindle fetches at `:30` seconds).
* **Ghosting Mitigation:** Standard draw (`eips -g`) on regular 5-minute ticks; full-screen flash clear (`eips -c`) once every 12 cycles (~60 minutes).

### Dashboard Content Zones
1. **Header / Status Bar:**
   * Current date/time and last successful render timestamp (`Updated HH:MM`).
   * System/connectivity health indicator.
2. **Train Departures (Brentwood):**
   * Bold `HH:MM` departure times, destination, platform, and delay/cancellation status.
   * **Catchability Filter:** Automatically excludes trains departing in `< 6 minutes` (accounting for the 4–5 minute walk to the station).
3. **Energy & EV Charging (Intelligent Octopus Go + Hypervolt):**
   * **Household Cheap-Rate Banner:** Clear `CHEAP RATE ACTIVE` vs `STANDARD RATE` state combining the guaranteed `23:30–05:30` window and dynamic IOG GraphQL smart slots (with end time, e.g., *"Cheap rate until 23:00 — good for washing/dryer"*, plus a 15–30 min safety buffer before slot expiry).
   * **Out-of-Slot Charge Alert:** Cross-checks Hypervolt live charging state (`kW` / active session) against Octopus cheap-rate windows. Displays a high-visibility warning (`CHARGE CHECK: PEAK?`) if the car is drawing power outside an off-peak/smart slot.
4. **Local Weather (Brentwood):**
   * Grouped into **2–3 hour bands** across the day showing temperature, rain chance, and high-contrast monochrome weather glyphs.

---

## 2. Project TODO & Roadmap

### Phase 1: Kindle Client & Cloud Storage (Completed ✅)
- [x] Jailbreak Kindle 4 NT and install USBNetwork (`USE_VOLUMD="true"`).
- [x] Configure SSH access and set accurate system/hardware clock (`hwclock -w`).
- [x] Create GCP project (`kindle-dashboard-480518`) and public GCS bucket (`kindle-dashboard-480518-images`) accessible via plain `http://`.
- [x] Write `/mnt/us/dashboard.sh` with inverted `powerd` sleep detection and atomic `wget` download.

### Phase 2: Local Dev & E-Ink Layout Engine (In Progress 🚧)
- [x] Initialize Python environment with **Poetry** and install `Pillow`.
- [x] Set up local `tkinter` e-ink previewer (`kindle_preview.py`) with 16-gray quantization and auto-reload.
- [ ] Design and implement the **800 × 600** landscape Pillow renderer (`16px` margin, grid layout, custom TTF fonts, monochrome icons).
- [ ] Verify `eips` orientation/rotation behavior on the physical Kindle 4 NT when pushing an 800 × 600 landscape PNG.

### Phase 3: Live Data Integrations
- [ ] **Octopus Energy Module:** Implement GraphQL authentication (`obtainKrakenToken`) and query active/upcoming IOG smart-charging dispatches + `23:30–05:30` window logic (respecting the 100 req/hr rate limit and 6-hour daily cap rules).
- [ ] **Hypervolt Module:** Implement `api.hypervolt.co.uk` authentication and status polling to read live charger power/state and detect out-of-slot peak charging.
- [ ] **Train Times Module:** Integrate Brentwood (`BRE`) live departures API with a `>= 6 min` walk-time cutoff filter.
- [ ] **Weather Module:** Integrate Brentwood forecast API and aggregate hourly data into 2–3 hour summary bands.
- [ ] Add graceful fallback/cached state handling so one failing API does not break the entire dashboard render.

### Phase 4: Automation & Production Deployment
- [ ] Configure atomic upload from Python (`gcloud storage cp` or `google-cloud-storage` Python SDK) with `Cache-Control: no-cache, max-age=60`.
- [ ] Finalize Kindle 5-minute timer/cron loop and verify wake/sleep reliability over 24+ hours (monitor battery drain vs. plugged-in operation).
- [ ] Deploy backend renderer to **GCP Always Free tier** (Cloud Run Job + Cloud Scheduler every 5 minutes, storing API keys in GCP Secret Manager).