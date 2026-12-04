/**
 * Colour palette selection. The palettes themselves live in assets/palettes.css;
 * this sets <html data-palette>, remembers the user's choice per browser, and follows
 * the site settings (Misc -> Settings): a default palette, and whether users may switch.
 */
import { reactive, ref, watch } from "vue";
import { branding } from "./branding";
import { brandGlyph } from "./brandGlyph";

const KEY = "raven_palette";
const SITE_KEY = "raven_site_appearance"; // last known site settings, so a reload starts right

export const PALETTES = [
  { id: "graphite", name: "Graphite", nav: "#15181e", accent: "#0d9488" },
  { id: "forest", name: "Forest", nav: "#11241c", accent: "#15803d" },
  { id: "petrol", name: "Petrol", nav: "#0d2630", accent: "#0e7490" },
  { id: "copper", name: "Copper", nav: "#1f1b18", accent: "#c2410c" },
  { id: "light", name: "Light", nav: "#ffffff", accent: "#0f766e" },
  { id: "indigo", name: "Indigo", nav: "#111a33", accent: "#4f46e5" }
];
const DEFAULT = "graphite";
const known = (id) => PALETTES.some((p) => p.id === id);

// The user's own choice in this browser, or null.
const readChoice = () => {
  try {
    const v = localStorage.getItem(KEY);
    return known(v) ? v : null;
  } catch {
    return null;
  }
};

const readSite = () => {
  try {
    return JSON.parse(localStorage.getItem(SITE_KEY)) || {};
  } catch {
    return {};
  }
};

// Site settings (GET /api/misc/settings/appearance), seeded from the last known values.
const cached = readSite();
export const site = reactive({
  defaultPalette: known(cached.defaultPalette) ? cached.defaultPalette : DEFAULT,
  showSwitcher: cached.showSwitcher !== false
});

// The site default, or the user's choice when users may switch. A hidden switcher
// overrides the choice but does not erase it.
const effective = () => (site.showSwitcher && readChoice()) || site.defaultPalette;

export const palette = ref(effective());

// Same drawing as public/favicon.svg (the sidebar logo), with the gradient stops filled in.
const faviconSvg = (stops) =>
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">` +
  `<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">` +
  stops.map(([color, offset]) => `<stop offset="${offset}" stop-color="${color}"/>`).join("") +
  `</linearGradient></defs><rect width="24" height="24" rx="5.5" fill="url(#bg)"/>` +
  `<g transform="translate(3.6 3.6) scale(0.7)" fill="none" stroke="#fff" stroke-linecap="round" stroke-linejoin="round" stroke-width="2.6">` +
  `<path d="m4 20l10-10m0-5v5h5m-9-1v5h5m-9-1v5h5m-5-5l4-4l4-4"/>` +
  `<path d="M19 10c.638-.636 1-1.515 1-2.486A3.515 3.515 0 0 0 16.483 4c-.97 0-1.847.367-2.483 1m-3 13l4-4l4-4"/>` +
  `</g></svg>`;

let paletteFavicon = null; // the href this module last set
let renderId = 0; // only the newest async favicon render may set the href

const logoStops = () => {
  const bg = getComputedStyle(document.documentElement).getPropertyValue("--logo-bg");
  return [...bg.matchAll(/(#[0-9a-f]{3,8})\s+(-?[\d.]+)%/gi)].map((m) => [m[1], Number(m[2]) / 100]);
};

const setFavicon = (link, href) => {
  paletteFavicon = href;
  link.setAttribute("href", href);
};

// A custom image as a white glyph on the palette's gradient tile, as a PNG data URL.
// Same layout as faviconSvg: rounded square, glyph inset to 70%. brandGlyph keys out a
// logo's own tile background, so a logo on a dark square doesn't become a white block.
const tintedFavicon = (src, stops) =>
  brandGlyph(src).then(loadImage).then((img) => {
      const size = 64;
      const inset = size * 0.15;
      const glyphSize = size - 2 * inset;
      const scale = Math.min(glyphSize / (img.naturalWidth || glyphSize), glyphSize / (img.naturalHeight || glyphSize));
      const w = (img.naturalWidth || glyphSize) * scale;
      const h = (img.naturalHeight || glyphSize) * scale;

      const canvas = document.createElement("canvas");
      canvas.width = canvas.height = size;
      const c = canvas.getContext("2d");
      const gradient = c.createLinearGradient(0, 0, size, size);
      for (const [color, offset] of stops) gradient.addColorStop(Math.min(1, Math.max(0, offset)), color);
      c.fillStyle = gradient;
      c.beginPath();
      c.roundRect(0, 0, size, size, size * (5.5 / 24));
      c.fill();
      c.drawImage(img, (size - w) / 2, (size - h) / 2, w, h);
      return canvas.toDataURL("image/png");
  });

const loadImage = (src) =>
  new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = reject;
    img.src = src;
  });

// The favicon follows the branding store and the palette (assets/palettes.css stays the only
// place the colours are defined):
// - a custom favicon (raven-branding plugin), drawn on the palette tile if it follows the palette;
// - else a logo that follows the palette, drawn the same way;
// - else the built-in icon, coloured from --logo-bg.
// A favicon set directly by someone else (raven-branding 1.0.0 sets link.href) is left alone.
const applyFavicon = () => {
  const link = document.querySelector("link[rel~='icon']");
  if (!link) return;
  const current = link.getAttribute("href");
  if (current !== "/favicon.svg" && current !== paletteFavicon) return;
  const id = ++renderId;

  const custom = branding.favicon
    ? { src: branding.favicon, tint: branding.faviconFollowPalette }
    : branding.logo && branding.logoFollowPalette
      ? { src: branding.logo, tint: true }
      : null;
  if (custom && !custom.tint) {
    setFavicon(link, custom.src);
    return;
  }

  const stops = logoStops();
  if (stops.length < 2) return;
  if (!custom) {
    setFavicon(link, "data:image/svg+xml," + encodeURIComponent(faviconSvg(stops)));
    return;
  }
  tintedFavicon(custom.src, stops)
    .then((href) => {
      if (id === renderId) setFavicon(link, href);
    })
    .catch(() => {
      if (id === renderId) setFavicon(link, custom.src); // undecodable as an image: show it as given
    });
};

watch(() => [branding.logo, branding.logoFollowPalette, branding.favicon, branding.faviconFollowPalette], applyFavicon);

// applyPalette(id): the user picked a palette; remember it. applyPalette(): show what
// applies now (the choice or the site default) without changing the stored choice.
export const applyPalette = (id) => {
  if (id !== undefined && known(id) && site.showSwitcher) {
    try {
      localStorage.setItem(KEY, id);
    } catch {
      /* storage unavailable: choice lasts for this page only */
    }
    palette.value = id;
  } else {
    palette.value = effective();
  }
  document.documentElement.dataset.palette = palette.value;
  applyFavicon();
};

// Fetch the site settings (no login needed), cache them, and re-apply the palette.
export const loadSiteAppearance = async () => {
  try {
    const r = await fetch("/api/misc/settings/appearance");
    if (!r.ok) return;
    const s = await r.json();
    site.defaultPalette = known(s.default_palette) ? s.default_palette : DEFAULT;
    site.showSwitcher = s.show_palette_switcher !== false;
    try {
      localStorage.setItem(SITE_KEY, JSON.stringify({ defaultPalette: site.defaultPalette, showSwitcher: site.showSwitcher }));
    } catch {
      /* storage unavailable: fetched again on the next load */
    }
    applyPalette();
  } catch {
    /* offline or older API: keep the cached / built-in settings */
  }
};
