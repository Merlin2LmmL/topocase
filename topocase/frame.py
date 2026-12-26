"""Rahmen aus TPU in einem Teil, mit Lippe rundum und verstaerkten Ecken.

Koordinaten: z = 0 ist die Handyrueckseite, +z nach hinten, -z zum Bildschirm; x nach rechts
von hinten gesehen, y nach oben. Gedruckt wird mit der Bildschirmseite nach unten, ohne Stuetzen.
"""
import math
import os

import numpy as np
import shapely.geometry as sg
from shapely.affinity import scale, translate
from shapely.ops import unary_union
import trimesh
from manifold3d import CrossSection, Manifold
from shapely.geometry.polygon import orient

from .phone import PHONE, H, W, camera_box

AIR_X, AIR_Y = -.5, -.8                            # je Seite unter Handymass, TPU wird aufgespannt
WALL, CORNER = 1.8, 3.4                            # Wanddicke an den Seiten und an den Ecken
LIP, GRIP = 1.2, 1.2                               # Lippe: Hoehe ueber und Griff aufs Display
REAR, BUMP = 2.5, 4.0                              # Hoehe hinter dem Handy: Seiten und Ecken

PW, PL, PT, PR = PHONE['width'], PHONE['height'], PHONE['thickness'], PHONE['corner_radius']
CW, CL, CR = PW + 2 * AIR_X, PL + 2 * AIR_Y, PR + AIR_X
ZF = -PT                                           # hier liegt das Display auf der Lippe auf
ZM = -PT / 2


def rrect(w, h, r, c=(0, 0)):
    r = max(.1, min(r, w / 2 - .01, h / 2 - .01))
    return translate(sg.box(-w / 2 + r, -h / 2 + r, w / 2 - r, h / 2 - r).buffer(r, quad_segs=32), *c)


def slab(g=0):
    return rrect(CW + 2 * g, CL + 2 * g, CR + g)


def screen():
    """Displayausschnitt, bezogen aufs Handy und nicht auf den engeren Rahmen."""
    return rrect(PW - 2 * GRIP, PL - 2 * GRIP, PR - GRIP)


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


def corners(g):
    """Flaeche der vier Ecken, g Millimeter ueber die Handykontur hinaus."""
    zones = unary_union([sg.Point(sx * CW / 2, sy * CL / 2).buffer(21, quad_segs=32)
                         for sx in (-1, 1) for sy in (-1, 1)])
    return slab(g).intersection(zones)


def outline():
    return unary_union([slab(WALL), corners(CORNER)]).buffer(3, quad_segs=24).buffer(-3, quad_segs=24)


def frame():
    cam, beside = camera()
    out = outline()
    body = chamfered(out, ZF - LIP, REAR, bottom=.6, top=1.0)
    body += chamfered(corners(CORNER).difference(slab(-1.0)), REAR - 1.0, BUMP, top=1.0)
    for i in range(20):                             # Kragen um die Kamera
        z = REAR - .2 + i * .1
        body += prism(cam(2.6 - i / 19), z - .001, z + .1)

    body -= prism(screen(), ZF - LIP - 1, ZF + .001)                  # Display
    body -= prism(slab(0), ZF, .001)                                           # Handy
    body -= prism(slab(.2), 0, .39)                                      # Sitz der Rueckplatte
    body -= Manifold.batch_hull([prism(slab(.2), .38, .39), prism(slab(-.95), 1.53, 1.54)])
    body -= prism((slab(-.95).difference(beside)).union(cam(0)), 1.5, 12)
    body -= prism(cam(0), -1, 12)

    for b in PHONE['buttons']:
        side = 1 if b['side'] == 'right' else -1
        body -= _window_x(side, PL / 2 - b['from_top'], b['length'], b['height'])
    for o in PHONE['bottom_openings']:
        body -= _window_y(o['center'], o['width'], o['height'])

    # geschlossene Luftkammern als Knautschzone in den Ecken
    ring = slab(2.4).difference(slab(1.1))
    for sx in (-1, 1):
        for sy in (-1, 1):
            ex, ey = CW / 2 - CR, CL / 2 - CR
            wedge = sg.Polygon([(ex, ey)] + [(ex + 40 * math.cos(math.radians(t)),
                                              ey + 40 * math.sin(math.radians(t))) for t in (18, 45, 72)])
            body -= prism(ring.intersection(scale(wedge, sx, sy, origin=(0, 0))), ZF + .4, .2)
    return body


def mesh(m):
    g = m.to_mesh()
    return trimesh.Trimesh(np.array(g.vert_properties)[:, :3], np.array(g.tri_verts), process=False)


def export(folder):
    """Schreibt Rahmen-TPU.stl und Passprobe-TPU.stl (das untere Ende), Displayseite unten."""
    os.makedirs(folder, exist_ok=True)
    full = frame().translate((0, 0, LIP - ZF))
    test = full ^ prism(sg.box(-60, -200, 60, -CL / 2 + 25), -1, 30)
    mesh(full).export(os.path.join(folder, 'Rahmen-TPU.stl'))
    mesh(test).export(os.path.join(folder, 'Passprobe-TPU.stl'))
