from .common import *

HALF_DOME_TRAIL = [(37.7327, -119.5585), (37.7290, -119.5520), (37.7276, -119.5436), (37.7249, -119.5331),
                   (37.7300, -119.5230), (37.7335, -119.5150), (37.7420, -119.5130), (37.7470, -119.5220),
                   (37.7475, -119.5280), (37.7459, -119.5332)]                  # Mist Trail + Kabelroute
FOUR_MILE = [(37.7340, -119.6010), (37.7318, -119.5920), (37.7300, -119.5830), (37.7305, -119.5736)]

def build():
    v = View(37.743, -119.562, ay=84, bearing=90, k=175)
    z = elevation(v)
    water = clean(landcover(v, 80) > .3, .45)
    mid, top = bands(z, [30, 68])
    peaks = star(v, 37.7459, -119.5332, 2.1)                                     # Half Dome
    for lat, lon in [(37.7340, -119.6377),      # El Capitan
                     (37.7678, -119.4894),      # Clouds Rest
                     (37.7231, -119.5842),      # Sentinel Dome
                     (37.7590, -119.5610)]:     # North Dome
        peaks |= triangle(v, lat, lon, 1.35)
    red = lines(v, [HALF_DOME_TRAIL, FOUR_MILE], .6) | peaks
    h = relief(z, hmax=1.9, eq=.2)
    d = Design(np.where(water, .15, h).astype(np.float32), [('dark', mid), ('white', top | water), ('red', red)], 'Yosemite',
               ['Stern: Half Dome', 'Dreiecke: El Capitan, Clouds Rest,', 'Sentinel Dome, North Dome',
                'Linien: Mist Trail, Four Mile Trail', 'Oben ist Osten.'])
    d.raised(red)
    return d
