from .common import *

PEAKS = [(27.9617, 86.9330), (27.9661, 86.8897), (28.0147, 86.8281),     # Lhotse, Nuptse, Pumori
         (27.8611, 86.8614), (27.8897, 87.0883), (28.0942, 86.6608)]     # Ama Dablam, Makalu, Cho Oyu

def build():
    v = View(27.9881, 86.9250, ax=41, ay=101, bearing=-62, k=540)
    z = elevation(v)
    ice = clean(landcover(v, 70) > .5, .6)
    red = star(v, 27.9881, 86.9250, 2.3)
    for p in PEAKS:
        red |= disc(v, *p, 1.05, .5)
    d = Design(relief(z, hmax=1.8, eq=.2), [('dark', bands(z, [45])[0]), ('white', ice), ('red', red)], 'Mount Everest',
               ['Stern: Everest (8849 m)', 'Ringe: Lhotse, Nuptse, Pumori,', 'Ama Dablam, Makalu, Cho Oyu',
                'Weiß: Gletscher. Oben ist Westnordwest.'])
    d.raised(red)
    return d
