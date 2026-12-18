<script setup>
// Particle number size distribution (PNSD) of one sampling point as a heatmap: time
// along x, particle size (nm, log scale) along y, the bin's concentration as colour
// (log scale). Drawn on a plain canvas: a spectrum per time step is not a line chart,
// and Chart.js has no heatmap without a plugin.
//
// Data: POST /api/data/pnsd (core/data/processing/pnsd.py read). Raw shows every
// stored scan, invalid ones grey; Hour/Day/Month show the mean of each bin over the
// valid scans of the period.
import { ref, computed, watch, onMounted, onBeforeUnmount, nextTick } from "vue";
import Service from "./service";
import { heatColor, niceLogTicks, timeTicks, parseTime, formatTime, edgesOf, shortNumber } from "./pnsd";

const props = defineProps({
  samplingPointId: { type: String, required: true },
  label: { type: String, default: "" },
  from: { type: String, required: true }, // "yyyy-MM-dd HH:mm"
  to: { type: String, required: true },
  aggregate: { type: String, default: "raw" }, // raw | hour | day | month
  reload: { type: Number, default: 0 } // bumped by the page to refetch
});
// The loaded rows go to the page too, for its table and Download.
const emit = defineEmits(["loaded"]);

const canvas = ref(null);
const wrapper = ref(null);
const loading = ref(false);
const error = ref("");
const result = ref(null);
const tooltip = ref(null);

const M = { left: 64, right: 92, top: 12, bottom: 34 };
let cells = [];
let layout = null;
let observer = null;

const rows = computed(() => result.value?.rows ?? []);
const unit = computed(() => result.value?.meta?.unit || "particles.cm-3");
const title = computed(() => props.label || result.value?.meta?.station || props.samplingPointId);

let seq = 0; // only the newest request may set the result
const load = async () => {
  if (!props.from || !props.to) return;
  const mine = ++seq;
  loading.value = true;
  error.value = "";
  let data = null;
  let failure = "";
  try {
    data = await Service.pnsd({
      sampling_point_id: props.samplingPointId,
      from_dt: props.from,
      to_dt: props.to,
      aggregate: props.aggregate
    });
  } catch (e) {
    failure = e?.message || "Could not load PNSD data";
  }
  if (mine !== seq) return;
  result.value = data;
  error.value = failure;
  loading.value = false;
  emit("loaded", {
    id: props.samplingPointId,
    rows: data?.rows ?? [],
    meta: data?.meta ?? null,
    truncated: !!data?.truncated,
    aggregate: props.aggregate
  });
  await nextTick();
  draw();
};

const draw = () => {
  const el = canvas.value;
  if (!el || !wrapper.value) return;
  const width = wrapper.value.clientWidth;
  const height = 360;
  const dpr = window.devicePixelRatio || 1;
  el.width = width * dpr;
  el.height = height * dpr;
  el.style.width = `${width}px`;
  el.style.height = `${height}px`;
  const ctx = el.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, width, height);
  cells = [];
  layout = null;
  if (!rows.value.length) return;

  // Bin edges: the stored upper edge, else the next bin's lower edge.
  const binEdges = edgesOf(rows.value);
  const t0 = Math.min(...rows.value.map((r) => parseTime(r.from_time)));
  const t1 = Math.max(...rows.value.map((r) => parseTime(r.to_time)));
  const yMin = Math.log10(Math.min(...[...binEdges.values()].map((e) => e[0])));
  const yMax = Math.log10(Math.max(...[...binEdges.values()].map((e) => e[1])));

  // Colour range: 2nd to 98th percentile of the positive values, on a log scale, so a
  // few spikes do not wash the rest out.
  const positive = rows.value.filter((r) => r.value > 0 && r.validity >= 1).map((r) => Math.log10(r.value)).sort((a, b) => a - b);
  const pick = (q) => positive[Math.min(positive.length - 1, Math.max(0, Math.floor(q * (positive.length - 1))))];
  const cMin = positive.length ? pick(0.02) : 0;
  const cMax = positive.length ? Math.max(pick(0.98), cMin + 1e-6) : 1;

  const plotW = width - M.left - M.right;
  const plotH = height - M.top - M.bottom;
  const x = (t) => M.left + ((t - t0) / (t1 - t0 || 1)) * plotW;
  const y = (nm) => M.top + plotH - ((Math.log10(nm) - yMin) / (yMax - yMin || 1)) * plotH;
  layout = { t0, t1, yMin, yMax, plotW, plotH };

  ctx.fillStyle = "#F4F6F9";
  ctx.fillRect(M.left, M.top, plotW, plotH);

  for (const r of rows.value) {
    const [lo, hi] = binEdges.get(r.lower_range);
    const x0 = x(parseTime(r.from_time));
    const x1 = Math.max(x(parseTime(r.to_time)), x0 + 1);
    const y0 = y(hi);
    const y1 = y(lo);
    const valid = r.validity >= 1;
    ctx.fillStyle = !valid ? "#D8DEE9" : r.value > 0 ? heatColor((Math.log10(r.value) - cMin) / (cMax - cMin)) : heatColor(0);
    // +0.5 closes the hairline gaps anti-aliasing leaves between neighbouring cells.
    ctx.fillRect(x0, y0, x1 - x0 + 0.5, y1 - y0 + 0.5);
    cells.push({ x0, x1, y0, y1, r, lo, hi });
  }

  // Axes
  ctx.strokeStyle = "#4C566A";
  ctx.lineWidth = 1;
  ctx.strokeRect(M.left + 0.5, M.top + 0.5, plotW, plotH);
  ctx.fillStyle = "#4C566A";
  ctx.font = "11px sans-serif";

  ctx.textAlign = "right";
  ctx.textBaseline = "middle";
  for (const nm of niceLogTicks(10 ** yMin, 10 ** yMax)) {
    const py = y(nm);
    ctx.beginPath();
    ctx.moveTo(M.left - 4, py);
    ctx.lineTo(M.left, py);
    ctx.stroke();
    ctx.fillText(String(nm), M.left - 6, py);
  }
  ctx.save();
  ctx.translate(14, M.top + plotH / 2);
  ctx.rotate(-Math.PI / 2);
  ctx.textAlign = "center";
  ctx.fillText("Particle size (nm)", 0, 0);
  ctx.restore();

  ctx.textAlign = "center";
  ctx.textBaseline = "top";
  for (const t of timeTicks(t0, t1, Math.max(2, Math.floor(plotW / 110)))) {
    const px = x(t.value);
    ctx.beginPath();
    ctx.moveTo(px, M.top + plotH);
    ctx.lineTo(px, M.top + plotH + 4);
    ctx.stroke();
    ctx.fillText(t.label, px, M.top + plotH + 8);
  }

  // Colour bar
  const barX = width - M.right + 18;
  const barW = 12;
  for (let i = 0; i < plotH; i++) {
    ctx.fillStyle = heatColor(1 - i / plotH);
    ctx.fillRect(barX, M.top + i, barW, 1);
  }
  ctx.strokeRect(barX + 0.5, M.top + 0.5, barW, plotH);
  ctx.textAlign = "left";
  ctx.textBaseline = "middle";
  ctx.fillStyle = "#4C566A";
  ctx.fillText(shortNumber(10 ** cMax), barX + barW + 4, M.top + 4);
  ctx.fillText(shortNumber(10 ** ((cMin + cMax) / 2)), barX + barW + 4, M.top + plotH / 2);
  ctx.fillText(shortNumber(10 ** cMin), barX + barW + 4, M.top + plotH - 4);
};

const onMove = (e) => {
  if (!layout) return;
  const box = canvas.value.getBoundingClientRect();
  const mx = e.clientX - box.left;
  const my = e.clientY - box.top;
  const hit = cells.find((c) => mx >= c.x0 && mx <= c.x1 && my >= c.y0 && my <= c.y1);
  if (!hit) {
    tooltip.value = null;
    return;
  }
  const r = hit.r;
  tooltip.value = {
    left: Math.min(mx + 14, box.width - 230),
    top: Math.max(my - 10, 0),
    time: `${formatTime(parseTime(r.from_time))} → ${formatTime(parseTime(r.to_time))}`,
    bin: `${hit.lo}–${hit.hi} nm`,
    value: r.value == null ? "–" : Number(r.value).toLocaleString(undefined, { maximumFractionDigits: 3 }),
    extra: props.aggregate === "raw" ? (r.validity >= 1 ? "" : `invalid (validity ${r.validity})`) : `mean of ${r.n} scan${r.n === 1 ? "" : "s"}`
  };
};

onMounted(() => {
  observer = new ResizeObserver(() => draw());
  observer.observe(wrapper.value);
  load();
});
onBeforeUnmount(() => observer?.disconnect());
watch(() => [props.samplingPointId, props.from, props.to, props.aggregate, props.reload], load);
</script>

<template>
  <div>
    <div class="flex items-baseline justify-between mb-2 gap-4">
      <div class="text-sm">
        <span class="font-bold">{{ title }}</span>
        <span class="text-nord3"> — PNSD, {{ unit }}, {{ aggregate === "raw" ? "raw scans" : `${aggregate}ly mean per bin` }}</span>
      </div>
      <div class="text-xs text-nord3">
        <template v-if="aggregate === 'raw'"><span class="inline-block w-2.5 h-2.5 align-middle mr-1" style="background: #d8dee9"></span>invalid scan · </template>
        colour: log scale, 2nd–98th percentile · {{ rows.length.toLocaleString() }} bin values
      </div>
    </div>
    <div v-if="result?.truncated" class="text-xs mb-2 p-2 rounded border border-nord13 bg-nord13/20">
      Only the first {{ rows.length.toLocaleString() }} bin values are shown. Choose a shorter period, or Hour, Day or Month.
    </div>
    <div ref="wrapper" class="relative w-full">
      <div v-if="loading" class="text-sm text-nord3 py-8 text-center">Loading PNSD…</div>
      <div v-else-if="error" class="text-sm text-nord11 py-8 text-center">{{ error }}</div>
      <div v-else-if="!rows.length" class="text-sm text-nord3 py-8 text-center">No PNSD data in this period.</div>
      <canvas v-show="!loading && rows.length" ref="canvas" style="cursor: crosshair" @mousemove="onMove" @mouseleave="tooltip = null"></canvas>
      <div v-if="tooltip" class="absolute pointer-events-none bg-white border border-nord4 rounded px-2 py-1 text-xs shadow" :style="{ left: `${tooltip.left}px`, top: `${tooltip.top}px` }">
        <div class="font-semibold">{{ tooltip.time }}</div>
        <div>{{ tooltip.bin }}: <span class="font-semibold">{{ tooltip.value }}</span> {{ unit }}</div>
        <div v-if="tooltip.extra" class="text-nord3">{{ tooltip.extra }}</div>
      </div>
    </div>
  </div>
</template>
