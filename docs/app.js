import { view, elevation, elevationTile, waterMask } from './geo.js';
import { render } from './render.js';

const $ = id => document.getElementById(id);
const all = sel => [...document.querySelectorAll(sel)];
const NAMES = { black: 'Schwarz', dark: 'Grau', white: 'Weiß', red: 'Rot' };

const IPHONE = {
  name: 'iPhone 14 Pro', width: 71.45, height: 147.46, corner_radius: 12.33, thickness: 7.85,
  camera: { left: 2.19, top: 2.19, width: 41.93, height: 43.42, radius: 12.2, clearance: .35 },
  buttons: [
    { name: 'Stummschalter', side: 'right', from_top: 31.15, length: 9.2, height: 6 },
    { name: 'Lauter', side: 'right', from_top: 44.6, length: 13, height: 5 },
    { name: 'Leiser', side: 'right', from_top: 58.8, length: 13, height: 5 },
    { name: 'Seitentaste', side: 'left', from_top: 55.55, length: 20, height: 5 },
  ],
  bottom_openings: [
    { name: 'Ladebuchse', center: 0, width: 13.65, height: 6.85 },
    { name: 'Lautsprecher rechts', center: 13.6, width: 9, height: 3 },
    { name: 'Lautsprecher links', center: -15.85, width: 13.5, height: 3 },
  ],
};

const state = {
  title: 'Matterhorn', lat: 45.9764, lon: 7.6586, bearing: 0, k: 100, relief: 2.4,
  percentiles: [45, 80], water: true, glaciers: true,
  colors: { low: 'black', mid: 'dark', high: 'white', water: 'white' },
  filaments: { black: '#1c1c1e', dark: '#7d8085', white: '#eeeeeb', red: '#c82026' },
  markers: [], routes: [], areas: [], phone: IPHONE,
};
try { Object.assign(state, JSON.parse(localStorage.getItem('topocase')) || {}); } catch {}

const card = () => ({ w: state.phone.width + 3.55, h: state.phone.height + 3.54 });
const rgb = name => state.filaments[name].match(/\w\w/g).map(x => parseInt(x, 16));

/* Karte */
const map = L.map('map', { zoomSnap: .05, zoomDelta: .5, wheelPxPerZoomLevel: 120 });
const slope = new (L.GridLayer.extend({
  createTile(coords, done) {
    const tile = L.DomUtil.create('canvas');
    tile.width = tile.height = 256;
    elevationTile(coords.z, ((coords.x % 2 ** coords.z) + 2 ** coords.z) % 2 ** coords.z, coords.y).then(z => {
      const ctx = tile.getContext('2d'), img = ctx.createImageData(256, 256);
      const lat = Math.atan(Math.sinh(Math.PI * (1 - 2 * (coords.y + .5) / 2 ** coords.z)));
      const res = 156543 * Math.cos(lat) / 2 ** coords.z;
      const stops = [[0, [250, 250, 248]], [20, [240, 217, 120]], [35, [214, 96, 45]], [50, [110, 20, 40]], [90, [20, 10, 20]]];
      for (let y = 0, i = 0; y < 256; y++) {
        for (let x = 0; x < 256; x++, i++) {
          const gx = (z[x < 255 ? i + 1 : i] - z[x ? i - 1 : i]) / (2 * res);
          const gy = (z[y < 255 ? i + 256 : i] - z[y ? i - 256 : i]) / (2 * res);
          const deg = Math.atan(Math.hypot(gx, gy)) * 180 / Math.PI;
          const n = stops.findIndex(s => s[0] >= deg) || 1;
          const [a, ca] = stops[n - 1], [b, cb] = stops[n];
          for (let c = 0; c < 3; c++) img.data[4 * i + c] = ca[c] + (cb[c] - ca[c]) * (deg - a) / (b - a);
          img.data[4 * i + 3] = 255;
        }
      }
      ctx.putImageData(img, 0, 0);
      done(null, tile);
    }).catch(e => done(e, tile));
    return tile;
  },
}))({ maxNativeZoom: 13, attribution: 'Höhen: AWS Terrain Tiles' });
const layers = {
  Satellit: L.tileLayer('https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg', {
    maxNativeZoom: 14, attribution: '<a href="https://s2maps.eu">Sentinel-2 cloudless 2016</a> von EOX, CC BY 4.0' }),
  Topografie: L.tileLayer('https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png', {
    maxNativeZoom: 17, attribution: '© OpenStreetMap, SRTM, <a href="https://opentopomap.org">OpenTopoMap</a> (CC-BY-SA)' }),
  Steigung: slope,
};
layers.Satellit.addTo(map);
L.control.layers(layers, null, { collapsed: false }).addTo(map);
L.control.scale({ imperial: false }).addTo(map);
const drawn = L.layerGroup().addTo(map);

// Bildschirmpixel je Karten-mm: der Rahmen bleibt stehen, die Karte bewegt sich darunter
const framePx = () => {
  const { w, h } = card(), size = map.getSize();
  return Math.min(size.y * .86 / h, size.x * .8 / w);
};
const metersPerPixel = () => 40075016.7 * Math.cos(map.getCenter().lat * Math.PI / 180) / (256 * 2 ** map.getZoom());

function moveMap() {
  const zoom = Math.log2(40075016.7 * Math.cos(state.lat * Math.PI / 180) / (256 * state.k / framePx()));
  map.setView([state.lat, state.lon], zoom, { animate: false });
}

function drawFrame() {
  const { w, h } = card(), s = framePx(), size = map.getSize(), p = state.phone, c = p.camera;
  const x = (size.x - w * s) / 2, y = (size.y - h * s) / 2;
  const rect = (x, y, w, h, r) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="none" stroke="#fff" stroke-width="2" style="filter:drop-shadow(0 0 2px #000)"/>`;
  $('frame').innerHTML = `<g transform="rotate(${state.bearing} ${size.x / 2} ${size.y / 2})">` +
    rect(x, y, w * s, h * s, p.corner_radius * s) +
    rect(x + ((w - p.width) / 2 + c.left) * s, y + ((h - p.height) / 2 + c.top) * s, c.width * s, c.height * s, c.radius * s) +
    '</g>';
}

function drawShapes() {
  drawn.clearLayers();
  const style = { color: state.filaments.red, weight: 2, fillOpacity: .7 };
  const v = view(state, card().w, card().h);
  for (const m of state.markers) {
    const [x, y] = v.toCard(m.lat, m.lon);
    const outline = shape(m.type, m.size).map(([dx, dy]) => v.toGeo(x + dx, y + dy));
    if (m.type === 'ring') L.circle([m.lat, m.lon], { ...style, radius: m.size * .75 * state.k, fill: false, weight: 4 }).addTo(drawn);
    else L.polygon(outline, style).addTo(drawn);
  }
  for (const r of state.routes) L.polyline(r, { ...style, weight: 3 }).addTo(drawn);
  for (const a of state.areas) L.polygon(a, style).addTo(drawn);
  if (draft.length) L.polyline(draft, { ...style, dashArray: '4 6' }).addTo(drawn);
}

// Umrisse der Symbole in mm, wie in topocase/geo.py
function shape(type, r) {
  if (type === 'triangle') return [[0, -r], [r * .9, r * .65], [-r * .9, r * .65]];
  const n = type === 'star' ? 10 : 32;
  return Array.from({ length: n }, (_, i) => {
    const a = -Math.PI / 2 + i * 2 * Math.PI / n, rr = type === 'star' && i % 2 ? r * .45 : r;
    return [rr * Math.cos(a), rr * Math.sin(a)];
  });
}

function redMask(nx, ny) {
  const { w, h } = card(), v = view(state, w, h);
  const ctx = new OffscreenCanvas(nx, ny).getContext('2d', { willReadFrequently: true });
  ctx.scale(nx / w, ny / h);
  ctx.lineCap = ctx.lineJoin = 'round';
  const path = pts => { ctx.beginPath(); pts.forEach(([x, y], i) => ctx[i ? 'lineTo' : 'moveTo'](x, y)); };
  for (const m of state.markers) {
    const [x, y] = v.toCard(m.lat, m.lon);
    path(shape(m.type, m.size).map(([dx, dy]) => [x + dx, y + dy]));
    ctx.closePath();
    if (m.type === 'ring') {
      ctx.moveTo(x + m.size / 2, y);
      ctx.arc(x, y, m.size / 2, 0, 2 * Math.PI);
    }
    ctx.fill('evenodd');
  }
  ctx.lineWidth = .8;
  for (const r of state.routes) { path(r.map(p => v.toCard(...p))); ctx.stroke(); }
  for (const a of state.areas) { path(a.map(p => v.toCard(...p))); ctx.fill(); }
  const d = ctx.getImageData(0, 0, nx, ny).data;
  return Uint8Array.from({ length: nx * ny }, (_, i) => d[4 * i + 3] > 100);
}

/* Vorschau */
let data, timer, run = 0;

function paint() {
  if (!data) return;
  render($('preview'), {
    ...data, ...card(), phone: state.phone, relief: state.relief, percentiles: state.percentiles,
    colors: Object.fromEntries(Object.entries(state.colors).map(([k, v]) => [k, rgb(v)])),
    red: redMask(data.nx, data.ny), redColor: rgb('red'),
  });
}

async function load() {
  const id = ++run, { w, h } = card(), nx = 300, ny = Math.round(nx * h / w);
  $('status').textContent = 'lädt';
  try {
    const [z, water] = await Promise.all([
      elevation(state, w, h, nx, ny),
      waterMask(state, w, h, nx, ny, state.water, state.glaciers),
    ]);
    if (id !== run) return;
    data = { z, water, nx, ny };
    paint();
    $('status').textContent = `${Math.round(w * state.k / 100) / 10} x ${Math.round(h * state.k / 100) / 10} km`;
  } catch (e) {
    if (id === run) $('status').textContent = `Fehler: ${e.message}`;
  }
}

function store() {
  try { localStorage.setItem('topocase', JSON.stringify(state)); } catch {}
}
const reload = () => { clearTimeout(timer); timer = setTimeout(load, 300); store(); };
const restyle = () => { drawShapes(); paint(); store(); };

/* Eingaben */
let tool = null, draft = [];

function sync() {
  $('title').value = state.title;
  $('bearing').value = state.bearing;
  $('bearingOut').value = `${state.bearing}°`;
  $('scale').value = Math.round(state.k);
  [0, 1].forEach(i => { $(`p${i}`).value = state.percentiles[i]; $(`p${i}Out`).value = `${state.percentiles[i]} %`; });
  $('water').checked = state.water;
  $('glaciers').checked = state.glaciers;
  $('relief').value = state.relief;
  $('reliefOut').value = `${state.relief} mm`;
  all('[data-color]').forEach(s => s.value = state.colors[s.dataset.color]);
  all('[data-phone]').forEach(i => i.value = i.dataset.phone.split('.').reduce((o, k) => o[k], state.phone));
  $('openings').value = JSON.stringify({ buttons: state.phone.buttons, bottom_openings: state.phone.bottom_openings }, null, 1);
  listShapes();
}

function listShapes() {
  const labels = { dot: 'Punkt', ring: 'Ring', star: 'Stern', triangle: 'Dreieck' };
  const items = [
    ...state.markers.map(m => [state.markers, m, `${labels[m.type] || m.type} ${m.size} mm`]),
    ...state.routes.map(r => [state.routes, r, `Linie, ${r.length} Punkte`]),
    ...state.areas.map(a => [state.areas, a, `Fläche, ${a.length} Ecken`]),
  ];
  $('shapes').replaceChildren(...items.map(([list, item, text]) => {
    const li = document.createElement('li'), del = document.createElement('button');
    del.textContent = '×';
    del.onclick = () => { list.splice(list.indexOf(item), 1); listShapes(); restyle(); };
    li.append(text, del);
    return li;
  }));
}

function finishDraft() {
  if (tool === 'route' && draft.length > 1) state.routes.push(draft);
  if (tool === 'area' && draft.length > 2) state.areas.push(draft);
  draft = [];
  $('finish').hidden = true;
  listShapes();
  restyle();
}

function pickTool(next) {
  finishDraft();
  tool = tool === next ? null : next;
  all('[data-tool]').forEach(b => b.classList.toggle('on', b.dataset.tool === tool));
  $('map').classList.toggle('placing', !!tool);
}

map.on('click', e => {
  if (!tool) return;
  const p = [+e.latlng.lat.toFixed(5), +e.latlng.lng.toFixed(5)];
  if (tool === 'route' || tool === 'area') {
    draft.push(p);
    $('finish').hidden = false;
    drawShapes();
  } else {
    state.markers.push({ type: tool, lat: p[0], lon: p[1], size: +$('size').value });
    listShapes();
    restyle();
  }
});
$('finish').onclick = finishDraft;
all('[data-tool]').forEach(b => b.onclick = () => pickTool(b.dataset.tool));

map.on('moveend', () => {
  const c = map.getCenter();
  Object.assign(state, { lat: +c.lat.toFixed(5), lon: +c.wrap().lng.toFixed(5), k: metersPerPixel() * framePx() });
  $('scale').value = Math.round(state.k);
  drawShapes();
  reload();
});
map.on('resize', () => { drawFrame(); moveMap(); });

all('#tabs button').forEach(b => b.onclick = () => {
  if (b.dataset.tab !== 'design') pickTool(null);
  all('#tabs button').forEach(o => o.classList.toggle('on', o === b));
  all('aside section').forEach(s => s.hidden = s.dataset.tab !== b.dataset.tab);
});

$('title').oninput = e => { state.title = e.target.value; store(); };
$('bearing').oninput = e => { state.bearing = +e.target.value; sync(); drawFrame(); drawShapes(); reload(); };
$('scale').onchange = e => { state.k = Math.max(5, +e.target.value); moveMap(); };
[0, 1].forEach(i => $(`p${i}`).oninput = e => {
  state.percentiles[i] = +e.target.value;
  state.percentiles[1 - i] = (i ? Math.min : Math.max)(state.percentiles[1 - i], state.percentiles[i]);
  sync();
  restyle();
});
$('water').onchange = e => { state.water = e.target.checked; reload(); };
$('glaciers').onchange = e => { state.glaciers = e.target.checked; reload(); };
$('relief').oninput = e => { state.relief = +e.target.value; sync(); restyle(); };
all('[data-color]').forEach(s => {
  s.append(...Object.entries(NAMES).map(([v, n]) => new Option(n, v)));
  s.onchange = () => { state.colors[s.dataset.color] = s.value; restyle(); };
});
$('filaments').append(...Object.keys(NAMES).map(name => {
  const i = document.createElement('input');
  Object.assign(i, { type: 'color', value: state.filaments[name], title: NAMES[name] });
  i.oninput = () => { state.filaments[name] = i.value; restyle(); };
  return i;
}));
all('[data-phone]').forEach(i => i.onchange = () => {
  const path = i.dataset.phone.split('.'), key = path.pop();
  path.reduce((o, k) => o[k], state.phone)[key] = i.type === 'number' ? +i.value : i.value;
  drawFrame();
  moveMap();
  reload();
});
$('openings').onchange = e => {
  try {
    Object.assign(state.phone, JSON.parse(e.target.value));
    e.target.setCustomValidity('');
    store();
  } catch {
    e.target.setCustomValidity('Kein gültiges JSON');
    e.target.reportValidity();
  }
};

$('search').onchange = async e => {
  const url = `https://nominatim.openstreetmap.org/search?format=json&limit=5&q=${encodeURIComponent(e.target.value)}`;
  const hits = await fetch(url).then(r => r.json()).catch(() => []);
  $('hits').replaceChildren(...hits.map(hit => {
    const li = document.createElement('li');
    li.textContent = hit.display_name;
    li.onclick = () => {
      Object.assign(state, { lat: +hit.lat, lon: +hit.lon, title: hit.name || e.target.value });
      $('hits').replaceChildren();
      sync();
      moveMap();
    };
    return li;
  }));
};

/* Import und Export */
function toJSON() {
  const { w, h } = card();
  return {
    title: state.title, caption: [],
    lat: state.lat, lon: state.lon, x_mm: +(w / 2).toFixed(3), y_mm: +(h / 2).toFixed(3),
    bearing: state.bearing, meters_per_mm: +state.k.toFixed(2), relief_mm: state.relief,
    color_percentiles: state.percentiles, colors: state.colors, water: state.water, glaciers: state.glaciers,
    markers: state.markers, routes: state.routes, route_width: .8, areas: state.areas,
    phone: state.phone,
  };
}

$('save').onclick = () => {
  finishDraft();
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([JSON.stringify(toJSON(), null, 2)], { type: 'application/json' }));
  a.download = `${state.title.toLowerCase().replace(/[^a-z0-9äöüß]+/g, '-') || 'karte'}.json`;
  a.click();
  URL.revokeObjectURL(a.href);
};

$('load').onchange = async e => {
  try {
    const c = JSON.parse(await e.target.files[0].text());
    if (c.camera) state.phone = c;                       // reine Handy-Datei
    else {
      if (c.phone) state.phone = c.phone;
      const { w, h } = card();
      const next = { bearing: c.bearing ?? 0, k: c.meters_per_mm ?? 300 };
      const [lat, lon] = view({ lat: c.lat, lon: c.lon, ...next }, w, h)
        .toGeo(w - (c.x_mm ?? 37.5), h - (c.y_mm ?? 75.5));    // Punkt (x_mm, y_mm) -> Kartenmitte
      Object.assign(state, next, {
        lat, lon, title: c.title || '', relief: c.relief_mm ?? 2.4, percentiles: c.color_percentiles || [40, 75],
        colors: { low: 'black', mid: 'dark', high: 'white', water: 'white', ...c.colors },
        water: c.water ?? true, glaciers: c.glaciers ?? false,
        markers: (c.markers || []).map(m => ({ type: 'dot', size: 1.6, ...m })), routes: c.routes || [], areas: c.areas || [],
      });
    }
    sync();
    drawFrame();
    moveMap();
    drawShapes();
    reload();
  } catch (err) {
    $('status').textContent = `Fehler: ${err.message}`;
  }
  e.target.value = '';
};

sync();
moveMap();
drawFrame();
drawShapes();
reload();
