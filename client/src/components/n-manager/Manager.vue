<script setup>
import { computed, nextTick, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import IconBack from "~icons/material-symbols/arrow-back";
import IconFullPage from "~icons/tabler/maximize";
import Eventy from "../../helpers/eventy";
import Crud from "./Crud.vue";
import GridDataTable from "./GridDataTable.vue";
import useFilter from "../../composables/useFilter";
import Confirm from "../Confirm.vue";
import ToolBar from "../ToolBar.vue";
import ColumnPicker from "../ColumnPicker.vue";
import useColumnVisibility from "../../composables/useColumnVisibility";
import CommonLayout from "../CommonLayout.vue";
import CMenuItems from "../CMenuItems.vue";
import CmdK from "../CmdK.vue";
import { focusKeys, focusRows } from "../../helpers/focusRows";

// changed: a row was added, saved, deleted or imported -- for a page that shows a
// summary of the same table next to it (Assessment).
const emit = defineEmits(["context-menu-action", "changed"]);

const props = defineProps({
  name: String,
  options: Object,
  service: Object,
  crudComponent: {
    type: [String, Object],
    default: Crud
  },
  showDownloadButton: {
    type: Boolean,
    default: true
  },
  showAddButton: {
    type: Boolean,
    default: true
  },
  // Derived row sets -- AQR3 CAM is rebuilt by Recalculate compliance -- have no
  // delete: the spec retracts a row with a flag, not by removing it.
  showDeleteButton: {
    type: Boolean,
    default: true
  },
  showDuplicate: {
    type: Boolean,
    default: false
  },
  // Shown inside another page (Assessment) rather than as a page of its own: no
  // page padding, so the table runs to the host's edges, and no `relative`, so this
  // manager's popups are placed against the host page and cover its content area
  // instead of being clipped to the embedded box.
  embedded: {
    type: Boolean,
    default: false
  },
  // Embedded only: opens this table as a page of its own. An icon next to Columns.
  fullPage: {
    type: Function,
    default: null
  },
  // Open the create form on arrival, filled with these values (a deep link's prefill).
  // Passed to the crud component as its duplicate source.
  initialAdd: {
    type: Object,
    default: null
  }
});

const showUpload = computed(() => typeof props.service?.upload === "function");
const fileInput = ref(null);

const data = ref([]);

const showEdit = ref(false);
const showAdd = ref(false);
const duplicateSource = ref(null);

const selected = ref([]);

const showConfirm = ref(false);

const { q, filteredList } = useFilter(data);

onMounted(async () => {
  try {
    await loadData();
  } catch {
    return; // shown above the table
  }
  await applyFocus();
});

const openInitialAdd = (prefill) => {
  if (!prefill || !props.showAddButton) return;
  duplicateSource.value = { ...prefill };
  showAdd.value = true;
};
watch(() => props.initialAdd, openInitialAdd, { immediate: true });

const loading = ref(false);
const loadError = ref("");
const loadData = async () => {
  loading.value = true;
  try {
    data.value = (await props.service.get()) ?? [];
    loadError.value = "";
  } catch (error) {
    // Say so on the page: an empty table reads as "there is nothing here".
    loadError.value = error.message;
    throw error;
  } finally {
    loading.value = false;
  }
};
const retry = () => loadData().catch(() => {});

const onDoubleClick = () => {
  if (showEdit.value) selected.value = [];
  showEdit.value = !showEdit.value;
};

const onDownload = async () => {
  if (typeof props.service?.download === "function") {
    await props.service.download();
  }
};

const onUpload = () => {
  fileInput.value.click();
};

const onFileChange = async (event) => {
  const file = event.target.files[0];
  if (!file) return;
  const formData = new FormData();
  formData.append("file", file);
  try {
    await props.service.upload(formData);
    await loadData();
    emit("changed");
    Eventy.showHideMessage(`${props.name} imported successfully`, "success", 5000);
  } finally {
    event.target.value = "";
  }
};

const onContextMenuAction = ({ action, data }) => {
  if (action === "edit") {
    selected.value = data?.row ? [data.row] : [];
    showEdit.value = true;
  } else if (action === "delete") {
    selected.value = data?.row ? [data.row] : [];
    showConfirm.value = true;
  } else if (action === "duplicate") {
    duplicateSource.value = data?.row ? { ...data.row } : null;
    showAdd.value = true;
  } else {
    emit("context-menu-action", { action, data });
  }
};

// Entities whose primary key is a single `id` column post a flat object and are
// deleted by `{ids: [...]}`; that is the shape `core/query.py::Q.delete` speaks and
// what every page predating AQR3 v5.02 uses. Declare `keyProps` in pageOptions when
// the key spans several columns -- the AQR3 tables all do -- and update/delete switch
// to the `{key, values}` shape those blueprints expect.
const cmp_keyProps = computed(() => props.options?.keyProps ?? ["id"]);
const isCompositeKey = computed(() => cmp_keyProps.value.length > 1);

const keyOf = (row) => Object.fromEntries(cmp_keyProps.value.map((k) => [k, row?.[k]]));

// Deep link: ?focus=<key>[,<key>...] selects, highlights and scrolls to those rows. A
// composite key is its values joined with "|", in keyProps order. The Dataflow page's
// recalculation feedback links here, so the row to fix is on screen, not somewhere in
// a few hundred.
const route = useRoute();
const router = useRouter();

// Opened from Assessment ("Open as full page", ?from=setup): offer the way back,
// to the same year, step and table view.
const backToSetup = computed(() => !props.embedded && route.query.from === "setup");
const goBackToSetup = () => router.push({
  name: "Assessment",
  query: { year: route.query.year, step: route.query.step, view: "table" }
});
const gridApi = ref(null);
const focused = ref(new Set());
const keyString = (row) => cmp_keyProps.value.map((k) => row?.[k] ?? "").join("|");

const applyFocus = async () => {
  const keys = focusKeys(route.query);
  focused.value = new Set(keys);
  if (!keys.length) return;
  q.value = ""; // a search left in the toolbar must not hide the row
  await nextTick();
  const found = await focusRows(() => gridApi.value, keyString, keys);
  if (!found) Eventy.showHideMessage(`${keys.join(", ")} is not in ${props.name}`, "warning", 5000);
};

watch(() => route.query.focus, applyFocus);

const getRowStyle = (params) => {
  if (focused.value.size && focused.value.has(keyString(params.data))) {
    return { background: "#ebcb8b66" };
  }
  return props.options?.getRowStyle?.(params) ?? null;
};

// One save or delete at a time: a second click on the button would send it again.
const saving = ref(false);
const once = (fn) => async (o) => {
  if (saving.value) return;
  saving.value = true;
  try {
    await fn(o);
  } finally {
    saving.value = false;
  }
};

const saveEdit = once(async (o) => {
  Eventy.showMessage("Updating data, Please wait!", "loading");
  for (const key in o) {
    o[key] = o[key]?.length == 0 ? null : o[key];
  }
  let result;
  if (isCompositeKey.value) {
    // selected[0] is the row as loaded -- Crud edits its own copy -- so the original
    // key survives even when the user changes a key column. An UPDATE keyed on the
    // new values would match nothing and leave the original row in place.
    result = await props.service.update(keyOf(selected.value[0]), o);
  } else {
    result = await props.service.update(o);
  }
  await loadData();
  emit("changed");
  // A route can add what else the save did (e.g. Compliance moving adjustments to a
  // renamed AttainmentId) as `notice`, with `notice_level` "warning" when it needs a look.
  if (result?.notice) {
    Eventy.showHideMessage(`${props.name} saved. ${result.notice}`, result.notice_level ?? "success", 10000);
  } else {
    Eventy.showHideMessage(`${props.name} saved`, "success", 5000);
  }
  close();
});

const saveAdd = once(async (o) => {
  Eventy.showMessage("Inserting data, Please wait!", "loading");
  for (const key in o) {
    o[key] = o[key]?.length == 0 ? null : o[key];
  }
  await props.service.insert(o);
  await loadData();
  emit("changed");
  Eventy.showHideMessage(`${props.name} saved`, "success", 5000);
  close();
});

const saveDelete = once(async () => {
  if (selected.value?.length == 0) return;

  Eventy.showMessage("Deleting data, Please wait!", "loading");
  showConfirm.value = false;
  if (isCompositeKey.value) {
    // `where id in (...)` cannot address a composite key, so these delete one row.
    for (const row of selected.value) await props.service.delete(keyOf(row));
  } else {
    // The one key column, which is `id` unless the page declares another.
    const [key] = cmp_keyProps.value;
    await props.service.delete({ ids: selected.value.map((p) => p[key]) });
  }
  await loadData();
  emit("changed");
  Eventy.showHideMessage(`${props.name} deleted`, "success", 5000);
  close();
});

// Name the row in the question: its label if it has one, and its key.
const deleteText = computed(() => {
  const row = selected.value?.[0];
  if (!row) return "";
  const key = cmp_keyProps.value.map((k) => row[k]).filter((v) => v !== null && v !== undefined && v !== "").join(", ");
  const label = row.name ?? row.title ?? row.label;
  return `Are you sure you want to delete ${label && label !== key ? `${label} (${key})` : key}?`;
});

const close = () => {
  showEdit.value = false;
  showAdd.value = false;
  showConfirm.value = false;
  selected.value = [];
  duplicateSource.value = null;
};

const cmp_properties = computed(() => {
  if (!props.options.properties) return [];
  return props.options.properties.filter((p) => p.type != "custom");
});

// Hidden grid columns; the Columns button is in the toolbar.
const { toggleableProps, hiddenCols, toggleCol } = useColumnVisibility(cmp_properties);
</script>

<template>
  <component :is="embedded ? 'div' : CommonLayout" :class="embedded ? 'h-full flex flex-col gap-1' : ''">
    <confirm :show="showConfirm" :title="`Delete ${options?.entityName ?? 'row'}`" :text="deleteText" ok-text="Delete" danger @close="close" @ok="saveDelete" />

    <component v-if="showAddButton" :is="crudComponent" :is-edit="false" :show="showAdd" :options="options" :duplicate-source="duplicateSource" :saving="saving" @close="close" @save="saveAdd" />
    <component :is="crudComponent" :is-edit="true" :show="showEdit" :options="options" :selected-value="selected[0]" :saving="saving" @close="close" @save="saveEdit" />

    <CmdK v-model="q" :result-count="filteredList.length" />

    <tool-bar :title="name" v-model:q="q" :show-add="showAddButton" :show-download="showDownloadButton" :show-upload="showUpload" @add-click="showAdd = true" @download-click="onDownload" @upload-click="onUpload">
      <button v-if="backToSetup" class="button order-first flex items-center gap-1 mr-2" title="Back to Assessment" @click="goBackToSetup">
        <icon-back class="text-base" /> Assessment
      </button>
      <button v-if="embedded && fullPage" class="tb-btn" title="Open as full page" aria-label="Open as full page" @click="fullPage()">
        <icon-full-page class="text-[1.05rem] text-nord3" />
      </button>
      <column-picker :properties="toggleableProps" :hidden="hiddenCols" @toggle="toggleCol" />
      <!-- Page-specific toolbar controls: a year selector, a bulk action. -->
      <slot name="toolbar" v-bind="{ reload: loadData }" />
    </tool-bar>
    <!-- Page-specific notices between the toolbar and the grid: a wizard step, a result. -->
    <slot name="banner" />
    <div v-if="loadError" role="alert" class="mb-2 flex items-center justify-between gap-4 rounded-lg border border-nord11/40 bg-nord11/5 px-3 py-2 text-nord1">
      <span>Could not load the table: {{ loadError }}</span>
      <button type="button" class="button" @click="retry">Try again</button>
    </div>
    <input ref="fileInput" type="file" accept=".csv,.gpkg" class="hidden" @change="onFileChange" />

    <grid-data-table v-model:selected="selected" :properties="cmp_properties" :hidden-cols="hiddenCols" :values="filteredList" :loading="loading" :get-row-style="getRowStyle" @grid-ready="(api) => (gridApi = api)" @context-menu-action="onContextMenuAction" @on-dbl-click="onDoubleClick">
      <template #context-menu-items="{ handleAction, contextData }">
        <CMenuItems :show-duplicate="showDuplicate" :show-delete="showDeleteButton" @edit="handleAction('edit')" @delete="handleAction('delete')" @duplicate="handleAction('duplicate')" />
        <slot name="extra-context-menu-items" v-bind="{ handleAction, contextData }" />
      </template>
    </grid-data-table>
  </component>
</template>

<style></style>
