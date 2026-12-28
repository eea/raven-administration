<script setup>
// The Columns button in a page header, next to Add/Upload/Download, with the
// list of columns the viewer can show or hide. State comes from useColumnVisibility.
import { onBeforeUnmount, ref, watch } from "vue";
import IconColumns from "~icons/tabler/columns-3";

defineProps({
  properties: { type: Array, default: () => [] }, // the toggleable ones
  hidden: { type: Set, required: true }
});
const emit = defineEmits(["toggle"]);

const open = ref(false);
const onKey = (e) => {
  if (e.key === "Escape") open.value = false;
};
watch(open, (v) => (v ? window.addEventListener("keydown", onKey) : window.removeEventListener("keydown", onKey)));
onBeforeUnmount(() => window.removeEventListener("keydown", onKey));
</script>

<template>
  <div v-if="properties.length" class="relative">
    <button class="tb-btn" title="Columns" aria-label="Columns" :aria-expanded="open" @click="open = !open">
      <IconColumns class="text-[1.05rem] text-nord3" />
    </button>
    <div v-if="open" class="fixed inset-0 z-40" @click="open = false" />
    <div v-if="open" class="absolute left-0 top-full mt-1.5 z-50 min-w-max max-h-[70vh] overflow-auto rounded-xl border border-nord4 bg-white p-1.5 shadow-lg">
      <div class="px-2.5 pt-1 pb-1.5 text-[0.7rem] font-semibold uppercase tracking-[0.12em] text-nord3">Columns</div>
      <label v-for="p in properties" :key="p.prop" class="flex items-center justify-between gap-6 pl-2.5 pr-3 py-1.5 rounded-lg cursor-pointer hover:bg-brand-soft text-nord1 whitespace-nowrap">
        <span>{{ p.label }}</span>
        <input type="checkbox" :checked="!hidden.has(p.prop)" @change="emit('toggle', p.prop)" />
      </label>
    </div>
  </div>
</template>
