<script setup>
/**
 * The brand tile in the sidebar and on the login page. Size and rounding come from the
 * caller's class. Shows the built-in Raven icon, or the logo from the branding store:
 * as a white shape on the palette's gradient (logoFollowPalette), or in its own colours.
 */
import { computed, ref, watchEffect } from "vue";
import { branding } from "../helpers/branding";
import { brandGlyph } from "../helpers/brandGlyph";
import IconLogo from "~icons/tabler/feather";

defineProps({ iconClass: { type: String, default: "text-lg" } });

// The logo as a white glyph with its own background keyed out (helpers/brandGlyph.js);
// the raw image until that is ready, or if it cannot be extracted.
const glyph = ref("");
watchEffect(() => {
  const src = branding.logoFollowPalette ? branding.logo : "";
  glyph.value = src;
  if (!src) return;
  brandGlyph(src)
    .then((g) => {
      if (branding.logo === src) glyph.value = g;
    })
    .catch(() => {});
});

const maskStyle = computed(() => {
  const mask = `url("${glyph.value}") center / 70% no-repeat`;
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
