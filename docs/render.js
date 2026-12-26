// Naeherung von topocase/geo.py und preview.py im Browser
function blur(a, nx, ny, sigma) {
  const r = Math.max(1, Math.round(sigma));
  let src = Float32Array.from(a), dst = new Float32Array(a.length);
  const pass = (n, m, step, line) => {
    for (let j = 0; j < m; j++) {
      const o = j * line;
      let sum = 0;
      for (let i = -r; i <= r; i++) sum += src[o + Math.min(n - 1, Math.max(0, i)) * step];
      for (let i = 0; i < n; i++) {
        dst[o + i * step] = sum / (2 * r + 1);
        sum += src[o + Math.min(n - 1, i + r + 1) * step] - src[o + Math.max(0, i - r) * step];
      }
    }
    [src, dst] = [dst, src];
  };
  for (let k = 0; k < 2; k++) { pass(nx, ny, 1, nx); pass(ny, nx, nx, 1); }
  return src;
}

function percentiles(a, ps) {
  const s = Float32Array.from(a).sort();
  return ps.map(p => s[Math.round(p / 100 * (s.length - 1))]);
}

const clamp = (x, lo, hi) => Math.min(hi, Math.max(lo, x));

function relief(z, nx, ny, px) {
  const s = blur(z, nx, ny, .3 / px);
  const [lo, hi] = percentiles(s, [.5, 99.7]);
  let g = s.map(v => clamp((v - lo) / (hi - lo || 1), 0, 1));
  const q = percentiles(s, Array.from({ length: 101 }, (_, i) => i));
  g = g.map((v, i) => {
    let a = 0, b = 100;
    while (b - a > 1) { const m = (a + b) >> 1; if (q[m] <= s[i]) a = m; else b = m; }
    return .8 * v + .2 * (a + clamp((s[i] - q[a]) / (q[b] - q[a] || 1), 0, 1)) / 100;
  });
  const soft = blur(g, nx, ny, 7 / px);
  const local = g.map((v, i) => v - soft[i]);
  const [top] = percentiles(local.map(Math.abs), [99]);
  const f = blur(g.map((v, i) => .55 * v + .45 * clamp(local[i] / (top || 1), -1, 1) * .5), nx, ny, .2 / px);
  const [a, b] = percentiles(f, [.2, 99.9]);
  return f.map(v => clamp((v - a) / (b - a || 1), 0, 1));
}

export function render(canvas, s) {
  const { z, water, red, nx, ny, w, h, phone } = s;
  const px = w / nx;
  const height = relief(z, nx, ny, px).map((v, i) => (water[i] ? .15 : v * s.relief) + (red[i] ? .3 : 0));
  const smoothed = blur(z, nx, ny, .4 / px);
  const [t0, t1] = percentiles(smoothed, s.percentiles);
  const soft = blur(height, nx, ny, .15 / px);
  const around = blur(soft, nx, ny, .9 / px);
  const big = blur(height, nx, ny, .5 / px);

  canvas.width = nx;
  canvas.height = ny;
  const flat = smoothed.map(v => (v > t1 ? 2 : v > t0 ? 1 : 0));
  const band = i => [s.names.low, s.names.mid, s.names.high][flat[i]];
  const color = Array.from(flat, (_, i) => (water[i] ? s.names.water : band(i)));

  // wie im Druck: Schwarz und Grau nach Hoehe getrennt
  const at = name => height.filter((_, i) => color[i] === name);
  const mean = a => a.reduce((x, y) => x + y, 0) / a.length;
  const black = at('black'), grey = at('dark');
  if (black.length && grey.length) {
    const [lower, upper] = mean(black) <= mean(grey) ? ['black', 'dark'] : ['dark', 'black'];
    const base = height.filter((_, i) => color[i] === 'black' || color[i] === 'dark');
    const [split] = percentiles(base, [100 * (lower === 'black' ? black : grey).length / base.length]);
    color.forEach((c, i) => { if (c === 'black' || c === 'dark') color[i] = height[i] > split ? upper : lower; });
  }

  const ctx = canvas.getContext('2d');
  const img = ctx.createImageData(nx, ny);
  const L = [-.55, -.55, .63], len = Math.hypot(...L);
  for (let y = 0, i = 0; y < ny; y++) {
    for (let x = 0; x < nx; x++, i++) {
      const gx = (soft[x < nx - 1 ? i + 1 : i] - soft[x ? i - 1 : i]) / (2 * px);
      const gy = (soft[y < ny - 1 ? i + nx : i] - soft[y ? i - nx : i]) / (2 * px);
      const shade = clamp((-gx * L[0] - gy * L[1] + L[2]) / len / Math.hypot(gx, gy, 1) / (L[2] / len), 0, 1.2);
      const slope = (big[x < nx - 1 ? i + 1 : i] - big[x ? i - 1 : i] + big[y < ny - 1 ? i + nx : i] - big[y ? i - nx : i]) / (2 * px);
      const light = (.35 + .65 * shade) * clamp(1 + (soft[i] - around[i]) * .9, .55, 1.15) * clamp(1 + slope * .55, .5, 1.4);
      const fill = s.palette[red[i] ? 'red' : color[i]];
      for (let n = 0; n < 3; n++) img.data[4 * i + n] = fill[n] * light;
      img.data[4 * i + 3] = 255;
    }
  }
  ctx.putImageData(img, 0, 0);

  const scale = nx / w;
  ctx.scale(scale, scale);
  ctx.globalCompositeOperation = 'destination-in';
  ctx.beginPath();
  ctx.roundRect(0, 0, w, h, phone.corner_radius + .2);
  ctx.fill();
  ctx.globalCompositeOperation = 'source-over';
  const c = phone.camera, g = c.clearance;
  const x = (w - phone.width) / 2 + c.left - g, y = (h - phone.height) / 2 + c.top - g;
  for (const [grow, fill] of [[1.6, '#222224'], [0, '#d6d6d8']]) {
    ctx.fillStyle = fill;
    ctx.beginPath();
    ctx.roundRect(x - grow, y - grow, c.width + 2 * (g + grow), c.height + 2 * (g + grow), c.radius + .3 + grow);
    ctx.fill();
  }
}
