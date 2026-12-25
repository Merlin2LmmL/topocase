"""Karten-Koordinaten, Datenquellen und Zeichenwerkzeuge. Alle Masse in mm auf der Platte."""
import gzip, heapq, io, os, urllib.request
import cv2, numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates

from .phone import H, W

PX = 0.15                                          # Rasterweite in mm
NX, NY = int(W / PX), int(H / PX)
X, Y = np.meshgrid((np.arange(NX) + .5) * PX, (np.arange(NY) + .5) * PX)
R_EARTH = 6371000.0
CACHE = os.environ.get('TOPOCASE_CACHE', os.path.expanduser('~/.cache/topocase'))
DATA = os.path.join(os.path.dirname(__file__), '..', 'data')

class View:
    """Punkt (lat0, lon0) liegt bei (ax, ay) mm; `bearing` = Kompassrichtung von 'oben'; k = Meter pro mm."""
    def __init__(self, lat0, lon0, ax=37.5, ay=75.5, bearing=0.0, k=500.0):
        self.lat0, self.lon0, self.ax, self.ay, self.k = lat0, lon0, ax, ay, k
        self.b = np.radians(bearing)
        u, v = (X - ax) * k, (ay - Y) * k
        east = u * np.cos(self.b) + v * np.sin(self.b)
        north = -u * np.sin(self.b) + v * np.cos(self.b)
        self.lat = lat0 + np.degrees(north / R_EARTH)
        self.lon = lon0 + np.degrees(east / (R_EARTH * np.cos(np.radians(lat0))))

    def pt(self, lat, lon):
        """Grad -> mm (x nach rechts, y nach unten)."""
        e = np.radians(np.asarray(lon) - self.lon0) * R_EARTH * np.cos(np.radians(self.lat0))
        n = np.radians(np.asarray(lat) - self.lat0) * R_EARTH
        return (self.ax + (e * np.cos(self.b) - n * np.sin(self.b)) / self.k,
                self.ay - (e * np.sin(self.b) + n * np.cos(self.b)) / self.k)

# ---------------------------------------------------------------- Daten
def _tile(lat, lon):
    name = f"{'N' if lat >= 0 else 'S'}{abs(lat):02d}{'E' if lon >= 0 else 'W'}{abs(lon):03d}"
    path = os.path.join(CACHE, name + '.hgt')
    if not os.path.exists(path):
        os.makedirs(CACHE, exist_ok=True)
        url = f"https://s3.amazonaws.com/elevation-tiles-prod/skadi/{name[:3]}/{name}.hgt.gz"
        print('lade', name)
        with urllib.request.urlopen(url, timeout=180) as r:
            raw = gzip.GzipFile(fileobj=io.BytesIO(r.read())).read()
        with open(path + '.tmp', 'wb') as f:
            f.write(raw)
        os.replace(path + '.tmp', path)
    return np.fromfile(path, '>i2').reshape(3601, 3601)

def elevation(v):
    """SRTM-Hoehen (30 m) auf dem Kartenraster."""
    la0, la1 = int(np.floor(v.lat.min())), int(np.floor(v.lat.max()))
    lo0, lo1 = int(np.floor(v.lon.min())), int(np.floor(v.lon.max()))
    m = np.zeros((3600 * (la1 - la0 + 1) + 1, 3600 * (lo1 - lo0 + 1) + 1), np.float32)
    for la in range(la0, la1 + 1):
        for lo in range(lo0, lo1 + 1):
            i, j = (la1 - la) * 3600, (lo - lo0) * 3600
            m[i:i + 3601, j:j + 3601] = _tile(la, lo)
    bad = m < -1000
    if bad.any():
        m = m[tuple(distance_transform_edt(bad, return_distances=False, return_indices=True))]
    return map_coordinates(m, [(la1 + 1 - v.lat) * 3600, (v.lon - lo0) * 3600], order=1, mode='nearest')

def landcover(v, cls):
    """Anteil (0..1) der ESA-WorldCover-Klasse: 10 Wald, 50 bebaut, 60 kahl, 70 Eis, 80 Wasser, 0 = keine Daten."""
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.windows import from_bounds
    total = np.zeros((NY, NX), np.float32)
    step = lambda x: int(np.floor(x / 3) * 3)
    for la in range(step(v.lat.min()), step(v.lat.max()) + 1, 3):
        for lo in range(step(v.lon.min()), step(v.lon.max()) + 1, 3):
            name = f"{'N' if la >= 0 else 'S'}{abs(la):02d}{'E' if lo >= 0 else 'W'}{abs(lo):03d}"
            url = ('/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/'
                   f'ESA_WorldCover_10m_2021_v200_{name}_Map.tif')
            inside = (v.lat >= la) & (v.lat < la + 3) & (v.lon >= lo) & (v.lon < lo + 3)
            if not inside.any():
                continue
            with rasterio.open(url) as d:
                w = from_bounds(v.lon[inside].min() - .01, v.lat[inside].min() - .01,
                                v.lon[inside].max() + .01, v.lat[inside].max() + .01,
                                d.transform).round_offsets().round_lengths()
                s = max(1, int(v.k * PX / 40))
                shape = (max(1, int(w.height) // s), max(1, int(w.width) // s))
                a = d.read(1, window=w, out_shape=shape, boundless=True, fill_value=0, resampling=Resampling.nearest)
                t = d.window_transform(w)
            c = (v.lon - t.c) / (t.a * w.width / shape[1]) - .5
            r = (v.lat - t.f) / (t.e * w.height / shape[0]) - .5
            part = map_coordinates(gaussian_filter((a == cls).astype(np.float32), .8), [r, c], order=1)
            total[inside] = part[inside]
    return total

# ---------------------------------------------------------------- Raster-Werkzeuge
def smooth(a, mm=.4):
    return gaussian_filter(a, mm / PX)

def clean(m, mm=.8):
    """Alles entfernen, was schmaler oder kleiner ist, als man drucken kann."""
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(mm / PX) | 1,) * 2)
    m = (cv2.GaussianBlur(m.astype(np.float32), (0, 0), 2) > .5).astype(np.uint8)
    m = cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_OPEN, k), cv2.MORPH_CLOSE, k)
    for value, area in ((1, 3.0), (0, 2.0)):
        n, lab, st, _ = cv2.connectedComponentsWithStats((m == value).astype(np.uint8))
        for i in range(1, n):
            if st[i, 4] * PX * PX < area:
                m[lab == i] = 1 - value
    return m.astype(bool)

def relief(z, hmax=1.5, loc=.45, eq=0.0):
    """Hoehen -> Relief 0..hmax mm: globale Hoehe plus lokaler Kontrast, optional teilweise egalisiert."""
    z = smooth(z, .3)
    lo, hi = np.percentile(z, [.5, 99.7])
    g = np.clip((z - lo) / (hi - lo), 0, 1)
    if eq:
        r = np.interp(z, np.percentile(z, np.arange(101)), np.arange(101) / 100)
        g = (1 - eq) * g + eq * r
    b = g - smooth(g, 7)
    f = (1 - loc) * g + loc * np.clip(b / np.percentile(np.abs(b), 99), -1, 1) * .5
    f = smooth(f, .2)
    lo, hi = np.percentile(f, [.2, 99.9])
    return np.clip((f - lo) / (hi - lo), 0, 1) * hmax

def _raster(draw, k=8):
    a = np.zeros((NY * k, NX * k), np.uint8)
    draw(a, lambda pts: np.round(np.asarray(pts, float) / PX * k * 16).astype(np.int32), k)
    return cv2.resize(a.astype(np.float32), (NX, NY), interpolation=cv2.INTER_AREA) > .4

def polyline_mm(paths, width):
    return _raster(lambda a, q, k: cv2.polylines(a, [q(p) for p in paths], False, 1,
                                                 max(1, int(round(width / PX * k))), cv2.LINE_8, 4))

def polygon_mm(*polys):
    return _raster(lambda a, q, k: [cv2.fillPoly(a, [q(p)], 1, cv2.LINE_8, 4) for p in polys])

def lines(v, segments, width):
    """segments: Liste von [(lat, lon), ...]."""
    return polyline_mm([np.stack(v.pt(*np.array(s).T), 1) for s in segments], width)

def disc(v, lat, lon, r, inner=0.0):
    x, y = v.pt(lat, lon)
    d = np.hypot(X - x, Y - y)
    return (d <= r) & (d >= inner)

# ---------------------------------------------------------------- Symbole (eigene Piktogramme, keine Logos)
def _at(v, lat, lon):
    return np.array(v.pt(lat, lon), float)

def star(v, lat, lon, r=2.0, points=5, inner=.45):
    a = -np.pi / 2 + np.arange(2 * points) * np.pi / points
    rr = np.where(np.arange(2 * points) % 2, r * inner, r)
    return polygon_mm(_at(v, lat, lon) + np.stack([rr * np.cos(a), rr * np.sin(a)], 1))

def triangle(v, lat, lon, r=1.5):
    return polygon_mm(_at(v, lat, lon) + np.array([[0, -r], [r * .9, r * .65], [-r * .9, r * .65]]))

def icon(v, lat, lon, kind, s=1.7):
    """s = halbe Symbolbreite in mm."""
    c = _at(v, lat, lon)
    P = lambda pts: c + np.array(pts, float) * s
    circle = lambda cx, cy, r, a0=0, a1=360: P([[cx + r * np.cos(t), cy + r * np.sin(t)]
                                                for t in np.radians(np.linspace(a0, a1, 40))])
    if kind == 'chip':            # Prozessor mit Pins
        m = polygon_mm(P([[-.65, -.65], [.65, -.65], [.65, .65], [-.65, .65]]))
        m &= ~polygon_mm(P([[-.25, -.25], [.25, -.25], [.25, .25], [-.25, .25]]))
        pins = [P([[t, a], [t, b]]) for t in (-.33, .33) for a, b in ((-.6, -1), (.6, 1))]
        pins += [P([[a, t], [b, t]]) for t in (-.33, .33) for a, b in ((-.6, -1), (.6, 1))]
        return m | polyline_mm(pins, .45)
    if kind == 'search':          # Lupe
        return polyline_mm([circle(-.2, -.2, .65), P([[.3, .3], [.95, .95]])], .6)
    if kind == 'chat':            # Sprechblase
        return polygon_mm(circle(0, -.15, .85), P([[-.6, .3], [-.8, 1.05], [.05, .65]]))
    if kind == 'bolt':            # Blitz
        return polygon_mm(P([[.25, -1.1], [-.65, .15], [-.05, .15], [-.3, 1.1], [.65, -.2], [.05, -.2]]))
    if kind == 'play':            # Abspieldreieck
        return polygon_mm(P([[-.65, -.9], [.95, 0], [-.65, .9]]))
    if kind == 'spark':           # vierzackiger Funke
        return star(v, lat, lon, 1.25 * s, 4, .3)
    if kind == 'pen':             # Stiftspitze
        return polygon_mm(P([[0, 1.1], [-.7, -.1], [-.35, -.9], [.35, -.9], [.7, -.1]])) & ~polyline_mm([P([[0, .1], [0, 1.1]])], .35)
    if kind == 'thermo':          # Thermometer
        return polygon_mm(circle(0, .55, .5)) | polyline_mm([P([[0, -1], [0, .5]])], .65)
    if kind == 'geyser':          # Fontaene
        return polyline_mm([P([[0, .9], [0, -1]]), P([[0, -.2], [-.65, -.75]]), P([[0, -.2], [.65, -.75]]),
                            P([[-.75, .9], [.75, .9]])], .5)
    if kind == 'spring':          # Thermalbecken (Ringe)
        return polyline_mm([circle(0, 0, .95)], .5) | polygon_mm(circle(0, 0, .3))
    raise ValueError(kind)

def river_through(v, z, waypoints, width=.75):
    """Flusslauf als tiefster Weg durch die Wegpunkte (aus den Hoehendaten, also genaehert)."""
    s = 3
    zs = smooth(z, .15)[::s, ::s].astype(float)
    n, m = zs.shape
    cost = np.exp((zs - zs.min()) / 70.)

    def cell(p):
        x, y = v.pt(*p)
        return (min(max(int(y / PX / s), 0), n - 1), min(max(int(x / PX / s), 0), m - 1))
    cells, path = [cell(p) for p in waypoints], []
    for a, b in zip(cells, cells[1:]):
        dist, prev, q = {a: 0.}, {}, [(0., a)]
        while q:
            d, c = heapq.heappop(q)
            if c == b:
                break
            if d > dist[c]:
                continue
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                i, j = c[0] + di, c[1] + dj
                if 0 <= i < n and 0 <= j < m:
                    nd = d + cost[i, j] * np.hypot(di, dj)
                    if nd < dist.get((i, j), 1e300):
                        dist[i, j], prev[i, j] = nd, c
                        heapq.heappush(q, (nd, (i, j)))
        seg = [b]
        while seg[-1] != a:
            seg.append(prev[seg[-1]])
        path += seg[::-1]
    return polyline_mm([np.array([((j * s + .5) * PX, (i * s + .5) * PX) for i, j in path])], width)
