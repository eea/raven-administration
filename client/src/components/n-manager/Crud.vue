<script setup>
import { computed, ref, watch } from "vue";
import { format } from "date-fns";
import Popup from "../Popup.vue";
import DatetimePicker from "../DatetimePicker.vue";
import FieldLabel from "./FieldLabel.vue";

const props = defineProps({
  show: Boolean,
  isEdit: Boolean,
  options: Object,
  selectedValue: {
    type: Object,
    default: null
  }
});

const emit = defineEmits(["close", "save"]);

const obj = ref({});
// Set when the user clicks the disabled Save: from then on (and always when editing an
// existing record) the empty required fields are outlined.
const triedSave = ref(false);

watch(
  () => props.show,
  () => {
    triedSave.value = false;
    if (!props.selectedValue) {
      obj.value = props.options.properties.reduce((a, v) => ({ ...a, [v.prop]: v.default }), {});
    } else {
      obj.value = Object.assign({}, props.selectedValue);

      // Convert string datetime values to Date objects for DatetimePicker
      props.options.properties
        .filter((p) => p.type === "eeaDatetime")
        .forEach((p) => {
          if (obj.value[p.prop] && typeof obj.value[p.prop] === "string") {
            obj.value[p.prop] = new Date(obj.value[p.prop]);
          }
        });
    }
  }
);

// `required` is a boolean, or a function of the record being edited for a field that
// is only required in some cases (e.g. kerb distance for a traffic sampling point).
// The field then moves between the Required and Optional sections as the record changes.
const isRequired = (p) => (typeof p.required === "function" ? !!p.required(obj.value ?? {}) : !!p.required);

const cmp_required_properties = computed(() => {
  if (!props.options.properties) return [];
  return props.options.properties.filter((p) => isRequired(p) && p.type != "gridOnly");
});

const cmp_optional_properties = computed(() => {
  if (!props.options.properties) return [];
  return props.options.properties.filter((p) => !isRequired(p) && p.type != "gridOnly");
});

const handleSave = () => {
  const saveData = Object.assign({}, obj.value);

  // Convert Date objects back to strings for API
  props.options.properties
    .filter((p) => p.type === "eeaDatetime")
    .forEach((p) => {
      if (saveData[p.prop] instanceof Date) {
        saveData[p.prop] = format(saveData[p.prop], "yyyy-MM-dd HH:00");
      }
    });

  emit("save", saveData);
};

const handleClose = () => {
  emit("close");
};

const title = computed(() => {
  const entityName = props.options?.entityName || "Item";
  return props.isEdit ? `Edit ${entityName}` : `Create ${entityName}`;
});

// A checkbox is never missing (unchecked is a value); 0 is a valid number.
const isMissing = (p) => {
  if (p.type === "checkbox") return false;
  const value = obj.value[p.prop] ?? obj.value[p.prop_id];
  return value === null || value === undefined || value === "";
};

// Required fields still empty, by label: the Save button says which.
const missingRequired = computed(() => cmp_required_properties.value.filter(isMissing).map((p) => p.label));

const isFormValid = computed(() => missingRequired.value.length === 0);

const showMissing = computed(() => props.isEdit || triedSave.value);
const missingText = computed(() => "Fill in the required fields: " + missingRequired.value.join(", "));
</script>

<template>
  <popup :show="show" :title="title" @on-close="handleClose" class="max-w-6xl w-full">
    <!-- Content Section with Scrollbar -->
    <div class="overflow-y-auto pr-2 max-h-[60vh]">
      <div class="flex gap-6" :class="options.showRequiredAndoptionalSideBySideInCrud ? 'flex-row' : 'flex-col'">
        <div class="flex-1">
          <div class="mb-4 font-bold text-lg border-b border-nord4">Required</div>

          <div class="mb-2" v-for="p in cmp_required_properties">
            <div v-if="!p.enableInEdit && p.type != 'gridOnly' && isEdit">
              <FieldLabel class="font-bold" :label="p.label" :help="p.help" :help-href="p.helpHref" />
              <input class="input w-full" v-model="obj[p.prop]" :disabled="true" />
            </div>

            <div v-else :class="{ 'crud-missing': showMissing && isMissing(p) }">
              <div v-if="p.type == 'text' || p.type == 'number'">
                <FieldLabel class="font-bold" :label="p.label" :help="p.help" :help-href="p.helpHref" />
                <input :type="p.type" class="input w-full" v-model="obj[p.prop]" :placeholder="p.placeholder" />
              </div>
              <div v-else-if="p.type == 'checkbox'" class="mb-2 flex cursor-pointer hover:bg-gray-50 p-1">
                <FieldLabel class="font-bold self-center flex-1" @click="obj[p.prop] = !obj[p.prop]"
                            :label="p.label" :help="p.help" :help-href="p.helpHref" />
                <input type="checkbox" v-model="obj[p.prop]" class="self-center" />
              </div>
              <div v-else-if="p.type == 'lookup'">
                <FieldLabel class="font-bold" :label="p.label" :help="p.help" :help-href="p.helpHref" />
                <select v-model="obj[p.prop_id]" class="select w-full">
                  <!-- ?? []: a plugin-contributed lookup can resolve to nothing when the
                       plugin owning the data is absent or refused by permission. -->
                  <option v-for="p in options.lookups?.[p.lookup] ?? []" :key="p.value" :value="p.value">{{ p.label }}</option>
                </select>
              </div>
              <div v-else-if="p.type == 'eeaDatetime'">
                <FieldLabel class="font-bold" :label="p.label" :help="p.help" :help-href="p.helpHref" />
                <DatetimePicker v-model="obj[p.prop]" />
              </div>
              <div v-else-if="p.type == 'textarea'">
                <FieldLabel class="font-bold" :label="p.label" :help="p.help" :help-href="p.helpHref" />
                <textarea class="input w-full" v-model="obj[p.prop]" :placeholder="p.placeholder" rows="3"></textarea>
              </div>
            </div>
          </div>
        </div>

        <div class="flex-1">
          <div class="mb-4 font-bold text-lg border-b border-nord4" v-if="cmp_optional_properties.length > 0">Optional</div>

          <div class="mb-2" v-for="p in cmp_optional_properties">
            <div v-if="!p.enableInEdit && p.type != 'gridOnly' && isEdit">
              <FieldLabel class="font-bold" :label="p.label" :help="p.help" :help-href="p.helpHref" />
              <input class="input w-full" v-model="obj[p.prop]" :disabled="true" />
            </div>

            <div v-else>
              <div v-if="p.type == 'text' || p.type == 'number'">
                <FieldLabel class="font-bold" :label="p.label" :help="p.help" :help-href="p.helpHref" />
                <input :type="p.type" class="input w-full" v-model="obj[p.prop]" :placeholder="p.placeholder" />
              </div>
              <div v-else-if="p.type == 'checkbox'" class="mb-2 flex cursor-pointer hover:bg-gray-50 p-1">
                <FieldLabel class="font-bold self-center flex-1" @click="obj[p.prop] = !obj[p.prop]"
                            :label="p.label" :help="p.help" :help-href="p.helpHref" />
                <input type="checkbox" v-model="obj[p.prop]" class="self-center" />
              </div>
              <div v-else-if="p.type == 'lookup'">
                <FieldLabel class="font-bold" :label="p.label" :help="p.help" :help-href="p.helpHref" />
                <select v-model="obj[p.prop_id]" class="select w-full">
                  <!-- An optional lookup can be cleared again once set. -->
                  <option :value="null">(none)</option>
                  <!-- ?? []: a plugin-contributed lookup can resolve to nothing when the
                       plugin owning the data is absent or refused by permission. -->
                  <option v-for="p in options.lookups?.[p.lookup] ?? []" :key="p.value" :value="p.value">{{ p.label }}</option>
                </select>
              </div>
              <div v-else-if="p.type == 'eeaDatetime'">
                <FieldLabel class="font-bold" :label="p.label" :help="p.help" :help-href="p.helpHref" />
                <DatetimePicker v-model="obj[p.prop]" />
              </div>
              <div v-else-if="p.type == 'textarea'">
                <FieldLabel class="font-bold" :label="p.label" :help="p.help" :help-href="p.helpHref" />
                <textarea class="input w-full" v-model="obj[p.prop]" :placeholder="p.placeholder" rows="3"></textarea>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Footer Section (Always Visible) -->
    <div class="border-t border-gray-300 mt-4"></div>
    <div class="flex justify-end items-center pt-2 gap-4">
      <span v-if="!isFormValid" class="text-sm text-nord3 mr-auto">{{ missingText }}</span>
      <!-- A disabled button gets no mouse events, so the hover text and the click that
           outlines the empty fields sit on a wrapper. -->
      <span :title="isFormValid ? '' : missingText" @click="triedSave = !isFormValid || triedSave">
        <button class="button" @click="handleSave" :disabled="!isFormValid">Save</button>
      </span>
      <button class="button" @click="handleClose">Cancel</button>
    </div>
  </popup>
</template>

<style>
.crud-missing :is(input, select, textarea) {
  border-color: var(--color-nord11);
}
</style>
