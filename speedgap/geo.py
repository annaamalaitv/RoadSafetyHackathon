"""Map reading for SpeedGap.

Reads an OpenStreetMap export (.osm XML), pulls out the road we care about,
cuts it into fixed-length segments and works out what sits along each one:
homes, schools, junctions, crossings. Everything is in local metres so the
maths stays simple.
"""
from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

import numpy as np

R_EARTH = 6_371_000.0


class LocalProjection:
    """Equirectangular projection around a reference point. Good to a few cm over a few km."""

    def __init__(self, lat0: float, lon0: float):
        self.lat0, self.lon0 = lat0, lon0
        self.kx = math.cos(math.radians(lat0)) * math.pi / 180 * R_EARTH
        self.ky = math.pi / 180 * R_EARTH

    def to_xy(self, lat, lon):
        return (np.asarray(lon) - self.lon0) * self.kx, (np.asarray(lat) - self.lat0) * self.ky

    def to_latlon(self, x, y):
        return self.lat0 + np.asarray(y) / self.ky, self.lon0 + np.asarray(x) / self.kx


@dataclass
class OSMData:
    nodes: dict
    ways: list
    bounds: tuple
    proj: LocalProjection = field(init=False)

    def __post_init__(self):
        s, w, n, e = self.bounds
        self.proj = LocalProjection((s + n) / 2, (w + e) / 2)


def load_osm(path: str) -> OSMData:
    root = ET.parse(path).getroot()
    b = root.find("bounds")
    bounds = tuple(float(b.get(k)) for k in ("minlat", "minlon", "maxlat", "maxlon"))
    nodes = {}
    for n in root.findall("node"):
        tags = {t.get("k"): t.get("v") for t in n.findall("tag")}
        nodes[n.get("id")] = (float(n.get("lat")), float(n.get("lon")), tags)
    ways = []
    for w in root.findall("way"):
        tags = {t.get("k"): t.get("v") for t in w.findall("tag")}
        refs = [x.get("ref") for x in w.findall("nd") if x.get("ref") in nodes]
        if refs:
            ways.append({"id": w.get("id"), "tags": tags, "refs": refs})
    return OSMData(nodes, ways, bounds)


def way_xy(osm: OSMData, way) -> np.ndarray:
    lat = [osm.nodes[r][0] for r in way["refs"]]
    lon = [osm.nodes[r][1] for r in way["refs"]]
    x, y = osm.proj.to_xy(lat, lon)
    return np.column_stack([x, y])


def centroid_xy(osm: OSMData, way) -> np.ndarray:
    return way_xy(osm, way).mean(axis=0)


# ---------------------------------------------------------------- polylines

def polyline_length(p: np.ndarray) -> float:
    return float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum())


def resample(p: np.ndarray, step: float) -> np.ndarray:
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    s = np.arange(0, d[-1] + 1e-9, step)
    return np.column_stack([np.interp(s, d, p[:, 0]), np.interp(s, d, p[:, 1])])


def chain_ways(polys: list[np.ndarray], tol: float = 5.0) -> np.ndarray:
    """Join way pieces end-to-end into one polyline (flipping pieces as needed)."""
    polys = [p.copy() for p in polys]
    line = polys.pop(0)
    while polys:
        best = None
        for i, p in enumerate(polys):
            for flip in (False, True):
                q = p[::-1] if flip else p
                for at_end in (True, False):
                    a = line[-1] if at_end else line[0]
                    b = q[0] if at_end else q[-1]
                    d = np.linalg.norm(a - b)
                    if best is None or d < best[0]:
                        best = (d, i, flip, at_end)
        d, i, flip, at_end = best
        q = polys.pop(i)
        q = q[::-1] if flip else q
        line = np.vstack([line, q[1:] if d < tol else q]) if at_end else np.vstack([q[:-1] if d < tol else q, line])
    return line


def carriageway_centreline(osm: OSMData, road_name: str) -> tuple[np.ndarray, list[dict]]:
    """Centreline of a (possibly dual-carriageway) road, resampled at 5 m.

    OSM maps a divided road as two one-way ways. We chain each direction, then
    average them point-by-point along the longer one.
    """
    ways = [w for w in osm.ways if w["tags"].get("name") == road_name and "highway" in w["tags"]]
    if not ways:
        raise ValueError(f"No way named {road_name!r} in the map")
    polys = [way_xy(osm, w) for w in ways]
    # group into directions by heading of each piece
    heads = [math.atan2(*(p[-1] - p[0])[::-1]) for p in polys]
    ref = heads[0]
    grp_a = [p for p, h in zip(polys, heads) if math.cos(h - ref) > 0]
    grp_b = [p for p, h in zip(polys, heads) if math.cos(h - ref) <= 0]
    a = resample(chain_ways(grp_a), 5.0)
    if not grp_b:
        return a, ways
    b = resample(chain_ways(grp_b), 5.0)
    # pair each point on a with nearest on b
    from scipy.spatial import cKDTree
    tree = cKDTree(b)
    _, idx = tree.query(a)
    centre = (a + b[idx]) / 2
    return resample(centre, 5.0), ways


def project_onto(line: np.ndarray, pts: np.ndarray):
    """Chainage (m along line), signed offset (m, +left) and distance for each point."""
    seg_a, seg_b = line[:-1], line[1:]
    ab = seg_b - seg_a
    L = np.linalg.norm(ab, axis=1)
    cum = np.r_[0, np.cumsum(L)]
    out = []
    for p in np.atleast_2d(pts):
        t = np.clip(((p - seg_a) * ab).sum(1) / np.maximum(L ** 2, 1e-9), 0, 1)
        proj = seg_a + ab * t[:, None]
        d = np.linalg.norm(p - proj, axis=1)
        i = int(np.argmin(d))
        cross = ab[i, 0] * (p[1] - seg_a[i, 1]) - ab[i, 1] * (p[0] - seg_a[i, 0])
        out.append((cum[i] + t[i] * L[i], math.copysign(d[i], cross), d[i]))
    return np.array(out)


def segment_intersections(line: np.ndarray, other: np.ndarray, tol: float = 15.0) -> list[float]:
    """Chainages where another road meets/crosses the line (within tol metres)."""
    res = project_onto(line, other)
    hits = res[res[:, 2] < tol]
    if len(hits) == 0:
        return []
    ch = np.sort(hits[:, 0])
    groups, cur = [], [ch[0]]
    for c in ch[1:]:
        if c - cur[-1] < 30:
            cur.append(c)
        else:
            groups.append(float(np.mean(cur)))
            cur = [c]
    groups.append(float(np.mean(cur)))
    return groups
