import { computed, ref, watch } from "vue";

// Which of a Manager page's grid columns the viewer has hidden, remembered per page
// in localStorage. Manager owns it, so the Columns button can sit in the toolbar
// while GridDataTable only reads the result.
// `key` overrides the default per-page storage key, for a page with more than one
// grid or a grid whose default columns changed.
export default function useColumnVisibility(properties, key = null) {
  // Properties the user can toggle on/off (showInGrid or defaultHidden)
  const toggleableProps = computed(() => (properties.value ?? []).filter((p) => p.showInGrid || p.defaultHidden));

  const storageKey = key ?? `raven-cols-${window.location.pathname}`;

  function savedHiddenCols() {
    try {
      const saved = localStorage.getItem(storageKey);
      if (saved) return new Set(JSON.parse(saved));
    } catch {}
    return null;
  }

  // Default: hide props that declare defaultHidden: true
  const defaultHiddenCols = (list) => new Set((list ?? []).filter((p) => p.defaultHidden).map((p) => p.prop));

  const hiddenCols = ref(savedHiddenCols() ?? defaultHiddenCols(properties.value));

  // Manager renders before the page's onMounted has fetched its lookups and assigned
  // `options`, so `properties` is [] on the first pass and the seed above has nothing
  // to read. Seed again the first time a real list arrives.
  //
  // Once only, and never over a stored choice: a plugin can contribute columns later
  // via usePluginPageExtension, and re-seeding then would un-show a column the viewer
  // had ticked. A defaultHidden column added after a viewer already has a preference
  // stored does show for them, being absent from their hidden set -- hiding it on
  // their behalf would silently overrule a choice they made.
  let seeded = (properties.value?.length ?? 0) > 0;
  watch(properties, (list) => {
    if (seeded || !list?.length) return;
    seeded = true;
    if (!savedHiddenCols()) hiddenCols.value = defaultHiddenCols(list);
  });

  function toggleCol(prop) {
    const next = new Set(hiddenCols.value);
    if (next.has(prop)) next.delete(prop);
    else next.add(prop);
    hiddenCols.value = next;
    try {
      localStorage.setItem(storageKey, JSON.stringify([...next]));
    } catch {}
  }

  return { toggleableProps, hiddenCols, toggleCol };
}
