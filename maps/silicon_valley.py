"""San Francisco, Oakland und das Valley. Symbole sind eigene Piktogramme, keine Firmenlogos."""
from .common import *

HWY101 = [(37.773, -122.405), (37.710, -122.392), (37.655, -122.405), (37.595, -122.365), (37.555, -122.300),
          (37.505, -122.240), (37.475, -122.190), (37.440, -122.130), (37.405, -122.070), (37.388, -122.010),
          (37.378, -121.950), (37.360, -121.900), (37.335, -121.860)]
BRIDGES = [[(37.8345, -122.4805), (37.8070, -122.4748)],                                        # Golden Gate
           [(37.7865, -122.3920), (37.8100, -122.3660), (37.8180, -122.3480), (37.8235, -122.3050)]]  # Bay Bridge
ICONS = [('chip', 37.3707, -121.9636),     # Nvidia
         ('search', 37.4220, -122.0841),   # Google
         ('chat', 37.4848, -122.1484),     # Meta
         ('bolt', 37.4937, -121.9440),     # Tesla (Werk Fremont)
         ('play', 37.2580, -121.9620),     # Netflix
         ('pen', 37.3307, -121.8930),      # Adobe
         ('spark', 37.7550, -122.4300)]    # OpenAI

def build():
    v = View(37.775, -122.42, ax=50, ay=53, bearing=-44, k=840)
    z = elevation(v)
    water = clean((landcover(v, 80) > .45) | ((landcover(v, 0) > .5) & (z <= 1)), .5)
    hills = clean((smooth(z) > 140) & ~water, .9)
    h = np.where(water, 0, .6 + 1.6 * np.clip(smooth(z, .3) / 900, 0, 1) ** .7).astype(np.float32)
    marks = disc(v, 37.3349, -122.0090, 2.0, 1.0) | star(v, 37.4275, -122.1697, 1.9) | star(v, 37.8719, -122.2585, 1.4)
    for kind, lat, lon in ICONS:
        marks |= icon(v, lat, lon, kind, 1.75)
    red = (lines(v, [HWY101], .5) & ~water) | lines(v, BRIDGES, .65) | marks
    d = Design(h, [('white', water), ('dark', ~water), ('black', hills), ('red', red)], 'Silicon Valley',
               ['Ring Apple, Chip Nvidia, Lupe Google', 'Blase Meta, Blitz Tesla, Dreieck Netflix',
                'Stift Adobe, Funke OpenAI', 'Sterne: Stanford, Berkeley', 'Linien: Highway 101 und die Brücken'])
    d.raised(red)
    return d
