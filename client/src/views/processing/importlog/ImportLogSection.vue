<script setup>
import { ref, computed, onMounted, onUnmounted, watch } from "vue";
import DataTable from "../../../components/DataTable.vue";
import ColumnPicker from "../../../components/ColumnPicker.vue";
import useColumnVisibility from "../../../composables/useColumnVisibility";
import Eventy from "../../../helpers/eventy";
import IconSearch from "~icons/tabler/search";
import Service from "./service";
import { STATUS, fmtTime, fmtDuration, fmtSize, fmtEndpoint } from "./format";

// The lower part of the Import page: every import, manual (uploaded in RAVEN) or
// API (scripts, logger pushes), with when it ran, how it ended and what it wrote.
// Rows are kept 90 days.

const data = ref([]);
const loading = ref(false);
const kind = ref("");
const includeLogger = ref(false);
const q = ref("");
let timer = null;
const rowId = (p) => String(p.data.id);

const num = (p) => (p.value == null ? "" : p.value.toLocaleString());
const spList = (p) => (p.data.sampling_points ?? []).join(", ");

// flex + minWidth rather than a fixed width: AG Grid lays flex columns out again on
// every resize, so they fill a wide window and scroll sideways in a narrow one,
// instead of keeping whatever width the grid had when it first rendered.
const ALL_COLUMNS = [
  {
    headerName: "Status",
    field: "status",
    width: 105,
    valueFormatter: (p) => STATUS[p.value]?.label ?? p.value,
    cellClass: (p) => ["font-bold", STATUS[p.value]?.cls ?? ""],
  },
  {
    headerName: "Type",
    defaultHidden: true,
    field: "kind",
    minWidth: 95,
    flex: 1,
    valueFormatter: (p) => (p.value === "manual" ? "Manual" : "API"),
  },
  {
    headerName: "What",
    defaultHidden: true,
    field: "endpoint",
    minWidth: 160,
    flex: 1,
    valueFormatter: (p) => fmtEndpoint(p.value),
  },
  {
    headerName: "File",
    field: "file_name",
    minWidth: 200,
    flex: 2,
    tooltipField: "file_name",
  },
  {
    headerName: "Size",
    defaultHidden: true,
    field: "file_size",
    minWidth: 90,
    flex: 1,
    valueFormatter: (p) => fmtSize(p.value),
  },
  {
    headerName: "User",
    defaultHidden: true,
    field: "username",
    minWidth: 120,
    flex: 1,
  },
  {
    headerName: "Started",
    field: "started_at",
    minWidth: 165,
    flex: 1,
    sort: "desc",
    valueGetter: (p) => p.data.started_at || p.data.queued_at,
    valueFormatter: (p) => fmtTime(p.value),
  },
  {
    headerName: "Finished",
    defaultHidden: true,
    field: "finished_at",
    minWidth: 165,
    flex: 1,
    valueFormatter: (p) => fmtTime(p.value),
  },
  {
    headerName: "Took",
    field: "duration_seconds",
    minWidth: 105,
    flex: 1,
    valueFormatter: (p) => fmtDuration(p.value),
  },
  {
    headerName: "Stage",
    defaultHidden: true,
    field: "stage",
    minWidth: 190,
    flex: 2,
    tooltipField: "stage",
  },
  {
    headerName: "Rows in file",
    field: "rows_in_file",
    minWidth: 115,
    flex: 1,
    type: "numericColumn",
    valueFormatter: num,
  },
  {
    headerName: "Inserted",
    field: "inserted",
    minWidth: 100,
    flex: 1,
    type: "numericColumn",
    valueFormatter: num,
  },
  {
    headerName: "Updated",
    defaultHidden: true,
    field: "updated",
    minWidth: 100,
    flex: 1,
    type: "numericColumn",
    valueFormatter: num,
  },
  {
    headerName: "Sampling points",
    field: "sampling_points",
    minWidth: 200,
    flex: 2,
    valueGetter: spList,
    tooltipValueGetter: spList,
  },
  {
    headerName: "Data from",
    defaultHidden: true,
    field: "data_from",
    minWidth: 140,
    flex: 1,
  },
  {
    headerName: "Data to",
    defaultHidden: true,
    field: "data_to",
    minWidth: 140,
    flex: 1,
  },
  {
    headerName: "Error",
    field: "error",
    minWidth: 300,
    flex: 4,
    tooltipField: "error",
    cellClass: "text-nord11",
  },
].map((c) => ({ filter: "agTextColumnFilter", ...c }));

// useColumnVisibility speaks the Manager's property format: prop / label / showInGrid.
const properties = ref(
  ALL_COLUMNS.map((c) => ({
    prop: c.field,
    label: c.headerName,
    showInGrid: !c.defaultHidden,
    defaultHidden: !!c.defaultHidden,
  })),
);
const { toggleableProps, hiddenCols, toggleCol } =
  useColumnVisibility(properties, "raven-cols-import-log");
// The Status column is how you read the table; it cannot be hidden.
const pickable = computed(() =>
  toggleableProps.value.filter((p) => p.prop !== "status"),
);
const columns = computed(() =>
  ALL_COLUMNS.filter((c) => !hiddenCols.value.has(c.field)).map(
    ({ defaultHidden, ...c }) => c,
  ),
);

const anyOpen = computed(() =>
  data.value.some((r) => r.status === "queued" || r.status === "running"),
);

const load = async (quiet = false) => {
  const opts = { kind: kind.value, includeLogger: includeLogger.value };
  if (quiet) {
    try {
      data.value = (await Service.listQuiet(opts)) ?? [];
    } catch {
      /* keep what is shown; the next tick tries again */
    }
    return;
  }
  loading.value = true;
  try {
    data.value = (await Service.list(opts)) ?? [];
  } finally {
    loading.value = false;
  }
};

// Refresh every 5 s while something is still queued or running.
watch(anyOpen, (open) => {
  clearInterval(timer);
  timer = open ? setInterval(() => load(true), 5000) : null;
});
watch([kind, includeLogger], () => load());

const onUpdated = () => load(true);
onMounted(() => {
  load();
  Eventy.listen("import-log-updated", onUpdated);
});
onUnmounted(() => {
  clearInterval(timer);
  Eventy.off("import-log-updated", onUpdated);
});

defineExpose({ reload: () => load(true) });
</script>

<template>
  <section class="flex flex-col flex-1 min-h-[24rem]">
    <div
      class="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 pb-2"
    >
      <div class="flex flex-wrap items-center gap-3 text-sm">
        <h2 class="font-display font-bold text-[1.1rem] text-nord0 mr-1">
          Import log
        </h2>
        <column-picker
          :properties="pickable"
          :hidden="hiddenCols"
          @toggle="toggleCol"
        />
        <label class="flex items-center gap-2">
          Type
          <select class="select w-32" v-model="kind">
            <option value="">All</option>
            <option value="manual">Manual</option>
            <option value="api">API</option>
          </select>
        </label>
        <label class="flex items-center gap-2">
          <input type="checkbox" v-model="includeLogger" />
          Include logger pushes
        </label>
        <button class="button" @click="load()">Refresh</button>
        <span class="text-nord3">
          Newest first, kept 90 days. Manual = uploaded in RAVEN; API = scripts
          and data loggers.
          <span v-if="anyOpen"
            >Updating every 5 seconds while an import runs.</span
          >
        </span>
      </div>
      <div class="relative flex w-full sm:w-auto">
        <IconSearch
          class="absolute left-2.5 top-1/2 -translate-y-1/2 text-[#667389] pointer-events-none"
        />
        <input
          v-model="q"
          aria-label="Filter the import log"
          placeholder="Type to filter"
          class="input w-full sm:w-64 pl-8!"
          type="search"
        />
      </div>
    </div>
    <div class="flex-1 min-h-0">
      <DataTable
        :data="data"
        :columns="columns"
        :loading="loading"
        :search-word="q"
        :quick-filter="q"
        :get-row-id="rowId"
        :filter="true"
        :enableCellTextSelection="true"
      />
    </div>
  </section>
</template>
