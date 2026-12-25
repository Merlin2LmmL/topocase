from .common import *

PARK = [(45.03, -111.06), (45.00, -110.00), (44.13, -110.00), (44.13, -111.06), (44.75, -111.07), (45.03, -111.06)]
BASINS = [(44.976, -110.703), (44.726, -110.704), (44.550, -110.807), (44.416, -110.572), (44.625, -110.433)]

def build():
    v = View(44.32, -110.55, ay=88, k=1150)
    z = elevation(v)
    water = clean(landcover(v, 80) > .4, .5)
    mid, top = bands(z, [40, 82])
    # Grenze gestrichelt
    dashes = []
    for a, b in zip(PARK, PARK[1:]):
        a, b = np.array(a), np.array(b)
        n = max(1, int(np.linalg.norm((b - a) * [111, 79]) / 6))
        dashes += [[tuple(a + (b - a) * i / n), tuple(a + (b - a) * (i + .6) / n)] for i in range(n)]
    red = lines(v, dashes, .6)
    for p in BASINS:
        red |= disc(v, *p, .9)
    marks = (icon(v, 44.4605, -110.828, 'geyser', 2.0)      # Old Faithful
             | icon(v, 44.5250, -110.875, 'spring', 2.0)    # Grand Prismatic Spring
             | triangle(v, 43.741, -110.802, 2.0))          # Grand Teton
    red |= marks
    h = np.where(water, .2, .5 + relief(z, hmax=1.6, eq=.2)).astype(np.float32)
    d = Design(h, [('dark', mid), ('black', ~mid), ('white', top | water), ('red', red)], 'Yellowstone',
               ['Fontäne: Old Faithful', 'Ringe: Grand Prismatic Spring', 'Punkte: weitere Geysirbecken',
                'Dreieck: Grand Teton', 'Gestrichelt: Parkgrenze (ungefähr)'])
    d.raised(red)
    return d
