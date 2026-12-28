<script setup>
import { AllCommunityModule, ModuleRegistry, ClientSideRowModelModule, TooltipModule } from "ag-grid-community";
import { AgGridVue } from "ag-grid-vue3";
import { getCurrentInstance, ref, watch, computed } from "vue";
import { themeQuartz } from "ag-grid-community";
import CMenu from "./CMenu.vue";
import { rowsToCsv, columnHeadersToCsv, copyToClipboard, copyCellValue } from "../helpers/utilsCopy.js";
import { escapeHtml } from "../helpers/utils.js";
import { numericAwareComparator } from "../helpers/gridSort.js";
import IconCopy from "~icons/ic/twotone-content-copy";

ModuleRegistry.registerModules([AllCommunityModule, ClientSideRowModelModule, TooltipModule]);

const props = defineProps({
  data: Array,
  columns: {
    type: Array,
    required: false,
    default: null
  },
  responsive: {
    type: Boolean,
    required: false,
    default: true
  },
  // "whenTruncated" (default): a tooltip only for text the cell cuts off. "standard":
  // always, for columns whose tooltip says something the value does not.
  tooltipShowMode: {
    type: String,
    default: "whenTruncated"
  },
  getRowStyle: {
    type: Function,
    required: false,
    default: () => {
      return null;
    }
  },
  searchWord: {
    type: String,
    required: false,
    default: ""
  },
  // Shows only the rows that contain every word of this text, in any column.
  quickFilter: {
    type: String,
    required: false,
    default: ""
  },
  loading: {
    type: Boolean,
    required: false,
    default: false
  },
  // A grid with its own menu items gets a last column with a button that opens the
  // menu, for the keyboard, touch, and anyone who does not try a right-click.
  actionsColumn: {
    type: Boolean,
    required: false,
    default: true
  },
  floatingFilter: {
    type: Boolean,
    required: false,
    default: false
  },
  filter: {
    type: Boolean,
    required: false,
    default: true
  },
  selectionMode: {
    type: String,
    required: false,
    default: null // "singleRow" or "multiRow"
  },
  enableClickSelection: {
    type: Boolean,
    required: false,
    default: null // null = auto-detect based on editable columns
  },
  getRowId: {
    type: Function,
    required: false,
    default: undefined
  },
  fontSize: {
    type: Number,
    required: false,
    default: 14
  },
  showCopyOptions: {
    type: Boolean,
    required: false,
    default: false
  },
  enableCellTextSelection: {
    type: Boolean,
    required: false,
    default: false
  }
});

const highlightRenderer = (params) => {
  // Show the column's valueFormatter output when it has one; sorting still uses the raw value.
  const value = params.valueFormatted ?? params.value ?? "";
  const keyword = props.searchWord || "";
  // The grid renders a returned string as HTML, so stored text must be escaped.
  if (!keyword) return escapeHtml(value);

  // Split on the keyword as plain text (odd parts are the matches), then escape each part.
  const regex = new RegExp(`(${keyword.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")})`, "gi");
  return value
    .toString()
    .split(regex)
    .map((part, i) => (i % 2 ? `<span style="background: yellow">${escapeHtml(part)}</span>` : escapeHtml(part)))
    .join("");
};

const emit = defineEmits(["on-double-click", "selection-changed", "grid-ready", "first-data-rendered", "context-menu-action"]);

const colDefs = ref([]);
const gridApi = ref(null);
const builtinMenuRef = ref(null);
const contextData = ref(null);
const slots = defineSlots();
const hasCustomMenuItems = computed(() => {
  return !!slots["context-menu-items"];
});

const ACTIONS = "__actions";
const actionsColDef = {
  colId: ACTIONS,
  headerName: "",
  headerTooltip: "Actions",
  headerValueGetter: () => "",
  width: 44,
  minWidth: 44,
  maxWidth: 44,
  flex: 0,
  pinned: "right",
  lockPosition: "right",
  sortable: false,
  filter: false,
  floatingFilter: false,
  resizable: false,
  suppressHeaderMenuButton: true,
  suppressMovable: true,
  cellClass: "dt-actions",
  cellRenderer: () => `<button type="button" tabindex="-1" aria-label="Actions" title="Actions">&#8942;</button>`
};
const gridColDefs = computed(() => (props.actionsColumn && hasCustomMenuItems.value && colDefs.value.length ? [...colDefs.value, actionsColDef] : colDefs.value));

defineExpose({ gridApi });

const hasEditableColumns = computed(() => {
  return colDefs.value.some((col) => col.editable === true);
});

const rowSelection = computed(() => {
  if (!props.selectionMode) return { mode: "singleRow", checkboxes: false, headerCheckbox: false, enableClickSelection: false };

  const isMultiRow = props.selectionMode === "multiRow";

  // Auto-detect: disable click selection if grid has editable columns (unless explicitly overridden)
  const shouldEnableClickSelection = props.enableClickSelection !== null ? props.enableClickSelection : !hasEditableColumns.value;

  return {
    mode: isMultiRow ? "multiRow" : "singleRow",
    checkboxes: isMultiRow,
    headerCheckbox: isMultiRow,
    enableClickSelection: shouldEnableClickSelection,
    enableSelectionWithoutKeys: isMultiRow
  };
});

const defaultColDef = {
  // On a phone, flex would squeeze every column to a few characters; give them a floor
  // so the grid scrolls sideways instead. Desktop widths are unaffected.
  minWidth: typeof window !== "undefined" && window.innerWidth < 640 ? 110 : undefined,
  sortable: true,
  resizable: true,
  filter: props.filter,
  floatingFilter: props.floatingFilter,
  cellRendererParams: {
    suppressCount: true
  },
  // Sort numbers held in varchar columns as numbers — id columns are varchar in the
  // schema but numeric at some installations, so 1213 used to sort before 694. Anything
  // non-numeric (dates, text, booleans) keeps ag-Grid's existing order. A column that
  // defines its own comparator still wins: colDef beats defaultColDef.
  comparator: numericAwareComparator,
  // Needed so HTML in renderer is rendered as HTML, but don't override
  // explicit cellRenderers (e.g. custom icons like DeleteIcon).
  cellRendererSelector: (params) => {
    const col = params.colDef || {};
    // If column defines its own cellRenderer or selector, let it win.
    if (col.cellRenderer) return null;
    // Otherwise, use the highlight renderer.
    return {
      component: highlightRenderer,
      params: {}
    };
  }
};
if (props.responsive) defaultColDef.flex = 1;

// to use myTheme in an application, pass it to the theme grid option
const myTheme = themeQuartz.withParams({
  // CSS variables, so the grid follows the palette chosen at runtime (assets/palettes.css).
  accentColor: "var(--color-nord10)",
  backgroundColor: "#ffffff",
  borderColor: "#e3e8f1",
  borderRadius: 6,
  browserColorScheme: "light",
  fontFamily: ["Inter Variable", "Inter", "ui-sans-serif", "system-ui", "sans-serif"],
  foregroundColor: "#1a2337",
  textColor: "#2d3a52",
  headerBackgroundColor: "#f5f7fb",
  headerTextColor: "#5b6880",
  headerFontWeight: 600,
  headerFontSize: Math.max(props.fontSize - 1, 10),
  headerRowBorder: true,
  headerColumnResizeHandleColor: "#cfd6e3",
  rowBorder: { color: "#eef1f6" },
  rowHoverColor: "color-mix(in srgb, var(--color-nord10) 6%, transparent)",
  selectedRowBackgroundColor: "color-mix(in srgb, var(--color-nord10) 12%, transparent)",
  oddRowBackgroundColor: "#fcfdfe",
  fontSize: props.fontSize,
  spacing: props.fontSize <= 12 ? 4 : 5,
  wrapperBorderRadius: 12,
  wrapperBorder: { color: "#dde3ee" },
  iconSize: 15,

  checkboxUncheckedBackgroundColor: "#fff",
  checkboxUncheckedBorderColor: "#c9d1df",
  checkboxCheckedBackgroundColor: "var(--color-nord10)",
  checkboxCheckedBorderColor: "var(--color-nord10)",
  checkboxCheckedShapeColor: "#fff",
  checkboxIndeterminateBorderColor: "var(--color-nord10)",
  checkboxIndeterminateBackgroundColor: "var(--color-nord9)"
});

// Watch for changes in props.columns only
watch(
  () => props.columns,
  (newColumns) => {
    if (newColumns !== null && newColumns !== undefined) {
      colDefs.value = newColumns;
    } else if (props.data?.length > 0) {
      colDefs.value = Object.keys(props.data[0]).map((field) => ({ field }));
    } else {
      colDefs.value = [];
    }
  },
  { immediate: true }
);

const instance = getCurrentInstance();
const hasDoubleClick = () => !!instance.vnode.props?.onOnDoubleClick;

const hasMenu = () => hasCustomMenuItems.value || props.showCopyOptions;

/** Opens the row's menu at the cell, for the keyboard and the actions button. */
const openMenuAtCell = (event) => {
  if (!hasMenu()) return;
  const cell = event.event.target.closest?.(".ag-cell") ?? document.activeElement;
  const r = cell.getBoundingClientRect();
  openMenu(event, { x: r.left, y: r.bottom });
};

/** Enter does what a double-click does; Shift+F10 and the menu key open the row's menu. */
const onCellKeyDown = (event) => {
  const key = event.event;
  if (event.node?.isEditing?.() || event.api.getEditingCells().length || key.target.matches?.("input, select, textarea")) return;
  const actions = event.column?.getColId() === ACTIONS;
  if (key.key === "ContextMenu" || (key.shiftKey && key.key === "F10") || (actions && (key.key === "Enter" || key.key === " "))) {
    key.preventDefault();
    openMenuAtCell(event);
  } else if (key.key === "Enter" && !event.column?.isCellEditable(event.node)) {
    if (hasDoubleClick()) {
      key.preventDefault();
      emit("on-double-click", event.data, key, event);
    } else if (hasCustomMenuItems.value) {
      key.preventDefault();
      openMenuAtCell(event);
    }
  }
};

const onClicked = (event) => {
  const { detail, button } = event.event; // Extract properties

  if (event.column?.getColId() === ACTIONS && button === 0) {
    openMenuAtCell(event);
    return;
  }
  // Right-click (button === 2) - show unified context menu
  if (button === 2) {
    openMenu(event);
    return;
  }
  // Double-click
  if (detail === 2) {
    emit("on-double-click", event.data, event.event, event);
    return;
  }
  // Single left-click - deselect if no selection mode enabled
  if (detail === 1 && !props.selectionMode) {
    gridApi.value?.deselectAll();
  }
};

const openMenu = (event, at = null) => {
  const { ctrlKey } = event.event;
  // Ensure the right-clicked row is selected for consistent UX with bulk operations
  if (gridApi.value && event.data) {
    const selectedRows = gridApi.value.getSelectedRows();
    const isRowSelected = selectedRows.some((r) => r === event.data);

    if (!isRowSelected) {
      if (ctrlKey) {
        // Ctrl+right-click: add to existing selection
        gridApi.value.forEachNode((node) => {
          if (node.data === event.data) {
            node.setSelected(true);
          }
        });
      } else {
        // Plain right-click: replace selection with clicked row
        gridApi.value.deselectAll();
        gridApi.value.forEachNode((node) => {
          if (node.data === event.data) {
            node.setSelected(true);
          }
        });
      }
    }
  }

  contextData.value = { row: event.data, event: event.event, gridEvent: event };
  builtinMenuRef.value?.showMenu(contextData.value, event.event, at);
};

// The matches are marked by the cell renderer, which runs again only when told to.
watch(
  () => props.searchWord,
  () => gridApi.value?.refreshCells({ force: true })
);

/**
 * Get visible columns from the grid API
 */
const getVisibleColumns = () => {
  if (!gridApi.value) return [];
  return gridApi.value.getAllDisplayedColumns().map((col) => col.getColDef()).filter((col) => col.colId !== ACTIONS);
};

/**
 * Copy selected rows (or right-clicked row) as CSV to clipboard
 */
const copyRowsAsCsv = async () => {
  const selectedRows = gridApi.value?.getSelectedRows() || [];
  const rowsToCopy = selectedRows.length > 0 ? selectedRows : contextData.value?.row ? [contextData.value.row] : [];

  if (rowsToCopy.length === 0) return false;

  const visibleColumns = getVisibleColumns();
  const csv = rowsToCsv(rowsToCopy, visibleColumns);
  return await copyToClipboard(csv);
};

/**
 * Copy column headers as CSV to clipboard
 */
const copyHeadersAsCsv = async () => {
  const visibleColumns = getVisibleColumns();
  const csv = columnHeadersToCsv(visibleColumns);
  return await copyToClipboard(csv);
};

/**
 * Copy clicked cell value to clipboard
 */
const copyCell = async () => {
  const cellValue = contextData.value?.gridEvent?.value;
  return await copyCellValue(cellValue);
};

/**
 * Handle context menu actions (both built-in and custom)
 */
const handleMenuAction = async (action) => {
  if (action === "copy-rows-csv") {
    await copyRowsAsCsv();
  } else if (action === "copy-headers-csv") {
    await copyHeadersAsCsv();
  } else if (action === "copy-cell") {
    await copyCell();
  }
  emit("context-menu-action", { action, data: contextData.value });
  builtinMenuRef.value?.hideMenu();
};

const onSelectionChanged = (event) => {
  emit("selection-changed", event.api.getSelectedRows());
};

const onGridReady = (params) => {
  gridApi.value = params.api;

  const hasFlexColumns = colDefs.value.some((col) => col.flex);
  if (!hasFlexColumns) {
    params.api.sizeColumnsToFit();
  }

  emit("grid-ready", params.api);
};

// A grid without flex columns is fitted once, at the width it first renders at. Opened
// in a small window and then maximised, it kept the small widths (one letter per
// column). Fit again whenever its width really changes. Flex grids (responsive, or
// columns with flex) are laid out again by AG Grid itself.
let lastWidth = 0;
const onGridSizeChanged = (params) => {
  const w = params.clientWidth;
  if (!w || w === lastWidth) return;
  lastWidth = w;
  if (props.responsive || colDefs.value.some((col) => col.flex)) return;
  params.api.sizeColumnsToFit();
};

const onFirstDataRendered = (params) => {
  emit("first-data-rendered", params.api);
};
</script>

<template>
  <ag-grid-vue @selection-changed="onSelectionChanged" :rowSelection="rowSelection" :getRowId="getRowId" :tooltipShowDelay="0" :tooltipHideDelay="10000" :tooltipShowMode="tooltipShowMode" style="width: 100%; height: 100%" :loading="loading" :getRowStyle="getRowStyle" :defaultColDef="defaultColDef" :columnDefs="gridColDefs" :quickFilterText="quickFilter" :rowData="data" :theme="myTheme" :suppressClickEdit="false" :suppressRowTransform="true" :suppressColumnVirtualisation="false" :immutableData="false" :suppressCellFlash="true" :enableCellTextSelection="enableCellTextSelection" @grid-ready="onGridReady" @grid-size-changed="onGridSizeChanged" @first-data-rendered="onFirstDataRendered" @cell-context-menu="onClicked" @cell-clicked="onClicked" @cell-key-down="onCellKeyDown" oncontextmenu="return false;"></ag-grid-vue>

  <!-- Context menu -->
  <CMenu ref="builtinMenuRef" @on-click="({ action }) => handleMenuAction(action)">
    <template #default="{ handleAction }">
      <!-- Custom items from parent -->
      <slot name="context-menu-items" :handleAction="handleMenuAction" :contextData="contextData" :gridApi="gridApi" />
      <!-- Built-in copy options -->
      <template v-if="showCopyOptions">
        <div v-if="hasCustomMenuItems" class="border-t border-nord4/70 my-1 mx-1"></div>
        <div v-if="contextData?.gridEvent?.column?.getColId() !== ACTIONS" @click="handleAction('copy-cell')" class="pl-2 pr-4 py-1.5 flex cursor-pointer hover:bg-nord6 whitespace-nowrap">
          <IconCopy class="text-nord9 text-base self-center" />
          <div class="self-center ml-1">Copy cell value</div>
        </div>
        <div @click="handleAction('copy-rows-csv')" class="pl-2 pr-4 py-1.5 flex cursor-pointer hover:bg-nord6 whitespace-nowrap">
          <IconCopy class="text-nord9 text-base self-center" />
          <div class="self-center ml-1">Copy rows as CSV</div>
        </div>
        <div @click="handleAction('copy-headers-csv')" class="pl-2 pr-4 py-1.5 flex cursor-pointer hover:bg-nord6 whitespace-nowrap">
          <IconCopy class="text-nord9 text-base self-center" />
          <div class="self-center ml-1">Copy headers as CSV</div>
        </div>
      </template>
    </template>
  </CMenu>
</template>
