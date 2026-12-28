<script setup>
import { ref, watch, computed } from "vue";
import Popup from "../../../components/Popup.vue";

const props = defineProps({
  // While the row is being saved: a second click would send it twice.
  saving: Boolean,
  show: Boolean,
  isEdit: Boolean,
  options: Object,
  selectedValue: {
    type: Object,
    default: null
  }
});

const emit = defineEmits(["close", "save"]);

const obj = ref(null);

// Collect plugin-declared group permissions from registered runtime plugins
const pluginPermissions = computed(() =>
  Object.values(window.__ravenPlugins || {}).flatMap((p) => p.groupPermissions || [])
);

const title = computed(() => {
  return props.isEdit ? "Edit Group" : "Add Group";
});

watch(
  () => props.show,
  () => {
    if (!props.selectedValue) {
      obj.value = {
        name: "",
        management: false,
        data: false,
        exporting: false,
        processing: false,
        qualitycontrol: false,
        importing: false,
        users: false,
        allnetworks: false,
        networks: [],
        plugin_permissions: {}
      };
    } else {
      obj.value = { ...props.selectedValue, plugin_permissions: { ...(props.selectedValue.plugin_permissions || {}) } };
    }
  }
);

const togglePluginPerm = (key) => {
  const pp = { ...(obj.value.plugin_permissions || {}) };
  pp[key] = !pp[key];
  obj.value.plugin_permissions = pp;
};

const onSave = () => {
  const o = {
    ...obj.value,
    networks: [...(obj.value.networks || [])]
  };
  emit("save", o);
};

const onClose = () => {
  emit("close");
};
</script>

<template>
  <popup :title="title" :show="show" @on-close="onClose" guard class="w-150">
    <div class="flex flex-col gap-4 h-full" v-if="obj">
      <div class="flex flex-col gap-4 text-sm mt-4">
        <div class="mb-4 font-bold text-base border-b border-nord4">Required</div>

        <div>
          <label for="groups-crud-name" class="font-bold">Name</label>
          <br />
          <input id="groups-crud-name" class="input w-full" v-model="obj.name" placeholder="A unique group name" />
        </div>

        <div class="mt-2 flex cursor-pointer hover:bg-gray-50 p-1 select-none">
          <label for="access-groups-management" class="font-bold self-center flex-1">Management:</label>
          <input id="access-groups-management" type="checkbox" v-model="obj.management" class="self-center" />
        </div>

        <div class="flex cursor-pointer hover:bg-gray-50 p-1 select-none">
          <label for="access-groups-data" class="font-bold self-center flex-1">Data:</label>
          <input id="access-groups-data" type="checkbox" v-model="obj.data" class="self-center" />
        </div>

        <div class="flex cursor-pointer hover:bg-gray-50 p-1 select-none">
          <label for="access-groups-exporting" class="font-bold self-center flex-1">EEA dataflow:</label>
          <input id="access-groups-exporting" type="checkbox" v-model="obj.exporting" class="self-center" />
        </div>

        <div class="flex cursor-pointer hover:bg-gray-50 p-1 select-none">
          <label for="access-groups-processing" class="font-bold self-center flex-1">Processing:</label>
          <input id="access-groups-processing" type="checkbox" v-model="obj.processing" class="self-center" />
        </div>

        <div class="flex cursor-pointer hover:bg-gray-50 p-1 select-none">
          <label for="access-groups-qualitycontrol" class="font-bold self-center flex-1">Quality control:</label>
          <input id="access-groups-qualitycontrol" type="checkbox" v-model="obj.qualitycontrol" class="self-center" />
        </div>

        <div class="flex cursor-pointer hover:bg-gray-50 p-1 select-none">
          <label for="access-groups-importing" class="font-bold self-center flex-1">Importing:</label>
          <input id="access-groups-importing" type="checkbox" v-model="obj.importing" class="self-center" />
        </div>

        <div class="flex cursor-pointer hover:bg-gray-50 p-1 select-none">
          <label for="access-groups-users" class="font-bold self-center flex-1">Users:</label>
          <input id="access-groups-users" type="checkbox" v-model="obj.users" class="self-center" />
        </div>

        <div class="mt-3 mb-1 flex cursor-pointer hover:bg-gray-50 p-1 select-none">
          <label for="access-groups-allnetworks" class="font-bold self-center flex-1">All networks:</label>
          <input id="access-groups-allnetworks" type="checkbox" v-model="obj.allnetworks" class="self-center" />
        </div>

        <div>
          <label for="groups-crud-networks" class="font-bold">Networks</label>
          <br />
          <select id="groups-crud-networks" class="select w-full" v-model="obj.networks" multiple size="10" :disabled="obj.allnetworks">
            <option v-for="t in options?.lookups?.networks" :key="t.value" :value="t.value">{{ t.label }}</option>
          </select>
        </div>

        <!-- Plugin permissions — populated dynamically by installed plugins -->
        <template v-if="pluginPermissions.length">
          <div class="mt-2 font-bold text-base border-b border-nord4">Plugin Permissions</div>
          <div
            v-for="perm in pluginPermissions"
            :key="perm.key"
            class="flex cursor-pointer hover:bg-gray-50 p-1 select-none"
          >
            <label :for="`access-groups-plugin-${perm.key}`" class="font-bold self-center flex-1">{{ perm.label }}:</label>
            <input :id="`access-groups-plugin-${perm.key}`" type="checkbox" :checked="obj.plugin_permissions?.[perm.key]" @change="togglePluginPerm(perm.key)" class="self-center" />
          </div>
        </template>
      </div>

      <!-- BUTTONS -->
      <div class="flex justify-end gap-4">
        <button type="button" class="button button-primary" :disabled="saving || (!obj.name)" @click="onSave">Save</button>
        <button class="button" @click="onClose">Cancel</button>
      </div>
    </div>
  </popup>
</template>
