# SpeedGap

**Locating the gap between operating speed and survivable speed on urban-fringe arterials.**

Road Safety Hackathon 2027. Theme: safer speeds on rural roads and highways. Study site: Tambaram Eastern Bypass at SSM Nagar, Chengalpattu district, Tamil Nadu.

![dashboard](docs/img/dashboard_full.png)

Demo video: [Google Drive link: DEMO_VIDEO_LINK](DEMO_VIDEO_LINK) (draft render: [`docs/demo_video.mp4`](docs/demo_video.mp4)). Pitch deck: [`docs/pdf/pitch_deck.pdf`](docs/pdf/pitch_deck.pdf). Idea submission: [`docs/pdf/idea_submission.pdf`](docs/pdf/idea_submission.pdf). Dashboard: [`outputs/dashboard.html`](outputs/dashboard.html), which opens in any browser without a server.

---

## 1. Theme and problem

The project addresses the theme *safer speeds on rural roads and highways*. Bypasses on the urban fringe of Chennai are built to highway geometry but pass between residential and educational land uses. The Tambaram Eastern Bypass is mapped in OpenStreetMap as two one-way carriageways of three lanes each with a posted limit of 40 km/h. It separates the SSM Nagar apartments from Srimathi Sundaravalli Memorial School and a college campus, so children cross it every school morning, and operating speeds rise after 21:00 when traffic is free-flowing. A signal installed at the Mahathma Gandhi Road junction after several years of resident complaints protects crossings at that point only.

**Problem statement.** Pedestrians on such corridors cross traffic whose operating speed exceeds the impact speed they can be expected to survive. No routine, low-cost method locates the segments and times of day at which this speed gap coincides with pedestrian exposure. Countermeasures are therefore installed reactively and often at locations offset from the actual crossing demand.

## 2. Solution overview

SpeedGap divides a corridor into 50 m segments and computes, for each segment and each of five time windows, the difference between the 85th-percentile operating speed and the survivable speed, weighted by pedestrian exposure. The inputs are an OpenStreetMap export, the UDISE+ school register, and roadside video or a GPS floating-car log. The outputs are a ranked list of segments, a segment-by-time risk matrix, and a counterfactual module that evaluates a speed cap, an additional signalised crossing, or full night-time signal compliance before construction.

The intended users are the District Road Safety Committee, the city corporation and the State Highways Department, which select the location and type of countermeasure; traffic police, who site enforcement; and residents' associations, which can support requests with quantitative evidence.

## 3. How it works

```
 roadside video ─► YOLO11n (fine-tuned, Chennai) ─► ByteTrack ─► homography ─► speeds, crossings, PET ─┐
 GPS log ──────────────────────────────────────────────────────────────────► floating-car speeds ─────┤
                                                                                                       ▼
 OpenStreetMap ─► centreline, 50 m segments, junctions ─┐                                     V85 per segment and window
 UDISE+ schools ─► schools on each side ────────────────┼─► crossing demand ─► survivable speed ─► risk R
 field facts (signal) ──────────────────────────────────┘                                              │
                                                                                                       ▼
                                                                       dashboard.html (map, profile, risk matrix, counterfactuals)
```

**Corridor geometry** (`speedgap/geo.py`). The two one-way carriageways are chained, resampled at 5 m and averaged into a single centreline, which is cut into 50 m segments. Each building and school is projected onto the centreline to obtain its chainage, its perpendicular distance and its side (the sign of a cross product).

**Crossing demand** (`speedgap/analyse.py`). For segment *i*, W<sub>L</sub> and W<sub>R</sub> are the sums of building weights (apartment block 12, house 1) and school weights (60) within 300 m on each side, each multiplied by exp(−d/150 m). Demand is D<sub>i</sub> = √(W<sub>L</sub> W<sub>R</sub>), normalised to the corridor maximum. School pull applies the same form with the school on one side and dwellings on the other.

**Survivable speed.** Following Safe System thresholds (ITF, 2016), V<sub>s</sub> is 30 km/h where D ≥ 0.20, 50 km/h at junctions, 70 km/h where 0.05 ≤ D < 0.20, and 100 km/h otherwise. In the two school windows, segments with school pull ≥ 0.25 are set to 30 km/h.

**Risk.** R<sub>i</sub> = Σ<sub>t</sub> h<sub>t</sub> E<sub>i,t</sub> [P(V<sub>85,i,t</sub>) − P(V<sub>s,i</sub>)], with P(v) = 1 / (1 + e<sup>6.9 − 0.090v</sup>) (Rosén and Sander, 2009), h<sub>t</sub> the window duration and E<sub>i,t</sub> the exposure (demand × the relative share of pedestrians in the window). Within 75 m of the signal, crossings in a protected phase are removed: 85% by day, and a provisional 40% at night. R is scaled so the highest segment scores 100.

**Video measurement** (`speedgap/video/analyse.py`):
1. A YOLO11n detector fine-tuned on the Chennai Traffic Dataset (six classes: bicycle, two-wheeler, car, bus, pedestrian, auto-rickshaw) finds road users.
2. ByteTrack assigns persistent track identities.
3. A homography estimated from four or more surveyed road points converts each track's ground-contact point to metres.
4. Vehicle speed is the Theil–Sen slope of longitudinal position against time.
5. A pedestrian track spanning more than 60% of the carriageway width counts as a crossing.
6. Post-encroachment time (PET) is computed on a 2 m × 2 m grid between pedestrian and vehicle occupancy, and PET below 1.5 s counts as a serious conflict.
7. Persons whose ground point lies within a two-wheeler, bicycle or auto-rickshaw box are classified as riders and excluded, because the dataset labels riders as pedestrians.

**Floating-car speeds** (`speedgap/drive.py`). GPX points within 25 m of the centreline are assigned to segments; each pass yields distance over time, and the 85th percentile (three or more passes) or the median is recorded per segment and window.

## 4. Setup and run

Python 3.10 or later; no GPU is required.

```bash
git clone https://github.com/annaamalaitv/RoadSafetyHackathon.git
cd RoadSafetyHackathon
pip install -r requirements.txt

python -m speedgap.analyse --config configs/perungalathur.yaml   # site model -> data/processed/site_analysis.json
python -m speedgap.dashboard                                     # -> outputs/dashboard.html
python -m pytest -q                                              # 7 tests
```

Field video, one clip per time window (calibration procedure in [`docs/field_guide.md`](docs/field_guide.md)):

```bash
python scripts/calibrate.py --video field/ssm_signal_am.mp4 --out configs/calib_ssm_signal.json --segment 15
python -m speedgap.video.analyse --video field/ssm_signal_am.mp4 --calib configs/calib_ssm_signal.json \
       --window school_am --out outputs/video_ssm_am --render
python -m speedgap.analyse && python -m speedgap.dashboard      # measured V85 replaces provisional values
```

GPS floating-car log: `python -m speedgap.drive --gpx field/drive_night.gpx`.

Detector retraining: `python scripts/train_detector.py --images <train dir> --labels <labels dir> --epochs 30`.

Document rebuild: the idea submission and the pitch deck are typeset in LaTeX from [`latex/`](latex/) (`cd latex && latexmk -pdf -outdir=../docs/pdf idea_submission.tex pitch_deck.tex`). Figures are read from `docs/img/`, which `python scripts/snap_dashboard.py` regenerates from the dashboard.

New site: export the area from openstreetmap.org, copy `configs/perungalathur.yaml`, set `osm_file` and `road_name`, and list any signals absent from OSM under `field_facts`.

## 5. Data and components

| Data | Use | Source and licence |
|---|---|---|
| OpenStreetMap export, 1.6 km × 0.9 km (`data/raw/map.osm`) | centreline, junctions, 188 buildings, schools | © OpenStreetMap contributors, ODbL |
| UDISE+ basic details of schools, filtered to the site (`data/raw/udise_schools_site.csv`) | school locations | Ministry of Education via India Data Portal, Government Open Data Licence India |
| Chennai Traffic Dataset, 1,855 labelled frames, six classes | detector fine-tuning | [Zenodo record 21545806](https://zenodo.org/records/21545806); not redistributed |
| Tamil Nadu Road Accident Analysis 2023 | evidence | Tamil Nadu State Transport Authority |
| Field video and GPS at the SSM Nagar signal | measured V85, crossings, conflicts | own collection (pending) |

| Component | Implementation |
|---|---|
| Detector | Ultralytics YOLO11n, fine-tuned (`models/speedgap_chennai_yolo11n.pt`, 5.4 MB) |
| Tracker | ByteTrack (Ultralytics) |
| Geometry | NumPy, SciPy and a dependency-free OSM reader |
| Injury models | Rosén and Sander (2009) fatality curve; Nilsson (2004) power model |
| Dashboard | single HTML file with Leaflet embedded; OSM tiles load when online |

The software cost is zero. The required equipment is a smartphone and a laptop.

## 6. Results

### 6.1 Site model

The site model covers 1,570 m of the corridor in 31 segments. Its four findings are listed below.

1. **Location of peak risk.** Crossing demand and risk peak in the segment 750 to 800 m along the corridor, where the SSM Nagar apartment blocks face the school campus. This segment is approximately 120 m from the signal at 656 m. Only 26% of the corridor's crossing demand lies within the signal's 75 m area of influence. A pedestrian at the peak segment who uses the signal walks an additional 238 m.
2. **Night-time gap.** At the peak segment the survivable speed is 30 km/h. At the provisional night-time V<sub>85</sub> of 75 km/h, P = 0.46, against 0.015 at 30 km/h.
3. **Counterfactual.** A 40 km/h cap on the segments with a risk index of 40 or more (500 to 1,050 m), combined with full night-time signal compliance, reduces modelled daily risk by 74%.
4. **Low-risk control.** Segments adjoining the Air Force Station land (0 to 400 m) have no roadside activity and receive the lowest scores.

### 6.2 Detector

Evaluated on 280 held-out frames. The split is temporal: the final 15% of each drive sequence is held out, to prevent leakage between near-identical consecutive frames.

| Class | AP@50 | AP@50-95 | Held-out instances |
|---|---|---|---|
| bicycle | 0.452 | 0.196 | 75 |
| two-wheeler | 0.666 | 0.366 | 583 |
| car | 0.832 | 0.656 | 294 |
| bus | 0.605 | 0.444 | 90 |
| pedestrian | 0.789 | 0.525 | 707 |
| auto-rickshaw | 0.790 | 0.629 | 241 |
| **all** | **0.689** | **0.469** | precision 0.677, recall 0.641 |

The model was trained on a two-core CPU: one full epoch, followed by three epochs with the first ten layers frozen (SGD, learning rate 0.004, 640 px). Validation mAP@50 rose from 0.577 to 0.689 and plateaued at 0.683 in the next epoch. Inference takes approximately 55 ms per frame on CPU. Bicycle performance is limited by the small number of training instances (569).

![detections](docs/img/detections.png)

### 6.3 Measurement functions

`tests/test_core.py` contains seven tests with known answers:

- synthetic tracks recover a known speed within 2%, and within ±6 km/h under ±0.3 m positional noise;
- a scripted pedestrian–vehicle interaction yields the expected PET and a serious conflict;
- a synthetic 60 km/h GPS drive is recovered at 60 ± 2 km/h on every segment;
- the injury functions reproduce their published values;
- the site model runs on the real OSM export;
- the rider filter removes riders and retains pedestrians.

### 6.4 Field measurement

Field video and GPS data have not yet been collected. The video and GPS modules are verified on synthetic data and in an end-to-end smoke run. Until field data are processed, the operating speeds in the site model are provisional (45, 60, 50, 55 and 75 km/h for the five windows), and the configuration, the dashboard and the deck label them as such.

### 6.5 Limitations

- Building weights approximate occupancy because OSM does not record dwelling units.
- Thresholds and protected-phase shares are stated parameters, calibrated by field data.
- The fatality curve derives from adult cases and underestimates risk to children.
- Monocular speed estimates carry approximately ±10% error at the far edge of the calibrated area.
- Night-time detection is untested because the training frames are daytime.
- The dataset has no truck class.
- Point-level crash records (iRAD) are not public, so the ranking cannot yet be validated against crash locations.
- The signal at Mahathma Gandhi Road is absent from OSM and is entered as a field fact.

## 7. Demo and pitch links

- Demo video (2 min): [Google Drive link: DEMO_VIDEO_LINK](DEMO_VIDEO_LINK); draft render in [`docs/demo_video.mp4`](docs/demo_video.mp4)
- Pitch deck: [`docs/pdf/pitch_deck.pdf`](docs/pdf/pitch_deck.pdf)
- Idea submission: [`docs/pdf/idea_submission.pdf`](docs/pdf/idea_submission.pdf)
- Method and code explainer: [`docs/pdf/SpeedGap complete explainer.pdf`](docs/pdf/SpeedGap%20complete%20explainer.pdf)

## 8. Team

Team SpeedGap. Annaamalai (B.Arch, Indian Institute of Technology Kharagpur; micro-specialisation in AI and Applications) developed the concept, the crossing-demand formulation, the site model, the detector training, the video and GPS modules, the dashboard and the submission documents.

---

**References.** ITF (2016) *Zero Road Deaths and Serious Injuries*, OECD. MoRTH (2024) *Road Accidents in India 2023*. Nilsson, G. (2004) *Traffic Safety Dimensions and the Power Model*, Lund University. Rosén, E. and Sander, U. (2009) *Accident Analysis and Prevention* 41(3), 536–542. TN STA (2024) *Road Accident Analysis in Tamil Nadu 2023*.
