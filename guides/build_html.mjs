#!/usr/bin/env node
// Builds guides/raven_docs.html: every guides/*.md on one self-contained page.
//
//   node guides/build_html.mjs [--version 4.502.40.4]
//
// The version shown on the page is the deploy version (RAVEN.EEASCHEMA.DB.PATCH):
// --version, else the VERSION file at the repository root (written by each release),
// else the schema version declared by the newest migration in sql/migrations/
// (e.g. 4.502.40, without the build counter).
//
// The .md files stay the source. The page embeds their text, the images they use
// (as data: URIs) and the marked + mermaid libraries, and renders in the browser,
// so it opens from disk, offline, or as an e-mail attachment. Rerun after editing
// a guide. Needs Node 18+ and, on the first run only, internet access to fetch the
// two libraries into guides/.vendor/.

import { readFileSync, writeFileSync, existsSync, mkdirSync, readdirSync, statSync } from 'node:fs';
import { join, dirname, extname, basename } from 'node:path';
import { fileURLToPath } from 'node:url';

const DIR = dirname(fileURLToPath(import.meta.url));
const OUT = join(DIR, 'raven_docs.html');
const VENDOR = join(DIR, '.vendor');

// Reading order. Guides not listed here are appended alphabetically.
// EXCLUDE: files left out of the page (raven.md is an empty placeholder; the yearly
// work report is not user documentation).
const EXCLUDE = ['raven.md', 'raven_2026_report.md'];
const ORDER = [
  'technical_overview.md',
  'raven_pages.md',
  'raven_db_vs_reporting_schema.md',
  'raven3_to_raven4.md',
  'dataflow_e2a.md',
  'import_via_api.md',
  'pnsd_user_guide.md',
  'create_module.md',
  'windows_iis_setup.md',
];

const LIBS = {
  'marked.min.js': 'https://cdn.jsdelivr.net/npm/marked@12.0.2/marked.min.js',
  'mermaid.min.js': 'https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js',
};

const MIME = { '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif', '.svg': 'image/svg+xml', '.webp': 'image/webp' };

async function vendor(name) {
  const file = join(VENDOR, name);
  if (!existsSync(file)) {
    mkdirSync(VENDOR, { recursive: true });
    console.log(`fetching ${LIBS[name]}`);
    const res = await fetch(LIBS[name]);
    if (!res.ok) throw new Error(`${LIBS[name]}: HTTP ${res.status}`);
    writeFileSync(file, await res.text());
  }
  return readFileSync(file, 'utf8');
}

// Text inside <script> must not contain "</script".
const scriptSafe = (s) => s.replace(/<\/(script)/gi, '<\\/$1');

let warnings = 0;
const imageCache = new Map();
function dataUri(mdFile, src) {
  if (/^(https?:|data:|#)/i.test(src)) return src;
  const path = join(DIR, decodeURI(src));
  if (!imageCache.has(path)) {
    if (!existsSync(path)) {
      console.warn(`warning: ${mdFile}: image not found: ${src}`);
      warnings++;
      imageCache.set(path, src);
    } else {
      const mime = MIME[extname(path).toLowerCase()] || 'application/octet-stream';
      imageCache.set(path, `data:${mime};base64,${readFileSync(path).toString('base64')}`);
    }
  }
  return imageCache.get(path);
}

function inlineImages(mdFile, md) {
  return md
    .replace(/(!\[[^\]]*\]\()([^)\s]+)/g, (_, pre, src) => pre + dataUri(mdFile, src))
    .replace(/(<img\b[^>]*\bsrc=")([^"]+)/gi, (_, pre, src) => pre + dataUri(mdFile, src));
}

// Release version: --version, the VERSION file, or 4.502.<DB> from the newest migration.
function docsVersion() {
  const i = process.argv.indexOf('--version');
  if (i > 0 && process.argv[i + 1]) return process.argv[i + 1];
  const versionFile = join(DIR, '..', 'VERSION');
  if (existsSync(versionFile)) {
    const v = readFileSync(versionFile, 'utf8').trim();
    if (v) return v;
  }
  const migrations = join(DIR, '..', 'sql', 'migrations');
  if (!existsSync(migrations)) return '';
  const newest = readdirSync(migrations).filter((f) => /^\d+_.*\.sql$/.test(f)).sort().pop();
  if (!newest) return '';
  const m = /values\s*\(\s*'(\d+\.\d+\.\d+)'/i.exec(readFileSync(join(migrations, newest), 'utf8'));
  return m ? m[1] : '';
}

const all = readdirSync(DIR).filter((f) => f.endsWith('.md') && !EXCLUDE.includes(f) && statSync(join(DIR, f)).isFile());
const files = [...ORDER.filter((f) => all.includes(f)), ...all.filter((f) => !ORDER.includes(f)).sort()];

const docs = files.map((f) => {
  const md = inlineImages(f, readFileSync(join(DIR, f), 'utf8').replace(/\r\n/g, '\n'));
  return `<script type="text/markdown" data-doc="${basename(f, '.md')}">\n${scriptSafe(md)}\n</script>`;
});

const [marked, mermaid] = [await vendor('marked.min.js'), await vendor('mermaid.min.js')];
const built = new Date().toISOString().slice(0, 10);
const version = docsVersion();

const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>RAVEN documentation${version ? ' ' + version : ''}</title>
<style>
:root {
  --bg: #ffffff; --fg: #1f2328; --muted: #59636e; --border: #d1d9e0; --soft: #f6f8fa;
  --link: #0969da; --accent: #0b5cad; --side: #f6f8fa; --code: #eff1f3; --hit: #fff8c5;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg: #0d1117; --fg: #e6edf3; --muted: #9198a1; --border: #3d444d; --soft: #151b23;
    --link: #4493f8; --accent: #4493f8; --side: #10161d; --code: #232a33; --hit: #3b2e00;
  }
}
* { box-sizing: border-box; }
html { scroll-padding-top: 16px; }
body { margin: 0; background: var(--bg); color: var(--fg);
  font: 15px/1.6 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; }
a { color: var(--link); text-decoration: none; }
a:hover { text-decoration: underline; }
#side { position: fixed; inset: 0 auto 0 0; width: 300px; overflow-y: auto; background: var(--side);
  border-right: 1px solid var(--border); padding: 16px 12px 32px; font-size: 13.5px; }
#side h1 { font-size: 17px; margin: 0 0 2px; }
#side .meta { color: var(--muted); font-size: 12px; margin-bottom: 10px; }
#filter { width: 100%; padding: 6px 8px; border: 1px solid var(--border); border-radius: 6px;
  background: var(--bg); color: var(--fg); font: inherit; margin-bottom: 10px; }
#toc ul { list-style: none; margin: 0; padding: 0; }
#toc > ul > li { margin-top: 10px; }
#toc > ul > li > a { font-weight: 600; color: var(--fg); }
#toc li li a { display: block; padding: 1px 0 1px 12px; color: var(--muted); border-left: 2px solid transparent; }
#toc li li a.active { color: var(--accent); border-left-color: var(--accent); font-weight: 600; }
#toc .hidden { display: none; }
main { margin-left: 300px; padding: 24px 48px 80px; max-width: 1180px; overflow-wrap: anywhere; }
pre, table { overflow-wrap: normal; }
section.doc { border-bottom: 3px solid var(--border); padding-bottom: 40px; margin-bottom: 40px; }
section.doc .src { color: var(--muted); font-size: 12px; float: right; }
h1, h2, h3, h4 { line-height: 1.25; margin: 1.6em 0 .6em; }
h1 { font-size: 2em; border-bottom: 1px solid var(--border); padding-bottom: .3em; }
h2 { font-size: 1.5em; border-bottom: 1px solid var(--border); padding-bottom: .3em; }
h3 { font-size: 1.25em; }
h1 .anchor, h2 .anchor, h3 .anchor, h4 .anchor { opacity: 0; margin-left: 6px; font-weight: 400; }
h1:hover .anchor, h2:hover .anchor, h3:hover .anchor, h4:hover .anchor { opacity: .6; }
code { background: var(--code); padding: .15em .35em; border-radius: 5px; font-size: 85%;
  font-family: ui-monospace, SFMono-Regular, Consolas, "Liberation Mono", monospace; }
pre { background: var(--soft); border: 1px solid var(--border); border-radius: 6px; padding: 12px 14px; overflow-x: auto; }
pre code { background: none; padding: 0; font-size: 85%; }
pre.mermaid { background: var(--bg); text-align: center; }
.table-wrap { overflow-x: auto; margin: 0 0 16px; }
table { border-collapse: collapse; font-size: 14px; }
th, td { border: 1px solid var(--border); padding: 6px 10px; vertical-align: top; text-align: left; }
th { background: var(--soft); }
tr:nth-child(2n) td { background: var(--soft); }
img { max-width: 100%; border: 1px solid var(--border); border-radius: 6px; cursor: zoom-in; }
blockquote { margin: 0 0 16px; padding: 0 1em; color: var(--muted); border-left: 4px solid var(--border); }
details { margin: 0 0 16px; border: 1px solid var(--border); border-radius: 6px; padding: 6px 12px; }
summary { cursor: pointer; color: var(--accent); }
figure.diagram { margin: 0 0 16px; border: 1px solid var(--border); border-radius: 6px; background: var(--bg); }
figure.diagram .bar { display: flex; justify-content: flex-end; gap: 6px; padding: 6px 8px; border-bottom: 1px solid var(--border); }
figure.diagram pre.mermaid { border: 0; margin: 0; cursor: zoom-in; }
.btn { font: inherit; font-size: 13px; padding: 4px 10px; border: 1px solid var(--border); border-radius: 6px;
  background: var(--soft); color: var(--fg); cursor: pointer; }
.btn:hover { border-color: var(--accent); }
#viewer { position: fixed; inset: 0; z-index: 10; display: none; flex-direction: column; background: var(--bg); }
#viewer.open { display: flex; }
#viewer .bar { display: flex; align-items: center; gap: 6px; padding: 8px 12px; border-bottom: 1px solid var(--border); background: var(--side); }
#viewer .bar .title { flex: 1; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#viewer .bar .pct { min-width: 48px; text-align: right; color: var(--muted); font-size: 13px; }
#stage { flex: 1; overflow: hidden; position: relative; cursor: grab; touch-action: none; }
#stage.dragging { cursor: grabbing; }
#stage > .content { position: absolute; left: 0; top: 0; transform-origin: 0 0; }
#stage > .content img { max-width: none; border: 0; cursor: inherit; display: block; }
#stage > .content svg { display: block; max-width: none !important; }
#viewer .hint { position: absolute; bottom: 8px; left: 50%; transform: translateX(-50%); color: var(--muted);
  font-size: 12px; background: var(--side); padding: 2px 10px; border-radius: 10px; pointer-events: none; }
@media (max-width: 600px) { #viewer .bar .title, #viewer .hint { display: none; } }
#menu { display: none; }
@media (max-width: 900px) {
  #side { transform: translateX(-100%); transition: transform .2s; z-index: 5; width: 280px; }
  #side.open { transform: none; box-shadow: 0 0 24px rgba(0,0,0,.3); }
  main { margin-left: 0; padding: 56px 16px 60px; }
  #menu { display: block; position: fixed; top: 10px; left: 10px; z-index: 6; padding: 6px 10px;
    border: 1px solid var(--border); border-radius: 6px; background: var(--bg); color: var(--fg); font: inherit; }
}
@media print {
  #side, #menu, #viewer, figure.diagram .bar { display: none !important; }
  main { margin: 0; padding: 0; max-width: none; }
  section.doc { page-break-after: always; border: 0; }
  details { border: 0; } details > * { display: block; }
  a { color: inherit; }
}
</style>
</head>
<body>
<button id="menu" aria-label="Contents">☰ Contents</button>
<nav id="side">
  <h1>RAVEN documentation</h1>
  <div class="meta">${version ? `Version ${version} · ` : ''}built ${built} · ${files.length} guides</div>
  <input id="filter" type="search" placeholder="Filter contents…" aria-label="Filter contents">
  <div id="toc"></div>
</nav>
<main id="content"></main>
<div id="viewer" role="dialog" aria-modal="true" aria-label="Zoom view">
  <div class="bar">
    <span class="title"></span>
    <button class="btn" data-act="out" title="Zoom out (-)">−</button>
    <span class="pct">100%</span>
    <button class="btn" data-act="in" title="Zoom in (+)">+</button>
    <button class="btn" data-act="fit" title="Fit to window (0)">Fit</button>
    <button class="btn" data-act="one" title="Actual size (1)">1:1</button>
    <button class="btn" data-act="fs" title="Full screen (F)">⛶ Full screen</button>
    <button class="btn" data-act="close" title="Close (Esc)">✕</button>
  </div>
  <div id="stage"><div class="content"></div><div class="hint">Scroll or pinch to zoom · drag to pan · double-click to fit</div></div>
</div>
${docs.join('\n')}
<script>${scriptSafe(marked)}</script>
<script>${scriptSafe(mermaid)}</script>
<script>
(function () {
  var docs = [].slice.call(document.querySelectorAll('script[type="text/markdown"]'));
  var names = docs.map(function (d) { return d.dataset.doc; });
  var main = document.getElementById('content');

  function plain(html) {
    var div = document.createElement('div');
    div.innerHTML = html;
    return div.textContent;
  }
  // GitHub's heading anchors: lower case, drop punctuation, spaces to hyphens.
  function slug(text) {
    return text.trim().toLowerCase().replace(/[^\\p{L}\\p{N}\\s_-]/gu, '').replace(/\\s/g, '-');
  }
  function esc(s) {
    return s.replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; });
  }

  docs.forEach(function (node) {
    var name = node.dataset.doc;
    var seen = {};
    var renderer = new marked.Renderer();
    renderer.heading = function (text, level) {
      var base = slug(plain(text)), id = base;
      if (seen[base] !== undefined) { seen[base]++; id = base + '-' + seen[base]; } else { seen[base] = 0; }
      var full = name + '--' + id;
      return '<h' + level + ' id="' + full + '">' + text + '<a class="anchor" href="#' + full + '" aria-label="Link">#</a></h' + level + '>\\n';
    };
    renderer.link = function (href, title, text) {
      var t = title ? ' title="' + esc(title) + '"' : '';
      var m;
      if (/^https?:/i.test(href)) return '<a href="' + esc(href) + '"' + t + ' target="_blank" rel="noopener">' + text + '</a>';
      if (href.charAt(0) === '#') return '<a href="#' + name + '--' + href.slice(1) + '"' + t + '>' + text + '</a>';
      if ((m = /^(?:\\.\\/)?([\\w.-]+)\\.md(?:#(.*))?$/.exec(href)) && names.indexOf(m[1]) >= 0) {
        return '<a href="#' + (m[2] ? m[1] + '--' + m[2] : 'doc-' + m[1]) + '"' + t + '>' + text + '</a>';
      }
      return '<a href="' + esc(href) + '"' + t + '>' + text + '</a>';
    };
    renderer.code = function (code, lang) {
      if (lang === 'mermaid') return '<pre class="mermaid">' + esc(code) + '</pre>';
      return '<pre><code' + (lang ? ' class="language-' + esc(lang) + '"' : '') + '>' + esc(code) + '</code></pre>';
    };
    renderer.table = function (header, body) {
      return '<div class="table-wrap"><table><thead>' + header + '</thead><tbody>' + body + '</tbody></table></div>';
    };
    var md = node.textContent.replace(/<\\\\\\/script/gi, '</script');
    var section = document.createElement('section');
    section.className = 'doc';
    section.id = 'doc-' + name;
    section.innerHTML = '<span class="src">' + name + '.md</span>' + marked.parse(md, { gfm: true, renderer: renderer });
    main.appendChild(section);
  });

  function headingText(h) { return h.textContent.replace(/#$/, '').trim(); }

  // Contents: each guide's first heading, then its h2s.
  var ul = document.createElement('ul');
  [].forEach.call(main.querySelectorAll('section.doc'), function (sec) {
    var li = document.createElement('li');
    var h = sec.querySelector('h1, h2');
    var a = document.createElement('a');
    a.href = '#' + sec.id;
    a.textContent = h ? headingText(h) : sec.id.slice(4);
    li.appendChild(a);
    var sub = document.createElement('ul');
    [].forEach.call(sec.querySelectorAll('h2'), function (h2) {
      var i = document.createElement('li'), l = document.createElement('a');
      l.href = '#' + h2.id;
      l.textContent = headingText(h2);
      i.appendChild(l);
      sub.appendChild(i);
    });
    li.appendChild(sub);
    ul.appendChild(li);
  });
  document.getElementById('toc').appendChild(ul);

  document.getElementById('filter').addEventListener('input', function (e) {
    var q = e.target.value.trim().toLowerCase();
    [].forEach.call(ul.children, function (li) {
      var any = false;
      [].forEach.call(li.querySelectorAll('li'), function (i) {
        var hit = !q || i.textContent.toLowerCase().indexOf(q) >= 0;
        i.classList.toggle('hidden', !hit);
        any = any || hit;
      });
      var self = li.firstChild.textContent.toLowerCase().indexOf(q) >= 0;
      li.classList.toggle('hidden', !!q && !any && !self);
    });
  });

  // Highlight the section being read.
  var links = {};
  [].forEach.call(ul.querySelectorAll('li li a'), function (a) { links[a.getAttribute('href').slice(1)] = a; });
  var current;
  var observer = new IntersectionObserver(function (entries) {
    entries.forEach(function (en) {
      if (en.isIntersecting && links[en.target.id]) {
        if (current) current.classList.remove('active');
        current = links[en.target.id];
        current.classList.add('active');
      }
    });
  }, { rootMargin: '0px 0px -75% 0px' });
  [].forEach.call(main.querySelectorAll('h2'), function (h) { observer.observe(h); });

  var side = document.getElementById('side');
  document.getElementById('menu').addEventListener('click', function () { side.classList.toggle('open'); });
  side.addEventListener('click', function (e) { if (e.target.tagName === 'A') side.classList.remove('open'); });

  // Zoom view for screenshots and diagrams: wheel/pinch zoom at the pointer, drag to pan.
  var viewer = document.getElementById('viewer');
  var stage = document.getElementById('stage');
  var content = stage.querySelector('.content');
  var pct = viewer.querySelector('.pct');
  var view = { s: 1, x: 0, y: 0, w: 1, h: 1 };
  var lastFocus = null;

  function apply() {
    content.style.transform = 'translate(' + view.x + 'px,' + view.y + 'px) scale(' + view.s + ')';
    pct.textContent = Math.round(view.s * 100) + '%';
  }
  function fit() {
    var r = stage.getBoundingClientRect();
    view.s = Math.min((r.width - 32) / view.w, (r.height - 32) / view.h, 4);
    view.x = (r.width - view.w * view.s) / 2;
    view.y = (r.height - view.h * view.s) / 2;
    apply();
  }
  function zoomAt(factor, cx, cy) {
    var s = Math.max(0.05, Math.min(view.s * factor, 20));
    view.x = cx - (cx - view.x) * (s / view.s);
    view.y = cy - (cy - view.y) * (s / view.s);
    view.s = s;
    apply();
  }
  function center() { var r = stage.getBoundingClientRect(); return [r.width / 2, r.height / 2]; }
  function openViewer(node, w, h, title) {
    lastFocus = document.activeElement;
    content.innerHTML = '';
    content.appendChild(node);
    view.w = w || 1; view.h = h || 1;
    viewer.querySelector('.title').textContent = title || '';
    viewer.classList.add('open');
    document.body.style.overflow = 'hidden';
    fit();
    viewer.querySelector('[data-act="close"]').focus();
  }
  function closeViewer() {
    if (document.fullscreenElement) document.exitFullscreen();
    viewer.classList.remove('open');
    document.body.style.overflow = '';
    content.innerHTML = '';
    if (lastFocus) lastFocus.focus();
  }
  function openImage(img) {
    var c = new Image();
    c.src = img.src; c.alt = img.alt;
    openViewer(c, img.naturalWidth, img.naturalHeight, img.alt);
  }
  function openDiagram(pre) {
    var svg = pre && pre.querySelector('svg');
    if (!svg) return;
    var vb = svg.viewBox && svg.viewBox.baseVal;
    var box = svg.getBoundingClientRect();
    var w = vb && vb.width ? vb.width : box.width;
    var h = vb && vb.height ? vb.height : box.height;
    var c = svg.cloneNode(true);
    c.removeAttribute('style');
    c.setAttribute('width', w); c.setAttribute('height', h);
    openViewer(c, w, h, pre.dataset.title || 'Diagram');
  }

  main.addEventListener('click', function (e) {
    if (e.target.tagName === 'IMG') return openImage(e.target);
    var btn = e.target.closest && e.target.closest('[data-open-diagram]');
    if (btn) return openDiagram(btn.closest('figure').querySelector('pre.mermaid'));
    var pre = e.target.closest && e.target.closest('pre.mermaid');
    if (pre) openDiagram(pre);
  });

  viewer.querySelector('.bar').addEventListener('click', function (e) {
    var b = e.target.closest('[data-act]');
    if (!b) return;
    var act = b.dataset.act, c = center();
    if (act === 'in') zoomAt(1.25, c[0], c[1]);
    else if (act === 'out') zoomAt(0.8, c[0], c[1]);
    else if (act === 'fit') fit();
    else if (act === 'one') { view.s = 1; view.x = c[0] - view.w / 2; view.y = c[1] - view.h / 2; apply(); }
    else if (act === 'fs') {
      if (document.fullscreenElement) document.exitFullscreen();
      else if (viewer.requestFullscreen) viewer.requestFullscreen();
    }
    else if (act === 'close') closeViewer();
  });
  document.addEventListener('fullscreenchange', function () { if (viewer.classList.contains('open')) setTimeout(fit, 50); });
  window.addEventListener('resize', function () { if (viewer.classList.contains('open')) fit(); });

  stage.addEventListener('wheel', function (e) {
    e.preventDefault();
    var r = stage.getBoundingClientRect();
    zoomAt(Math.exp(-e.deltaY * 0.0015), e.clientX - r.left, e.clientY - r.top);
  }, { passive: false });
  stage.addEventListener('dblclick', fit);

  var pointers = {}, pinch = null;
  stage.addEventListener('pointerdown', function (e) {
    stage.setPointerCapture(e.pointerId);
    pointers[e.pointerId] = { x: e.clientX, y: e.clientY };
    stage.classList.add('dragging');
  });
  stage.addEventListener('pointermove', function (e) {
    var p = pointers[e.pointerId];
    if (!p) return;
    var ids = Object.keys(pointers);
    if (ids.length === 2) {
      var other = pointers[ids[0] == e.pointerId ? ids[1] : ids[0]];
      var d = Math.hypot(e.clientX - other.x, e.clientY - other.y);
      var r = stage.getBoundingClientRect();
      if (pinch) zoomAt(d / pinch, (e.clientX + other.x) / 2 - r.left, (e.clientY + other.y) / 2 - r.top);
      pinch = d;
    } else {
      view.x += e.clientX - p.x; view.y += e.clientY - p.y; apply();
    }
    p.x = e.clientX; p.y = e.clientY;
  });
  function release(e) {
    delete pointers[e.pointerId];
    pinch = null;
    if (!Object.keys(pointers).length) stage.classList.remove('dragging');
  }
  stage.addEventListener('pointerup', release);
  stage.addEventListener('pointercancel', release);

  document.addEventListener('keydown', function (e) {
    if (!viewer.classList.contains('open')) return;
    var c = center();
    if (e.key === 'Escape' && !document.fullscreenElement) closeViewer();
    else if (e.key === '+' || e.key === '=') zoomAt(1.25, c[0], c[1]);
    else if (e.key === '-') zoomAt(0.8, c[0], c[1]);
    else if (e.key === '0') fit();
    else if (e.key === '1') viewer.querySelector('[data-act="one"]').click();
    else if (e.key === 'f' || e.key === 'F') viewer.querySelector('[data-act="fs"]').click();
  });

  // Diagrams get a frame with a "Full screen" button. Their title is the nearest heading above.
  [].forEach.call(main.querySelectorAll('pre.mermaid'), function (pre) {
    var h = pre;
    while (h && !/^H[1-4]$/.test(h.tagName)) h = h.previousElementSibling || h.parentElement;
    pre.dataset.title = h && h.id ? headingText(h) : 'Diagram';
    var fig = document.createElement('figure');
    fig.className = 'diagram';
    fig.innerHTML = '<div class="bar"><button class="btn" data-open-diagram title="Open with zoom">⛶ Full screen</button></div>';
    pre.parentNode.insertBefore(fig, pre);
    fig.appendChild(pre);
  });

  var dark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
  mermaid.initialize({ startOnLoad: false, theme: dark ? 'dark' : 'default', securityLevel: 'strict' });
  mermaid.run({ querySelector: 'pre.mermaid' }).catch(function (err) { console.error(err); });

  // Jump to the anchor in the URL now that the headings exist.
  if (location.hash) {
    var target = document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if (target) target.scrollIntoView();
  }
})();
</script>
</body>
</html>
`;

writeFileSync(OUT, html);
const mb = (Buffer.byteLength(html) / 1048576).toFixed(1);
console.log(`wrote ${OUT}: version ${version || '(none)'}, ${files.length} guides, ${imageCache.size} images, ${mb} MB${warnings ? `, ${warnings} warning(s)` : ''}`);
