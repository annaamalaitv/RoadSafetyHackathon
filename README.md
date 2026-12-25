# SpeedGap

**Finding where a road invites a speed its people can't survive, and when.**

Road Safety Hackathon 2027 · Theme: **Safer speeds on rural roads and highways** · Site: Tambaram Eastern Bypass at SSM Nagar, Chengalpattu district, Tamil Nadu

![dashboard](docs/img/dashboard_full.png)

> Demo video: [Google Drive link: DEMO_VIDEO_LINK](DEMO_VIDEO_LINK) (draft also in [`docs/demo_video.mp4`](docs/demo_video.mp4)) · Pitch deck: [`docs/pdf/pitch_deck.pdf`](docs/pdf/pitch_deck.pdf) · Idea submission: [`docs/pdf/idea_submission.pdf`](docs/pdf/idea_submission.pdf) · Dashboard: open [`outputs/dashboard.html`](outputs/dashboard.html) in any browser

---

## 1. Theme and problem

**Theme:** safer speeds on rural roads and highways.

New bypasses around our cities are built like highways: wide, straight and divided. The land on both sides is not highway land. It is houses, schools and shops, and people have to cross. The Tambaram Eastern Bypass is 3 + 3 lanes, divided, with a 40 km/h sign (that is how OpenStreetMap has it tagged). It runs right between the SSM Nagar apartments and the school on the other side. Every school morning children cross it. At night people drive rash on it.

A signal came up at the Mahathma Gandhi Road junction and it fixed a lot. But it came after years of the problem sitting there, and a signal only protects the few metres around it. Nobody measures *where* and *when* a road's speed is higher than what a person can survive. So fixes come late, and in the wrong place.

**The exact problem:** on roads that are built for speed but lived next to, there is no cheap way to find the stretches and hours where traffic speed is above the survivable speed for people crossing. That is why speed control comes only after complaints or deaths.

## 2. Solution overview

SpeedGap turns a phone video and an OpenStreetMap export into a ranked map of risk along a road, hour by hour. It also lets you test a fix before anyone builds it.

**Who uses it:** the District Road Safety Committee, the city corporation and the Highways Department to decide where to put crossings, humps and signals; traffic police to place enforcement; residents' associations to back a request with numbers instead of only letters.

**What you get**
- a **risk clock**: every 50 m stretch × five time windows (school morning, daytime, school evening, evening, night)
- for each stretch: crossing demand, school pull, survivable speed, traffic speed, the gap, the death risk if hit, and the walk to the nearest signal
- **measured** speeds, crossings and near-misses from roadside video
- a **what-if** panel: cap the speed on a stretch, add a crossing, make the signal hold at night, and see the change in risk

## 3. How it works

```
 phone video ──► YOLO (fine-tuned on Chennai traffic) ──► ByteTrack ──► homography ──► speeds, crossings, PET near-misses ─┐
 phone GPS log ─────────────────────────────────────────────────────────────────────► floating-car speeds per stretch ───┤
                                                                                                                          ▼
 OpenStreetMap ──► road centreline, 50 m stretches, junctions ─┐                                              gap = traffic speed − survivable speed
 UDISE+ schools ──► schools on each side ──────────────────────┼──► crossing demand ──► Safe System speed ──►  risk = gap × exposure × injury curve
 field facts (signal) ─────────────────────────────────────────┘                                                         │
                                                                                                                          ▼
                                                                                   dashboard.html (map, profile, risk clock, what-if)
```

**Reading the land** (`speedgap/geo.py`, `speedgap/analyse.py`). The bypass is mapped as two one-way carriageways, so we chain each direction and average them into one centreline. Then we cut it into 50 m stretches. Every building is weighted (an apartment block counts more than a house) and every school gets a weight, with a distance decay of 150 m. We keep left-side and right-side sums apart. **Crossing demand** is √(left × right): you need people on one side *and* a reason to be on the other. **School pull** is the same idea, with the school on one side and homes on the other.

**Survivable speed** (Safe System thresholds). 30 km/h where people mix with traffic (demand ≥ 0.2), 50 km/h at junctions, 70 km/h with occasional crossers, 100 km/h with nothing on the roadside. In the school windows, stretches with school pull ≥ 0.25 drop to 30.

**Traffic speed.** It comes from video (`speedgap/video/analyse.py`) or a GPS drive (`speedgap/drive.py`). Until we have field data for a stretch and window, the config holds provisional values, and the dashboard shows a badge for that.

**Risk.** For each stretch and window: death risk if hit at the traffic speed (Rosén & Sander, 2009), minus the same at the survivable speed, times exposure (people on foot in that window × demand). Inside the signal's reach, crossings in a protected phase are taken off (85% by day; at night it is a parameter, because people jump the red). The day total ranks the stretches.

**Video** (`speedgap/video/analyse.py`):
1. A **YOLO11n detector fine-tuned on the Chennai Traffic Dataset**, with 6 classes: bicycle, two-wheeler, car, bus, pedestrian, auto.
2. **ByteTrack** for track IDs.
3. A **homography** from 4+ points marked on the road (lane width, kerb, markings) to metres.
4. **Speed** = Theil–Sen slope of distance against time along each track, so a few bad boxes don't spoil it.
5. **Crossing** = a pedestrian track that covers more than 60% of the carriageway width.
6. **Near-miss** = post-encroachment time (PET) between a pedestrian and a vehicle in the same 2 m × 2 m patch. Under 1.5 s counts as serious.

## 4. Setup and run

Python 3.10+. A GPU is not needed.

```bash
git clone https://github.com/<you>/roadsafetyhackathon.git
cd roadsafetyhackathon
pip install -r requirements.txt

# 1. site model on the bundled OSM export -> data/processed/site_analysis.json
python -m speedgap.analyse --config configs/perungalathur.yaml

# 2. dashboard -> outputs/dashboard.html (open in a browser)
python -m speedgap.dashboard

# 3. tests
python -m pytest -q
```

**Field video** (one clip per time window):
```bash
# mark 4+ road points in the first frame and save configs/calib_<spot>.json (see docs/field_guide.md)
python -m speedgap.video.analyse --video field/ssm_signal_am.mp4 --calib configs/calib_ssm_signal.json \
       --window school_am --out outputs/video_ssm_am --render
python -m speedgap.analyse && python -m speedgap.dashboard      # measured speeds now replace provisional ones
```

**GPS drive:** log a GPX at 1 Hz while driving with the traffic:
```bash
python -m speedgap.drive --gpx field/drive_night.gpx
```

**Retrain the detector** on the Chennai Traffic Dataset:
```bash
python scripts/train_detector.py --images <train dir> --labels <labels dir> --epochs 30
```

**Rebuild the documents:** `python scripts/snap_dashboard.py && python scripts/build_deck.py && python scripts/build_docs.py docs/idea_submission.md`

**A new site:** export the area from openstreetmap.org, copy `configs/perungalathur.yaml`, change `osm_file` and `road_name`, and add any signals OSM doesn't have under `field_facts`.

## 5. Data and components

| Data | Use | Source / licence |
|---|---|---|
| OpenStreetMap export of the site (`data/raw/map.osm`) | road, junctions, buildings, schools | © OpenStreetMap contributors, ODbL |
| UDISE+ basic details of schools (filtered to the site, `data/raw/udise_schools_site.csv`) | school locations | Ministry of Education via India Data Portal, Open Government Licence India |
| Chennai Traffic Dataset (1,855 labelled frames, 6 classes) | detector fine-tuning | [Zenodo record 21545806](https://zenodo.org/records/21545806). Not redistributed here; download it from Zenodo |
| Field video and GPS from the SSM Nagar signal | measured speeds, crossings, near-misses | our own |
| Tamil Nadu Road Accident Analysis 2023 | evidence | TN State Transport Authority |

| Component | Choice |
|---|---|
| Detector | Ultralytics YOLO11n, fine-tuned (`models/speedgap_chennai_yolo11n.pt`) |
| Tracker | ByteTrack (built into Ultralytics) |
| Geometry | NumPy, SciPy, own OSM reader (no GDAL needed) |
| Injury models | Rosén & Sander (2009) pedestrian fatality curve; Nilsson power model |
| Dashboard | single HTML file with Leaflet inlined, so it works offline (OSM tiles load when online) |

**Cost:** ₹0 in software. Hardware is a phone and a laptop.

## 6. Results

### Site model: Tambaram Eastern Bypass, 1,570 m inside the export, 31 stretches

- **The signal sits off the desire line.** Crossing demand peaks at **750–800 m**, where SSM Nagar's apartment blocks face the school campus. That is about **120 m east of the signal**. Only **26%** of the stretch's crossing demand falls inside the signal's reach (±75 m). From the top stretch, a legal crossing is a **~240 m** walk to the signal and back, about 4 minutes for a child.
- **Night has the widest gap.** On the top stretch the survivable speed is 30 km/h. At a night speed of 75 km/h (provisional), a pedestrian hit has about a **46%** chance of dying, against **1.5%** at 30.
- **What-if:** capping the top stretch (500–1,050 m) at 40 km/h and making the signal hold at night cuts the modelled daily pedestrian death risk by about **three quarters** (see the dashboard).
- Stretches inside the Air Force Station land (0–400 m) have no roadside activity. SpeedGap leaves them alone instead of crying wolf.

### Detector (held-out frames, split by time so near-duplicate frames don't leak)

| class | AP@50 | AP@50-95 | instances (held-out) |
|---|---|---|---|
| bicycle | 0.452 | 0.196 | 75 |
| two wheeler | 0.666 | 0.366 | 583 |
| car | 0.832 | 0.656 | 294 |
| bus | 0.605 | 0.444 | 90 |
| pedestrian | 0.789 | 0.525 | 707 |
| auto rickshaw | 0.79 | 0.629 | 241 |
| **all** | **0.689** | **0.469** | precision 0.677, recall 0.641 |

YOLO11n, 1575 train / 280 held-out frames, 640 px, trained on a 2-core CPU (one full epoch, then three with the backbone frozen). Inference is about 55.2 ms a frame on CPU, so a 15-minute clip at 15 fps takes roughly 12 minutes on a laptop.
Pedestrians (0.79) and autos (0.79) are the strongest classes. Bicycles are weakest (0.45, only 75 examples). More epochs on a GPU should lift all of them.

![detections](docs/img/detections.png)

### Speed and near-miss maths

`tests/test_core.py`:
- synthetic tracks with known speeds come back within **2%** (clean) and **±6 km/h** (with ±0.3 m jitter)
- a scripted pedestrian–car pass gives the right PET
- a synthetic GPS drive at 60 km/h comes back at 60 ± 2 km/h on every stretch

### Field video

Not yet collected. The video module (`speedgap/video/analyse.py`) and the GPS module (`speedgap/drive.py`) are built and tested on synthetic data with known answers, and on an end-to-end smoke run. The next step is filming at the SSM Nagar signal in the school morning and at night. Until then, the traffic speeds in the site model are **provisional** and are marked as such everywhere (config, dashboard badge, deck). See [`docs/field_guide.md`](docs/field_guide.md) for how to shoot and process the clips.

### Where it fails, honestly

- **Speeds are provisional** until field video or GPS covers a stretch and window. The ranking of stretches depends mostly on the land (demand, school pull), but the size of the gap depends on speed.
- **Building weights are a proxy** for how many people live there. OSM doesn't hold floor counts or unit counts.
- **Monocular speed** needs a decent calibration. With 4 points about 20 m apart, expect ±10% at the far end of the frame.
- **Night video:** the detector was trained on daytime frames, so recall drops in the dark, and that is exactly when the gap is widest. A night model is on the roadmap.
- **No truck class:** the Chennai dataset has no truck label, so lorries are missed and their speeds aren't counted. A COCO "truck" pass or a few hundred labelled lorry frames would fix it.
- **Riders vs walkers:** the dataset labels riders as "pedestrian". We drop any person whose feet sit inside a two-wheeler, bicycle or auto box, so riders aren't counted as crossings or near-misses (tested in `tests/test_core.py`).
- **No crash points:** iRAD data isn't public, so we can't yet check the ranking against where people were actually hit.
- **Unmapped facts:** the signal at Mahathma Gandhi Road isn't in OSM. We add field facts in the config, and we will add it to OSM itself.

## 7. Demo and pitch links

- Demo video (2 min): [Google Drive link: DEMO_VIDEO_LINK](DEMO_VIDEO_LINK) · draft render in [`docs/demo_video.mp4`](docs/demo_video.mp4)
- Full explainer of the method and code: [`docs/pdf/SpeedGap complete explainer.pdf`](docs/pdf/SpeedGap%20complete%20explainer.pdf)
- Pitch deck: [`docs/pdf/pitch_deck.pdf`](docs/pdf/pitch_deck.pdf)
- Idea submission (Card 01): [`docs/pdf/idea_submission.pdf`](docs/pdf/idea_submission.pdf)

## 8. Team

**Team SpeedGap**

| Who | Built |
|---|---|
| Annaamalai (B.Arch, IIT Kharagpur; micro-specialisation in AI and Applications) | idea, site model, crossing-demand method, dashboard, field study, detector training, documents |

---

### References
- MoRTH, *Road Accidents in India 2023*.
- Tamil Nadu State Transport Authority, *Road Accident Analysis in Tamil Nadu 2023 (Final)*.
- Rosén, E. & Sander, U. (2009). Pedestrian fatality risk as a function of car impact speed. *Accident Analysis & Prevention* 41(3), 536–542.
- Nilsson, G. (2004). *Traffic safety dimensions and the Power Model to describe the effect of speed on safety*. Lund University.
- Safe System speed thresholds: ITF/OECD (2016), *Zero Road Deaths and Serious Injuries*.
