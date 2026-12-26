"""Design -> 3MF: Rueckplatte mit Kameraausschnitt, ein Teil je Filament, automatische Farb- und Schichtzuordnung."""
import zipfile
from xml.sax.saxutils import quoteattr
import cv2, manifold3d as m3, numpy as np, shapely, shapely.geometry as sg
from scipy.ndimage import distance_transform_edt
from shapely.ops import unary_union
from skimage import measure
from .design import COLORS, FILAMENTS
from .geo import H, NX, NY, PX, W, smooth
from .phone import PHONE, camera_box

B0, FINE, COARSE, Z_COLOR = .8, .06, .12, .44      # Grundplatte, Schichthoehen, ab hier farbig
SX, SY = .5, .8                                    # Uebermass je Seite, spannt den TPU-Rahmen
BX, BY = PHONE['width'] / 2 + SX, PHONE['height'] / 2 + SY
Z0, BEVEL = .44, 1.2
F = 3                                              # Ueberabtastung fuer die Konturen

def _rrect(x0, y0, x1, y1, r):
    return sg.box(x0 + r, y0 + r, x1 - r, y1 - r).buffer(r, quad_segs=24)

def _shape():
    out = _rrect(-BX, -BY, BX, BY, PHONE['corner_radius'])
    mx0, my0, mx1, my1, r = camera_box()
    x0, x1, y1, y0 = mx0 - W / 2, mx1 - W / 2, H / 2 - my0, H / 2 - my1
    opening = _rrect(x0, y0, x1, y1, r)
    notch = opening
    cam = PHONE['camera']
    if cam['left'] < 4 and cam['top'] < 4 and cam['width'] > 25:     # grosser Block in der Ecke:
        notch = opening | sg.box(-200, y0 + 8.5, x0 + r, 200) | sg.box(-200, y1 - r, x1 - 8.5, 200)   # Rand uebernimmt der Rahmen
    ring = ((opening.buffer(1.6, quad_segs=24) - notch) & out.buffer(-1.25, quad_segs=24)).buffer(0)
    ring = max(getattr(ring, 'geoms', [ring]), key=lambda p: p.area)
    ringtop = (opening.buffer(1.4, quad_segs=24) - opening.buffer(.2, quad_segs=24)) & ring
    return out, notch, opening, ring, ringtop

def _up(a):
    return cv2.resize(a.astype(np.float32), (NX * F, NY * F), interpolation=cv2.INTER_CUBIC)

def _contour(field, level, tol=.035):
    """Gebiet field >= level als Polygon in Huellenkoordinaten (Mitte = Plattenmitte, y nach oben)."""
    p = np.pad(field, 1, constant_values=-9)
    rings = []
    for c in measure.find_contours(p, level):
        x = (c[:, 1] - 1 + .5) * PX / F - W / 2
        y = H / 2 - (c[:, 0] - 1 + .5) * PX / F
        if len(x) > 3:
            rings.append(sg.Polygon(np.stack([x, y], 1)).buffer(0))
    g = sg.Polygon()
    for r in sorted(rings, key=lambda r: -r.area):
        g = g.symmetric_difference(r)
    return g.simplify(tol).buffer(0)

def _tidy(g, r=.2, amin=.35):
    """Nichts schmaler als eine 0,4er Bahn."""
    g = g.buffer(-r, quad_segs=4).buffer(2 * r, quad_segs=4).buffer(-r, quad_segs=4).simplify(.04)
    keep = [sg.Polygon(p.exterior, [i for i in p.interiors if sg.Polygon(i).area > amin])
            for p in getattr(g, 'geoms', [g]) if p.geom_type == 'Polygon' and p.area > amin]
    return unary_union(keep)

def _cross(g):
    contours = []
    for p in getattr(g, 'geoms', [g]):
        if p.geom_type != 'Polygon' or p.area < .02:
            continue
        p = sg.polygon.orient(p)
        contours += [np.array(r.coords)[:-1] for r in [p.exterior, *p.interiors]]
    return m3.CrossSection(contours) if contours else m3.CrossSection()

def _extrude(layers, mask, z0):
    parts = []
    for z, g in layers.items():
        if z <= z0 + 1e-6:
            continue
        c = _cross(g if mask is None else g & mask)
        if c.area() >= .05:
            parts.append(m3.Manifold.extrude(c, z - z0).translate((0, 0, z0)))
    return m3.Manifold.batch_boolean(parts, m3.OpType.Add) if parts else m3.Manifold()

SKIN = .36                                         # Deckschicht fuer Akzente, deckt auf Schwarz

def height_split(d, h):
    """(Hoehe, untere Farbe, obere Farbe) fuer Schwarz/Grau nach Druckhoehe, Anteile etwa wie im Design."""
    labels = d.labels()
    black, grey = h[labels == 1], h[labels == 2]
    if not len(black) or not len(grey):
        return relief_top(h), 1 if len(black) else 2, 2 if len(black) else 1
    lower, upper = (1, 2) if black.mean() <= grey.mean() else (2, 1)
    base = labels <= 2
    return float(np.quantile(h[base], (labels[base] == lower).mean())), lower, upper

def relief_top(h):
    return float(h.max()) + 1

def build(d, relief_mm=2.4, ring_slot=1, few_changes=True):
    """-> {slot: Manifold}. ring_slot: Filament des Kamerarands, 1 Schwarz (Standard) oder 3 Weiss.
    few_changes: Schwarz und Grau nach Druckhoehe statt nach Flaeche, Weiss und Rot nur als Deckschicht."""
    out, notch, opening, ring, ringtop = _shape()
    inner = out.buffer(-BEVEL, quad_segs=24)
    h = smooth(np.clip(d.height * (relief_mm / float(d.height.max())), 0, relief_mm), .12)
    gx, gy = np.meshgrid((np.arange(NX * F) + .5) * PX / F - W / 2, H / 2 - (np.arange(NY * F) + .5) * PX / F)
    edge = distance_transform_edt(shapely.contains_xy(inner, gx, gy)) * PX / F
    cap = 1.55 + .45 * edge                          # zum Rand hin abflachen
    hu = np.clip(-.12 * np.logaddexp(-_up(h) / .12, -cap / .12), 0, relief_mm)
    levels = [round(.2 + COARSE * k, 3) for k in range(6)]
    levels += [round(B0 + FINE * k, 3) for k in range(1, int(relief_mm / FINE) + 3)]
    levels += [round(B0 + relief_mm + COARSE * k, 3) for k in range(2, 30)]
    layers, below = {}, None
    for z in levels:
        if z > 4.3:
            break
        parts = []
        if z <= B0 + 1e-6:
            parts = [(out if z <= Z0 + 1e-6 else out.buffer(-(z - Z0), quad_segs=24)) - notch]
        else:
            level = z - B0 - FINE / 2
            if level < relief_mm:
                g = _tidy(_contour(hu, level) & inner)
                if below is not None:                # Stufen sauber ineinander
                    g = (g & below.buffer(-.02)).buffer(-.03).buffer(.03)
                below = g
                parts.append(g)
            if z <= Z0 + BEVEL + 1e-6:
                parts.append(out.buffer(-(z - Z0), quad_segs=24) - inner)
            parts = [unary_union(parts) - notch, ringtop if z > 4.1 else ring]
        g = unary_union(parts).buffer(0)
        if not g.is_empty:
            layers[z] = g
    rim = out.buffer(-(BEVEL + .2), quad_segs=24) - opening.buffer(1.6, quad_segs=24) - notch
    labels = d.labels()
    taken, masks = sg.Polygon(), {}
    for slot in (4, 3, 2):                           # Rot vor Weiss vor Grau
        m = labels == slot
        if m.any():
            g = _contour(_up(smooth(m.astype(np.float32), .1)), .5)
            g = _tidy(g - taken.buffer(.02), .16 if slot == 4 else .22, .2) & rim
            masks[slot] = g - taken
            taken = unary_union([taken, masks[slot]])
    body = _extrude(layers, None, 0.)
    if few_changes:
        skin = body - body.translate((0, 0, -SKIN))
        solids = {slot: _extrude(layers, g, Z_COLOR) ^ skin for slot, g in masks.items() if slot > 2}
        split, lower, upper = height_split(d, h)
        base = body
        for s in solids.values():
            base = base - s
        base = base - m3.Manifold.extrude(_cross(ring), 6.0).translate((0, 0, Z_COLOR))     # Kamerarand bleibt schwarz
        above = base ^ m3.Manifold.cube((200, 300, 10)).translate((-100, -150, B0 + split))
        if lower == 2:                               # Grau unten, Schwarz oben
            above = (base - above) ^ m3.Manifold.cube((200, 300, 10)).translate((-100, -150, Z_COLOR))
        solids[2] = above
    else:
        solids = {slot: _extrude(layers, g, Z_COLOR) for slot, g in masks.items()}
    for s in solids.values():
        body = body - s
    body = max(body.decompose(), key=lambda m: m.volume())
    if ring_slot != 1:                               # Kamerarand in Gehaeusefarbe
        c = _cross(ring)
        band = body ^ m3.Manifold.extrude(c, 6.0).translate((0, 0, Z_COLOR))
        body = body - band
        solids[ring_slot] = solids.get(ring_slot, m3.Manifold()) + band
    solids[1] = body
    return {k: v for k, v in sorted(solids.items()) if not v.is_empty()}

def _mesh_xml(man):
    mesh = man.to_mesh()
    v = ''.join(f'<vertex x="{a:.4f}" y="{b:.4f}" z="{c:.4f}"/>' for a, b, c in mesh.vert_properties[:, :3])
    t = ''.join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in mesh.tri_verts)
    return f'<mesh><vertices>{v}</vertices><triangles>{t}</triangles></mesh>'

def write_3mf(solids, path, title='Rueckplatte', relief_mm=2.4):
    ids = {slot: i + 1 for i, slot in enumerate(solids)}
    top = len(solids) + 1
    objects = ''.join(f'<object id="{ids[s]}" type="model" name={quoteattr(FILAMENTS[s])}>{_mesh_xml(m)}</object>'
                      for s, m in solids.items())
    comps = ''.join(f'<component objectid="{i}"/>' for i in ids.values())
    model = ('<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" '
             'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><resources>'
             f'{objects}<object id="{top}" type="model" name={quoteattr(title)}><components>{comps}</components></object>'
             f'</resources><build><item objectid="{top}"/></build></model>')
    meta = lambda k, v: f'<metadata key="{k}" value={quoteattr(str(v))}/>'
    parts = ''.join(f'<part id="{ids[s]}" subtype="normal_part">{meta("name", FILAMENTS[s])}{meta("extruder", s)}</part>'
                    for s in solids)
    settings = (f'<?xml version="1.0" encoding="UTF-8"?><config><object id="{top}">{meta("name", title)}'
                f'{meta("extruder", 1)}{meta("wall_loops", 3)}{meta("sparse_infill_density", "100%")}{parts}</object></config>')

    def rng(a, b, lh):
        opts = [('extruder', 0), ('layer_height', lh)]
        return f'<range min_z="{a}" max_z="{b}">' + ''.join(f'<option opt_key="{k}">{v}</option>' for k, v in opts) + '</range>'
    z1 = round(B0 + relief_mm + COARSE, 2)
    ranges = ('<?xml version="1.0" encoding="UTF-8"?><objects><object id="1">'
              + rng(0, B0, COARSE) + rng(B0, z1, FINE) + rng(z1, 20, COARSE) + '</object></objects>')
    types = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
             '<Default Extension="config" ContentType="application/xml"/><Default Extension="xml" ContentType="application/xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="model" Target="/3D/3dmodel.model" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in (('[Content_Types].xml', types), ('_rels/.rels', rels), ('3D/3dmodel.model', model),
                           ('Metadata/model_settings.config', settings), ('Metadata/layer_config_ranges.xml', ranges)):
            z.writestr(name, data)
