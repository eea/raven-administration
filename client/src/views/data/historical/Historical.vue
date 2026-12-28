<script setup>
import { ref, shallowRef, computed, onBeforeUnmount, onMounted, watch } from "vue";
import { useRoute } from "vue-router";
import Service from "./service";

import Chart from "chart.js/auto";
import "chartjs-adapter-luxon";
import zoomPlugin from "chartjs-plugin-zoom";
import Plot, { palette, hexToRgba } from "./plot";

import { format, isAfter, isBefore, startOfWeek } from "date-fns";
import { groupBy, downloadCsv } from "../../../helpers/utils";
import { datetimeCellRenderer, granularityFromHistoricalRow } from "../../../helpers/datetimeHighlight";
import Eventy from "../../../helpers/eventy";
import useHistoricalExtension from "../../../composables/useHistoricalExtension";
import WindRose from "./WindRose.vue";
import PnsdHeatmap from "./PnsdHeatmap.vue";
import { listSeries, isDirection } from "./windrose";
import { pnsdRows, pnsdRowColumns, pnsdPivot } from "./pnsd";
import IconModify from "~icons/material-symbols/tune";
import IconReplot from "~icons/material-symbols/bar-chart";
import IconList from "~icons/material-symbols/table-rows-narrow";
import IconPivot from "~icons/material-symbols/pivot-table-chart";

import CommonLayout from "../../../components/CommonLayout.vue";
import ToolBar from "../../../components/ToolBar.vue";
import Container from "../../../components/Container.vue";
import DatetimePicker from "../../../components/DatetimePicker.vue";
import DateRangePresets from "../../../components/DateRangePresets.vue";
import DataTable from "../../../components/DataTable.vue";
import FavoritesPicker from "../../../components/favorites/FavoritesPicker.vue";

Chart.register(zoomPlugin);

const timeseries = ref([]);
const timeseriesGridApi = ref();

const fromtime = ref(startOfWeek(new Date(), { weekStartsOn: 1 }));
const totime = ref(new Date());
const selectedIds = ref([]);
const meantype = ref("0");
const activeMeantype = ref("0");
const coverage = ref(75);
const plotType = ref("line");
const beginAtZero = ref(false);
const collapsed = ref(false);

const meantypeLabel = computed(() => {
  const labels = { 1000: "Raw", 0: "Original", 1: "Hour", 2: "Day", 5: "Moving 24 hour", 3: "Moving eight hour", 6: "Moving eight hour max", 7: "Month", 4: "Year", 8: "Winter year", 11: "Winter season", 12: "Summer year", 9: "AOT40 Vegetation", 10: "AOT40 forest protection", 999: "Period" };
  return labels[meantype.value] || meantype.value;
});

const showPlot = ref(false);
const legendItems = ref([]);
const hoveredLegendIndex = ref(-1);

const route = useRoute();
const gridData = shallowRef([]); // up to hundreds of thousands of rows; always replaced whole

// Series contributed by plugins (e.g. external data sources), plotted alongside our own.
const { pickers: extensionPickers, selections: extensionSelections, selectedCount: extensionCount, fetchSeries: fetchExtensionSeries } = useHistoricalExtension();
const nothingSelected = computed(() => selectedIds.value.length === 0 && extensionCount.value === 0);

// Wind / pollution rose, offered when a wind direction series is among the plotted ones.
const showWindRose = ref(false);
const hasWindDirection = computed(() => listSeries(gridData.value).some(isDirection));

// Particle number size distribution (pollutant 6004) has one value per size bin per
// scan, stored apart from the ordinary series (observations_pnsd), so it is not a line:
// each selected PNSD series gets its own heatmap (PnsdHeatmap.vue) instead.
const PNSD_POLLUTANT_ID = 6004;
const pnsdIdSet = computed(() => new Set(timeseries.value.filter((t) => t.pollutant_id === PNSD_POLLUTANT_ID).map((t) => String(t.sampling_point_id))));
const isPnsd = (id) => pnsdIdSet.value.has(String(id));
const plottedPnsd = ref([]); // [{ id, label }], fixed at Plot time
const pnsdQuery = ref({ from: "", to: "", aggregate: "raw" });
const pnsdReload = ref(0);
// The heatmap averages per bin over whole periods; moving means and AOT40 are not
// meaningful for a spectrum, so those fall back to Day.
const PNSD_AGGREGATE = { 1000: "raw", 0: "raw", 1: "hour", 2: "day", 7: "month", 4: "month", 8: "month", 11: "month", 12: "month", 999: "month" };
const pnsdAggregate = (m) => PNSD_AGGREGATE[m] ?? "day";

// What each heatmap loaded, keyed by sampling point, for the PNSD table and Download.
const pnsdResults = ref({});
const onPnsdLoaded = (res) => {
  if (!plottedPnsd.value.some((p) => p.id === res.id)) return;
  const label = plottedPnsd.value.find((p) => p.id === res.id)?.label;
  pnsdResults.value = { ...pnsdResults.value, [res.id]: { ...res, label } };
};
// In plot order, so the table lists the points as the heatmaps do.
const pnsdLoaded = computed(() => plottedPnsd.value.map((p) => pnsdResults.value[p.id]).filter(Boolean));
const pnsdAggregated = computed(() => pnsdQuery.value.aggregate !== "raw");
const pnsdTableRows = computed(() => pnsdRows(pnsdLoaded.value));
const pnsdTableColumns = computed(() => pnsdRowColumns(pnsdTableRows.value, pnsdAggregated.value));
const pnsdPivotTable = computed(() => pnsdPivot(pnsdLoaded.value));
const pnsdRowStyle = (params) =>
  params.data && ((params.data.validity != null && params.data.validity < 1) || params.data.invalid > 0)
    ? { background: "rgba(191, 97, 106, 0.1)" }
    : {};
const hasLineSeries = ref(true);

var chart;

onMounted(async () => {
  timeseries.value = await Service.timeseries();

  if (route.query.ids) selectedIds.value = route.query.ids.split(";");
  if (route.query.from) fromtime.value = new Date(route.query.from);
  if (route.query.to) totime.value = new Date(route.query.to);
  if (route.query.ids || route.query.from || route.query.to) plotData();
});

onBeforeUnmount(() => {
  chart?.destroy();
  chart = null;
});

// Watch for chart display option changes and update chart without refetching data
watch([beginAtZero, plotType], () => {
  if (chart && gridData.value.length > 0) {
    updateChart();
  }
});

const updateChart = () => {
  if (!chart || !gridData.value.length) return;

  const xMin = chart.scales.x?.min;
  const xMax = chart.scales.x?.max;

  chart.destroy();

  var axes = getAxes(gridData.value);
  let config = Plot.config(axes, beginAtZero.value, plotType.value);
  chart = new Chart("chart", config);

  chart.data = formatValues(gridData.value, axes);
  chart.update();

  if (xMin !== undefined && xMax !== undefined) {
    chart.zoomScale("x", { min: xMin, max: xMax }, "none");
  }
};

const plotting = ref(false);
const plotData = async () => {
  // One at a time: two would draw on the same canvas.
  if (plotting.value) return;
  plotting.value = true;
  try {
    await plot();
  } finally {
    plotting.value = false;
  }
};

const plot = async () => {
  showPlot.value = true;
  Eventy.showMessage("Plotting data. Please wait", "loading");
  if (chart) {
    chart.destroy();
    chart = null;
  }

  gridData.value = [];

  const query = {
    from_dt: format(fromtime.value, "yyyy-MM-dd HH:00"),
    to_dt: format(totime.value, "yyyy-MM-dd HH:00"),
    meantype: meantype.value,
    coverage: coverage.value
  };

  // The period first: setting plottedPnsd mounts the heatmaps, which fetch at once.
  pnsdQuery.value = { from: query.from_dt, to: query.to_dt, aggregate: pnsdAggregate(meantype.value) };
  pnsdReload.value++;
  pnsdResults.value = {};
  const lineIds = selectedIds.value.filter((id) => !isPnsd(id));
  plottedPnsd.value = selectedIds.value.filter(isPnsd).map((id) => {
    const t = timeseries.value.find((s) => String(s.sampling_point_id) === String(id));
    return { id: String(id), label: t ? [t.station, t.pollutant, t.timestep].filter(Boolean).join(" - ") : String(id) };
  });

  // The core endpoint requires at least one sampling point, so skip it when only
  // plugin series are selected.
  const [coreRows, extension] = await Promise.all([
    lineIds.length > 0 ? Service.get({ sampling_point_ids: lineIds, ...query }) : [],
    fetchExtensionSeries(query)
  ]);
  gridData.value = [...coreRows, ...extension.rows];

  activeMeantype.value = meantype.value;
  collapsed.value = true;

  hasLineSeries.value = lineIds.length > 0 || extensionCount.value > 0;

  if (hasLineSeries.value) {
    var axes = getAxes(gridData.value);
    let config = Plot.config(axes, beginAtZero.value, plotType.value);
    chart = new Chart("chart", config);

    chart.data = formatValues(gridData.value, axes);
    chart.update();
  } else {
    legendItems.value = [];
  }

  if (extension.errors.length > 0) Eventy.showHideMessage(extension.errors.join(" | "), "error", 8000);
  else Eventy.hideMessage();
};

const onDownload = async () => {
  const hasLines = filteredGridData.value.length > 0;
  const hasPnsd = pnsdTableRows.value.length > 0;
  if (!hasLines && !hasPnsd) {
    Eventy.showHideMessage("Nothing to download: plot some data first.", "warning", 4000);
    return;
  }
  if (hasLines) {
    if (pivotView.value) downloadCsv(pivotData.value, pivotColumns.value, "historical_data_pivot");
    else downloadCsv(filteredGridData.value, gridDataColumns.value.filter((c) => c.field !== "_color"), "historical_data");
  }
  // PNSD is a different shape (one value per size bin), so it gets its own file, in
  // the shape the table shows.
  if (hasPnsd) {
    if (pnsdPivotView.value) downloadCsv(pnsdPivotTable.value.rows, pnsdPivotTable.value.columns, "historical_pnsd_pivot");
    else downloadCsv(pnsdTableRows.value, pnsdTableColumns.value, "historical_pnsd");
    if (pnsdLoaded.value.some((r) => r.truncated)) {
      Eventy.showHideMessage("The PNSD file holds only the first 200 000 bin values per series. Choose a shorter period, or Hour, Day or Month.", "warning", 10000);
    }
  }
};
const onPresetSelect = ({ from, to }) => {
  fromtime.value = from;
  totime.value = to;
};

const formatValues = (meanvalues, axes) => {
  var grouped_values = groupBy(meanvalues, (p) => p.sampling_point_id);

  // Build shared sorted timeline across all series
  const allTimestamps = [...new Set(meanvalues.map((o) => o.datetime))].sort();

  const series = [];
  legendItems.value = [];
  grouped_values.forEach((p, i) => {
    const color = palette[i % palette.length];
    const values = p[1];
    values.forEach((row) => (row._color = color));
    const byDatetime = new Map(values.map((o) => [o.datetime, o]));
    // Align to shared timeline so mode:"index" works across different-length series
    const data = allTimestamps.map((ts) => {
      const o = byDatetime.get(ts);
      return { x: ts.replace(" ", "T"), y: o ? o.value : null };
    });
    var axis = axes.find((a) => a == values[0].unit);
    const first = values[0];
    const equipmentPart = [first.equipment, first.equipment_identifier].filter(Boolean).join(" / ");
    const label = [first.station, first.component, first.unit, equipmentPart].filter(Boolean).join(" - ");
    legendItems.value.push({ color, label, hidden: false, sampling_point_id: p[0] });
    let serie = Plot.dataset(label, data, color, plotType.value, axis);
    series.push(serie);
  });
  return { datasets: series };
};

const getAxes = (meanvalues) => {
  return groupBy(meanvalues, (p) => p.unit).map((p) => p[0]);
};

const onResetZoom = () => {
  if (chart) chart.resetZoom();
};

const filteredGridData = computed(() => {
  const hiddenIds = new Set(legendItems.value.filter((l) => l.hidden).map((l) => l.sampling_point_id));
  if (hiddenIds.size === 0) return gridData.value;
  return gridData.value.filter((row) => !hiddenIds.has(row.sampling_point_id));
});

const toggleSeries = (i) => {
  if (!chart) return;
  const visible = chart.isDatasetVisible(i);
  chart.setDatasetVisibility(i, !visible);
  chart.update();
  legendItems.value[i].hidden = visible;
};

const onLegendHover = (i) => {
  if (!chart || legendItems.value[i].hidden) return;
  hoveredLegendIndex.value = i;
  chart.data.datasets.forEach((dataset, idx) => {
    const color = legendItems.value[idx].color;
    const faded = hexToRgba(color, 0.2);
    const isBar = dataset.type === "bar";
    if (idx === i) {
      dataset.borderColor = color;
      dataset.backgroundColor = color;
      dataset.pointBackgroundColor = color;
      dataset.pointBorderColor = color;
      dataset.borderWidth = 3;
      dataset.pointRadius = 1;
      dataset.pointHoverRadius = 3;
    } else {
      dataset.borderColor = faded;
      dataset.backgroundColor = faded;
      dataset.pointBackgroundColor = faded;
      dataset.pointBorderColor = faded;
      dataset.borderWidth = 1;
      dataset.pointRadius = 0;
      dataset.pointHoverRadius = 0;
    }
  });
  chart.update();
};

const onLegendLeave = () => {
  if (!chart) return;
  hoveredLegendIndex.value = -1;
  chart.data.datasets.forEach((dataset, idx) => {
    const color = legendItems.value[idx].color;
    dataset.borderColor = color;
    dataset.backgroundColor = color;
    dataset.pointBackgroundColor = color;
    dataset.pointBorderColor = color;
    dataset.borderWidth = 2;
    dataset.pointRadius = 1;
    dataset.pointHoverRadius = 3;
  });
  chart.update();
};

const cmp_timeseries = computed(() => {
  return timeseries.value.filter((t) => {
    if (!t.fromtime && !t.totime) return true;
    return isAfter(new Date(t.totime), fromtime.value) && isBefore(new Date(t.fromtime), totime.value);
  });
});

const timeseriesColumns = [
  { field: "station", headerName: "Station", flex: 1, filter: true },
  { field: "pollutant", headerName: "Pollutant", flex: 1, filter: true },
  { field: "timestep", headerName: "Timestep", flex: 1, filter: true },
  { field: "unit", headerName: "Unit", flex: 1, filter: true },
  { field: "equipment", headerName: "Equipment", flex: 1, filter: true },
  { field: "equipment_identifier", headerName: "Eq. Identifier", flex: 1, filter: true }
];

const gridDataColumns = computed(() => {
  const isRawOrOriginal = activeMeantype.value === "1000" || activeMeantype.value === "0";
  const colorCol = { field: "_color", headerName: "", width: 32, minWidth: 32, maxWidth: 32, flex: 0, sortable: false, filter: false, cellRenderer: (params) => params.value ? `<div style="width:8px;height:8px;border-radius:50%;background:${params.value};margin:auto;margin-top:8px"></div>` : "" };
  const validCol = { field: "valid", headerName: "Valid", flex: 0.5, cellRenderer: (params) => (params.value ? "✓" : "✗"), cellStyle: (params) => ({ color: params.value ? "#a3be8c" : "#bf616a", fontWeight: "bold", textAlign: "center" }) };

  if (isRawOrOriginal) {
    return [
      colorCol,
      { field: "datetime_begin", headerName: "From", flex: 1, filter: true, sort: "desc", cellRenderer: datetimeCellRenderer(granularityFromHistoricalRow) },
      { field: "datetime", headerName: "To", flex: 1, filter: true, cellRenderer: datetimeCellRenderer(granularityFromHistoricalRow) },
      { field: "actual_value", headerName: "Value", flex: 0.5, filter: true },
      { field: "component", headerName: "Pollutant", flex: 0.5, filter: true },
      { field: "unit", headerName: "Unit", flex: 0.5, filter: true },
      validCol,
      { field: "network", headerName: "Network", flex: 1, filter: true },
      { field: "station", headerName: "Station", flex: 1, filter: true },
      { field: "equipment", headerName: "Equipment", flex: 1, filter: true },
      { field: "equipment_identifier", headerName: "Eq. Identifier", flex: 1, filter: true }
    ];
  } else {
    return [
      colorCol,
      { field: "datetime", headerName: "Datetime", flex: 1, filter: true, sort: "desc", cellRenderer: datetimeCellRenderer(granularityFromHistoricalRow) },
      { field: "actual_value", headerName: "Value", flex: 0.5, filter: true },
      { field: "component", headerName: "Pollutant", flex: 0.5, filter: true },
      { field: "unit", headerName: "Unit", flex: 0.5, filter: true },
      { field: "coverage", headerName: "Coverage", flex: 0.5, filter: true },
      validCol,
      { field: "network", headerName: "Network", flex: 1, filter: true },
      { field: "station", headerName: "Station", flex: 1, filter: true },
      { field: "equipment", headerName: "Equipment", flex: 1, filter: true },
      { field: "equipment_identifier", headerName: "Eq. Identifier", flex: 1, filter: true }
    ];
  }
});

const getRowStyle = (params) => {
  if (!params.data) return {};
  return params.data.valid === false ? { background: "rgba(191, 97, 106, 0.1)" } : {};
};

const onTimeseriesGridReady = (api) => {
  timeseriesGridApi.value = api;
};

const onTimeseriesFirstDataRendered = (api) => {
  if (selectedIds.value.length > 0) {
    api.forEachNode((node) => {
      if (selectedIds.value.includes(node.data.sampling_point_id)) {
        node.setSelected(true);
      }
    });
  }
};

const onTimeseriesSelectionChanged = (rows) => {
  selectedIds.value = rows.map((r) => r.sampling_point_id);
};

// Apply a favorite: replace the grid selection with the favorite's series.
// String-normalize ids — favorites store numbers, route query ids are strings.
const applyFavorite = (favorite) => {
  const ids = new Set((favorite.config?.seriesIds || []).map(String));
  timeseriesGridApi.value?.forEachNode((node) => node.setSelected(ids.has(String(node.data.sampling_point_id))));
};

const pivotView = ref(false);
// PNSD has its own toggle: its pivot (bins as columns) is a different thing.
const pnsdPivotView = ref(false);

const pivotColumns = computed(() => {
  if (!filteredGridData.value.length) return [];
  const isRawOrOriginal = activeMeantype.value === "1000" || activeMeantype.value === "0";
  const uniqueSps = [...new Map(filteredGridData.value.map((r) => [r.sampling_point_id, r])).values()];
  const cols = [];
  if (isRawOrOriginal) {
    cols.push({ field: "datetime_begin", headerName: "From", flex: 1, filter: true });
  }
  cols.push({ field: "datetime", headerName: isRawOrOriginal ? "To" : "Datetime", flex: 1, filter: true, sort: "desc" });
  uniqueSps.forEach((sp) => {
    const equipmentPart = [sp.equipment, sp.equipment_identifier].filter(Boolean).join(" / ");
    const label = [sp.station, sp.component, sp.unit, equipmentPart].filter(Boolean).join(" / ");
    cols.push({ field: `sp_${sp.sampling_point_id}`, headerName: label, flex: 1, filter: true });
  });
  return cols;
});

const pivotData = computed(() => {
  if (!filteredGridData.value.length) return [];
  const byDatetime = new Map();
  filteredGridData.value.forEach((row) => {
    const key = row.datetime;
    if (!byDatetime.has(key)) {
      byDatetime.set(key, { datetime: row.datetime, datetime_begin: row.datetime_begin });
    }
    byDatetime.get(key)[`sp_${row.sampling_point_id}`] = row.actual_value;
  });
  return [...byDatetime.values()].sort((a, b) => b.datetime.localeCompare(a.datetime));
});
</script>

<template>
  <CommonLayout class="flex flex-col gap-4">
    <ToolBar title="Historical data" :show-add="false" :show-filter="false" @download-click="onDownload" />

    <Transition name="collapse">
      <Container v-show="!collapsed">
        <div class="flex gap-2">
        <div>
          <label for="historical-historical-from" class="block font-bold">From</label>
          <DatetimePicker id="historical-historical-from" v-model="fromtime" />
        </div>
        <div>
          <label for="historical-historical-to" class="block font-bold">To</label>
          <DatetimePicker id="historical-historical-to" v-model="totime" />
        </div>
        <div>
          <br />
          <DateRangePresets @select="onPresetSelect" />
        </div>
      </div>

      <div class="flex gap-6 bg-white border border-nord4 rounded p-2 self-start">
        <div class="flex gap-2">
          <label for="historical-historical-aggregation" class="block font-bold self-center">Aggregation</label>
          <select id="historical-historical-aggregation" class="select self-center" v-model="meantype">
            <option value="1000">Raw</option>
            <option value="0">Original</option>
            <option value="1">Hour</option>
            <option value="2">Day</option>
            <option value="5">Moving 24 hour</option>
            <option value="3">Moving eigth hour</option>
            <option value="6">Moving eigth hour max</option>
            <option value="7">Month</option>
            <option value="4">Year</option>
            <option value="8">Winter year</option>
            <option value="11">Winter season</option>
            <option value="12">Summer year</option>
            <option value="9">AOT40 Vegetion</option>
            <option value="10">AOT40 forest protection</option>
            <option value="999">Period</option>
          </select>
        </div>
        <div class="flex gap-2">
          <div class="font-bold mb-1 self-center">
            Coverage
            <span class="inline-block w-8 text-right">{{ coverage }}</span>
            %:
          </div>
          <input aria-label="Coverage in percent" type="range" min="0" max="100" step="1" v-model="coverage" class="self-center" :disabled="meantype === '1000' || meantype === '0'" :class="{ 'opacity-40': meantype === '1000' || meantype === '0' }" />
        </div>
      </div>

      <div class="h-64">
        <div class="font-bold flex items-center gap-2">
          Sampling Points
          <FavoritesPicker title="Select favorite series" @select="applyFavorite" />
        </div>
        <DataTable :font-size="12" :columns="timeseriesColumns" :data="cmp_timeseries" selection-mode="multiRow" :get-row-id="(params) => params.data.sampling_point_id" @grid-ready="onTimeseriesGridReady" @first-data-rendered="onTimeseriesFirstDataRendered" @selection-changed="onTimeseriesSelectionChanged" />
      </div>

      <!-- The picker sets its own height; it may also draw its own title row (pickerHasTitle). -->
      <div v-for="ext in extensionPickers" :key="ext.id" class="mt-6" :class="{ 'h-64': !ext.pickerHasTitle }">
        <div v-if="!ext.pickerHasTitle" class="font-bold">{{ ext.title || ext.id }}</div>
        <component :is="ext.picker" v-model="extensionSelections[ext.id]" :from="fromtime" :to="totime" :sampling-point-ids="selectedIds" />
      </div>

      <div class="mt-6">
        <button class="button" @click="plotData" :disabled="nothingSelected || plotting">Plot data</button>
      </div>
      </Container>
    </Transition>

    <Transition name="collapse">
      <Container v-show="collapsed">
      <div class="flex flex-row items-center justify-between gap-4">
        <div class="flex items-center gap-3 text-sm text-nord3">
          <span class="text-nord10 font-semibold">{{ format(fromtime, "yyyy-MM-dd HH:mm") }}</span>
          <span class="text-nord4">→</span>
          <span class="text-nord10 font-semibold">{{ format(totime, "yyyy-MM-dd HH:mm") }}</span>
          <span class="text-nord4">|</span>
          <span class="font-semibold text-nord2">{{ meantypeLabel }}</span>
          <template v-if="meantypeLabel !== 'Raw' && meantypeLabel !== 'Original'">
            <span class="text-nord4">|</span>
            <span>
              Coverage
              <span class="font-semibold">{{ coverage }}%</span>
            </span>
          </template>
          <span class="text-nord4">|</span>
          <span>
            <span class="font-semibold">{{ selectedIds.length }}</span>
            sampling point{{ selectedIds.length !== 1 ? "s" : "" }}
          </span>
          <template v-if="extensionCount > 0">
            <span class="text-nord4">|</span>
            <span>
              <span class="font-semibold">{{ extensionCount }}</span>
              external series
            </span>
          </template>
        </div>
        <div class="flex gap-2">
          <button class="button flex items-center gap-1.5" @click="collapsed = false">
            <IconModify class="text-base" />
            Modify
          </button>
          <button class="button flex items-center gap-1.5" @click="plotData" :disabled="nothingSelected || plotting">
            <IconReplot class="text-base" />
            Re-plot
          </button>
        </div>
      </div>
    </Container>
    </Transition>

    <Container v-show="showPlot && hasLineSeries" class="mt-4 p-4! w-full h-96">
      <div class="flex justify-between mb-2 gap-4">
        <div class="flex flex-wrap items-center gap-x-4 gap-y-1">
          <button v-for="(item, i) in legendItems" :key="item.label" type="button" :aria-pressed="!item.hidden" class="flex items-center gap-1.5 cursor-pointer select-none" :style="{ opacity: item.hidden ? 0.35 : (hoveredLegendIndex === -1 || hoveredLegendIndex === i ? 1 : 0.35) }" @click="toggleSeries(i)" @mouseenter="onLegendHover(i)" @mouseleave="onLegendLeave">
            <div :style="{ width: '8px', height: '8px', borderRadius: '50%', background: item.color, flexShrink: 0 }"></div>
            <span class="text-xs text-nord3">{{ item.label }}</span>
          </button>
        </div>
        <div class="flex items-center gap-6 shrink-0">
          <div v-if="hasWindDirection" class="flex gap-2">
            <label for="historical-windrose" class="self-center cursor-pointer font-bold">Wind rose:</label>
            <input id="historical-windrose" type="checkbox" class="self-center" v-model="showWindRose" />
          </div>
          <div class="flex gap-2">
            <label for="historical-zero" class="self-center cursor-pointer font-bold">Start Y-axis at zero:</label>
            <input id="historical-zero" type="checkbox" class="self-center" v-model="beginAtZero" />
          </div>
          <div class="flex gap-2">
            <label for="historical-bar" class="self-center cursor-pointer font-bold">Bar chart:</label>
            <input id="historical-bar" type="checkbox" class="self-center" :checked="plotType === 'bar'" @change="plotType = plotType === 'bar' ? 'line' : 'bar'" />
          </div>
        </div>
      </div>
      <div class="h-full w-full py-4">
        <canvas id="chart" @dblclick="onResetZoom" style="cursor: crosshair"></canvas>
      </div>
    </Container>

    <Container v-for="p in showPlot ? plottedPnsd : []" :key="p.id" class="mt-4 p-4!">
      <PnsdHeatmap :sampling-point-id="p.id" :label="p.label" :from="pnsdQuery.from" :to="pnsdQuery.to" :aggregate="pnsdQuery.aggregate" :reload="pnsdReload" @loaded="onPnsdLoaded" />
    </Container>

    <Container v-if="showPlot && showWindRose && hasWindDirection" class="mt-4 p-4!">
      <WindRose :rows="gridData" :meantype="activeMeantype" />
    </Container>

    <!-- Straight on the page background (no card) to save margins; tall enough for ~10 rows. -->
    <div v-show="showPlot && (hasLineSeries || pnsdTableRows.length > 0)" class="flex-1 mt-4 flex flex-col min-h-[440px]">
      <div v-if="hasLineSeries" class="flex justify-end mb-2">
        <button type="button" class="flex items-center gap-1.5 cursor-pointer select-none text-sm font-bold" @click="pivotView = !pivotView" :title="pivotView ? 'Switch to row view' : 'Switch to pivot view'">
          <component :is="pivotView ? IconList : IconPivot" class="text-base text-nord10" />
          {{ pivotView ? "Row view" : "Pivot view" }}
        </button>
      </div>
      <div v-if="hasLineSeries" class="flex-1 min-h-[400px]">
        <DataTable v-if="!pivotView" :columns="gridDataColumns" :data="filteredGridData" :get-row-style="getRowStyle"></DataTable>
        <DataTable v-else :columns="pivotColumns" :data="pivotData"></DataTable>
      </div>
      <template v-if="pnsdTableRows.length > 0">
        <div class="flex items-center justify-between gap-4 mb-2" :class="hasLineSeries ? 'mt-4' : ''">
          <div class="text-sm font-bold">
            PNSD
            <span class="font-normal text-nord3">
              — {{ pnsdPivotView ? "one row per scan, one column per size bin" : "one row per size bin" }}{{ pnsdAggregated ? `, ${pnsdQuery.aggregate}ly mean of valid scans` : "" }}
            </span>
          </div>
          <button type="button" class="flex items-center gap-1.5 cursor-pointer select-none text-sm font-bold" @click="pnsdPivotView = !pnsdPivotView" :title="pnsdPivotView ? 'Switch to row view' : 'Switch to pivot view'">
            <component :is="pnsdPivotView ? IconList : IconPivot" class="text-base text-nord10" />
            {{ pnsdPivotView ? "Row view" : "Pivot view" }}
          </button>
        </div>
        <div class="flex-1 min-h-[400px]">
          <DataTable v-if="!pnsdPivotView" :key="'pnsd-rows'" :columns="pnsdTableColumns" :data="pnsdTableRows" :get-row-style="pnsdRowStyle"></DataTable>
          <DataTable v-else :key="'pnsd-pivot'" :columns="pnsdPivotTable.columns" :data="pnsdPivotTable.rows" :get-row-style="pnsdRowStyle"></DataTable>
        </div>
      </template>
    </div>
  </CommonLayout>
</template>

<style>
.collapse-enter-active,
.collapse-leave-active {
  transition: max-height 0.3s ease, opacity 0.3s ease;
  overflow: hidden;
}
.collapse-enter-from,
.collapse-leave-to {
  max-height: 0;
  opacity: 0;
}
.collapse-enter-to,
.collapse-leave-from {
  max-height: 1400px;
  opacity: 1;
}
</style>
