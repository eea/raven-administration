<script setup>
import { ref, watch } from "vue";
const props = defineProps({
  show: Boolean,
  scalingpoint: Object
});

const emit = defineEmits(["save", "close"]);
const obj = ref({});

watch(
  () => props.show,
  () => (obj.value = Object.assign({}, props.scalingpoint))
);

const onSave = () => {
  obj.value.current_timestamp = props.scalingpoint.timestamp;
  emit("save", Object.assign({}, obj.value));
};
</script>

<template>
  <side-bar-crud :show="show" @cancel="$emit('close')" @commit="onSave">
    <div class="mb-4 font-bold text-base border-b">Required</div>
    <div class="mb-2">
      <label for="scale-ledit-zero-point" class="block font-bold">Zero point:</label>
      <input id="scale-ledit-zero-point" type="number" class="input w-72" v-model="obj.zero_point" placeholder="float: Zero point value" />
    </div>
    <div class="mb-2">
      <label for="scale-ledit-span-value" class="block font-bold">Span value:</label>
      <input id="scale-ledit-span-value" type="number" class="input w-72" v-model="obj.span_value" placeholder="float: Span value" />
    </div>
    <div class="mb-2">
      <label for="scale-ledit-gas-concentration" class="block font-bold">Gas concentration:</label>
      <input id="scale-ledit-gas-concentration" type="number" class="input w-72" v-model="obj.gas_concentration" placeholder="float: Gas concentration" />
    </div>
    <div class="mb-2">
      <div class="font-bold">Timestamp:</div>
      <n-datetime v-model="obj.timestamp" class="w-72!" />
    </div>
  </side-bar-crud>
</template>
<style></style>
