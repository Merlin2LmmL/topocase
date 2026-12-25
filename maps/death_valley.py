from .common import *
from topocase.geo import X, Y

def build():
    v = View(36.35, -116.95, ay=95, bearing=-22, k=800)
    z = elevation(v)
    salt = clean(smooth(z, .25) < -55, .6)
    mid, top = bands(z, [40, 75])
    # Mesquite Flat Dunes: Duenenkaemme als erhabene Wellen (ueberhoeht, sonst unsichtbar)
    cx, cy = v.pt(36.620, -117.110)
    patch = ((X - cx) / 6.5) ** 2 + ((Y - cy) / 6.0) ** 2 <= 1
    xs = np.linspace(-6, 6, 60)
    crests = polyline_mm([np.stack([cx + xs, cy + dy + .75 * np.sin(xs * 1.5 + dy)], 1) for dy in (-4, -1.5, 1, 3.5)], .8) & patch
    peak = triangle(v, 36.1698, -117.0892, 1.5)                                  # Telescope Peak
    furnace = icon(v, 36.4570, -116.8660, 'thermo', 1.8)                         # Furnace Creek
    h = np.where(salt, .2, .4 + relief(z, hmax=1.6, eq=.2))
    h = np.where(patch, .7, h)
    d = Design(h.astype(np.float32), [('dark', mid & ~patch), ('black', (top | patch)), ('white', salt | crests),
                                      ('red', furnace | peak)], 'Death Valley',
               ['Thermometer: Furnace Creek', 'Wellen: Mesquite Flat Dunes', 'Dreieck: Telescope Peak',
                'Weiß: Salzpfanne'])
    d.raised(furnace | peak)
    d.raised(crests, .45)
    return d
