/**
 * Follows background imports (POST /api/imports/observations with background=1)
 * until they end, and says how they ended wherever the user is in the app.
 *
 * Pending ids live in sessionStorage, so a page reload resumes the watch. Polls
 * with plain axios, not helpers/request, so a poll neither flashes the progress
 * bar nor shows an error message of its own.
 */
import axios from "axios";
import Eventy from "./eventy";

const KEY = "raven_pending_imports";
const POLL_MS = 5000;
let timer = null;

const pending = () => {
  try {
    return JSON.parse(sessionStorage.getItem(KEY) || "[]");
  } catch {
    return [];
  }
};
const save = (ids) => sessionStorage.setItem(KEY, JSON.stringify(ids));

export const describe = (r) => {
  const what = r.file_name || r.endpoint;
  if (r.status === "success") {
    const n = (x) => (x ?? 0).toLocaleString();
    return { type: "success", msg: `Import of ${what} finished: ${n(r.inserted)} inserted, ${n(r.updated)} updated.` };
  }
  if (r.status === "failed") return { type: "error", msg: `Import of ${what} failed: ${r.error}` };
  return { type: "warning", msg: `Import of ${what} was interrupted: ${r.error}` };
};

const poll = async () => {
  const ids = pending();
  if (!ids.length) {
    clearInterval(timer);
    timer = null;
    return;
  }
  const still = [];
  for (const id of ids) {
    try {
      const { data: r } = await axios.get(`/api/imports/log/${id}`);
      if (r.status === "queued" || r.status === "running") {
        still.push(id);
        continue;
      }
      const { type, msg } = describe(r);
      Eventy.showHideMessage(msg, type, type === "success" ? 10000 : 60000);
    } catch (e) {
      // Signed out or the API is restarting: keep it, unless the row is gone.
      if (e?.response?.status !== 404) still.push(id);
    }
  }
  save(still);
  Eventy.emit("import-log-updated");
};

const ensureTimer = () => {
  if (!timer && pending().length) timer = setInterval(poll, POLL_MS);
};

const ImportWatcher = {
  watch(id) {
    save([...new Set([...pending(), id])]);
    ensureTimer();
  },
  resume: ensureTimer
};

export default ImportWatcher;
