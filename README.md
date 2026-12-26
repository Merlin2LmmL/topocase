# topocase

Austauschbare Topografie-Rückplatten in vier Farben für eine zweiteilige iPhone-14-Pro-Hülle
(PLA-Platte, PLA-Ring und vier TPU-Ecken). Aus einer Karte entstehen Vorschaubild und Druckdatei.

| Großglockner | Zell am See / Kaprun | Grand Canyon | Everest | Silicon Valley |
|---|---|---|---|---|
| ![](previews/glockner.png) | ![](previews/zell_am_see.png) | ![](previews/grand_canyon.png) | ![](previews/everest.png) | ![](previews/silicon_valley.png) |

| Yosemite | Death Valley | Nevada | Yellowstone |
|---|---|---|---|
| ![](previews/yosemite.png) | ![](previews/death_valley.png) | ![](previews/nevada.png) | ![](previews/yellowstone.png) |

## Web-Editor

<https://merlin2lmml.github.io/topocase/>

Handymaße eintragen, Ausschnitt wählen, Farben und Markierungen setzen, als JSON exportieren. Dann:

```bash
python -m topocase 3mf matterhorn.json
python -m topocase frame --phone matterhorn.json --out frame/meins
```

Die Vorschau im Browser nimmt Wasser und Eis aus OpenStreetMap, die Druckdatei aus ESA WorldCover.
Kleine Abweichungen sind möglich.

## Installation

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Benutzung

```bash
python -m topocase list
python -m topocase preview everest            # -> previews/everest.png
python -m topocase 3mf everest                # -> prints/everest.3mf
python -m topocase 3mf all                    # alle Karten
```

Höhendaten werden beim ersten Lauf geladen und in `~/.cache/topocase` gespeichert.
Wasser und Gletscher kommen direkt aus ESA WorldCover (braucht Netz).

## Eigene Karte

`examples/matterhorn.json` kopieren, anpassen, dann:

```bash
python -m topocase preview examples/matterhorn.json
python -m topocase 3mf examples/matterhorn.json
```

| Feld | Bedeutung |
|---|---|
| `lat`, `lon` | Punkt, der bei (`x_mm`, `y_mm`) liegt, Standard ist die Mitte (37.5, 75.5) |
| `meters_per_mm` | Maßstab. Die Kartenfläche ist 75 x 151 mm |
| `bearing` | Kompassrichtung von "oben" (0 = Norden, 90 = Osten) |
| `color_percentiles` | Höhenperzentile für Schwarz/Grau und Grau/Weiß |
| `water`, `glaciers` | Seen/Meer bzw. Eis weiß einfärben |
| `markers` | `dot`, `ring`, `star`, `triangle`, `chip`, `search`, `chat`, `bolt`, `play`, `spark`, `pen`, `thermo`, `geyser`, `spring` |
| `routes` | Liste von Linienzügen `[[lat, lon], ...]` |

Die Kamera samt Rand verdeckt beim iPhone 14 Pro ungefähr x < 48 mm, y < 50 mm.

## Anderes Handy

`phones/iphone14pro.json` kopieren, Maße eintragen und mit `--phone` übergeben:

```bash
python -m topocase preview everest --phone phones/meins.json
python -m topocase 3mf everest --phone phones/meins.json
```

| Feld (alles in mm) | Bedeutung |
|---|---|
| `width`, `height` | Breite und Höhe des Handys, zugleich die Plattengröße |
| `corner_radius` | Eckradius des Handys |
| `camera.left`, `camera.top` | Abstand des Kamerablocks vom linken und oberen Rand, **von hinten** gesehen |
| `camera.width`, `camera.height`, `camera.radius` | Größe und Eckradius des Blocks |
| `camera.clearance` | Luft rundum, Standard 0,35 |

Die Kartenausschnitte sind auf das iPhone 14 Pro abgestimmt, bei anderen Maßen
in der Vorschau prüfen, ob die Kamera etwas verdeckt.

## Rahmen

```bash
python -m topocase frame                      # schreibt frame/Rahmen-PLA.stl und frame/Bumper-TPU.stl
python -m topocase frame --phone phones/meins.json --out frame/meins
```

Der Rahmen besteht aus einem PLA-Ring und vier TPU-Ecken. Beide liegen in der STL schon richtig
(Bildschirmseite unten), ohne Stützen. Ring aus PLA, Ecken aus TPU.

Zusammenbau: Ecken außen auf den Ring stecken, bis beide Rippen je Ecke einrasten. Rückplatte von der
Bildschirmseite in den Ring legen. Dann das Handy eindrücken, erst unten, dann oben.

Für den Rahmen stehen in der Handy-JSON zusätzlich `thickness`, `buttons` (Seite von hinten gesehen,
Abstand der Tastenmitte vom oberen Rand, Länge und Höhe der Öffnung) und `bottom_openings` (Mitte, Breite, Höhe).

## Gehäuse schwarz oder weiß

`--case weiss` färbt den Kamerarand der Rückplatte weiß (`<karte>-weiss.3mf`), passend zu einem weißen Ring.
Ohne die Option ist er schwarz. Die 3MF nutzt vier Filamente: 1 Schwarz, 2 Grau, 3 Weiß, 4 Rot.

## Genauigkeit

Gipfel, Firmenstandorte, Wanderwege, Highway, Brücken, Sperrgebiets- und Parkgrenzen sind von Hand
eingetragene, ungefähre Koordinaten. Der Colorado ist aus den Höhendaten rekonstruiert. Die Symbole
im Silicon Valley sind eigene Piktogramme, keine Firmenlogos.

## Datenquellen

- Höhen: SRTM über [AWS Terrain Tiles](https://registry.opendata.aws/terrain-tiles/)
- Landbedeckung: [ESA WorldCover 2021](https://esa-worldcover.org), CC BY 4.0
- Gletscher 1969: Patzelt, G. (2015): The Austrian glacier inventory GI 1, 1969.
  PANGAEA, https://doi.org/10.1594/PANGAEA.844983, CC BY 3.0 (Ausschnitt, nach WGS84 umgerechnet)
- Straßen und Seen um den Glockner: © OpenStreetMap-Mitwirkende, ODbL
