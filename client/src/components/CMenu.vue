<script setup>
import { ref, onMounted, onUnmounted, onUpdated, nextTick } from "vue";

const emit = defineEmits(["on-click", "click-outside"]);

const visible = ref(false);
const menu = ref(null);
const menuStyle = ref({ top: "0px", left: "0px" });
const menuData = ref(null);

// Gap kept between the menu and the viewport edge.
const MARGIN = 8;

// A menu shorter than this is not worth scrolling — fall back to the full viewport height.
const MIN_SCROLL_HEIGHT = 160;

// The items are written by the views and by plugins, as elements with a click handler.
// Making them menu items here gives all of them the keyboard and a role.
const items = () => [...(menu.value?.querySelectorAll(".cmenu-item, .cursor-pointer") ?? [])].filter((el) => el.getClientRects().length > 0);
const markItems = () => {
  for (const el of items()) {
    if (el.matches("input, label")) continue;
    if (!el.hasAttribute("role")) el.setAttribute("role", "menuitem");
    if (!el.hasAttribute("tabindex")) el.setAttribute("tabindex", "-1");
  }
};
onUpdated(markItems);

let opener = null;
const restoreFocus = () => {
  if (opener?.isConnected && (menu.value?.contains(document.activeElement) || document.activeElement === document.body)) opener.focus({ preventScroll: true });
  opener = null;
};

// at: { x, y }, for a menu opened with the keyboard or a button instead of the pointer.
const showMenu = async (data, event, at = null) => {
  event.preventDefault();
  event.stopPropagation(); // Prevent click from bubbling to document listener
  if (!visible.value) opener = document.activeElement;
  visible.value = true;
  menuData.value = data;

  const { x, y } = at ?? pointOf(event);

  // Initially position the menu off-screen to get true dimensions without constraints.
  // The measurement has to happen before any max-height is applied, otherwise the
  // fits-below / flip-above decision below is made against an already-clamped height.
  menuStyle.value = { left: "0px", top: "0px", visibility: "hidden" };

  // Wait for menu to render
  await nextTick();

  // Get actual menu dimensions
  const menuRect = menu.value?.getBoundingClientRect();
  if (!menuRect) return;

  const menuWidth = menuRect.width;
  const menuHeight = menuRect.height;
  const viewportWidth = window.innerWidth;
  const viewportHeight = window.innerHeight;

  let posX = x;

  // Adjust horizontal position if menu would overflow right edge
  if (x + menuWidth > viewportWidth) {
    posX = viewportWidth - menuWidth - 10;
  }

  // Ensure menu doesn't overflow left edge
  if (posX < 0) {
    posX = 10;
  }

  // Vertical placement: choose a side by how much room it has, rather than clamping the
  // menu to an edge. A menu taller than the viewport used to be pinned to top: 10px with
  // no way to reach the items below the fold — the nilu-qa plugin contributes 36 QA flags
  // to the Validate menu, roughly 1100px, so this is the normal case on a laptop.
  const below = viewportHeight - y - MARGIN;
  const above = y - MARGIN;

  let posY;
  let maxH = null;

  if (menuHeight <= below) {
    posY = y; // fits below the cursor
  } else if (menuHeight <= above) {
    posY = y - menuHeight; // flip above the cursor
  } else if (below >= above) {
    posY = y; // scroll, opening downwards
    maxH = below;
  } else {
    posY = MARGIN; // scroll, ending at the cursor
    maxH = above;
  }

  // Cursor near the vertical middle of a short window: neither side is usable, so take
  // the whole viewport instead of offering a 40px-tall scroller.
  if (maxH !== null && maxH < MIN_SCROLL_HEIGHT) {
    posY = MARGIN;
    maxH = viewportHeight - 2 * MARGIN;
  }

  menuStyle.value = {
    left: `${posX}px`,
    top: `${posY}px`,
    visibility: "visible",
    ...(maxH === null ? {} : { maxHeight: `${maxH}px` })
  };

  await nextTick();
  markItems();
  menu.value?.focus({ preventScroll: true });
};

// Enter or Space on a button gives a click without a position: use the button's.
const pointOf = (event) => {
  if (event.clientX || event.clientY) return { x: event.clientX, y: event.clientY };
  const r = (event.currentTarget ?? event.target)?.getBoundingClientRect?.();
  return r ? { x: r.left, y: r.bottom } : { x: 0, y: 0 };
};

const hideMenu = (event) => {
  if (!menu.value || (event && menu.value.contains(event.target))) {
    return;
  }
  if (!visible.value) return;
  restoreFocus();
  visible.value = false;
  emit("click-outside");
};

const handleAction = (action) => {
  if (!menuData.value) return;
  restoreFocus();
  emit("on-click", { action, data: menuData.value });
  visible.value = false;
};

const onKeydown = (event) => {
  if (!visible.value) return;
  const typing = event.target.matches?.("input, textarea, select");
  if (["ArrowDown", "ArrowUp"].includes(event.key) || (!typing && ["Home", "End"].includes(event.key))) {
    const list = items().filter((el) => el.hasAttribute("tabindex"));
    if (!list.length) return;
    event.preventDefault();
    const i = list.indexOf(document.activeElement);
    const next = { ArrowDown: (i + 1) % list.length, ArrowUp: i <= 0 ? list.length - 1 : i - 1, Home: 0, End: list.length - 1 }[event.key];
    list[next].focus();
    return;
  }
  if ((event.key === "Enter" || event.key === " ") && !typing) {
    if (event.target.getAttribute?.("role") !== "menuitem" || event.target.matches("button, a")) return;
    event.preventDefault();
    event.target.click();
    return;
  }
  if (event.key !== "Escape" && event.key !== "Tab") return;
  event.preventDefault(); // Escape closes the menu, not the dialog it was opened in
  restoreFocus();
  // Deliberately not hideMenu(): its "target is inside the menu" guard exists to keep a
  // click on a menu item from closing the menu before the item handler runs, but it would
  // also swallow Escape pressed in a menu's filter input — the one place it matters most.
  visible.value = false;
  emit("click-outside");
};

onMounted(() => {
  document.addEventListener("click", hideMenu);
  document.addEventListener("scroll", hideMenu, true);
  document.addEventListener("keydown", onKeydown);
});

onUnmounted(() => {
  document.removeEventListener("click", hideMenu);
  document.removeEventListener("scroll", hideMenu, true);
  document.removeEventListener("keydown", onKeydown);
});

defineExpose({ showMenu, hideMenu });
</script>

<template>
  <!-- overflow-y-auto pairs with the maxHeight showMenu() may set. The capture-phase
       scroll -> hideMenu listener is guarded by menu.contains(target), and contains() is
       true for the node itself, so scrolling the menu does not dismiss it. -->
  <div ref="menu" v-if="visible" role="menu" tabindex="-1" class="cmenu outline-none rounded-xl ring-1 ring-nord0/8 shadow-pop bg-white/95 backdrop-blur-md fixed z-1000 flex flex-col p-1.5 text-[0.93rem] overflow-y-auto min-w-48" :style="menuStyle">
    <slot :handleAction="handleAction" />
  </div>
</template>
