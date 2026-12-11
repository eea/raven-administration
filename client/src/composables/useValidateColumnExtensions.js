/**
 * Composable letting installed plugins add columns to the Validate grid (one row per
 * observation), keyed by observations.id.
 *
 * Previously only the first plugin with validateContextMenu.columnExtension got a column,
 * so a second plugin (e.g. ai-flags next to nilu-qa) was silently ignored. This collects
 * from every plugin, the same way useObservationLogExtension does for the history popup.
 *
 * Two registration keys are accepted:
 *
 *   window.__ravenPlugins[id].validateContextMenu.columnExtension  (legacy; tied to the menu)
 *   window.__ravenPlugins[id].validateColumnExtension              (column only)
 *
 * Shape of an extension:
 *   {
 *     colDef  | colDefs: [...],            // ag-Grid column definitions
 *     replacesValidation?: boolean,        // only honoured on the context-menu plugin
 *     getRowData(ids) -> Promise<Map<observationId, fields>>,
 *     bind?(ctx)                           // optional: receives { reload, getSelectedIds,
 *                                          //   getSamplingPointId, showMessage }
 *   }
 */
export default function useValidateColumnExtensions() {
  const plugins = () => Object.values(window.__ravenPlugins || {});

  const extensions = () => {
    const seen = new Set();
    const list = [];
    for (const p of plugins()) {
      for (const ext of [p.validateContextMenu?.columnExtension, p.validateColumnExtension]) {
        if (ext && !seen.has(ext)) {
          seen.add(ext);
          list.push(ext);
        }
      }
    }
    return list;
  };

  const colDefsOf = (ext) => (ext.colDefs ? ext.colDefs : ext.colDef ? [ext.colDef] : []);

  /** Column defs from every extension except `exclude` (placed separately by the caller). */
  const extraColumns = (exclude) =>
    extensions()
      .filter((e) => e !== exclude)
      .flatMap(colDefsOf);

  /** Fetch every extension's data for these rows in parallel and merge it in. */
  const mergeRowData = async (rows) => {
    const exts = extensions().filter((e) => typeof e.getRowData === "function");
    if (!rows.length || !exts.length) return rows;
    const ids = rows.map((r) => r.id);
    const maps = await Promise.all(exts.map((e) => e.getRowData(ids).catch(() => new Map())));
    return rows.map((r) => {
      let merged = r;
      for (const m of maps) {
        const extra = m?.get(r.id);
        if (extra) merged = { ...merged, ...extra };
      }
      return merged;
    });
  };

  const bindAll = (ctx) => {
    for (const e of extensions()) {
      if (typeof e.bind === "function") {
        try {
          e.bind(ctx);
        } catch (err) {
          console.error("validate column extension bind failed", err);
        }
      }
    }
  };

  return { extraColumns, colDefsOf, mergeRowData, bindAll };
}
