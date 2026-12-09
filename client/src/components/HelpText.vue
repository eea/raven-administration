<script setup>
// One line of help with an optional "More" that expands the details in place.
// The default slot is the line; the `more` slot the rest. With `storageKey`, whether
// "More" is open is remembered per browser (raven-help-<key>), so someone who never
// wants the long version reads it once.
import { ref, useSlots, watch } from "vue";

const props = defineProps({
  storageKey: { type: String, default: null }
});

const slots = useSlots();
const key = props.storageKey ? `raven-help-${props.storageKey}` : null;
const open = ref(key ? localStorage.getItem(key) === "1" : false);
watch(open, (v) => key && localStorage.setItem(key, v ? "1" : "0"));
</script>

<template>
  <div class="text-xs text-nord3 leading-relaxed">
    <slot />
    <button v-if="slots.more" type="button" class="ml-1 text-nord10 hover:underline" :aria-expanded="open"
            @click="open = !open">{{ open ? "Less" : "More" }}</button>
    <div v-if="slots.more && open" class="mt-1 border-l-2 border-nord4 pl-2">
      <slot name="more" />
    </div>
  </div>
</template>
