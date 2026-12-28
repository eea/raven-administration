<script setup>
import { ref, useId } from "vue";
import IconAlert from "~icons/tabler/alert-triangle";
import useDialog from "../composables/useDialog";

const props = defineProps({
  show: Boolean,
  title: String,
  // Plain text; a line break starts a new line.
  text: String,
  okText: { type: String, default: "Ok" },
  cancelText: { type: String, default: "Cancel" },
  // For what cannot be undone: a red button instead of the primary one.
  danger: Boolean
});

const emit = defineEmits(["ok", "close"]);

const close = () => {
  emit("close");
};

const ok = () => {
  emit("ok");
};

const id = useId();
const box = ref(null);
const cancelButton = ref(null);
// Cancel has the focus, so Enter does not delete by accident.
useDialog(box, () => props.show, close, () => cancelButton.value);
</script>

<template>
  <div class="absolute inset-0 z-998 bg-nord0/30 backdrop-blur-[2px] grid place-items-center p-4" v-if="show">
    <div ref="box" role="alertdialog" aria-modal="true" :aria-labelledby="`${id}-title`" :aria-describedby="`${id}-text`" tabindex="-1" class="z-999 w-full max-w-lg p-5 bg-white rounded-2xl shadow-pop ring-1 ring-nord0/5 flex flex-col gap-4 animate-fade-in outline-none">
      <div class="flex gap-3">
        <div class="grid place-items-center size-10 rounded-full bg-nord11/10 text-nord11 shrink-0"><IconAlert class="text-xl" /></div>
        <div class="min-w-0">
          <div :id="`${id}-title`" class="font-display font-bold text-lg text-nord0">{{ title }}</div>
          <!-- Ids are long unbroken words; let them wrap rather than run out of the box. -->
          <div :id="`${id}-text`" class="mt-1 text-nord3 whitespace-pre-line [overflow-wrap:anywhere]">{{ text }}</div>
        </div>
      </div>
      <div class="flex justify-end gap-2">
        <button ref="cancelButton" type="button" class="button" @click="close">{{ cancelText }}</button>
        <button type="button" class="button" :class="danger ? 'button-danger' : 'button-primary'" @click="ok">{{ okText }}</button>
      </div>
    </div>
  </div>
</template>
