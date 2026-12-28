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

const title = computed(() => {
  return props.isEdit ? "Edit User" : "Add User";
});

watch(
  () => props.show,
  () => {
    if (!props.selectedValue) {
      obj.value = { name: "", username: "", password: "", groups: [] };
    } else {
      obj.value = { ...props.selectedValue, password: "" };
    }
  }
);

const onSave = () => {
  const o = {
    ...obj.value,
    groups: [...obj.value.groups]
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
        <div>
          <label for="users-crud-name" class="font-bold">Name</label>
          <br />
          <input id="users-crud-name" class="input w-full" v-model="obj.name" placeholder="The fullname of the user" />
        </div>

        <div>
          <label for="users-crud-username" class="font-bold">Username</label>
          <br />
          <input id="users-crud-username" class="input w-full" v-model="obj.username" placeholder="A unique username" />
        </div>

        <div>
          <label for="users-crud-password" class="font-bold">Password</label>
          <br />
          <input id="users-crud-password" type="password" class="input w-full" v-model="obj.password" :placeholder="obj.id ? 'Leave empty to keep current password' : 'A password'" autocomplete="new-password" />
        </div>

        <div>
          <label for="users-crud-groups" class="font-bold">Groups</label>
          <br />
          <select id="users-crud-groups" class="input w-full" v-model="obj.groups" multiple size="5">
            <option v-for="g in options?.lookups?.groups" :key="g.value" :value="g.value">{{ g.label }}</option>
          </select>
        </div>
      </div>

      <!-- BUTTONS -->
      <div class="flex justify-end gap-4">
        <button type="button" class="button button-primary" :disabled="saving || (!obj.name || !obj.username)" @click="onSave">Save</button>
        <button class="button" @click="onClose">Cancel</button>
      </div>
    </div>
  </popup>
</template>
