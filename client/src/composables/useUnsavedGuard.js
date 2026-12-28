/**
 * Asks before unsaved work is lost by going to another page, or by closing or
 * reloading the browser tab. Use inside a page or a component on it.
 */
import { inject, onBeforeUnmount, onMounted } from "vue";
import { matchedRouteKey, onBeforeRouteLeave } from "vue-router";
import ask from "../helpers/ask";

export const askDiscard = () =>
  ask({ title: "Discard changes?", text: "What you have changed has not been saved.", okText: "Discard", cancelText: "Keep editing", danger: true });

export default function useUnsavedGuard(isDirty) {
  const onBeforeUnload = (event) => {
    if (isDirty()) event.preventDefault();
  };
  onMounted(() => window.addEventListener("beforeunload", onBeforeUnload));
  onBeforeUnmount(() => window.removeEventListener("beforeunload", onBeforeUnload));
  // Dialogs outside the page (the menu's) have no route to leave.
  if (inject(matchedRouteKey, null)?.value) onBeforeRouteLeave(async () => (isDirty() ? await askDiscard() : true));
}
