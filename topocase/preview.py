"""Schnelle 2D-Vorschau der Platte in der Huelle (Schummerung, Kameraausschnitt, Bumper)."""
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
from .design import COLORS
from .geo import H, PX, W
from .phone import PHONE, camera_box

def _round_rect(shape, x0, y0, x1, y1, r, s):
    m = np.zeros(shape, np.uint8)
    f = lambda a: int(round(a * s))
    cv2.rectangle(m, (f(x0 + r), f(y0)), (f(x1 - r), f(y1)), 255, -1)
    cv2.rectangle(m, (f(x0), f(y0 + r)), (f(x1), f(y1 - r)), 255, -1)
    for x in (x0 + r, x1 - r):
        for y in (y0 + r, y1 - r):
            cv2.circle(m, (f(x), f(y)), f(r), 255, -1)
    return m

def _font(size, bold=False):
    name = 'DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf'
    for p in (f'/usr/share/fonts/truetype/dejavu/{name}', name):
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            pass
    return ImageFont.load_default(size)

def render(d, layer=.12, s=14):
    w, h = int(W * s), int(H * s)
    q = cv2.resize(d.height.astype(np.float32), (w, h))
    q = np.round(q / layer) * layer
    img = np.zeros((h, w, 3), np.float32)
    img[:] = COLORS['black'][0]
    for name, mask in d.layers:
        m = cv2.resize(mask.astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC) > .5
        img[m] = COLORS[name][0]
    soft = cv2.GaussianBlur(q, (0, 0), 1.1)
    gx, gy = cv2.Sobel(soft, 5, 1, 0, scale=s / 8), cv2.Sobel(soft, 5, 0, 1, scale=s / 8)
    light = np.array([-.55, -.55, .63]); light /= np.linalg.norm(light)
    shade = np.clip((-gx * light[0] - gy * light[1] + light[2]) / np.sqrt(gx**2 + gy**2 + 1), 0, 1.2) / light[2]
    ao = np.clip(1 + (soft - cv2.GaussianBlur(soft, (0, 0), .9 * s)) * .9, .55, 1.15)
    big = cv2.GaussianBlur(d.height.astype(np.float32), (0, 0), .5 / PX)
    bx, by = cv2.Sobel(big, 5, 1, 0, scale=1 / PX / 8), cv2.Sobel(big, 5, 0, 1, scale=1 / PX / 8)
    img *= ((.35 + .65 * shade) * ao * cv2.resize(np.clip(1 + (bx + by) * .55, .5, 1.4), (w, h)))[..., None]
    img = np.clip(img, 0, 255)
    case = _round_rect((h, w), 0, 0, W - .05, H - .05, PHONE['corner_radius'] + .2, s) / 255.
    bump = np.zeros((h, w), np.uint8)
    for cx in (0, W):
        for cy in (0, H):
            cv2.circle(bump, (int(cx * s), int(cy * s)), int(17 * s), 255, -1)
    ring = (case > 0) & ~(_round_rect((h, w), 2.6, 2.6, W - 2.6, H - 2.6, 10, s) > 0)
    img[ring & (bump > 0)] = (34, 34, 36)
    x0, y0, x1, y1, r = camera_box()                  # so gross wie in der Druckdatei
    img[_round_rect((h, w), x0 - 1.6, y0 - 1.6, x1 + 1.6, y1 + 1.6, r + 1.6, s) > 0] = (34, 34, 36)
    img[_round_rect((h, w), x0, y0, x1, y1, r, s) > 0] = (214, 214, 216)
    img = img * case[..., None] + 246 * (1 - case[..., None])
    return cv2.resize(img.astype(np.uint8), (w // 2, h // 2), interpolation=cv2.INTER_AREA)

def card(d):
    im = Image.fromarray(render(d))
    title, body = _font(34, True), _font(22)
    out = Image.new('RGB', (im.width, im.height + 80 + 32 * len(d.caption)), (247, 247, 247))
    out.paste(im, (0, 0))
    draw = ImageDraw.Draw(out)
    draw.text((20, im.height + 20), d.title, font=title, fill=(20, 20, 20))
    for i, t in enumerate(d.caption):
        if draw.textlength(t, font=body) > im.width - 30:
            print('Warnung: Bildunterschrift zu breit:', t)
        draw.text((20, im.height + 68 + 32 * i), t, font=body, fill=(60, 60, 60))
    return out
