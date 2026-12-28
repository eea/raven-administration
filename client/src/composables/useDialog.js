/**
 * What every dialog needs besides its looks: focus moves in when it opens and back when
 * it closes, Tab stays inside, and Escape closes the topmost dialog only.
 */
import { nextTick, onBeforeUnmount, watch } from "vue";

const FOCUSABLE = "a[href], button:not(:disabled), input:not(:disabled):not([type=hidden]), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex='-1'])";

const stack = [];

const focusable = (el) => [...el.querySelectorAll(FOCUSABLE)].filter((e) => e.getClientRects().length > 0);

const onKeydown = (event) => {
  const top = stack[stack.length - 1];
  if (!top || event.defaultPrevented) return;
  const el = top.el.value;
  if (event.key === "Escape") {
    // The date picker's calendar is outside the dialog and closes on Escape itself.
    if (document.querySelector(".dp__menu")) return;
    event.preventDefault();
    top.onEscape();
  } else if (event.key === "Tab" && el) {
    const items = focusable(el);
    const active = document.activeElement;
    if (!items.length) {
      event.preventDefault();
      el.focus();
    } else if (event.shiftKey && (active === items[0] || active === el)) {
      event.preventDefault();
      items[items.length - 1].focus();
    } else if (!event.shiftKey && active === items[items.length - 1]) {
      event.preventDefault();
      items[0].focus();
    } else if (active === document.body) {
      event.preventDefault();
      items[0].focus();
    }
  }
};

/**
 * @param {Ref<HTMLElement>} el the dialog box; needs tabindex="-1"
 * @param {() => boolean} isOpen
 * @param {() => void} onEscape
 * @param {() => HTMLElement} initial what gets focus first; default the first field, else the box
 */
export default function useDialog(el, isOpen, onEscape, initial = null) {
  const entry = { el, onEscape };
  let before = null;

  const open = async () => {
    if (stack.includes(entry)) return;
    before = document.activeElement;
    if (!stack.length) window.addEventListener("keydown", onKeydown);
    stack.push(entry);
    await nextTick();
    if (!el.value || el.value.contains(document.activeElement)) return;
    const field = initial?.() ?? el.value.querySelector("input:not(:disabled):not([type=hidden]):not([type=file]):not([readonly]), select:not(:disabled), textarea:not(:disabled)");
    (field ?? el.value).focus({ preventScroll: true });
  };

  const close = () => {
    const i = stack.indexOf(entry);
    if (i < 0) return;
    stack.splice(i, 1);
    if (!stack.length) window.removeEventListener("keydown", onKeydown);
    if (before?.isConnected) before.focus({ preventScroll: true });
    before = null;
  };

  watch(isOpen, (v) => (v ? open() : close()), { immediate: true, flush: "post" });
  onBeforeUnmount(close);
}
