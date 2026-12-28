<script setup>
// The label half of a form control.
//
// Attributes fall through to the root div, which is how a checkbox row keeps its own
// `self-center flex-1`. The help icon is outside the label, so clicking it does not
// toggle the checkbox it explains and its text is not read as part of the field's name.
import HelpTip from "../HelpTip.vue";

defineProps({
  label: { type: String, required: true },
  // The id of the control. Clicking the label then focuses or toggles it.
  for: { type: String, default: null },
  help: { type: String, default: null },
  // Only for a help string that cites something worth opening -- a directive, say.
  helpHref: { type: String, default: null }
});
</script>

<template>
  <div class="flex items-center gap-1">
    <label :for="$props.for">{{ label }}:</label>
    <HelpTip v-if="help" :href="helpHref">{{ help }}</HelpTip>
  </div>
</template>
