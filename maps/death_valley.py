from .common import *

def build():
    v = View(36.35, -116.95, ay=95, bearing=-22, k=800)
    z = elevation(v)
    salt = clean(smooth(z, .25) < -55, .6)
    mid, top = bands(z, [40, 75])
    # Mesquite Flat Dunes als ganze weisse Flaeche (Umriss ungefaehr)
    ring = np.array([(36.655, -117.135), (36.648, -117.095), (36.622, -117.072), (36.600, -117.085),
                     (36.597, -117.120), (36.612, -117.145), (36.632, -117.150)])
    p = np.stack(v.pt(*ring.T), 1)
    t = np.linspace(0, 1, 12, endpoint=False)[:, None]                          # runder Umriss (Catmull-Rom)
    curve = []
    for i in range(len(p)):
        a, b, c, d = (p[(i + j - 1) % len(p)] for j in range(4))
        curve.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    patch = polygon_mm(np.vstack(curve))
    peak = triangle(v, 36.1698, -117.0892, 1.5)                                  # Telescope Peak
    furnace = icon(v, 36.4570, -116.8660, 'thermo', 1.8)                         # Furnace Creek
    h = np.where(salt, .2, .4 + relief(z, hmax=1.6, eq=.2))
    h = np.where(patch, .7, h)
    d = Design(h.astype(np.float32), [('dark', mid & ~patch), ('black', top & ~patch), ('white', salt | patch),
                                      ('red', furnace | peak)], 'Death Valley',
               ['Thermometer: Furnace Creek', 'Weiß: Salzpfanne und', 'Mesquite Flat Dunes', 'Dreieck: Telescope Peak',
                ])
    d.raised(furnace | peak)
    return d
