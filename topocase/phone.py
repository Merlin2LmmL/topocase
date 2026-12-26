"""Handymasse aus einer JSON-Datei (Umgebungsvariable TOPOCASE_PHONE oder --phone)."""
import json, os

DEFAULT = os.path.join(os.path.dirname(__file__), '..', 'phones', 'iphone14pro.json')

def load():
    with open(os.environ.get('TOPOCASE_PHONE') or DEFAULT, encoding='utf-8') as f:
        p = json.load(f)
    p = p.get('phone', p)                        # auch eine Karte aus dem Web-Editor
    c = p['camera']
    if c['left'] + c['width'] > p['width'] or c['top'] + c['height'] > p['height']:
        raise ValueError('Kameraausschnitt liegt ausserhalb des Handys')
    return p

PHONE = load()
W = round(PHONE['width'] + 3.55, 2)          # Kartenflaeche = Handy plus Rahmen
H = round(PHONE['height'] + 3.54, 2)

def camera_box():
    """(x0, y0, x1, y1, radius) der Oeffnung in Kartenkoordinaten, von hinten gesehen, y nach unten."""
    c = PHONE['camera']
    g = c.get('clearance', .35)
    x0 = (W - PHONE['width']) / 2 + c['left'] - g
    y0 = (H - PHONE['height']) / 2 + c['top'] - g
    return x0, y0, x0 + c['width'] + 2 * g, y0 + c['height'] + 2 * g, c['radius'] + .3
