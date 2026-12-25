"""Build the SpeedGap dashboard: one HTML file, no server needed.

    python -m speedgap.dashboard   ->  outputs/dashboard.html
"""
from __future__ import annotations

import glob
import json
import os

from .risk import pedestrian_fatality_risk

TEMPLATE = os.path.join(os.path.dirname(__file__), "dashboard_template.html")


def insights(data):
    S, segs = data["summary"], data["segments"]
    w = S["windows"]
    tot = sum(s["demand"] for s in segs) or 1
    covered = sum(s["demand"] for s in segs if s["signal"]) / tot
    top = min(segs, key=lambda s: s["rank"])
    sig = S["signals"][0] if S["signals"] else None
    out = []
    if sig:
        out.append(dict(
            k="The signal sits off the desire line",
            v=f"The signal covers {covered:.0%} of the crossing demand within its reach. The strongest pull "
              f"(SSM Nagar homes facing the school campus) peaks at {top['start_m']:.0f}-{top['end_m']:.0f} m, "
              f"{abs(top['mid_m'] - sig['chainage']):.0f} m from the signal. Crossing there legally means a "
              f"{top['detour_m']:.0f} m walk back and forth - about {top['detour_m'] / 1.0 / 60:.0f} min for a child."))
    night = top["windows"]["night"]
    am = top["windows"]["school_am"]
    out.append(dict(
        k="Night is where the gap is widest",
        v=f"On the top stretch the survivable speed is {night['v_safe']} km/h. At night traffic is taken as "
          f"{night['v']} km/h ({night['v_source']}): a pedestrian hit at that speed has about "
          f"{pedestrian_fatality_risk(night['v']):.0%} chance of dying, against "
          f"{pedestrian_fatality_risk(night['v_safe']):.1%} at {night['v_safe']} km/h."))
    out.append(dict(
        k="School mornings are slower, but full of children",
        v=f"Congestion holds the 7:30-9:00 speed near {am['v']} km/h, yet exposure is at its peak. "
          f"The gap is {am['gap']:.0f} km/h - small in speed, large in people."))
    out.append(dict(
        k="The sign says 40, the road says more",
        v=f"OpenStreetMap tags this bypass as 3 + 3 lanes, divided, maxspeed {S['posted_limit']} km/h. "
          f"A six-lane divided carriageway is built to invite well above that; a sign alone rarely wins that argument."))
    return out


def build(analysis="data/processed/site_analysis.json", metrics="models/detector_metrics.json",
          video_glob="outputs/video_*/summary.json", out="outputs/dashboard.html"):
    data = json.load(open(analysis))
    data["insights"] = insights(data)
    data["detector"] = json.load(open(metrics)) if os.path.exists(metrics) else None
    data["videos"] = [json.load(open(p)) for p in sorted(glob.glob(video_glob))]
    vend = os.path.join(os.path.dirname(__file__), "vendor")
    html = open(TEMPLATE, encoding="utf-8").read()
    html = html.replace("/*__LEAFLET_CSS__*/", open(os.path.join(vend, "leaflet.css"), encoding="utf-8").read())
    html = html.replace("/*__LEAFLET_JS__*/", open(os.path.join(vend, "leaflet.js"), encoding="utf-8").read())
    html = html.replace("/*__DATA__*/null", json.dumps(data))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "w", encoding="utf-8").write(html)
    return out


if __name__ == "__main__":
    print(build())
