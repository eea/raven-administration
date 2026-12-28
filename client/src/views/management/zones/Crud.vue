<script setup>
import { computed, ref, watch, nextTick } from "vue";
import Popup from "../../../components/Popup.vue";
import { LMap, LGeoJson } from "@vue-leaflet/vue-leaflet";
import { addBasemap } from "../../../helpers/basemap";
import "leaflet/dist/leaflet.css";
import Eventy from "../../../helpers/eventy";
import Service from "./service";

const props = defineProps({
  // While the row is being saved: a second click would send it twice.
  saving: Boolean,
  show: Boolean,
  isEdit: Boolean,
  options: Object,
  selectedValue: {
    type: Object,
    default: null
  }
});

const emit = defineEmits(["close", "save"]);

const obj = ref({});
const mapRef = ref(null);
const geoJsonRef = ref(null);
const fileInput = ref(null);
// The EPSG of the file being uploaded, not of the zone: a stored geometry is always
// EPSG:4326. Issue #17: this used to survive between openings, so re-saving a zone
// first uploaded in 3035 transformed its (by then 4326) geometry a second time.
const sourceEpsg = ref(4326);
const rawUpload = ref(null); // the uploaded geometry, in sourceEpsg

const geoJsonData = computed(() => {
  if (obj.value.geojson) {
    try {
      return JSON.parse(obj.value.geojson);
    } catch (e) {
      return null;
    }
  }
  return null;
});

const geoJsonOptions = {
  style: {
    color: "#ff0000",
    fillColor: "#ff0000",
    weight: 1
  }
};

watch(
  () => props.show,
  () => {
    if (!props.selectedValue) {
      // A lookup's value lives under prop_id (zone_category_id); defaulting `prop`
      // left the Category select blank although it has a default.
      obj.value = props.options.properties.reduce(
        (a, v) => ({ ...a, [v.type === "lookup" ? v.prop_id : v.prop]: v.default }),
        {}
      );
    } else {
      obj.value = Object.assign({}, props.selectedValue);
    }

    sourceEpsg.value = 4326;
    rawUpload.value = null;
    triedSave.value = false;

    if (props.show) {
      // Wait for popup and map to be rendered
      setTimeout(() => {
        if (mapRef.value?.leafletObject) {
          mapRef.value.leafletObject.invalidateSize();
          fitBounds();
        }
      }, 100);
    }
  }
);

watch(geoJsonData, () => {
  if (props.show) {
    nextTick(() => {
      setTimeout(() => {
        if (mapRef.value?.leafletObject) {
          mapRef.value.leafletObject.invalidateSize();
          fitBounds();
        }
      }, 100);
    });
  }
});

const onMapReady = () => {
  if (mapRef.value?.leafletObject) {
    addBasemap(mapRef.value.leafletObject);
    mapRef.value.leafletObject.invalidateSize();
    fitBounds();
  }
};

const fitBounds = () => {
  if (mapRef.value && geoJsonRef.value && geoJsonData.value) {
    const leafletObject = geoJsonRef.value.leafletObject;
    if (leafletObject && leafletObject.getBounds) {
      mapRef.value.leafletObject.fitBounds(leafletObject.getBounds());
    }
  }
};

const handleFileUpload = async (event) => {
  const file = event.target.files[0];
  if (file) {
    try {
      const text = await file.text();
      const json = JSON.parse(text);
      
      let geometry;
      if (json.type === 'FeatureCollection' && json.features && json.features.length > 0) {
        geometry = json.features[0].geometry;
      } else if (json.type === 'Feature' && json.geometry) {
        geometry = json.geometry;
      } else if (json.type && json.coordinates) {
        geometry = json;
      } else {
        Eventy.showHideMessage("Invalid GeoJSON format. Must be a FeatureCollection, Feature, or Geometry.", "error", 6000);
        return;
      }
      
      // A GeoJSON file may name its CRS ("EPSG:3035", "urn:ogc:def:crs:EPSG::3035",
      // or CRS84 for longitude/latitude); use it rather than trusting the dropdown.
      const crs = String(json.crs?.properties?.name || "");
      const m = crs.match(/EPSG:+(\d+)$/i);
      if (m && [4326, 4258, 3035].includes(Number(m[1]))) sourceEpsg.value = Number(m[1]);
      else if (/CRS84$/i.test(crs)) sourceEpsg.value = 4326;

      rawUpload.value = JSON.stringify(geometry);
      await applyUpload();
    } catch (error) {
      Eventy.showHideMessage("Error reading GeoJSON file: " + error.message, "error", 6000);
    } finally {
      event.target.value = ""; // picking the same file again still fires change
    }
  }
};

// The form holds the geometry as it will be stored: EPSG:4326. An upload in another
// CRS is transformed by the API (which also refuses coordinates that do not fit the
// chosen EPSG), so the preview shows what is saved and the save never transforms.
const applyUpload = async () => {
  if (!rawUpload.value) return;
  if (sourceEpsg.value === 4326) {
    obj.value.geojson = rawUpload.value;
    return;
  }
  try {
    const r = await Service.preview({ geojson: rawUpload.value, source_epsg: sourceEpsg.value });
    obj.value.geojson = r.geojson;
  } catch (e) {
    obj.value.geojson = null;
  }
};

watch(sourceEpsg, () => applyUpload());

const triggerFileInput = () => {
  fileInput.value.click();
};

// The same rule as the generic form (components/n-manager/Crud.vue): Save stays
// disabled until every required field has a value, and says which are missing.
// The geometry is checked separately (geoJsonData).
const triedSave = ref(false);
const isMissing = (p) => {
  const value = p.type === "lookup" ? obj.value[p.prop_id] : obj.value[p.prop];
  return value === null || value === undefined || value === "";
};
const missingRequired = computed(() => {
  const missing = (props.options?.properties ?? [])
    .filter((p) => p.required && p.type !== "custom" && p.type !== "gridOnly")
    .filter((p) => !(props.isEdit && !p.enableInEdit))
    .filter(isMissing)
    .map((p) => p.label);
  if (!geoJsonData.value) missing.push("Geometry");
  return missing;
});
const isFormValid = computed(() => missingRequired.value.length === 0);
const showMissing = computed(() => props.isEdit || triedSave.value);
const missingText = computed(() => "Fill in the required fields: " + missingRequired.value.join(", "));

const handleSave = () => {
  const data = Object.assign({}, obj.value);
  data.source_epsg = 4326; // already transformed by applyUpload
  emit("save", data);
};

const handleClose = () => {
  emit("close");
};
</script>

<template>
  <popup :show="show" :title="isEdit ? 'Edit Zone' : 'Add Zone'" @on-close="handleClose" guard class="max-w-[60rem] w-[60rem]">
    <!-- Content Section with Scrollbar -->
    <div class="overflow-y-auto pr-2 max-h-[60vh]">
      <div class="mb-4 font-bold text-base border-b border-nord4">Required</div>

        <div class="mb-2" v-for="prop in props.options.properties" :key="prop.prop">
          <div v-if="!prop.enableInEdit && prop.type != 'gridOnly' && isEdit">
            <div class="font-bold">{{ prop.label }}:</div>
            <input class="input w-full" v-model="obj[prop.prop]" :aria-label="prop.label" :disabled="true" />
          </div>

          <div v-else :class="{ 'crud-missing': showMissing && prop.required && prop.type != 'custom' && isMissing(prop) }">
            <div v-if="prop.type == 'text' || prop.type == 'number'">
              <div class="font-bold">{{ prop.label }}:</div>
              <input :type="prop.type" class="input w-full" v-model="obj[prop.prop]" :aria-label="prop.label" :placeholder="prop.placeholder" />
            </div>
            <div v-else-if="prop.type == 'lookup'">
              <div class="font-bold">{{ prop.label }}:</div>
              <select v-model="obj[prop.prop_id]" :aria-label="prop.label" class="select w-full">
                <option v-if="!prop.required" :value="null">(none)</option>
                <option v-for="opt in options.lookups[prop.lookup]" :key="opt.value" :value="opt.value">{{ opt.label }}</option>
              </select>
            </div>
          </div>
        </div>

        <div class="mb-2">
          <div class="font-bold">Geometry (GeoJSON):</div>
          <div class="flex gap-2 items-center mb-2">
            <div class="flex flex-col gap-1">
              <label for="zones-crud-epsg-of-the-file-to-upload" class="text-sm">EPSG of the file to upload:</label>
              <select id="zones-crud-epsg-of-the-file-to-upload" v-model="sourceEpsg" class="select">
                <option :value="4326">EPSG:4326 (WGS84)</option>
                <option :value="4258">EPSG:4258 (ETRS89)</option>
                <option :value="3035">EPSG:3035 (LAEA)</option>
              </select>
            </div>
          </div>
          <div class="flex gap-2 items-center">
            <input 
              ref="fileInput" 
              type="file" 
              accept=".json,.geojson" 
              @change="handleFileUpload" 
              class="hidden"
            />
            <button 
              type="button" 
              class="button bg-nord10 hover:bg-nord10/80" 
              @click="triggerFileInput"
            >
              Upload GeoJSON File
            </button>
            <span v-if="geoJsonData" class="text-nord14 text-sm">
              ✓ Geometry loaded
            </span>
            <span v-else class="text-nord11 text-sm">
              No geometry
            </span>
          </div>
        </div>

        <div class="mb-2 flex flex-col h-96">
          <div class="font-bold">Preview:</div>
          <div class="border border-nord4 h-full w-full flex-1">
            <LMap ref="mapRef" :zoom="3" :center="[0, 0]" :options="{ zoomControl: true, attributionControl: false }" :use-global-leaflet="true" @ready="onMapReady">
              <LGeoJson v-if="geoJsonData" ref="geoJsonRef" :geojson="geoJsonData" :options="geoJsonOptions" />
            </LMap>
          </div>
        </div>
      </div>

    <!-- Footer Section (Always Visible) -->
    <div class="border-t border-gray-300 mt-4"></div>
    <div class="flex justify-end items-center pt-2 gap-4">
      <span v-if="!isFormValid" class="text-sm text-nord3 mr-auto">{{ missingText }}</span>
      <!-- A disabled button gets no mouse events; the wrapper carries the hover text
           and the click that outlines the empty fields. -->
      <span :title="isFormValid ? '' : missingText" @click="triedSave = !isFormValid || triedSave">
        <button type="button" class="button button-primary" @click="handleSave" :disabled="saving || (!isFormValid)">Save</button>
      </span>
      <button class="button" @click="handleClose">Cancel</button>
    </div>
  </popup>
</template>

<style>
.crud-missing :is(input, select, textarea) {
  border-color: var(--color-nord11);
}
</style>
