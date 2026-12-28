<script setup>
// One field of the shared form (Crud.vue): its label and the control for its type.
import { useId } from "vue";
import DatetimePicker from "../DatetimePicker.vue";
import FieldLabel from "./FieldLabel.vue";

defineProps({
  property: { type: Object, required: true },
  lookups: { type: Object, default: null },
  required: Boolean,
  isEdit: Boolean
});

// The record being edited; the control writes straight to it.
const obj = defineModel({ type: Object, required: true });

const id = useId();
</script>

<template>
  <div v-if="!property.enableInEdit && isEdit">
    <FieldLabel class="font-bold" :for="id" :label="property.label" :help="property.help" :help-href="property.helpHref" />
    <input :id="id" class="input w-full" v-model="obj[property.prop]" :disabled="true" />
  </div>

  <div v-else-if="property.type == 'checkbox'" class="mb-2 flex cursor-pointer hover:bg-gray-50 p-1">
    <FieldLabel class="font-bold self-center flex-1" :for="id" :label="property.label" :help="property.help" :help-href="property.helpHref" />
    <input :id="id" type="checkbox" v-model="obj[property.prop]" class="self-center" />
  </div>

  <div v-else-if="['text', 'number', 'lookup', 'eeaDatetime', 'textarea'].includes(property.type)">
    <FieldLabel class="font-bold" :for="id" :label="property.label" :help="property.help" :help-href="property.helpHref" />
    <input v-if="property.type == 'text' || property.type == 'number'" :id="id" :type="property.type" class="input w-full" v-model="obj[property.prop]" :placeholder="property.placeholder" :aria-required="required" />
    <select v-else-if="property.type == 'lookup'" :id="id" v-model="obj[property.prop_id]" class="select w-full" :aria-required="required">
      <!-- An optional lookup can be cleared again once set. -->
      <option v-if="!required" :value="null">(none)</option>
      <!-- ?? []: a plugin-contributed lookup can resolve to nothing when the
           plugin owning the data is absent or refused by permission. -->
      <option v-for="o in lookups?.[property.lookup] ?? []" :key="o.value" :value="o.value">{{ o.label }}</option>
    </select>
    <DatetimePicker v-else-if="property.type == 'eeaDatetime'" :id="id" v-model="obj[property.prop]" />
    <textarea v-else :id="id" class="input w-full" v-model="obj[property.prop]" :placeholder="property.placeholder" :aria-required="required" rows="3"></textarea>
  </div>
</template>
