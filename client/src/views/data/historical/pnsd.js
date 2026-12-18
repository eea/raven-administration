// Helpers for the PNSD heatmap (PnsdHeatmap.vue). Pure functions, no DOM.

// Viridis, sampled: perceptually even and readable in greyscale and for the common
// colour-vision deficiencies, which a rainbow is not.
const VIRIDIS = [
  [68, 1, 84], [72, 40, 120], [62, 74, 137], [49, 104, 142], [38, 130, 142],
  [31, 158, 137], [53, 183, 121], [109, 205, 89], [180, 222, 44], [253, 231, 37]
];

/** Colour for t in [0, 1] (clamped). */
export const heatColor = (t) => {
  const v = Math.min(1, Math.max(0, Number.isFinite(t) ? t : 0)) * (VIRIDIS.length - 1);
  const i = Math.min(VIRIDIS.length - 2, Math.floor(v));
  const f = v - i;
  const c = VIRIDIS[i].map((a, k) => Math.round(a + (VIRIDIS[i + 1][k] - a) * f));
  return `rgb(${c[0]}, ${c[1]}, ${c[2]})`;
};

/** 1-2-5 ticks per decade between lo and hi (both > 0). */
export const niceLogTicks = (lo, hi) => {
  const ticks = [];
  for (let e = Math.floor(Math.log10(lo)); e <= Math.ceil(Math.log10(hi)); e++) {
    for (const m of [1, 2, 5]) {
      const v = m * 10 ** e;
      // Tolerance: 10 ** Math.log10(500) is 499.99999..., which would drop the top tick.
      if (v >= lo * (1 - 1e-9) && v <= hi * (1 + 1e-9)) ticks.push(Number(v.toPrecision(3)));
    }
  }
  return ticks;
};

/**
 * Times are Raven's wall-clock strings ("YYYY-MM-DD HH:MM:SS"), read and written as UTC
 * so the browser's own timezone never shifts them -- the same convention as the line
 * chart (adapters.date.zone = "UTC").
 */
export const parseTime = (s) => Date.parse(`${String(s).replace(" ", "T")}Z`);

const pad = (n) => String(n).padStart(2, "0");
export const formatTime = (ms) => {
  const d = new Date(ms);
  return `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())} ${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}`;
};

/** About `count` evenly spaced ticks on whole hours/days, labelled for the span. */
export const timeTicks = (t0, t1, count) => {
  const span = t1 - t0;
  if (!(span > 0)) return [];
  const steps = [3600e3, 3 * 3600e3, 6 * 3600e3, 12 * 3600e3, 86400e3, 2 * 86400e3, 7 * 86400e3, 14 * 86400e3, 30 * 86400e3, 91 * 86400e3];
  const step = steps.find((s) => span / s <= count) ?? steps[steps.length - 1];
  const ticks = [];
  for (let t = Math.ceil(t0 / step) * step; t <= t1; t += step) {
    const d = new Date(t);
    const date = `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}`;
    const label = step < 86400e3 ? (d.getUTCHours() === 0 ? date : `${pad(d.getUTCHours())}:00`) : date;
    ticks.push({ value: t, label });
  }
  return ticks;
};

/**
 * lower_range -> [lower, upper] edge in nm. The stored upper edge when there is one,
 * else the next bin's lower edge, else (the last bin) the previous bin's width ratio.
 */
export const edgesOf = (rows) => {
  const uppers = new Map();
  for (const r of rows) if (r.upper_range != null) uppers.set(r.lower_range, r.upper_range);
  const lowers = [...new Set(rows.map((r) => r.lower_range))].sort((a, b) => a - b);
  const edges = new Map();
  lowers.forEach((lo, i) => {
    let hi = uppers.get(lo) ?? lowers[i + 1];
    if (hi == null) {
      const prev = lowers[i - 1];
      hi = prev ? lo * (lo / prev) : lo * 1.1;
    }
    edges.set(lo, [lo, hi]);
  });
  return edges;
};

/** A colour-bar label: two significant digits, thousands separated (6 900, 98, 1.4). */
export const shortNumber = (v) => Number(v.toPrecision(2)).toLocaleString("en-US").replace(/,/g, " ");

// ---------------------------------------------------------------------------
// Table and CSV shapes for the Historical page. `results` is a list of
// { id, label, rows, meta, truncated, aggregate } as PnsdHeatmap emits them.
// ---------------------------------------------------------------------------

const binNumber = (v) => Number(Number(v).toPrecision(4)).toString();
// Means come back as full floats; three decimals, as AQR3 reports Value.
const round3 = (v) => (v == null ? v : Math.round(v * 1000) / 1000);
const MEASURED = ["value", "temperature", "relative_humidity", "pressure"];

/** Row view: one row per sampling point, time step and size bin. */
export const pnsdRows = (results) =>
  results.flatMap((res) =>
    res.rows.map((r) => {
      const row = { ...r, sampling_point_id: res.id, series: res.label || res.id, unit: res.meta?.unit ?? "" };
      for (const f of MEASURED) row[f] = round3(r[f]);
      return row;
    })
  );

/** Row view columns. Scans only for averages; T/RH/P only when any row has them. */
export const pnsdRowColumns = (rows, aggregated) => {
  const has = (f) => rows.some((r) => r[f] != null);
  return [
    { field: "series", headerName: "Series", flex: 1.5, filter: true },
    { field: "from_time", headerName: "From", flex: 1, filter: true },
    { field: "to_time", headerName: "To", flex: 1, filter: true },
    { field: "lower_range", headerName: "Lower (nm)", flex: 0.6, filter: true },
    { field: "upper_range", headerName: "Upper (nm)", flex: 0.6, filter: true },
    { field: "value", headerName: "Value", flex: 0.7, filter: true },
    { field: "unit", headerName: "Unit", flex: 0.7, filter: true },
    ...(aggregated ? [{ field: "n", headerName: "Scans", flex: 0.5, filter: true }] : [
      { field: "validity", headerName: "Validity", flex: 0.5, filter: true },
      { field: "verification", headerName: "Verification", flex: 0.5, filter: true }
    ]),
    ...(has("temperature") ? [{ field: "temperature", headerName: "Temperature", flex: 0.6, filter: true }] : []),
    ...(has("relative_humidity") ? [{ field: "relative_humidity", headerName: "RH", flex: 0.5, filter: true }] : []),
    ...(has("pressure") ? [{ field: "pressure", headerName: "Pressure", flex: 0.6, filter: true }] : [])
  ];
};

/**
 * Pivot view: one row per sampling point and time step, one column per size bin
 * (the union of the points' bins), as instruments usually write a scan. In raw
 * data an invalid bin is left empty, and `invalid` counts them for the row tint.
 */
export const pnsdPivot = (results) => {
  const all = results.flatMap((res) => res.rows);
  const edges = edgesOf(all);
  const lowers = [...edges.keys()].sort((a, b) => a - b);
  const key = (lo) => `b_${String(lo).replace(/[^0-9a-zA-Z]/g, "_")}`;
  const columns = [
    { field: "series", headerName: "Series", minWidth: 220, filter: true, pinned: "left" },
    { field: "from_time", headerName: "From", minWidth: 175, filter: true, pinned: "left" },
    { field: "to_time", headerName: "To", minWidth: 175, filter: true },
    ...lowers.map((lo) => ({
      field: key(lo),
      headerName: `${binNumber(lo)}–${binNumber(edges.get(lo)[1])} nm`,
      minWidth: 95,
      filter: false
    }))
  ];
  const rows = [];
  for (const res of results) {
    const byTime = new Map();
    for (const r of res.rows) {
      let row = byTime.get(r.from_time);
      if (!row) {
        row = { series: res.label || res.id, sampling_point_id: res.id, from_time: r.from_time, to_time: r.to_time, invalid: 0 };
        byTime.set(r.from_time, row);
        rows.push(row);
      }
      if (r.validity != null && r.validity < 1) row.invalid++;
      else row[key(r.lower_range)] = round3(r.value);
    }
  }
  return { columns, rows };
};
