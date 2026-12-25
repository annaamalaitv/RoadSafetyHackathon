"""Checks the maths that matters: speeds, near-miss timing, injury curves, map reading.

Run: python -m pytest -q
"""
import numpy as np
import cv2

from speedgap.risk import pedestrian_fatality_risk, power_model_fatal_ratio
from speedgap.video.analyse import analyse_tracks, summarise


def _calib():
    # simple camera: image x,y in px -> ground X (along road), Y (across) in metres at 20 px / m
    img = [[0, 0], [400, 0], [400, 200], [0, 200]]
    gnd = [[0, 0], [20, 0], [20, 10], [0, 10]]
    H, _ = cv2.findHomography(np.float32(img), np.float32(gnd))
    return {"H": H, "carriageway_width_m": 10}


def _rows_vehicle(tid, kmh, t0, y_m=3.0, fps=15, dur=1.2):
    v = kmh / 3.6
    rows = []
    for i in range(int(dur * fps)):
        t = t0 + i / fps
        X = v * (t - t0)
        rows.append(dict(t=t, id=tid, cat="car", fx=X * 20, fy=y_m * 20))
    return rows


def test_speed_recovered_within_2_percent():
    rows = _rows_vehicle(1, 54, 0.0)
    veh, _, _ = analyse_tracks(rows, _calib())
    assert len(veh) == 1
    assert abs(veh[0]["speed_kmh"] - 54) / 54 < 0.02


def test_noisy_speed_still_close():
    rng = np.random.default_rng(0)
    rows = _rows_vehicle(1, 60, 0.0, dur=1.0)
    for r in rows:
        r["fx"] += rng.normal(0, 6)  # +-0.3 m jitter
    veh, _, _ = analyse_tracks(rows, _calib())
    assert abs(veh[0]["speed_kmh"] - 60) < 6


def test_pedestrian_crossing_and_pet():
    # pedestrian walks across at X=10 m from t=0 to t=8 s; car passes X=10 m about 0.8 s after she clears lane 1
    ped = [dict(t=t, id=7, cat="pedestrian", fx=10 * 20, fy=(t / 8) * 10 * 20) for t in np.arange(0, 8.01, 0.2)]
    # car in lane at Y=1 m (ped leaves that cell at ~1.6 s); car reaches X=10 at 2.4 s
    car = _rows_vehicle(2, 36, 2.4 - 10 / 10, y_m=1.0, dur=2.0)
    veh, peds, conf = analyse_tracks(ped + car, _calib())
    assert peds[0]["crossed"]
    worst = min(c["pet_s"] for c in conf)
    assert 0.3 < worst < 1.5
    s = summarise(veh, peds, conf, duration_s=10)
    assert s["crossings"] == 1 and s["serious_conflicts"] >= 1


def test_injury_curves():
    assert abs(float(pedestrian_fatality_risk(30)) - 0.015) < 0.005
    assert abs(float(pedestrian_fatality_risk(50)) - 0.083) < 0.01
    assert abs(float(power_model_fatal_ratio(50, 70)) - 0.26) < 0.01


def test_site_analysis_runs(tmp_path):
    from speedgap.analyse import run
    summ, segs = run("configs/perungalathur.yaml", None, str(tmp_path))
    assert summ["n_segments"] > 10
    assert summ["signals"], "signal at Mahathma Gandhi Road should be placed"
    assert max(s["risk_index"] for s in segs) == 100


def test_gps_drive_speeds(tmp_path):
    """A synthetic night drive at 60 km/h along the bypass should come back as ~60 on every stretch it covers."""
    import json
    from datetime import datetime, timedelta
    from speedgap.analyse import run
    from speedgap.drive import run as drive
    run("configs/perungalathur.yaml", None, "data/processed")
    segs = json.load(open("data/processed/site_analysis.json"))["segments"]
    pts = [p for s in segs for p in s["geometry"]]
    # resample at 60 km/h, 1 Hz
    import numpy as np
    from speedgap.geo import load_osm
    osm = load_osm("data/raw/map.osm")
    xy = np.column_stack(osm.proj.to_xy([p[0] for p in pts], [p[1] for p in pts]))
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
    s = np.arange(0, d[-1], 60 / 3.6)
    x, y = np.interp(s, d, xy[:, 0]), np.interp(s, d, xy[:, 1])
    lat, lon = osm.proj.to_latlon(x, y)
    t0 = datetime(2026, 12, 22, 22, 0, 0)
    trk = "".join(f'<trkpt lat="{a}" lon="{b}"><time>{(t0 + timedelta(seconds=i)).isoformat()}</time></trkpt>'
                  for i, (a, b) in enumerate(zip(lat, lon)))
    g = tmp_path / "d.gpx"
    g.write_text(f'<gpx><trk><trkseg>{trk}</trkseg></trk></gpx>')
    out = tmp_path / "m.csv"
    agg = drive(str(g), "configs/perungalathur.yaml", out=str(out))
    vs = [v for (sid, wk), vv in agg.items() for v in vv]
    assert len(agg) > 20 and all(wk == "night" for (_, wk) in agg)
    assert abs(np.median(vs) - 60) < 2


def test_rider_is_not_a_pedestrian():
    from speedgap.video.analyse import drop_riders
    bike = dict(frame=0, t=0, id=1, cat="two_wheeler", fx=100, fy=200, x1=80, y1=120, x2=120, y2=200)
    rider = dict(frame=0, t=0, id=2, cat="pedestrian", fx=100, fy=190, x1=90, y1=90, x2=110, y2=190)
    walker = dict(frame=0, t=0, id=3, cat="pedestrian", fx=300, fy=210, x1=290, y1=130, x2=310, y2=210)
    kept = {r["id"] for r in drop_riders([bike, rider, walker])}
    assert kept == {1, 3}
