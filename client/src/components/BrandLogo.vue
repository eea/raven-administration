<script setup>
/**
 * The brand tile in the sidebar and on the login page. Size and rounding come from the
 * caller's class. Shows the built-in Raven icon, or the logo from the branding store:
 * as a white shape on the palette's gradient (logoFollowPalette), or in its own colours.
 */
import { computed } from "vue";
import { branding } from "../helpers/branding";
import IconLogo from "~icons/tabler/feather";

defineProps({ iconClass: { type: String, default: "text-lg" } });

const maskStyle = computed(() => {
  const mask = `url("${branding.logo}") center / 70% no-repeat`;
  return { mask, WebkitMask: mask };
});
</script>

<template>
  <div v-if="branding.logo && !branding.logoFollowPalette" class="grid place-items-center overflow-hidden shadow-none!">
    <img :src="branding.logo" alt="" class="size-full object-contain" />
  </div>
  <div v-else class="logo grid place-items-center text-white">
    <span v-if="branding.logo" class="size-full bg-white" :style="maskStyle" />
    <IconLogo v-else :class="iconClass" />
  </div>
</template>

<style scoped>
.logo {
  background: var(--logo-bg);
}
</style>
