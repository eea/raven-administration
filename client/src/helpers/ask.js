/**
 * Ask the user a yes/no question in Raven's own dialog (ConfirmHost in App.vue):
 *
 *   if (!(await ask({ title: "Delete file", text: name, okText: "Delete", danger: true }))) return;
 */
import { ref } from "vue";

export const question = ref(null);

export const answer = (ok) => {
  const q = question.value;
  question.value = null;
  q?.resolve(ok);
};

export default function ask(options) {
  answer(false); // a question still open is answered no
  return new Promise((resolve) => (question.value = { ...options, resolve }));
}
