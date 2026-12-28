<script setup>
import { computed } from "vue";
import { klona } from "klona";
import DataTable from "../DataTable.vue";

const props = defineProps({
  properties: Array,
  values: Array,
  selected: Array,
  getRowStyle: {
    type: Function,
    default: null
  },
  // Columns the viewer has hidden (useColumnVisibility, owned by Manager, whose
  // toolbar has the Columns button).
  hiddenCols: {
    type: Set,
    default: () => new Set()
  },
  loading: Boolean
});

const emit = defineEmits(["update:selected", "on-dbl-click", "context-menu-action", "grid-ready"]);

// Map properties to DataTable column format, respecting hidden state
const columns = computed(() => {
  return props.properties
    .filter((p) => (p.showInGrid || p.defaultHidden) && !props.hiddenCols.has(p.prop))
    .map((prop) => {
      const col = {
        field: prop.prop,
        headerName: prop.label,
        // Columns are flex: 1 by default, so a long header ellipsis-truncates.
        // DataTable already sets tooltipShowMode="whenTruncated", so this makes
        // the full label appear on hover only when it has actually been cut off.
        headerTooltip: prop.label,
        sortable: true
      };

      if (prop.width) col.width = prop.width;
      if (prop.flex) col.flex = prop.flex;

      if (prop.type === "checkbox") {
        col.cellRenderer = (params) => {
          const checked = params.value ? "checked" : "";
          return `<input type="checkbox" aria-label="${checked ? "Yes" : "No"}" ${checked} disabled />`;
        };
      }

      // Any property may render through val_func, not just gridOnly: a lookup whose
      // stored value is not what the grid should show -- a tri-state boolean, an id
      // with no display column beside it -- needs the same hook.
      if (prop.val_func) {
        col.valueGetter = (params) => prop.val_func(klona(params.data));
      }

      if (prop.cls_func) {
        col.cellClass = (params) => prop.cls_func(klona(params.data));
      }
      return col;
    });
});

const onContextMenuAction = ({ action, data }) => {
  if (data?.row) emit("update:selected", [klona(data.row)]);
  emit("context-menu-action", { action, data });
};

const onDoubleClick = (data, event, gridEvent) => {
  emit("update:selected", [klona(data)]);
  emit("on-dbl-click");
};
</script>

<template>
  <div class="flex flex-col h-full">
    <div class="flex-1 min-h-0">
      <DataTable
        :data="values"
        :columns="columns"
        :filter="true"
        :floating-filter="false"
        :responsive="true"
        :get-row-style="getRowStyle"
        :show-copy-options="true"
        :loading="loading"
        @context-menu-action="onContextMenuAction"
        @on-double-click="onDoubleClick"
        @grid-ready="(api) => emit('grid-ready', api)"
      >
        <template #context-menu-items="slotProps">
          <slot name="context-menu-items" v-bind="slotProps" />
        </template>
      </DataTable>
    </div>
  </div>
</template>

<style scoped></style>
