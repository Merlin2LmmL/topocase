from scipy.ndimage import zoom
from skimage.graph import route_through_array

from .common import *

# Stuetzpunkte der Autostrassen (ungefaehr); dazwischen folgt die Linie dem flachsten Weg im Gelaende
ROADS = {
    'CA-41 Wawona Road': [(37.537, -119.656), (37.653, -119.703), (37.7156, -119.677), (37.716, -119.655)],
    'Glacier Point Road': [(37.653, -119.703), (37.663, -119.662), (37.667, -119.625), (37.7305, -119.5736)],
    'Yosemite Valley': [(37.716, -119.655), (37.724, -119.635), (37.748, -119.588), (37.7385, -119.5725)],
    'CA-140 El Portal': [(37.6747, -119.784), (37.688, -119.730), (37.7185, -119.710), (37.716, -119.655)],
    'CA-120 Big Oak Flat': [(37.7185, -119.710), (37.755, -119.800), (37.801, -119.874)],
    'CA-120 Tioga Road': [(37.755, -119.800), (37.870, -119.650), (37.807, -119.566), (37.8105, -119.4857),
                          (37.831, -119.462), (37.874, -119.360), (37.911, -119.258)],
}


def roads(v, z, width=.6):
    step = 3                                                   # Rechenraster 0.45 mm
    g = smooth(z, .3)[::step, ::step]
    gy, gx = np.gradient(g, .15 * step * v.k)
    cost = 1 + (np.hypot(gx, gy) / .07) ** 2                   # steiler als 7 % wird schnell teuer
    out = []
    for pts in ROADS.values():
        cells = []
        for lat, lon in pts:
            x, y = v.pt(lat, lon)
            cells.append((int(np.clip(y / .15 / step, 0, g.shape[0] - 1)), int(np.clip(x / .15 / step, 0, g.shape[1] - 1))))
        for a, b in zip(cells, cells[1:]):
            path, _ = route_through_array(cost, a, b, fully_connected=True, geometric=True)
            p = np.array(path, float)[:, ::-1] * step * .15
            k = np.ones(5) / 5
            if len(p) > 8:                                      # Rasterzacken glaetten, Enden behalten
                q = np.stack([np.convolve(p[:, i], k, 'valid') for i in (0, 1)], 1)
                p = np.vstack([p[0], q, p[-1]])
            out.append(p)
    return polyline_mm(out, width)


def build():
    v = View(37.752, -119.590, ay=98, bearing=50, k=430)
    z = elevation(v)
    water = clean(landcover(v, 80) > .3, .45)
    mid, top = bands(z, [30, 68])
    peaks = star(v, 37.7459, -119.5332, 2.1)                                     # Half Dome
    for lat, lon in [(37.7340, -119.6377),      # El Capitan
                     (37.7678, -119.4894)]:     # Clouds Rest
        peaks |= triangle(v, lat, lon, 1.35)
    road = roads(v, z)
    red = road | peaks
    h = relief(z, hmax=1.9, eq=.2)
    d = Design(np.where(water, .15, h).astype(np.float32), [('dark', mid), ('white', top | water), ('red', red)], 'Yosemite',
               ['Stern: Half Dome', 'Dreiecke: El Capitan, Clouds Rest', 'Linien: CA-41, CA-120 (Tioga Road),',
                'CA-140, Glacier Point Road', 'Oben ist Nordosten.'])
    d.raised(red)
    return d
