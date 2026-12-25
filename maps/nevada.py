from .common import *
from topocase.geo import PX

# Sperrgebiet (Area 51 + Testgelaende), grob vereinfacht
ZONE = [(37.45, -116.20), (37.45, -115.58), (37.10, -115.58), (36.68, -115.72), (36.68, -116.45),
        (37.20, -116.45), (37.45, -116.20)]

def build():
    v = View(37.06, -115.75, k=1800)
    z = elevation(v)
    gy, gx = np.gradient(smooth(z, .3), PX * v.k)
    playa = clean((landcover(v, 60) > .5) & (np.hypot(gx, gy) < .008), .8)
    lake = clean(landcover(v, 80) > .4, .5)
    town = clean(landcover(v, 50) > .3, .6)
    mid, top = bands(z, [45, 82])
    vegas = star(v, 36.1716, -115.1391, 2.0)
    red = lines(v, [ZONE], .7) | lines(v, [[(37.2650, -115.7930), (37.2150, -115.8200)]], .9) | vegas
    h = np.where(playa | lake, .25, .5 + relief(z, hmax=1.3, loc=.6, eq=.2)).astype(np.float32)
    d = Design(h, [('dark', ~(top & ~town)), ('black', town | top), ('white', playa | lake), ('red', red)],
               'Süd-Nevada und Area 51', ['Rote Linie: Sperrgebiet (ungefähr)', 'Balken: Landebahn am Groom Lake',
                                          'Stern: Las Vegas', 'Weiß: Salzpfannen und Seen'])
    d.raised(red)
    return d
