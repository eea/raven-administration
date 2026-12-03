import { reactive } from "vue";

export const branding = reactive({
  appName: "Raven4",
  subtitle: "Administration",
  tabTitle: "Raven",
  // Custom images (data URLs), set by the raven-branding plugin. Empty = the built-in Raven icon.
  // With *FollowPalette the image is used as a one-colour shape, drawn white on the palette's
  // --logo-bg tile (components/BrandLogo.vue, helpers/palette.js applyFavicon).
  logo: "",
  logoFollowPalette: false,
  favicon: "",
  faviconFollowPalette: false,
});

// Expose globally so standalone runtime-loaded plugin scripts can write to the reactive store
window.__ravenBranding = branding;
