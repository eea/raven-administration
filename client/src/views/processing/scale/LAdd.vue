<script setup>
import { ref, watch } from "vue";
const props = defineProps({
  show: Boolean,
  obj: Object
});

const _obj = ref({});

watch(
  () => props.show,
  () => {
    _obj.value = Object.assign({}, props.obj);
  }
);
</script>

<template>
  <side-bar-crud :show="show" @cancel="$emit('close')" @commit="$emit('save', Object.assign({}, _obj))">
    <div class="mb-4 font-bold text-base border-b">Required</div>
    <div class="mb-2">
      <label for="scale-ladd-zero-point" class="block font-bold">Zero point:</label>
      <input id="scale-ladd-zero-point" type="number" class="input w-72" v-model="_obj.zero_point" placeholder="float: Zero point value" />
    </div>
    <div class="mb-2">
      <label for="scale-ladd-span-value" class="block font-bold">Span value:</label>
      <input id="scale-ladd-span-value" type="number" class="input w-72" v-model="_obj.span_value" placeholder="float: Span value" />
    </div>
    <div class="mb-2">
      <label for="scale-ladd-gas-concentration" class="block font-bold">Gas concentration:</label>
      <input id="scale-ladd-gas-concentration" type="number" class="input w-72" v-model="_obj.gas_concentration" placeholder="float: Gas concentration" />
    </div>
    <div class="mb-2">
      <div class="font-bold">Timestamp:</div>
      <n-datetime v-model="_obj.timestamp" class="w-72!" />
    </div>
  </side-bar-crud>
</template>
<style></style>
