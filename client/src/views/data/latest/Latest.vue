<script setup>
import IconValidate from "~icons/material-symbols/fact-check";
import IconPlot from "~icons/material-symbols/bar-chart";
import IconScale from "~icons/uil/process";
import IconHeart from "~icons/mdi/heart";
import IconHeartOutline from "~icons/mdi/heart-outline";
import CircleHover from "../../../components/CircleHover.vue";
import { ref as vref } from "vue";

const PREF_KEY = "raven_default_view";
const isDefault = vref(localStorage.getItem(PREF_KEY) === "Latest" || !localStorage.getItem(PREF_KEY));
const toggleDefault = () => {
  const val = "Latest";
  localStorage.setItem(PREF_KEY, val);
  isDefault.value = true;
};

import { useRouter } from "vue-router";
import { ref, computed, onMounted, watch } from "vue";

import { format, sub, add } from "date-fns";
import Service from "./service";
import Auth from "../../../helpers/auth";
import { escapeHtml, filterList, downloadCsv } from "../../../helpers/utils";
import { highlightDatetime, granularityFromTimestep } from "../../../helpers/datetimeHighlight";

import CommonLayout from "../../../components/CommonLayout.vue";
import ToolBar from "../../../components/ToolBar.vue";
import DataTable from "../../../components/DataTable.vue";
import CmdK from "../../../components/CmdK.vue";
import FavoritesPicker from "../../../components/favorites/FavoritesPicker.vue";
import IconClose from "~icons/mdi/close";

const q = ref("");
const data = ref([]);
const selected = ref({});
const aqi_type = ref(localStorage.getItem("aqi_type") || "eea");
const showAqiToggle = ref(false);

const router = useRouter();

// The row menu offers only pages the user may open.
const claims = Auth.claims();

const columns = ref([]);

// Both dates are endDates in the station network's time zone, which the API sends as
// `timezone` (e.g. UTC+01); null when the network has none.
const endDateRenderer = (params) => {
  const html = highlightDatetime(params.value, granularityFromTimestep(params.data?.timestep));
  const tz = params.data?.timezone;
  return html && tz ? `${html} <span style="color:var(--color-nord3)">${escapeHtml(tz)}</span>` : html;
};

// status 1: nothing in the last 3 hours; 2: nothing in the last 6 months.
const LATE = { 1: "late", 2: "stopped" };
const latestDateRenderer = (params) => {
  const late = LATE[params.data?.status];
  return `${endDateRenderer(params)}${late ? ` <span class="font-semibold">(${late})</span>` : ""}`;
};

const createColumns = () => {
  columns.value = [
    { field: "station", headerName: "Station", flex: 1 },
    { field: "pollutant", headerName: "Pollutant/Meteo", flex: 1 },
    { field: "timestep", headerName: "Timestep", flex: 0.8 },
    { field: "from_time", headerName: "First endDate", headerTooltip: "End of the first observation period, in the station network's time zone", flex: 1, cellRenderer: endDateRenderer },
    {
      field: "to_time",
      headerName: "Latest endDate",
      headerTooltip: "End of the newest observation period, in the station network's time zone. Late: older than 3 hours. Stopped: older than 6 months.",
      flex: 1.2,
      minWidth: 270,
      cellRenderer: latestDateRenderer,
      cellStyle: (params) => {
        if (params.data.status == 1) return { color: "#b45309" };
        if (params.data.status == 2) return { color: "#be123c" };
        return null;
      }
    },
    {
      field: "aqi",
      headerName: "AQI",
      flex: 0.7,
      cellStyle: { display: "flex", alignItems: "center", justifyContent: "center" },
      cellRenderer: (params) => {
        const level = aqi_type.value === "eea" ? params.data.eea_aqi_level : params.data.local_aqi_level;
        if (!level || level <= 0) return "";

        const color = escapeHtml(aqi_type.value === "eea" ? params.data.eea_aqi_color : params.data.local_aqi_color);
        const desc = escapeHtml(aqi_type.value === "eea" ? params.data.eea_aqi_desc : params.data.local_aqi_desc);

        return `<div class="w-4 h-4 rounded-full" role="img" aria-label="${desc}" title="${desc}" style="background-color: ${color}BB; border: 1px solid ${color};"></div>`;
      }
    },
    { field: "value", headerName: "Value", flex: 1 },
    { field: "observationvalidity_id", headerName: "Validity", flex: 1 },
    { field: "observationverification_id", headerName: "Verification", flex: 1 },
    { field: "unit", headerName: "Unit", flex: 0.7 },
    { field: "id", headerName: "SPO", flex: 1 }
  ];
};

onMounted(async () => {
  createColumns();
  await loadData();
  // check if all data.local_aqi is null, if so, set aqi_type to eea
  if (data.value.every((row) => row.local_aqi_level === null)) {
    aqi_type.value = "eea";
    showAqiToggle.value = false;
  } else {
    showAqiToggle.value = true;
  }
});

watch(aqi_type, (val) => {
  localStorage.setItem("aqi_type", val);
  createColumns(); // Recreate columns to update AQI rendering
});

const loadData = async () => {
  const result = await Service.get();
  if (result) data.value = result;
};

// Optional favorite filter: only rows whose sampling point is in the favorite.
// String-normalize ids — favorites may store them as numbers.
const activeFavorite = ref(null);

const cmp_data = computed(() => {
  let list = data.value;
  if (activeFavorite.value) {
    const ids = new Set((activeFavorite.value.config?.seriesIds || []).map(String));
    list = list.filter((d) => ids.has(String(d.id)));
  }
  return filterList(q.value, list);
});

const getRowStyle = (params) => {
  const row = params.data;
  if (!row) return null;

  if (row.observationvalidity_id && row.observationvalidity_id !== 1) {
    return { backgroundColor: "#bf616a1a" }; // bg-nord11/10
  }

  return null;
};

const onContextMenuAction = ({ action, data }) => {
  if (data?.row) {
    selected.value = data.row;
  }

  if (action === "Historical" || action === "Validate" || action === "Scale") {
    onGoto(action);
  }
};

const onDownload = () => {
  downloadCsv(cmp_data.value, [...columns.value, { field: "timezone", headerName: "Time zone" }], "latest_data");
};

const onGoto = (name) => {
  const { id, to_time } = selected.value;
  var tt = format(add(new Date(to_time), { hours: 1 }), "yyy-MM-dd HH:00");
  var ft = format(sub(new Date(tt), { days: 14 }), "yyy-MM-dd HH:00");
  if (name == "Scale") router.push({ name: name, query: { id: id } });
  else router.push({ name: name, query: { ids: id, from: ft, to: tt } });
};
</script>

<template>
  <CommonLayout>
    <CmdK v-model="q" :result-count="cmp_data.length" />
    <ToolBar title="Latest data" :show-add="false" v-model:q="q" @download-click="onDownload">
      <CircleHover class="ml-1 self-center" @click="toggleDefault" :title="isDefault ? 'Opens here after login' : 'Open here after login'">
        <icon-heart v-if="isDefault" class="text-nord10 text-sm self-center" />
        <icon-heart-outline v-else class="text-nord3 text-sm self-center" />
      </CircleHover>
      <div class="self-center flex items-center gap-2 ml-6">
        <FavoritesPicker title="Filter by favorite" @select="activeFavorite = $event" />
        <button type="button" v-if="activeFavorite" class="flex items-center gap-1 px-2 py-0.5 rounded-full bg-nord6 border border-nord4 text-xs font-normal text-nord2 cursor-pointer hover:border-nord11 select-none" title="Clear favorite filter" @click="activeFavorite = null">
          <span class="truncate max-w-40">{{ activeFavorite.name }}</span>
          <icon-close class="text-nord3" />
        </button>
      </div>
      <div class="self-center flex gap-2 ml-10" v-if="showAqiToggle">
        <div class="flex items-center gap-1">
          <input v-model="aqi_type" type="radio" value="eea" id="aqi_eea" class="cursor-pointer accent-[#74992e]" />
          <label for="aqi_eea" class="cursor-pointer">EEA AQI</label>
        </div>
        <div class="flex items-center gap-1">
          <input v-model="aqi_type" type="radio" value="local" id="aqi_local" class="cursor-pointer accent-[#74992e]" />
          <label for="aqi_local" class="cursor-pointer">Local AQI</label>
        </div>
      </div>
    </ToolBar>

    <div class="flex-1 min-h-0">
      <DataTable :data="cmp_data" :columns="columns" :get-row-style="getRowStyle" :filter="true" :floating-filter="false" :show-copy-options="true" @context-menu-action="onContextMenuAction">
        <template #context-menu-items="{ handleAction, contextData }">
          <div class="px-2.5 pt-1 pb-1.5 text-[0.7rem] font-semibold uppercase tracking-[0.12em] text-muted">Actions</div>
          <div class="pl-2 pr-4 py-1.5 flex cursor-pointer hover:bg-nord6" @click="handleAction('Historical')">
            <icon-plot class="text-nord15 self-center" />
            <div class="self-center ml-1">Plot data</div>
          </div>
          <div class="pl-2 pr-4 py-1.5 flex cursor-pointer hover:bg-nord6" v-if="claims.qualitycontrol" @click="handleAction('Validate')">
            <icon-validate class="text-nord12 self-center" />
            <div class="self-center ml-1">Validate data</div>
          </div>
          <div v-if="claims.processing && !contextData?.row?.is_calculated" class="pl-2 pr-4 py-1.5 flex cursor-pointer hover:bg-nord6" @click="handleAction('Scale')">
            <icon-scale class="text-nord10 self-center" />
            <div class="self-center ml-1">Scale data</div>
          </div>
        </template>
      </DataTable>
    </div>
  </CommonLayout>
</template>
