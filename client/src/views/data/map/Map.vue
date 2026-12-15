<script setup>
import { onMounted, onBeforeUnmount, nextTick, ref, watch, computed } from "vue";
import "leaflet/dist/leaflet.css";
import { LMap, LCircleMarker, LTooltip } from "@vue-leaflet/vue-leaflet";
import { addBasemap } from "../../../helpers/basemap";
import CommonLayout from "../../../components/CommonLayout.vue";
import ToolBar from "../../../components/ToolBar.vue";

import Service from "./service";
import Eventy from "../../../helpers/eventy";

const map = ref(null);
const stations = ref([]);
const legends = ref([]);
const aqi_type = ref(localStorage.getItem("aqi_type") || "eea");
const mapReady = ref(false);

const currentLegend = computed(() => legends.value[aqi_type.value] || []);
const hasMultipleLegends = computed(() => Object.keys(legends.value).length > 1);

let sizeObserver = null;
let fitPending = false;

const onMapReady = () => {
  const leafletMap = map.value?.leafletObject;
  if (!leafletMap) return;
  addBasemap(leafletMap);
  mapReady.value = true;
  // Leaflet only re-measures on window resize, so a map that was laid out late keeps
  // its first size. A fit that had to wait for a usable size is done here.
  sizeObserver = new ResizeObserver(() => {
    if (fitPending) fitStations();
  });
  sizeObserver.observe(leafletMap.getContainer());
  fitStations();
};

onBeforeUnmount(() => sizeObserver?.disconnect());

onMounted(async () => {
  legends.value = await Service.legend();
  if (Object.keys(legends.value).length === 1) aqi_type.value = "eea";
  await loadStations();
});

watch(aqi_type, (val) => {
  localStorage.setItem("aqi_type", val);
});

// 0/0 is a station nobody gave a position; out-of-range values are usually projected
// (UTM) coordinates. One of either would stretch the fit to the whole world.
const hasPosition = (s) => {
  const lat = Number(s.y);
  const lng = Number(s.x);
  return Number.isFinite(lat) && Number.isFinite(lng) && Math.abs(lat) <= 90 && Math.abs(lng) <= 180 && !(lat === 0 && lng === 0);
};

const loadStations = async () => {
  Eventy.showMessage("Loading stations. Please wait", "loading");
  // On failure Request replaces this message with the error, so it is only cleared here.
  const result = await Service.get(aqi_type.value);
  Eventy.hideMessage();
  stations.value = result.filter(hasPosition);
  await fitStations();
};

const fitStations = async () => {
  if (!mapReady.value || stations.value.length === 0) return;
  await nextTick();
  const leafletMap = map.value?.leafletObject;
  if (!leafletMap) return;

  leafletMap.invalidateSize({ animate: false });
  const size = leafletMap.getSize();
  fitPending = size.x === 0 || size.y === 0;
  if (fitPending) return;

  // Padding as large as the map makes Leaflet compute a NaN zoom and throw.
  const padding = [Math.min(100, size.x / 5), Math.min(100, size.y / 5)];
  leafletMap.fitBounds(
    stations.value.map((s) => [s.y, s.x]),
    { padding, maxZoom: 12, animate: false }
  );
};

const rectByAqi = (color, hideNoData) => {
  if (hideNoData && color === "#cccccc") return;

  const hex = color || "#cccccc";

  return {
    backgroundColor: hex + "BB",
    borderColor: hex,
    borderWidth: "1px",
    borderStyle: "solid"
  };
};
</script>

<template>
  <common-layout>
    <tool-bar title="Map" :show-add="false" :show-download="false" :show-filter="false" />
    <div class="border border-nord4 h-full w-full flex-1">
      <LMap ref="map" :zoom="2" :center="[0, 0]" :options="{ zoomControl: false, attributionControl: false }" class="relative" :use-global-leaflet="true" @ready="onMapReady">
        <LCircleMarker v-for="station in stations" :key="station.id" :name="station.name" :radius="6 + station.aqi" :lat-lng="[station.y, station.x]" :color="station.aqi_color" :fill-opacity="0.7" :weight="2">
          <l-tooltip :options="{ interactive: true, offset: [15, 0], className: 'map-tooltip' }">
            <div class="font-bold text-xl">{{ station.name }}</div>
            <div class="text-base">{{ station.network }}</div>
            <div v-if="station.area_classification" class="text-sm text-gray-500">
              {{ station.area_classification }}
            </div>
            <div class="w-full border-t border-gray-400 mt-2"></div>
            <table class="text-sm mt-2 w-full border-spacing-2">
              <tr v-for="timeserie in station.timeseries" :key="timeserie.id">
                <td>
                  <div class="w-4 h-4 rounded-full" :style="rectByAqi(timeserie.aqi_color, true)"></div>
                </td>
                <td class="font-bold pr-3 pl-1">{{ timeserie.pollutant }}</td>
                <td class="px-6">{{ timeserie.timestep }}</td>
                <td class="px-3">{{ timeserie.value }}</td>
                <td>{{ timeserie.unit }}</td>
                <td v-if="timeserie.station_classification" class="pl-3 text-gray-500">{{ timeserie.station_classification }}</td>
              </tr>
            </table>
          </l-tooltip>
        </LCircleMarker>

        <div v-if="hasMultipleLegends && currentLegend.length > 0" class="absolute left-5 bottom-20 z-888 flex gap-3 shadow border border-nord4 bg-white p-2 flex-col!">
          <div class="flex gap-3">
            <div class="flex items-center gap-1">
              <input v-model="aqi_type" type="radio" value="eea" id="aqi_eea" class="cursor-pointer accent-[#74992e]" @change="loadStations()" />
              <label for="aqi_eea" class="cursor-pointer">EEA AQI</label>
            </div>
            <div class="flex items-center gap-1">
              <input v-model="aqi_type" type="radio" value="local" id="aqi_local" class="cursor-pointer accent-[#74992e]" @change="loadStations()" />
              <label for="aqi_local" class="cursor-pointer">LOCAL AQI</label>
            </div>
          </div>
        </div>

        <div v-if="currentLegend.length > 0" class="absolute left-5 bottom-5 z-888 flex gap-3 shadow border border-nord4 bg-white p-2 flex-col!">
          <div class="flex gap-3">
            <div class="font-bold self-center">{{ currentLegend[0].description }}</div>
            <div v-for="item in currentLegend" :key="item.id" class="w-8 h-8 rounded-full flex items-center justify-center" :style="rectByAqi(item.color)" v-tooltip="item.description"></div>
            <div class="font-bold self-center">{{ currentLegend[currentLegend.length - 1].description }}</div>
          </div>
        </div>
      </LMap>
    </div>
  </common-layout>
</template>

<style>
/* @reference, not @import: importing tailwindcss here re-emitted the whole framework
   with its default theme the moment this page loaded, overriding the app theme. */
@reference "../../../assets/style.css";
.map-tooltip {
  @apply bg-gray-100 text-gray-600 flex flex-col gap-0 px-4;
}
</style>
