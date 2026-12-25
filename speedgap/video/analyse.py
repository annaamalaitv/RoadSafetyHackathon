"""Turn a roadside phone video into measured speeds, crossings and near-misses.

    python -m speedgap.video.analyse --video field/ssm_signal_am.mp4 \
        --calib configs/calib_ssm_signal.json --window school_am --out outputs/video_ssm_am

What it does
1. Detects and tracks road users (YOLO fine-tuned on Chennai traffic + ByteTrack).
2. Maps each track's ground point to metres on the road using a homography
   (4+ image points with known ground positions, saved in the calib JSON).
3. Speed per vehicle = robust slope of distance vs time along its track.
4. Pedestrian crossing = a pedestrian track that moves across the carriageway (y in road metres).
5. Near-miss = post-encroachment time (PET) between a pedestrian and a vehicle
   passing through the same 2 m x 2 m patch of road. PET < 1.5 s is counted as serious.

The calib JSON looks like:
{
  "image_points": [[x,y], ...],        # pixels, at least 4
  "ground_points": [[X,Y], ...],       # metres; X along the road, Y across it (0 = near kerb)
  "carriageway_width_m": 10.5,
  "segment_id": 15,                    # which SpeedGap segment this camera looks at
  "fps_override": null
}
"""
from __future__ import annotations

import argparse
import csv
import json
import os
from collections import defaultdict

import cv2
import numpy as np

# map detector class names to SpeedGap categories (works with our Chennai model and COCO models)
CATEGORY = {
    "pedestrian": "pedestrian", "person": "pedestrian",
    "two_wheeler": "two_wheeler", "motorcycle": "two_wheeler",
    "bicycle": "bicycle",
    "car": "car", "auto_rickshaw": "auto", "bus": "bus", "truck": "truck",
}
VEHICLES = {"two_wheeler", "car", "auto", "bus", "truck"}
RIDDEN = {"two_wheeler", "bicycle", "auto"}


def drop_riders(rows):
    """The Chennai dataset labels riders as 'pedestrian'. A person whose feet sit inside a
    two-wheeler / bicycle / auto box in the same frame is a rider, not someone on foot."""
    by_frame = defaultdict(list)
    for r in rows:
        by_frame[r["frame"]].append(r)
    keep = []
    for fr in by_frame.values():
        rides = [r for r in fr if r["cat"] in RIDDEN]
        for r in fr:
            if r["cat"] == "pedestrian":
                fx, fy = r["fx"], r["fy"]
                if any(v["x1"] - 5 <= fx <= v["x2"] + 5 and v["y1"] <= fy <= v["y2"] + 0.15 * (v["y2"] - v["y1"]) for v in rides):
                    continue
            keep.append(r)
    return keep


def load_calib(path):
    c = json.load(open(path))
    H, _ = cv2.findHomography(np.float32(c["image_points"]), np.float32(c["ground_points"]))
    c["H"] = H
    return c


def to_ground(H, pts):
    pts = np.float32(pts).reshape(-1, 1, 2)
    return cv2.perspectiveTransform(pts, H).reshape(-1, 2)


def robust_speed(t, x):
    """Theil-Sen slope of position vs time, in m/s. Shrugs off a few bad detections."""
    if len(t) < 4:
        return None
    t, x = np.asarray(t), np.asarray(x)
    i, j = np.triu_indices(len(t), 1)
    dt = t[j] - t[i]
    ok = dt > 0.2
    if ok.sum() < 3:
        return None
    return float(np.median((x[j] - x[i])[ok] / dt[ok]))


def track_video(video, weights, conf=0.25, imgsz=960, stride=1, max_frames=None, render=None):
    from ultralytics import YOLO
    model = YOLO(weights)
    cap = cv2.VideoCapture(video)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    cap.release()
    rows = []
    writer = None
    for fi, res in enumerate(model.track(source=video, stream=True, persist=True, conf=conf, imgsz=imgsz,
                                          tracker="bytetrack.yaml", vid_stride=stride, verbose=False)):
        if max_frames and fi >= max_frames:
            break
        t = fi * stride / fps
        names = res.names
        if res.boxes is not None and res.boxes.id is not None:
            for (x1, y1, x2, y2), c, tid, cf in zip(res.boxes.xyxy.tolist(), res.boxes.cls.tolist(),
                                                     res.boxes.id.tolist(), res.boxes.conf.tolist()):
                cat = CATEGORY.get(names[int(c)])
                if cat:
                    rows.append(dict(frame=fi, t=t, id=int(tid), cat=cat, conf=cf,
                                     fx=(x1 + x2) / 2, fy=y2, x1=x1, y1=y1, x2=x2, y2=y2))
        if render:
            img = res.plot(line_width=2, font_size=12)
            if writer is None:
                h, w = img.shape[:2]
                writer = cv2.VideoWriter(render, cv2.VideoWriter_fourcc(*"mp4v"), fps / stride, (w, h))
            writer.write(img)
    if writer:
        writer.release()
    return drop_riders(rows), fps


def analyse_tracks(rows, calib, pet_cell=2.0, pet_serious=1.5):
    H = calib["H"]
    width = calib.get("carriageway_width_m", 10.5)
    tracks = defaultdict(list)
    for r in rows:
        tracks[(r["id"], r["cat"])].append(r)
    vehicles, peds, occupancy = [], [], defaultdict(list)
    for (tid, cat), rs in tracks.items():
        rs.sort(key=lambda r: r["t"])
        g = to_ground(H, [[r["fx"], r["fy"]] for r in rs])
        t = [r["t"] for r in rs]
        on_road = (g[:, 1] > -1) & (g[:, 1] < width + 1)
        for (X, Y), tt, ok in zip(g, t, on_road):
            if ok:
                occupancy[(int(X // pet_cell), int(Y // pet_cell))].append((tt, cat, tid))
        if cat in VEHICLES:
            v = robust_speed(t, g[:, 0])
            if v is not None and len(rs) >= 6:
                vehicles.append(dict(id=tid, cat=cat, t_start=t[0], speed_kmh=abs(v) * 3.6,
                                     direction=1 if v > 0 else -1, n_obs=len(rs)))
        elif cat in ("pedestrian", "bicycle"):
            span = float(g[:, 1].max() - g[:, 1].min())
            crossed = span > 0.6 * width
            peds.append(dict(id=tid, cat=cat, t_start=t[0], t_end=t[-1], lateral_span_m=span, crossed=crossed,
                             on_road_s=float(np.sum(np.diff(t)[on_road[1:]])) if len(t) > 1 else 0.0))
    # post-encroachment time per cell: pedestrian leaves, vehicle arrives (or the reverse)
    conflicts = []
    for cell, ev in occupancy.items():
        ev.sort()
        by = defaultdict(list)
        for tt, cat, tid in ev:
            by[(cat in VEHICLES, tid)].append(tt)
        spans = {k: (min(v), max(v)) for k, v in by.items()}
        ped_k = [k for k in spans if not k[0]]
        veh_k = [k for k in spans if k[0]]
        for pk in ped_k:
            for vk in veh_k:
                p0, p1 = spans[pk]
                v0, v1 = spans[vk]
                if v0 >= p1:
                    pet = v0 - p1
                elif p0 >= v1:
                    pet = p0 - v1
                else:
                    pet = 0.0
                if pet < 3.0:
                    conflicts.append(dict(cell=cell, ped=pk[1], veh=vk[1], pet_s=round(pet, 2),
                                          t=round(min(p0, v0), 1), serious=pet < pet_serious))
    # keep the worst PET per ped-vehicle pair
    best = {}
    for c in conflicts:
        k = (c["ped"], c["veh"])
        if k not in best or c["pet_s"] < best[k]["pet_s"]:
            best[k] = c
    return vehicles, peds, list(best.values())


def summarise(vehicles, peds, conflicts, duration_s, posted=40):
    sp = np.array([v["speed_kmh"] for v in vehicles]) if vehicles else np.array([])
    out = dict(duration_min=round(duration_s / 60, 1), vehicles=len(vehicles),
               pedestrians=len([p for p in peds if p["cat"] == "pedestrian"]),
               crossings=len([p for p in peds if p["crossed"]]),
               conflicts=len(conflicts), serious_conflicts=len([c for c in conflicts if c["serious"]]))
    if len(sp):
        out.update(v_mean=round(float(sp.mean()), 1), v85=round(float(np.percentile(sp, 85)), 1),
                   share_over_posted=round(float((sp > posted).mean()), 3),
                   share_over_50=round(float((sp > 50).mean()), 3))
        out["by_class"] = {c: dict(n=int((np.array([v["cat"] for v in vehicles]) == c).sum()),
                                   v85=round(float(np.percentile([v["speed_kmh"] for v in vehicles if v["cat"] == c], 85)), 1))
                           for c in sorted({v["cat"] for v in vehicles})}
    if duration_s > 0:
        out["crossings_per_hour"] = round(out["crossings"] * 3600 / duration_s, 1)
        out["vehicles_per_hour"] = round(out["vehicles"] * 3600 / duration_s, 0)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--calib", required=True)
    ap.add_argument("--weights", default="models/speedgap_chennai_yolo11n.pt")
    ap.add_argument("--window", required=True, help="time window key from the site config, e.g. school_am")
    ap.add_argument("--out", required=True)
    ap.add_argument("--stride", type=int, default=2)
    ap.add_argument("--render", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    calib = load_calib(a.calib)
    rows, fps = track_video(a.video, a.weights, stride=a.stride,
                            render=os.path.join(a.out, "annotated.mp4") if a.render else None)
    duration = (max(r["t"] for r in rows) if rows else 0)
    vehicles, peds, conflicts = analyse_tracks(rows, calib)
    summ = summarise(vehicles, peds, conflicts, duration)
    summ.update(window=a.window, segment_id=calib.get("segment_id"), video=os.path.basename(a.video))
    json.dump(summ, open(os.path.join(a.out, "summary.json"), "w"), indent=1)
    for name, data in (("vehicles", vehicles), ("pedestrians", peds), ("conflicts", conflicts)):
        if data:
            with open(os.path.join(a.out, f"{name}.csv"), "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(data[0].keys()))
                w.writeheader()
                w.writerows(data)
    # feed the site model
    if "v85" in summ and calib.get("segment_id") is not None:
        p = "data/processed/measured_speeds.csv"
        new = not os.path.exists(p)
        with open(p, "a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["segment", "window", "v85_kmh", "source"])
            w.writerow([calib["segment_id"], a.window, summ["v85"], os.path.basename(a.video)])
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
