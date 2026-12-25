"""Eigene Karte aus einer JSON-Datei (siehe examples/)."""
import json
from .common import *

def build(path):
    with open(path, encoding='utf-8') as f:
        c = json.load(f)
    v = View(c['lat'], c['lon'], ax=c.get('x_mm', 37.5), ay=c.get('y_mm', 75.5), bearing=c.get('bearing', 0),
             k=c.get('meters_per_mm', 300))
    z = elevation(v)
    mid, top = bands(z, c.get('color_percentiles', [40, 75]))
    water = clean(landcover(v, 80) > .45, .5) if c.get('water', True) else np.zeros((NY, NX), bool)
    ice = clean(landcover(v, 70) > .5, .6) if c.get('glaciers', False) else np.zeros((NY, NX), bool)
    red = np.zeros((NY, NX), bool)
    for m in c.get('markers', []):
        kind, lat, lon, size = m.get('type', 'dot'), m['lat'], m['lon'], m.get('size', 1.6)
        if kind == 'dot':
            red |= disc(v, lat, lon, size)
        elif kind == 'ring':
            red |= disc(v, lat, lon, size, size * .5)
        elif kind == 'star':
            red |= star(v, lat, lon, size)
        elif kind == 'triangle':
            red |= triangle(v, lat, lon, size)
        else:
            red |= icon(v, lat, lon, kind, size)
    if c.get('routes'):
        red |= lines(v, c['routes'], c.get('route_width', .6))
    h = relief(z, hmax=2.0, eq=.2)
    h = np.where(water, .15, h).astype(np.float32)
    d = Design(h, [('dark', mid), ('white', top | water | ice), ('red', red)], c.get('title', ''), c.get('caption', []))
    d.raised(red)
    return d
