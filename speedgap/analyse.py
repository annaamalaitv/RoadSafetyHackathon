"""SpeedGap site analysis.

    python -m speedgap.analyse --config configs/perungalathur.yaml

Cuts the road into segments, works out who lives / studies on each side,
decides the survivable speed per segment and time window, compares it with the
speed the road actually gets (measured from video if we have it, else the
provisional values in the config) and ranks where the gap hurts most.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os

import numpy as np
import yaml

from .geo import (carriageway_centreline, centroid_xy, load_osm, project_onto,
                  segment_intersections, way_xy)
from .risk import pedestrian_fatality_risk, power_model_fatal_ratio

# how much "people" a building stands for. Rough, relative, and stated openly.
BUILDING_WEIGHT = {"apartments": 12, "house": 1, "terrace": 3, "residential": 2, "yes": 1, "detached": 1}
SCHOOL_WEIGHT = 60          # one school ~ the morning crossing pull of a few apartment blocks
DECAY_M = 150               # people further away are less likely to cross here


def _hours(window):
    a, b = window["hours"]
    return b - a


def load_schools(osm, cfg):
    """Schools from OSM (named node or school polygons) plus UDISE+, merged within 120 m."""
    pts = []
    for w in osm.ways:
        t = w["tags"]
        if t.get("amenity") in ("school", "college") or t.get("building") == "school":
            pts.append((centroid_xy(osm, w), t.get("name") or "school building (OSM)", "osm"))
    for _id, (la, lo, t) in osm.nodes.items():
        if t.get("amenity") in ("school", "college") or t.get("building") == "school":
            x, y = osm.proj.to_xy(la, lo)
            pts.append((np.array([x, y]), t.get("name", "school (OSM)"), "osm"))
    path = cfg["site"].get("udise_file")
    if path and os.path.exists(path):
        s, w_, n, e = osm.bounds
        for r in csv.DictReader(open(path, encoding="utf-8")):
            try:
                la, lo = float(r["latitude"]), float(r["longitude"])
            except ValueError:
                continue
            if s <= la <= n and w_ <= lo <= e:
                x, y = osm.proj.to_xy(la, lo)
                pts.append((np.array([x, y]), r["school_name"].title(), "udise"))
    merged = []
    for p, name, src in pts:
        for m in merged:
            if np.linalg.norm(m["xy"] - p) < 120:
                if src == "osm" and not m["named"] and "OSM" not in name:
                    m["name"], m["named"] = name, True
                m["sources"].add(src)
                break
        else:
            merged.append({"xy": p, "name": name, "named": "OSM" not in name and "building" not in name,
                           "sources": {src}})
    # keep one entry per campus: prefer a named one
    return merged


def run(cfg_path: str, measured_speeds: str | None = None, out_dir: str = "data/processed"):
    cfg = yaml.safe_load(open(cfg_path))
    site = cfg["site"]
    osm = load_osm(site["osm_file"])
    line, _ = carriageway_centreline(osm, site["road_name"])

    # keep only the part of the road inside the exported map (outside it we can't see homes)
    s, w_, n, e = osm.bounds
    bx0, by0 = osm.proj.to_xy(s, w_)
    bx1, by1 = osm.proj.to_xy(n, e)
    inside = (line[:, 0] > bx0 + 30) & (line[:, 0] < bx1 - 30) & (line[:, 1] > by0 + 30) & (line[:, 1] < by1 - 30)
    idx = np.where(inside)[0]
    line = line[idx.min(): idx.max() + 1]
    cum = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    L = cum[-1]

    # junctions and the signal
    junctions = []
    for w in osm.ways:
        t = w["tags"]
        if t.get("highway") in ("tertiary", "secondary", "primary", "unclassified", "residential") \
                and t.get("name") != site["road_name"]:
            for c in segment_intersections(line, way_xy(osm, w), tol=12):
                junctions.append((c, t.get("name") or t.get("highway")))
    junctions = sorted({round(c / 20) * 20: (c, nm) for c, nm in junctions}.values())
    signals = []
    for sig in cfg.get("field_facts", {}).get("signals", []):
        for c, nm in junctions:
            if nm == sig["snap_to_road"]:
                signals.append({"chainage": c, "name": sig["name"]})
                break

    # people around the road
    homes = []
    for w in osm.ways:
        b = w["tags"].get("building")
        if b in BUILDING_WEIGHT:
            homes.append((centroid_xy(osm, w), BUILDING_WEIGHT[b]))
    homes_xy = np.array([h[0] for h in homes])
    homes_w = np.array([h[1] for h in homes], float)
    homes_proj = project_onto(line, homes_xy)
    schools = load_schools(osm, cfg)
    sch_xy = np.array([s_["xy"] for s_ in schools]) if schools else np.zeros((0, 2))
    sch_proj = project_onto(line, sch_xy) if len(sch_xy) else np.zeros((0, 3))

    seg_len = site["segment_length_m"]
    buf = site["activity_buffer_m"]
    windows = cfg["time_windows"]
    safe = cfg["safe_system"]
    measured = {}
    if measured_speeds and os.path.exists(measured_speeds):
        for r in csv.DictReader(open(measured_speeds)):
            measured[(int(r["segment"]), r["window"])] = float(r["v85_kmh"])

    segs = []
    starts = np.arange(0, L - seg_len / 2, seg_len)
    for k, a in enumerate(starts):
        b = min(a + seg_len, L)
        mid = (a + b) / 2
        msk = (cum >= a) & (cum <= b)
        pts = line[msk] if msk.sum() >= 2 else line[np.argsort(np.abs(cum - mid))[:2]]
        mid_xy = np.array([np.interp(mid, cum, line[:, 0]), np.interp(mid, cum, line[:, 1])])

        def side_sum(proj, wts):
            d = np.hypot(proj[:, 0] - mid, proj[:, 2])
            keep = (proj[:, 2] < buf) & (np.abs(proj[:, 0] - mid) < buf)
            kern = np.exp(-d / DECAY_M) * keep * wts
            return float(kern[proj[:, 1] > 0].sum()), float(kern[proj[:, 1] < 0].sum())

        hl, hr = side_sum(homes_proj, homes_w)
        sl, sr = side_sum(sch_proj, np.full(len(sch_proj), SCHOOL_WEIGHT)) if len(sch_proj) else (0.0, 0.0)
        left, right = hl + sl, hr + sr
        demand = math.sqrt(left * right)                     # two-sided pull: people on one side, a reason to be on the other
        school_pull = math.sqrt(max(sl, sr) * (hr if sl >= sr else hl)) if (sl + sr) > 0 else 0.0
        jn = [nm for c, nm in junctions if abs(c - mid) <= seg_len * 0.75]
        sig = [g for g in signals if abs(g["chainage"] - mid) <= cfg["signal"]["influence_m"]]
        near_sig = min([abs(g["chainage"] - mid) for g in signals], default=float("inf"))
        segs.append(dict(id=k, start_m=round(a, 1), end_m=round(b, 1), mid_m=round(mid, 1),
                         geometry=[list(map(float, osm.proj.to_latlon(p[0], p[1]))) for p in pts],
                         mid_latlon=list(map(float, osm.proj.to_latlon(*mid_xy))),
                         people_left=left, people_right=right, demand_raw=demand, school_pull_raw=school_pull,
                         junction=", ".join(sorted(set(jn))) if jn else "",
                         signal=sig[0]["name"] if sig else "", dist_to_signal_m=near_sig))

    dmax = max(s_["demand_raw"] for s_ in segs) or 1
    smax = max(s_["school_pull_raw"] for s_ in segs) or 1
    for s_ in segs:
        s_["demand"] = round(s_["demand_raw"] / dmax, 3)
        s_["school_pull"] = round(s_["school_pull_raw"] / smax, 3)
        # Safe System conflict type -> survivable speed
        if s_["demand"] >= 0.20:
            s_["conflict"] = "pedestrian_mix"
        elif s_["junction"]:
            s_["conflict"] = "side_impact_junction"
        elif s_["demand"] >= 0.05:
            s_["conflict"] = "head_on_undivided"   # occasional crossers, treat like an unprotected edge
        else:
            s_["conflict"] = "divided_no_roadside"
        s_["v_safe"] = safe[s_["conflict"]]
        # walking detour to the nearest signal and back, for someone who wants to cross here
        s_["detour_m"] = round(2 * s_["dist_to_signal_m"], 0) if math.isfinite(s_["dist_to_signal_m"]) else None

        s_["windows"] = {}
        daily = 0.0
        for wk, wv in windows.items():
            v = measured.get((s_["id"], wk), cfg["provisional_invited_speed"][wk])
            src = "measured" if (s_["id"], wk) in measured else "provisional"
            v_safe = s_["v_safe"]
            if wv.get("children") and s_["school_pull"] >= 0.25:
                v_safe = min(v_safe, safe["pedestrian_mix"])
            protected = 0.0
            if s_["signal"]:
                protected = cfg["signal"]["protected_share_night" if wk == "night" else "protected_share_day"]
            p_hit_death = pedestrian_fatality_risk(v) * (1 - protected)
            p_safe = pedestrian_fatality_risk(v_safe)
            exposure = wv["ped_exposure"] * (0.5 * s_["demand"] + 0.5 * s_["school_pull"] if wv.get("children") else s_["demand"])
            excess = max(0.0, p_hit_death - p_safe) * exposure
            gap = max(0.0, v - v_safe)
            s_["windows"][wk] = dict(v=v, v_source=src, v_safe=v_safe, gap=round(gap, 1),
                                     p_death_if_hit=round(float(p_hit_death), 3),
                                     power_ratio=round(float(power_model_fatal_ratio(max(v, v_safe), v_safe)), 2),
                                     exposure=round(exposure, 3), excess_risk=round(float(excess), 4))
            daily += excess * _hours(wv)
        s_["daily_risk"] = round(daily, 4)

    rmax = max(s_["daily_risk"] for s_ in segs) or 1
    for s_ in segs:
        s_["risk_index"] = round(100 * s_["daily_risk"] / rmax, 1)
    ranked = sorted(segs, key=lambda x: -x["risk_index"])
    for r, s_ in enumerate(ranked, 1):
        s_["rank"] = r

    # light vector basemap so the dashboard works offline
    base = {"buildings": [], "roads": [], "areas": []}
    for w in osm.ways:
        t = w["tags"]
        ll = [[round(osm.nodes[r][0], 6), round(osm.nodes[r][1], 6)] for r in w["refs"]]
        if "building" in t:
            base["buildings"].append({"ll": ll, "kind": t["building"]})
        elif t.get("highway") in ("primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "service"):
            base["roads"].append({"ll": ll, "kind": t["highway"], "name": t.get("name", "")})
        elif t.get("landuse") in ("residential", "military", "forest", "industrial", "grass") or t.get("leisure") == "park" \
                or t.get("amenity") in ("school", "college"):
            base["areas"].append({"ll": ll, "kind": t.get("landuse") or t.get("leisure") or t.get("amenity")})
    os.makedirs(out_dir, exist_ok=True)
    summary = dict(
        site=site["name"], road_length_m=round(L, 0), n_segments=len(segs),
        posted_limit=cfg["posted_limit_kmh"], signals=signals,
        junctions=[{"chainage": round(c, 0), "name": nm} for c, nm in junctions],
        schools=[{"name": s_["name"], "latlon": list(map(float, osm.proj.to_latlon(*s_["xy"]))),
                  "sources": sorted(s_["sources"])} for s_ in schools],
        windows={k: {"label": v["label"], "hours": v["hours"], "ped_exposure": v["ped_exposure"]} for k, v in windows.items()},
        speeds_source="measured" if measured else "provisional",
        params=dict(signal=cfg["signal"], safe_system=safe, provisional=cfg["provisional_invited_speed"],
                    children_windows=[k for k, v in windows.items() if v.get("children")]),
    )
    json.dump({"summary": summary, "segments": segs, "basemap": base}, open(os.path.join(out_dir, "site_analysis.json"), "w"), indent=1)
    with open(os.path.join(out_dir, "segments.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "start_m", "end_m", "rank", "risk_index", "conflict", "v_safe", "demand", "school_pull",
                    "junction", "signal", "detour_m"] + [f"gap_{k}" for k in windows] + [f"v_{k}" for k in windows])
        for s_ in segs:
            w.writerow([s_["id"], s_["start_m"], s_["end_m"], s_["rank"], s_["risk_index"], s_["conflict"], s_["v_safe"],
                        s_["demand"], s_["school_pull"], s_["junction"], s_["signal"], s_["detour_m"]]
                       + [s_["windows"][k]["gap"] for k in windows] + [s_["windows"][k]["v"] for k in windows])
    return summary, segs


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/perungalathur.yaml")
    ap.add_argument("--measured", default="data/processed/measured_speeds.csv")
    ap.add_argument("--out", default="data/processed")
    a = ap.parse_args()
    summ, segs = run(a.config, a.measured, a.out)
    print(json.dumps(summ, indent=1)[:1500])
    for s_ in sorted(segs, key=lambda x: x["rank"])[:8]:
        print(s_["rank"], s_["id"], s_["mid_m"], s_["conflict"], s_["demand"], s_["school_pull"], s_["signal"] or "-",
              s_["junction"] or "-", s_["risk_index"], {k: v["gap"] for k, v in s_["windows"].items()})
