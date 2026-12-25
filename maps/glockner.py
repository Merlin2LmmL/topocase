"""Grossglockner + Pasterze (1969) mit der Hochalpenstrasse, oben ist Osten. Das ist die gedruckte Platte."""
from .common import *

def build():
    k, shift = 190.0, 5.3                                  # shift schiebt die Karte nach unten (Kamera)
    east = 12.962 + np.degrees(shift * k / (R_EARTH * np.cos(np.radians(47.0789))))
    v = View(*corner(east=east, north=47.143, k=k, up_east=True), bearing=90, k=k)
    z = elevation(v)
    ice = glaciers_1969(v)
    # Strassenverlauf: Serpentinen vorab auf druckbaren Abstand auseinandergezogen (in mm)
    road = polyline_mm([np.array(p) + [0, shift] for p in load('glockner_route_mm.json')], .5)
    marks = disc(v, 47.0818, 12.8425, 1.5) | disc(v, 47.0742, 12.6939, 1.5)
    h = relief(z, hmax=2.4)
    h = np.where(road, smooth(h) + .12, h).astype(np.float32)
    d = Design(h, [('dark', bands(z, [50], 1.0)[0]), ('white', ice), ('red', road | marks)],
               'Großglockner', ['Rot: Hochalpenstraße, Glockner, Hochtor', 'Weiß: Pasterze im Stand von 1969', 'Oben ist Osten.'])
    d.raised(marks)
    return d
