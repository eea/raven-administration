/**
 * Turn a branding image into a one-colour glyph for the palette tile: white where the logo
 * draws, transparent elsewhere, cropped to the drawing. Returns a PNG data URL.
 *
 * Two kinds of upload are handled:
 * - a transparent one-colour logo: its alpha is the glyph, as before;
 * - a logo on its own tile or background (e.g. a dark rounded square with a light icon):
 *   the background colour is keyed out, so the icon is the glyph and not the whole square.
 *   Used as a plain mask, such a logo turned into a solid white block.
 *
 * The background is detected on a ring just inside the image edge (inset, so a rounded
 * tile's transparent corners don't hide it): if most of the ring is opaque, its median
 * colour is the background.
 */

const SIZE = 128;
const cache = new Map();

const loadImage = (src) =>
  new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = reject;
    img.src = src;
  });

const median = (values) => {
  const s = [...values].sort((a, b) => a - b);
  return s[Math.floor(s.length / 2)];
};

// Opaque pixels on a rectangle `inset` pixels in from the edge; null if the ring is mostly
// transparent (a free-standing glyph, nothing to key out).
const ringBackground = (data, inset) => {
  const px = [];
  const at = (x, y) => {
    const i = (y * SIZE + x) * 4;
    px.push(i);
  };
  const lo = inset;
  const hi = SIZE - 1 - inset;
  for (let t = lo; t <= hi; t++) {
    at(t, lo);
    at(t, hi);
    at(lo, t);
    at(hi, t);
  }
  const opaque = px.filter((i) => data[i + 3] > 200);
  if (opaque.length < px.length * 0.6) return null;
  return [0, 1, 2].map((c) => median(opaque.map((i) => data[i + c])));
};

const extract = async (src) => {
  const img = await loadImage(src);
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = SIZE;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  const w = img.naturalWidth || SIZE;
  const h = img.naturalHeight || SIZE;
  const scale = Math.min(SIZE / w, SIZE / h);
  ctx.drawImage(img, (SIZE - w * scale) / 2, (SIZE - h * scale) / 2, w * scale, h * scale);

  const image = ctx.getImageData(0, 0, SIZE, SIZE);
  const d = image.data;
  const bg = ringBackground(d, Math.round(SIZE * 0.08));

  // Glyph alpha per pixel, and its bounding box.
  let minX = SIZE, minY = SIZE, maxX = -1, maxY = -1;
  for (let y = 0; y < SIZE; y++) {
    for (let x = 0; x < SIZE; x++) {
      const i = (y * SIZE + x) * 4;
      let a = d[i + 3];
      if (bg) {
        // Distance from the background colour; 0 at the background, full beyond ~25%.
        const dist = Math.hypot(d[i] - bg[0], d[i + 1] - bg[1], d[i + 2] - bg[2]) / 441.7;
        a = Math.round(a * Math.min(1, Math.max(0, (dist - 0.08) / 0.17)));
      }
      d[i] = d[i + 1] = d[i + 2] = 255;
      d[i + 3] = a;
      if (a > 24) {
        if (x < minX) minX = x;
        if (x > maxX) maxX = x;
        if (y < minY) minY = y;
        if (y > maxY) maxY = y;
      }
    }
  }
  if (maxX < 0) throw new Error("no glyph"); // blank image, or all background
  ctx.putImageData(image, 0, 0);

  // Crop to the glyph, centred in a square, so it fills the tile like the built-in icon.
  const bw = maxX - minX + 1;
  const bh = maxY - minY + 1;
  const side = Math.max(bw, bh);
  const out = document.createElement("canvas");
  out.width = out.height = side;
  out.getContext("2d").drawImage(canvas, minX, minY, bw, bh, (side - bw) / 2, (side - bh) / 2, bw, bh);
  return out.toDataURL("image/png");
};

// Cached per source; rejects if the image cannot be decoded or has no visible glyph.
export const brandGlyph = (src) => {
  if (!cache.has(src)) {
    const p = extract(src);
    p.catch(() => cache.delete(src));
    cache.set(src, p);
  }
  return cache.get(src);
};
