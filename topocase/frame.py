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
FIT = -.1                                          # TPU sitzt mit Vorspannung auf dem PLA
GRIP = 1.3                                         # so weit greift die Lippe uebers Display
PRESS = .25                                        # Uebermass der Pressrippen je Seite

PW, PL, PT, PR = PHONE['width'], PHONE['height'], PHONE['thickness'], PHONE['corner_radius']
CW, CL, CR = PW + 2 * AIR, PL + 2 * AIR, PR + AIR
ZF, ZB = -(PT + .1), 2.5                           # Vorder- und Rueckseite des PLA-Rahmens
AX, AY = CW / 2 - CR, CL / 2 - CR                  # Mittelpunkt des Eckradius
ZM = -PT / 2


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
    return out


def chamfered(poly, z0, z1, bottom=0.0, top=0.0, step=.2):
    """Prisma, dessen Kanten unten und oben in Schichtstufen abgeschraegt sind."""
    out = prism(poly, z0 + bottom, z1 - top)
    for c, z, d in ((bottom, z0 + bottom, -1), (top, z1 - top, 1)):
        n = int(round(c / step))
        for i in range(n):
            a, b = sorted((z + d * i * step, z + d * (i + 1) * step))
            out += prism(poly.buffer(-(i + 1) * step, quad_segs=32), a, b + (.001 if d < 0 else 0))
            out += prism(poly.buffer(-(i + 1) * step, quad_segs=32), a - .001, b)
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
    """Zwei Nuten je Ecke: (Punkt auf der Aussenwand, Richtung nach aussen in Grad)."""
    y = CL / 2 - 20
    a = math.radians(64)
    pts = [((CW / 2 + WALL, y), 0.0),
           ((AX + (CR + WALL) * math.cos(a), AY + (CR + WALL) * math.sin(a)), 64.0)]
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
    return out


def base():
    cam, beside = camera()
    body = _envelope(0) + _collar(cam)
    body -= prism(slab(0), ZF - 1, .39)
    for i, g in enumerate((.3, .15)):               # Fase gegen den Elefantenfuss
        body -= prism(slab(g), ZF - 1, ZF + .2 * (i + 1))
    top, bot = prism(slab(-1.15), 1.53, 1.54), prism(slab(0), .38, .39)
    body -= Manifold.batch_hull([bot, top])
    body -= prism((slab(-1.15).difference(beside)).union(cam(0)), 1.5, 12)
    body -= prism(cam(0), -1, 12)
    for b in PHONE['buttons']:
        s = 1 if b['side'] == 'right' else -1
        y, half = PL / 2 - b['from_top'], b['length'] / 2
        dip = sg.Polygon([(CW / 2 + 1.0, y - half - 1), (CW / 2 + 1.0, y + half + 1),
                          (CW / 2 + WALL + .05, y + half + 3), (CW / 2 + WALL + 2, y + half + 3),
                          (CW / 2 + WALL + 2, y - half - 3), (CW / 2 + WALL + .05, y - half - 3)])
        body -= prism(scale(dip, s, 1, origin=(0, 0)), -12, 12)          # Mulde fuer den Finger
        body -= _window_x(s, y, b['length'], b['height'])
    for o in PHONE['bottom_openings']:
        body -= _window_y(o['center'], o['width'], o['height'])
    for sx in (-1, 1):
        for sy in (-1, 1):
            for pl in groove_places(sx, sy):
                body -= prism(dovetail(pl, 2.4, 4.4, 1.2, out=1), ZF - 1, 1.0)
    return body + press_ribs()


def press_ribs():
    """Flache Rippen an den Laengswaenden, die das Handy klemmen, mit Einfuehrschraege zum Display."""
    out = Manifold()
    d = AIR + PRESS
    for sx in (-1, 1):
        for y in (-35, -2, 63):
            x = CW / 2
            for i in range(5):                          # Schraege in Stufen
                h = d * (i + 1) / 5
                rib = sg.Polygon([(x + .1, y - 5), (x - h, y - 4), (x - h, y + 4), (x + .1, y + 5)])
                z0 = ZF + .2 * i
                out += prism(scale(rib, sx, 1, origin=(0, 0)), z0, z0 + .2 if i < 4 else -1.0)
    return out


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


def bumper(sx, sy):
    cam, _ = camera()
    ox, oy = CW / 2 + BUMP, CL / 2 + BUMP
    er = 12.0
    shell = lambda g=0: rrect(2 * (ox - g), 2 * (oy - g), er - g)
    ylo = CL / 2 - 27                               # endet ueber dem Stummschalter
    xlo = CW / 2 - 17
    if sy < 0:                                      # unten: endet vor den Lautsprechern
        free = min([CW / 2 - abs(o['center']) - o['width'] / 2 for o in PHONE['bottom_openings']] + [17])
        xlo = CW / 2 - max(free - .2, 12.0)
    sidex = CW / 2 + WALL
    clip = sg.Polygon([(sidex - 9, ylo), (sidex + .3, ylo), (ox, ylo + 9), (ox + 9, ylo + 12),
                       (ox + 9, oy + 9), (xlo + 9, oy + 9), (xlo + 5, oy), (xlo, CL / 2 + WALL),
                       (xlo, CL / 2 - 12), (sidex - 9, ylo + 8)])
    clip = scale(clip, sx, sy, origin=(0, 0))
    outline = shell(0).intersection(clip).buffer(-2, quad_segs=24).buffer(2, quad_segs=24)
    rear = 5.4 if sy > 0 else 4.4
    cap = chamfered(outline, ZF - LIP, rear, bottom=.8, top=1.2)
    cap -= _envelope(FIT)
    cap -= _collar(cam, .15)
    cap -= prism(rrect(PW - 2 * GRIP, PL - 2 * GRIP, 10), -20, ZF + .001)              # Bildschirm
    cap -= prism(slab(-1.15), ZB - .01, 12)                                  # Rueckseite frei
    cap -= prism(cam(1.75), 2.3, 12)
    for pl in groove_places(sx, sy):                                         # Rippen
        rib = prism(dovetail(pl, 2.3, 3.2, 1.1, out=.4), ZF + .05, .9)
        cap += rib
    # Luftkammern zwischen Aussenhaut und PLA-Kanal, auf der Diagonale am dicksten
    ex, ey = ox - er, oy - er
    zone = (shell(1.1)).difference(slab(WALL + .9))
    for a, b in ((6, 27), (33, 57), (63, 84)):
        wedge = sg.Polygon([(ex, ey)] + [(ex + 40 * math.cos(math.radians(t)),
                                          ey + 40 * math.sin(math.radians(t))) for t in (a, b)])
        cap -= prism(scale(zone.intersection(wedge), sx, sy, origin=(0, 0)), ZF + .2, .8)
    for t in (9, 27, 45, 63, 81):                                            # Rillen aussen
        c = sg.Point(ex + (er + 1.1) * math.cos(math.radians(t)),
                     ey + (er + 1.1) * math.sin(math.radians(t))).buffer(1.6, quad_segs=24)
        cap -= prism(scale(c, sx, sy, origin=(0, 0)), -20, 12)
    parts = cap.decompose()
    return max(parts, key=lambda m: m.volume())


CORNERS = {'oben_links': (-1, 1), 'oben_rechts': (1, 1), 'unten_links': (-1, -1), 'unten_rechts': (1, -1)}


def mesh(m):
    g = m.to_mesh()
    return trimesh.Trimesh(np.array(g.vert_properties)[:, :3], np.array(g.tri_verts), process=False)


def export(folder):
    """Schreibt Rahmen-PLA.stl und Bumper-TPU.stl, beide fertig ausgerichtet (Lippenseite unten)."""
    import os
    os.makedirs(folder, exist_ok=True)
    b = base()
    b = b.translate((0, 0, -ZF))
    mesh(b).export(os.path.join(folder, 'Rahmen-PLA.stl'))
    caps = [bumper(*s).translate((s[0] * 8, s[1] * 8, -(ZF - LIP))) for s in CORNERS.values()]
    # Ecken enger zusammenschieben, damit die Platte klein bleibt
    moved = [c.translate((-s[0] * 12, -s[1] * 40, 0)) for c, s in zip(caps, CORNERS.values())]
    total = Manifold()
    for c in moved:
        total += c
    mesh(total).export(os.path.join(folder, 'Bumper-TPU.stl'))
