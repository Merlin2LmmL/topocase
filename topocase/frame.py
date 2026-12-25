"""Rahmen aus zwei Materialien: Grundgeruest aus PLA, vier aufgesteckte Eck-Bumper aus TPU.

Koordinaten: z = 0 ist die Handyrueckseite, +z nach hinten, -z zum Bildschirm; x nach rechts
von hinten gesehen, y nach oben. Gedruckt wird beides mit der Bildschirmseite nach unten, ohne Stuetzen.
"""
import math

import numpy as np
import shapely.geometry as sg
from shapely.affinity import rotate, scale, translate
from shapely.ops import unary_union
import trimesh
from manifold3d import CrossSection, Manifold
from shapely.geometry.polygon import orient

from .phone import PHONE, H, W, camera_box

WALL, BUMP, AIR, LIP = 2.0, 4.6, .2, 1.2          # PLA-Wand, Bumperdicke, Luft ums Handy, Lippe
CHAMF = 1.4                                        # Fase hinten aussen: der TPU-Flansch liegt darauf
FIT = .1                                           # Spalt PLA zu TPU

PW, PL, PT, PR = PHONE['width'], PHONE['height'], PHONE['thickness'], PHONE['corner_radius']
CW, CL, CR = PW + 2 * AIR, PL + 2 * AIR, PR + AIR
ZF, ZB = -(PT + .1), 2.5                           # Vorder- und Rueckseite des PLA-Rahmens
AX, AY = CW / 2 - CR, CL / 2 - CR                  # Mittelpunkt des Eckradius
ZM = -PT / 2
LEG = 17.0                                         # Schenkellaenge der Ecke, an beiden Seiten gleich
RIB_D = 14.6                                       # Abstand der geraden Rippen von der Ecke


def rrect(w, h, r, c=(0, 0)):
    r = max(.1, min(r, w / 2 - .01, h / 2 - .01))
    return translate(sg.box(-w / 2 + r, -h / 2 + r, w / 2 - r, h / 2 - r).buffer(r, quad_segs=32), *c)


def slab(g=0):
    return rrect(CW + 2 * g, CL + 2 * g, CR + g)


def prism(poly, z0, z1):
    out = Manifold()
    for g in getattr(poly, 'geoms', [poly]):
        if g.is_empty or g.area < .02:
            continue
        g = orient(g, 1.0)                        # aussen gegen, Loecher im Uhrzeigersinn
        rings = [list(g.exterior.coords)[:-1]] + [list(i.coords)[:-1] for i in g.interiors]
        cs = CrossSection([np.array(r) for r in rings])
        out += Manifold.extrude(cs, z1 - z0).translate((0, 0, z0))
        out.num_tri()
    return out


def chamfered(poly, z0, z1, bottom=0.0, top=0.0, step=.2):
    """Prisma, dessen Kanten unten und oben in Schichtstufen abgeschraegt sind."""
    out = prism(poly, z0 + bottom, z1 - top)
    for c, z, d in ((bottom, z0 + bottom, -1), (top, z1 - top, 1)):
        n = int(round(c / step))
        for i in range(n):
            a, b = sorted((z + d * i * step, z + d * (i + 1) * step))
            out += prism(poly.buffer(-(i + 1) * step, quad_segs=32), a, b + (.001 if d < 0 else 0))
            out.num_tri()
            out += prism(poly.buffer(-(i + 1) * step, quad_segs=32), a - .001, b)
            out.num_tri()
    return out


def camera():
    """Kameraoeffnung als Flaeche, plus der Streifen daneben, den der Rahmen auffuellt."""
    mx0, my0, mx1, my1, r = camera_box()
    x0, x1, y1, y0 = mx0 - W / 2, mx1 - W / 2, H / 2 - my0, H / 2 - my1
    cam = lambda g=0: rrect(x1 - x0 + 2 * g, y1 - y0 + 2 * g, r + g, ((x0 + x1) / 2, (y0 + y1) / 2))
    c = PHONE['camera']
    beside = sg.Polygon()
    if c['left'] < 4 and c['top'] < 4 and c['width'] > 25:
        beside = sg.Polygon([(-90, y0 + 8.7), (x0 + r, y0 + 8.7), (x0 + r, y1 - r),
                             (x1 - 8.7, y1 - r), (x1 - 8.7, 120), (-90, 120)])
    return cam, beside


def groove_places(sx, sy):
    """Drei Nuten je Ecke, spiegelgleich zur Eckdiagonale: (Punkt aussen, Richtung in Grad)."""
    r = math.radians(45)
    pts = [((CW / 2 + WALL, CL / 2 - RIB_D), 0.0),
           ((AX + (CR + WALL) * math.cos(r), AY + (CR + WALL) * math.sin(r)), 45.0),
           ((CW / 2 - RIB_D, CL / 2 + WALL), 90.0)]
    out = []
    for (px, py), ang in pts:
        out.append(((sx * px, sy * py), math.degrees(math.atan2(sy * math.sin(math.radians(ang)),
                                                               sx * math.cos(math.radians(ang))))))
    return out


def dovetail(place, mouth, root, depth, out=.0):
    """Schwalbenschwanz von der Aussenwand nach innen; 'out' verlaengert ihn nach aussen."""
    (px, py), ang = place
    p = sg.Polygon([(out, mouth / 2), (0, mouth / 2), (-depth, root / 2),
                    (-depth, -root / 2), (0, -mouth / 2), (out, -mouth / 2)])
    return translate(rotate(p, ang, origin=(0, 0)), px, py)


def _envelope(g, zg=0.0):
    """Aussenform des PLA-Rings mit Fase hinten."""
    return chamfered(slab(WALL + g), ZF - zg, ZB + zg, top=CHAMF)


def _collar(cam, g=0.0):
    out = Manifold()
    for i in range(20):                             # Kragen um die Kamera, 2.3 bis 4.3 mm
        z0 = 2.3 + i * .1
        out += prism(cam(2.6 - i / 19 + g), z0 - .001, z0 + .1)
        out.num_tri()
    return out


def base():
    cam, beside = camera()
    body = _envelope(0) + _collar(cam)
    body.num_tri()
    body -= prism(slab(0), ZF - 1, .39)
    body.num_tri()
    for i, g in enumerate((.3, .15)):               # Fase gegen den Elefantenfuss
        body -= prism(slab(g), ZF - 1, ZF + .2 * (i + 1))
        body.num_tri()
    top, bot = prism(slab(-1.15), 1.53, 1.54), prism(slab(0), .38, .39)
    body -= Manifold.batch_hull([bot, top])
    body.num_tri()
    body -= prism((slab(-1.15).difference(beside)).union(cam(0)), 1.5, 12)
    body.num_tri()
    body -= prism(cam(0), -1, 12)
    body.num_tri()
    for b in PHONE['buttons']:
        s = 1 if b['side'] == 'right' else -1
        y, half = PL / 2 - b['from_top'], b['length'] / 2
        dip = sg.Polygon([(CW / 2 + 1.0, y - half - 1), (CW / 2 + 1.0, y + half + 1),
                          (CW / 2 + WALL + .05, y + half + 3), (CW / 2 + WALL + 2, y + half + 3),
                          (CW / 2 + WALL + 2, y - half - 3), (CW / 2 + WALL + .05, y - half - 3)])
        body -= prism(scale(dip, s, 1, origin=(0, 0)), -12, 12)          # Mulde fuer den Finger
        body.num_tri()
        body -= _window_x(s, y, b['length'], b['height'])
        body.num_tri()
    for o in PHONE['bottom_openings']:
        body -= _window_y(o['center'], o['width'], o['height'])
        body.num_tri()
    for sx in (-1, 1):
        for sy in (-1, 1):
            for pl in groove_places(sx, sy):
                body -= prism(dovetail(pl, 2.1, 3.45, 1.0, out=1), ZF - 1, 1.0)
                body.num_tri()
    return body


def _slot2d(length, height):
    r = height / 2
    a = max(.01, length / 2 - r)
    return sg.LineString([(-a, 0), (a, 0)]).buffer(r, quad_segs=24)


def _window_x(side, y, length, height):
    """Langloch durch die Seitenwand."""
    m = prism(_slot2d(length, height), 0, 8)          # in (y, z), Dicke 8
    m = m.transform(np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0]], float))
    return m.translate((side * (CW / 2 + .5) - 4, y, ZM))


def _window_y(x, width, height):
    """Langloch durch die untere Stirnwand."""
    m = prism(_slot2d(width, height), 0, 14)          # in (x, z)
    m = m.transform(np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0]], float))
    return m.translate((x, -(CL / 2 + .5) + 7, ZM))


def _diagonal(m):
    """Spiegelt an der Diagonale der Ecke oben rechts."""
    return m.translate((-CW / 2, -CL / 2, 0)).mirror((1, -1, 0)).translate((CW / 2, CL / 2, 0))


def corner():
    """Das eine Eckteil (Lage oben rechts). Spiegelgleich zur Diagonale, passt so an alle vier Ecken."""
    cam, _ = camera()
    ox, oy = CW / 2 + BUMP, CL / 2 + BUMP
    er = 12.0
    shell = lambda g=0: rrect(2 * (ox - g), 2 * (oy - g), er - g)
    x, y = CW / 2, CL / 2
    clip = sg.Polygon([(x - 8, y - LEG), (x + WALL + .3, y - LEG), (ox, y - LEG + 5), (ox + 9, y - LEG + 8),
                       (ox + 9, oy + 9), (x - LEG + 8, oy + 9), (x - LEG + 5, oy), (x - LEG, y + WALL + .3),
                       (x - LEG, y - 8)])
    outline = shell(0).intersection(clip).buffer(-2, quad_segs=24).buffer(2, quad_segs=24)
    cap = chamfered(outline, ZF - LIP, 5.4, bottom=.8, top=1.2)
    cap.num_tri()
    cap -= _envelope(FIT)
    cap.num_tri()                      # sofort rechnen, sonst laeuft der Speicher voll
    mirror = lambda m: m.mirror((1, 0, 0))            # Kamera sitzt oben links
    cap -= mirror(_collar(cam, .15))
    cap.num_tri()
    cap -= mirror(prism(cam(1.75), 2.3, 12))
    cap.num_tri()
    cap -= prism(rrect(PW - 1.9, PL - 1.9, 10), -20, ZF + .001)              # Bildschirm
    cap.num_tri()
    cap -= prism(slab(-1.15), ZB - .01, 12)                                  # Rueckseite frei
    cap.num_tri()
    ex, ey = ox - er, oy - er
    zone = (shell(1.1)).difference(slab(WALL + .9))
    for a, b in ((6, 27), (33, 57), (63, 84)):        # Luftkammern, auf der Diagonale am dicksten
        wedge = sg.Polygon([(ex, ey)] + [(ex + 40 * math.cos(math.radians(t)),
                                          ey + 40 * math.sin(math.radians(t))) for t in (a, b)])
        cap -= prism(zone.intersection(wedge), ZF + .2, .8)
        cap.num_tri()
    for t in (9, 27, 45, 63, 81):                                            # Rillen aussen
        c = sg.Point(ex + (er + 1.1) * math.cos(math.radians(t)),
                     ey + (er + 1.1) * math.sin(math.radians(t))).buffer(1.6, quad_segs=24)
        cap -= prism(c, -20, 12)
        cap.num_tri()
    for pl in groove_places(1, 1):                                           # Rippen
        cap += prism(dovetail(pl, 1.95, 3.25, .92, out=.4), ZF + .05, .9)
        cap.num_tri()
    # Schlitz am Schenkelende, damit die Oeffnungen unten frei bleiben
    free = min([CW / 2 - abs(o['center']) - o['width'] / 2 for o in PHONE['bottom_openings']] + [LEG]) - .2
    if free < LEG:
        h = max(o['height'] for o in PHONE['bottom_openings']) / 2 + .2
        cap -= prism(sg.box(x - .5, y - LEG - 1, ox + 1, y - free), ZM - h, ZM + h)
        cap.num_tri()
    n = (2 ** -.5, -2 ** -.5, 0.0)                    # eine Haelfte behalten und spiegeln
    half = cap.trim_by_plane(n, n[0] * x + n[1] * y)
    half.num_tri()
    cap = half + _diagonal(half)
    cap.num_tri()
    return max(cap.decompose(), key=lambda m: m.volume())


def bumper(sx, sy):
    cap = corner()
    if sx < 0:
        cap = cap.mirror((1, 0, 0))
    if sy < 0:
        cap = cap.mirror((0, 1, 0))
    return cap


CORNERS = {'oben_links': (-1, 1), 'oben_rechts': (1, 1), 'unten_links': (-1, -1), 'unten_rechts': (1, -1)}


def mesh(m):
    g = m.to_mesh()
    return trimesh.Trimesh(np.array(g.vert_properties)[:, :3], np.array(g.tri_verts), process=False)


def export(folder):
    """Schreibt Rahmen-PLA.stl und Ecke-TPU.stl (4x drucken), beide mit der Bildschirmseite unten."""
    import os
    os.makedirs(folder, exist_ok=True)
    mesh(base().translate((0, 0, -ZF))).export(os.path.join(folder, 'Rahmen-PLA.stl'))
    mesh(corner().translate((-CW / 2, -CL / 2, -(ZF - LIP)))).export(os.path.join(folder, 'Ecke-TPU.stl'))
