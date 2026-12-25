import json, os
import numpy as np
from topocase.design import Design
from topocase.geo import (DATA, NX, NY, R_EARTH, H, W, View, clean, disc, elevation, icon, landcover, lines, polygon_mm,
                          polyline_mm, relief, river_through, smooth, star, triangle)

def load(name):
    with open(os.path.join(DATA, name)) as f:
        return json.load(f)

def bands(z, percentiles, mm=.8):
    """Masken 'oberhalb von Perzentil p' fuer jede Zahl in percentiles."""
    g = smooth(z)
    return [clean(g > t, mm) for t in np.percentile(g, percentiles)]

def glaciers_1969(v):
    """Gletscherstand des Oesterreichischen Gletscherinventars GI1 (1969)."""
    polys = []
    for ring in load('glaciers_1969.json'):
        x, y = v.pt(*np.array(ring).T)
        if x.max() > 0 and x.min() < W and y.max() > 0 and y.min() < H:
            polys.append(np.clip(np.stack([x, y], 1), -300, 600))
    return clean(polygon_mm(*polys)) if polys else np.zeros((NY, NX), bool)

def corner(west=None, east=None, north=None, k=200.0, up_east=False):
    """Kartenmitte aus den Kanten eines Ausschnitts."""
    dlat = lambda m: np.degrees(m / R_EARTH)
    half_w, half_h = W / 2 * k, H / 2 * k
    lat = north - dlat(half_w if up_east else half_h)
    dlon = dlat(half_h if up_east else half_w) / np.cos(np.radians(lat))
    return lat, (east - dlon if up_east else west + dlon)
