"""Region Zell am See - Kaprun - Grossglockner, Norden oben."""
import cv2
from .common import *
from topocase.geo import PX

def build():
    k = 330.0
    v = View(*corner(west=12.575, north=47.4948, k=k), k=k)
    z = elevation(v)
    osm = load('osm_glockner.json')
    lake = clean(polygon_mm(*[np.stack(v.pt(*np.array(r).T), 1) for r in osm['water']]))
    road = lines(v, osm['roads'], .8)
    peaks = (triangle(v, 47.3288, 12.7373) | triangle(v, 47.1883, 12.6876) | triangle(v, 47.0742, 12.6939)
             | disc(v, 47.0818, 12.8425, 1.5))
    h = relief(z, loc=.4, hmax=2.0)
    n, lab = cv2.connectedComponents(lake.astype(np.uint8))
    for i in range(1, n):
        h[lab == i] = np.median(h[lab == i])             # Seen sind flach
    h = np.where(road, smooth(h, .5) + .12, h).astype(np.float32)
    d = Design(h, [('dark', bands(z, [50], 1.0)[0]), ('white', glaciers_1969(v) | lake), ('red', road | peaks)],
               'Zell am See und Kaprun', ['Dreiecke: Schmittenhöhe, Kitzsteinhorn,', 'Großglockner. Punkt: Hochtor',
                                          'Rot: Glocknerstraßen. Weiß: Eis und Seen.'])
    d.raised(peaks)
    return d
