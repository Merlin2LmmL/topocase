"""Ein Design = Relief + Farbflaechen. Daraus entstehen Vorschau und Druckdatei."""
from dataclasses import dataclass, field
import numpy as np

# Vorschaufarbe und Filament-Slot je Farbname
COLORS = {'black': ((28, 28, 30), 1), 'dark': ((125, 128, 133), 2), 'white': ((238, 238, 235), 3), 'red': ((200, 32, 38), 4)}
FILAMENTS = {1: 'Schwarz', 2: 'Grau', 3: 'Weiss', 4: 'Rot'}

@dataclass
class Design:
    height: np.ndarray                      # mm ueber der Grundplatte
    layers: list                            # [(farbname, maske)], spaeter ueberdeckt frueher
    title: str = ''
    caption: list = field(default_factory=list)
    relief_mm: float = None

    def labels(self):
        """Slotnummer je Rasterpunkt."""
        out = np.ones(self.height.shape, np.uint8)
        for name, mask in self.layers:
            out[mask] = COLORS[name][1]
        return out

    def raised(self, mask, step=.3):
        """Markierungen leicht anheben, damit sie fuehlbar sind."""
        self.height = np.where(mask, self.height + step, self.height).astype(np.float32)
