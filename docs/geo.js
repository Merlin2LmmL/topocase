import Pbf from 'https://cdn.jsdelivr.net/npm/pbf@3.2.1/+esm';
import { VectorTile } from 'https://cdn.jsdelivr.net/npm/@mapbox/vector-tile@1.3.1/+esm';

const R = 6371000, DEG = Math.PI / 180;
export const TERRARIUM = 'https://s3.amazonaws.com/elevation-tiles-prod/terrarium';

export const merc = (lat, lon, z) => {
  const n = 256 * 2 ** z, s = Math.sin(lat * DEG);
  return [(lon + 180) / 360 * n, (0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI)) * n];
};

// wie topocase.geo.View: die Kartenmitte liegt bei (w/2, h/2) mm, k = Meter pro mm
export function view(c, w, h) {
  const b = c.bearing * DEG, cos = Math.cos(c.lat * DEG);
  return {
    toGeo(x, y) {
      const u = (x - w / 2) * c.k, v = (h / 2 - y) * c.k;
      const east = u * Math.cos(b) + v * Math.sin(b), north = -u * Math.sin(b) + v * Math.cos(b);
      return [c.lat + north / R / DEG, c.lon + east / (R * cos) / DEG];
    },
    toCard(lat, lon) {
      const e = (lon - c.lon) * DEG * R * cos, n = (lat - c.lat) * DEG * R;
      return [w / 2 + (e * Math.cos(b) - n * Math.sin(b)) / c.k, h / 2 - (e * Math.sin(b) + n * Math.cos(b)) / c.k];
    },
  };
}

const cache = new Map();
export function elevationTile(z, x, y) {
  const url = `${TERRARIUM}/${z}/${x}/${y}.png`;
  if (!cache.has(url)) {
    const job = fetch(url)
      .then(r => { if (!r.ok) throw new Error(r.status); return r.blob(); })
      .then(createImageBitmap)
      .then(img => {
        const ctx = new OffscreenCanvas(256, 256).getContext('2d');
        ctx.drawImage(img, 0, 0);
        const d = ctx.getImageData(0, 0, 256, 256).data, out = new Float32Array(65536);
        for (let i = 0; i < 65536; i++) out[i] = d[4 * i] * 256 + d[4 * i + 1] + d[4 * i + 2] / 256 - 32768;
        return out;
      });
    job.catch(() => cache.delete(url));
    cache.set(url, job);
  }
  return cache.get(url);
}

export async function elevation(c, w, h, nx, ny) {
  const z = Math.max(1, Math.min(13, Math.ceil(Math.log2(156543 * Math.cos(c.lat * DEG) / (c.k * w / nx)))));
  const v = view(c, w, h), px = new Float64Array(nx * ny), py = new Float64Array(nx * ny);
  const need = new Set();
  for (let j = 0, i = 0; j < ny; j++) {
    for (let x = 0; x < nx; x++, i++) {
      [px[i], py[i]] = merc(...v.toGeo((x + .5) * w / nx, (j + .5) * h / ny), z);
      need.add(`${px[i] >> 8}/${py[i] >> 8}`);
    }
  }
  if (need.size > 80) throw new Error('Ausschnitt zu groß');
  const tiles = new Map(await Promise.all([...need].map(async key => {
    const [x, y] = key.split('/').map(Number);
    return [key, await elevationTile(z, x, y)];
  })));
  const out = new Float32Array(nx * ny);
  for (let i = 0; i < out.length; i++) {
    const t = tiles.get(`${px[i] >> 8}/${py[i] >> 8}`);
    const fx = Math.min(254.999, Math.max(0, (px[i] % 256) - .5)), fy = Math.min(254.999, Math.max(0, (py[i] % 256) - .5));
    const x = fx | 0, y = fy | 0, dx = fx - x, dy = fy - y, o = y * 256 + x;
    out[i] = (t[o] * (1 - dx) + t[o + 1] * dx) * (1 - dy) + (t[o + 256] * (1 - dx) + t[o + 257] * dx) * dy;
  }
  return out;
}

let tileTemplate;
const vectorCache = new Map();
function vectorTile(z, x, y) {
  tileTemplate ??= fetch('https://tiles.openfreemap.org/planet').then(r => r.json()).then(j => j.tiles[0]);
  const key = `${z}/${x}/${y}`;
  if (!vectorCache.has(key)) {
    vectorCache.set(key, tileTemplate
      .then(t => fetch(t.replace('{z}', z).replace('{x}', x).replace('{y}', y)))
      .then(r => r.arrayBuffer())
      .then(buf => new VectorTile(new Pbf(buf))));
  }
  return vectorCache.get(key);
}

// Wasser und Eis aus OpenStreetMap als Maske auf dem Kartenraster
export async function waterMask(c, w, h, nx, ny, water, ice) {
  const mask = new Uint8Array(nx * ny);
  if (!water && !ice) return mask;
  const z = Math.max(0, Math.min(14, Math.floor(Math.log2(40075016 * Math.cos(c.lat * DEG) / (w * c.k))) + 1));
  const v = view(c, w, h);
  const corners = [[0, 0], [w, 0], [0, h], [w, h]].map(p => merc(...v.toGeo(...p), z));
  const range = i => [Math.floor(Math.min(...corners.map(p => p[i])) / 256), Math.floor(Math.max(...corners.map(p => p[i])) / 256)];
  const [[x0, x1], [y0, y1]] = [range(0), range(1)];
  const ctx = new OffscreenCanvas(nx, ny).getContext('2d', { willReadFrequently: true });
  for (let ty = y0; ty <= y1; ty++) {
    for (let tx = x0; tx <= x1; tx++) {
      const tile = await vectorTile(z, tx, ty);
      for (const [name, wanted] of [['water', f => water], ['landcover', f => ice && f.properties.class === 'ice']]) {
        const layer = tile.layers[name];
        for (let i = 0; layer && i < layer.length; i++) {
          const f = layer.feature(i);
          if (f.type !== 3 || !wanted(f)) continue;
          ctx.beginPath();
          for (const ring of f.loadGeometry()) {
            ring.forEach((p, n) => {
              const size = 2 ** z;
              const lon = (tx + p.x / layer.extent) / size * 360 - 180;
              const lat = Math.atan(Math.sinh(Math.PI * (1 - 2 * (ty + p.y / layer.extent) / size))) / DEG;
              const [mx, my] = v.toCard(lat, lon);
              ctx[n ? 'lineTo' : 'moveTo'](mx * nx / w, my * ny / h);
            });
          }
          ctx.fill('evenodd');
        }
      }
    }
  }
  const d = ctx.getImageData(0, 0, nx, ny).data;
  for (let i = 0; i < mask.length; i++) mask[i] = d[4 * i + 3] > 127;
  return mask;
}
