"""Floating-car speeds from a phone GPS log (GPX), mapped onto SpeedGap segments.

    python -m speedgap.drive --gpx field/drive_night.gpx --config configs/perungalathur.yaml

Drive with the traffic (not faster, not slower) and log GPS at 1 Hz with any GPX logger app.
Each 50 m stretch gets the median speed of the passes through it, tagged with the time window
the pass happened in. Results are appended to data/processed/measured_speeds.csv.
With several passes per window we report the 85th percentile; with one pass, the median.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta

import numpy as np
import yaml

from .geo import carriageway_centreline, load_osm, project_onto


def read_gpx(path, utc_offset_h=5.5):
    root = ET.parse(path).getroot()
    ns = {"g": root.tag.split("}")[0].strip("{")} if "}" in root.tag else {}
    q = ".//g:trkpt" if ns else ".//trkpt"
    pts = []
    for p in root.findall(q, ns):
        t = p.find("g:time", ns) if ns else p.find("time")
        if t is None:
            continue
        ts = datetime.fromisoformat(t.text.replace("Z", "+00:00")).replace(tzinfo=None)
        if t.text.endswith("Z"):
            ts += timedelta(hours=utc_offset_h)
        pts.append((float(p.get("lat")), float(p.get("lon")), ts))
    return pts


def window_of(ts, windows):
    h = ts.hour + ts.minute / 60
    for k, w in windows.items():
        a, b = w["hours"]
        if a <= h < b or a <= h + 24 < b:
            return k
    return None


def run(gpx, cfg_path, out="data/processed/measured_speeds.csv", max_offset_m=25):
    cfg = yaml.safe_load(open(cfg_path))
    osm = load_osm(cfg["site"]["osm_file"])
    line, _ = carriageway_centreline(osm, cfg["site"]["road_name"])
    ana = json.load(open("data/processed/site_analysis.json"))
    seg_bounds = [(s["id"], s["start_m"], s["end_m"]) for s in ana["segments"]]
    # chainage of the analysis starts where the map clip starts: recover the offset
    first_mid = np.array(osm.proj.to_xy(*ana["segments"][0]["geometry"][0]))
    ch0 = project_onto(line, first_mid[None, :])[0, 0]

    pts = read_gpx(gpx)
    xy = np.column_stack(osm.proj.to_xy([p[0] for p in pts], [p[1] for p in pts]))
    pr = project_onto(line, xy)
    t = np.array([(p[2] - pts[0][2]).total_seconds() for p in pts])
    rows = []
    for (sid, a, b) in seg_bounds:
        inside = (pr[:, 2] < max_offset_m) & (pr[:, 0] - ch0 >= a) & (pr[:, 0] - ch0 < b)
        if inside.sum() < 2:
            continue
        # split into separate passes by time gaps
        idx = np.where(inside)[0]
        passes = np.split(idx, np.where(np.diff(idx) > 3)[0] + 1)
        for ps in passes:
            if len(ps) < 2:
                continue
            ds = abs(pr[ps[-1], 0] - pr[ps[0], 0])
            dt = t[ps[-1]] - t[ps[0]]
            if dt <= 0 or ds < 15:
                continue
            rows.append((sid, window_of(pts[ps[0]][2], cfg["time_windows"]), ds / dt * 3.6))
    agg = {}
    for sid, wk, v in rows:
        agg.setdefault((sid, wk), []).append(v)
    new = not os.path.exists(out)
    with open(out, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["segment", "window", "v85_kmh", "source"])
        for (sid, wk), vs in sorted(agg.items()):
            v = np.percentile(vs, 85) if len(vs) >= 3 else np.median(vs)
            w.writerow([sid, wk, round(float(v), 1), "gps:" + os.path.basename(gpx)])
    return agg


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--gpx", required=True)
    ap.add_argument("--config", default="configs/perungalathur.yaml")
    a = ap.parse_args()
    r = run(a.gpx, a.config)
    print(f"{len(r)} segment-window speeds written")
