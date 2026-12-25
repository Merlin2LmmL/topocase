from .common import *

def build():
    v = View(36.17, -112.22, bearing=90, k=620)
    z = elevation(v)
    river = river_through(v, z, [(36.865, -111.59), (36.50, -111.85), (36.19, -111.80), (36.07, -111.90),
                                 (36.10, -112.09), (36.23, -112.33), (36.31, -112.76), (36.20, -113.06)])
    mid, top = bands(z, [30, 66])
    return Design(relief(z, loc=.3, eq=.2), [('dark', mid), ('white', top), ('red', river)],
                  'Grand Canyon', ['Rot: Colorado River', 'Weiß: Plateaus. Schwarz: Schlucht.', 'Oben ist Osten.'])
