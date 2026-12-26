"""python -m topocase preview|3mf <karte | datei.json | all>"""
import argparse, importlib, json, os, sys
from maps import MAPS

ROOT = os.path.join(os.path.dirname(__file__), '..')

def design(name):
    if name.endswith('.json'):
        return importlib.import_module('maps.custom').build(name), os.path.splitext(os.path.basename(name))[0]
    return importlib.import_module(f'maps.{name}').build(), name

def main():
    ap = argparse.ArgumentParser(prog='topocase', description=__doc__)
    ap.add_argument('command', choices=['preview', '3mf', 'frame', 'list'])
    ap.add_argument('maps', nargs='*', help="Kartenname, JSON-Datei oder 'all'")
    ap.add_argument('--relief', type=float, help='Reliefhoehe in mm (3mf), Standard 2.4')
    ap.add_argument('--out', help='Zielordner')
    ap.add_argument('--case', choices=['schwarz', 'weiss'], default='schwarz', help='Gehaeusefarbe, faerbt den Kamerarand')
    ap.add_argument('--flaechenfarben', action='store_true', help='Schwarz und Grau nach Flaeche statt je Schicht, mehr Filamentwechsel')
    ap.add_argument('--phone', help='JSON mit Handymassen, Standard: phones/iphone14pro.json')
    a = ap.parse_args()
    if a.phone:
        os.environ['TOPOCASE_PHONE'] = a.phone          # vor dem Import: die Kartengroesse haengt daran
    elif a.maps and a.maps[0].endswith('.json'):
        with open(a.maps[0], encoding='utf-8') as f:
            if 'phone' in json.load(f):
                os.environ['TOPOCASE_PHONE'] = a.maps[0]
    from . import plate, preview
    if a.command == 'frame':
        from . import frame
        frame.export(a.out or os.path.join(ROOT, 'frame'))
        print('Rahmen fertig')
        return
    if a.command == 'list':
        print('Karten:', ', '.join(MAPS))
        return
    names = [n for m in a.maps for n in {'all': MAPS}.get(m, [m])]
    if not names:
        sys.exit('Welche Karte? python -m topocase list')
    out = a.out or os.path.join(ROOT, 'previews' if a.command == 'preview' else 'prints')
    os.makedirs(out, exist_ok=True)
    for n in names:
        d, stem = design(n)
        if a.command == 'preview':
            if not a.flaechenfarben:
                split, lower, upper = plate.height_split(d, d.height)
                d = d.recolored(split, lower, upper)
            preview.card(d).save(os.path.join(out, stem + '.png'))
        else:
            relief = a.relief or d.relief_mm or 2.4
            solids = plate.build(d, relief, ring_slot=3 if a.case == 'weiss' else 1,
                                few_changes=not a.flaechenfarben)
            plate.write_3mf(solids, os.path.join(out, stem + ('-weiss' if a.case == 'weiss' else '') + '.3mf'), d.title or stem, relief)
        print(stem, 'fertig', flush=True)
    if a.command == '3mf' and os.environ.get('TOPOCASE_PHONE'):      # eigenes Handy: Rahmen gleich mit
        from . import frame
        frame.export(out)

if __name__ == '__main__':
    main()
