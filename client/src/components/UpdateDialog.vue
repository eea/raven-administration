<script setup>
// "New version available" -> this dialog. With the opt-in updater container (Docker
// Compose, see README "Updating from the web page") a user with Management and All
// networks can update from here; everyone else, and every install without the
// updater, gets the manual commands.
import { computed, nextTick, onUnmounted, ref, watch } from "vue";
import axios from "axios";
import { jwtDecode } from "jwt-decode";
import Popup from "./Popup.vue";
import Auth from "../helpers/auth";

const props = defineProps({
  show: Boolean,
  version: { type: Object, default: () => ({}) }
});
const emit = defineEmits(["close"]);

const CHANGELOG = "https://github.com/eea/raven-administration/blob/raven-v4/CHANGELOG.md";
const README_UPGRADE = "https://github.com/eea/raven-administration/blob/raven-v4/README.md#upgrading";

const status = ref(null);       // /api/misc/update/status, or null before it answers
const backupDone = ref(false);
const phase = ref("idle");      // idle | starting | running | restarting | done | failed
const error = ref("");
let timer = null;

const target = computed(() => props.version?.latest);
const tag = computed(() => (target.value ? `v.${target.value}` : ""));

// Same claims as the API checks; asking without them would land on /forbidden.
const mayUpdate = computed(() => {
  try {
    const jwt = jwtDecode(Auth.getToken() || "");
    return !!(jwt.management && jwt.allnetworks);
  } catch {
    return false;
  }
});

// Plain axios, not helpers/request: while Raven restarts every call fails, and those
// failures are expected, not error toasts.
const quiet = async (method, url, data) => (await axios({ method, url, data, timeout: 8000 })).data;

const loadStatus = async () => {
  try {
    status.value = await quiet("get", "/api/misc/update/status");
    return status.value;
  } catch {
    return null;
  }
};

const stop = () => {
  clearInterval(timer);
  timer = null;
};

// While the update runs: the updater's log through the api; once the api is gone, the
// restart; once /api/version answers with the new version, reload into it.
const poll = async () => {
  const s = await loadStatus();
  if (s?.available && s.state === "failed") {
    phase.value = "failed";
    error.value = s.error || "The update failed.";
    return stop();
  }
  if (!s) phase.value = "restarting";
  try {
    const v = await quiet("get", "/api/version");
    if (v.current === target.value && (!s || s.state !== "running")) {
      phase.value = "done";
      stop();
      setTimeout(() => window.location.reload(), 2500);
    }
  } catch {
    phase.value = "restarting";
  }
};

const start = async () => {
  phase.value = "starting";
  error.value = "";
  try {
    status.value = { ...(status.value || {}), ...(await quiet("post", "/api/misc/update", { tag: tag.value })) };
    phase.value = "running";
    timer = setInterval(poll, 2500);
  } catch (e) {
    phase.value = "failed";
    error.value = e.response?.data?.msg || e.message;
  }
};

watch(
  () => props.show,
  async (shown) => {
    if (!shown) return;
    backupDone.value = false;
    error.value = "";
    if (phase.value !== "running" && phase.value !== "restarting") phase.value = "idle";
    status.value = null;
    if (!mayUpdate.value) return;
    const s = await loadStatus();
    // An update started elsewhere (another tab, another admin) is still running.
    if (s?.available && s.state === "running" && !timer) {
      phase.value = "running";
      timer = setInterval(poll, 2500);
    }
  },
  // The menu mounts this dialog together with show=true.
  { immediate: true }
);

onUnmounted(stop);

// Keep the newest log lines in view.
const logBox = ref(null);
watch(
  () => status.value?.log?.at(-1),
  async () => {
    await nextTick();
    if (logBox.value) logBox.value.scrollTop = logBox.value.scrollHeight;
  }
);

const busy = computed(() => ["starting", "running", "restarting"].includes(phase.value));
const close = () => {
  if (!busy.value) emit("close");
};
</script>

<template>
  <popup :show="show" title="New version available" class="max-w-3xl w-full" @on-close="close">
    <div class="space-y-4 text-sm">
      <p>
        Raven <b>{{ version.latest }}</b> is available. This server runs <b>{{ version.current }}</b>.
        <a :href="CHANGELOG" target="_blank" class="text-nord10 underline">What's new</a>
      </p>

      <!-- Update from here -->
      <template v-if="mayUpdate && status?.available">
        <template v-if="phase === 'idle' || phase === 'failed'">
          <p>
            Raven is unavailable for a few minutes while it updates: the server pulls the new version, rebuilds,
            applies database migrations and restarts. Migrations are not rolled back, so take a database backup first.
          </p>
          <label class="flex items-center gap-2 cursor-pointer">
            <input type="checkbox" v-model="backupDone" />
            I have a backup of the database
          </label>
        </template>
        <p v-if="phase === 'running' || phase === 'starting'">Updating to {{ version.latest }}…</p>
        <p v-if="phase === 'restarting'">Raven is restarting. This page reloads when {{ version.latest }} is up.</p>
        <p v-if="phase === 'done'" class="text-nord14 font-semibold">Updated to {{ version.latest }}. Reloading…</p>
        <p v-if="error" class="text-nord11">{{ error }}</p>
        <pre v-if="status?.log?.length && phase !== 'idle'" ref="logBox"
             class="bg-nord6 text-xs p-2 max-h-72 overflow-auto whitespace-pre-wrap">{{ status.log.join("\n") }}</pre>
      </template>

      <!-- Manual -->
      <template v-else>
        <p>To update a Docker Compose installation, run in the raven-admin folder:</p>
        <pre class="bg-nord6 text-xs p-2">git pull
docker compose up -d --build</pre>
        <p>
          Other installations: see
          <a :href="README_UPGRADE" target="_blank" class="text-nord10 underline">Upgrading</a> in the README.
        </p>
        <p v-if="mayUpdate" class="text-nord3">
          {{ status?.reason || "" }} A Docker Compose installation can update from this page by turning on the
          updater (README, "Updating from the web page").
        </p>
      </template>
    </div>

    <div class="flex justify-end gap-4 pt-4">
      <button v-if="mayUpdate && status?.available && (phase === 'idle' || phase === 'failed')"
              class="button button-primary" :disabled="!backupDone" @click="start">Update now</button>
      <button class="button" :disabled="busy" @click="close">Close</button>
    </div>
  </popup>
</template>
