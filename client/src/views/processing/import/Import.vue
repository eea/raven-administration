<script setup>
import { ref } from "vue";
import CommonLayout from "../../../components/CommonLayout.vue";
import ToolBar from "../../../components/ToolBar.vue";
import Container from "../../../components/Container.vue";
import Service from "./service";
import Eventy from "../../../helpers/eventy";
import ImportWatcher from "../../../helpers/import-watcher";
import ImportLogSection from "../importlog/ImportLogSection.vue";

const file = ref(null);
const log = ref(null);

const onUpload = async () => {
  const f = file.value.files[0];
  if (!f) {
    Eventy.showHideMessage("Choose a file first", "warning", 4000);
    return;
  }
  Eventy.showMessage(`Uploading ${f.name}…`, "loading");
  let formData = new FormData();
  formData.append("file", f);
  formData.append("background", "1");
  const r = await Service.upload(formData);
  file.value.value = null;
  if (r?.import_id) ImportWatcher.watch(r.import_id);
  Eventy.showHideMessage(
    `${f.name} uploaded and is being imported in the background. Follow it in the import log ` +
      `below, or leave this page: you will be told when it is done.`,
    "success",
    10000,
  );
  log.value?.reload();
};
</script>

<template>
  <common-layout>
    <tool-bar
      title="Import"
      :show-add="false"
      :show-download="false"
      :show-filter="false"
    />
    <container class="flex flex-col gap-3">
      <div class="flex flex-wrap items-center gap-2">
        <input type="file" aria-label="CSV file" ref="file" accept=".csv" class="input" />
        <button class="button" @click="onUpload()">Upload</button>
        <span class="text-sm text-nord3"
          >Observations CSV (E1a). The import runs in the background; its
          progress and result appear in the log below.</span
        >
      </div>
      <details class="rounded bg-nord7/20 px-3 py-2 text-sm">
        <summary class="cursor-pointer font-bold">CSV format</summary>
        <div class="mt-2">The csv file must contain the following headers:</div>
        <table>
          <tbody>
            <tr>
              <td class="font-bold align-top">sampling_point_id</td>
              <td class="pl-4">
                A valid reference to a
                <a href="/management/samplingpoints">sampling_point_id</a>
              </td>
            </tr>
            <tr>
              <td class="font-bold align-top">begin_position</td>
              <td class="pl-4">
                ISO 8601 date standard with format: 2001-01-01T00:00:00+01:00
              </td>
            </tr>
            <tr>
              <td class="font-bold align-top">end_position</td>
              <td class="pl-4">
                ISO 8601 date standard with format: 2001-01-01T00:00:00+01:00
              </td>
            </tr>
            <tr>
              <td class="font-bold align-top">value</td>
              <td class="pl-4">The measured value</td>
            </tr>
            <tr>
              <td class="font-bold align-top">validation_flag</td>
              <td class="pl-4">
                An integer validity flag (observationvalidity).
                <a
                  href="http://dd.eionet.europa.eu/vocabulary/aq/observationvalidity"
                  >Read more about validation levels here</a
                >
              </td>
            </tr>
            <tr>
              <td class="font-bold align-top">verification_flag</td>
              <td class="pl-4">
                An integer verification flag (observationverification).
                <a
                  href="http://dd.eionet.europa.eu/vocabulary/aq/observationverification"
                  >Read more about verification levels here</a
                >
              </td>
            </tr>
            <tr>
              <td class="font-bold align-top">data_capture</td>
              <td class="pl-4">
                Optional. The share of valid measurement time in the value's period, in percent (0-100),
                reported as AQR3 DataCapture. Needed for series with a variable timestep, such as bulk filters.
                An empty cell, or no such column, keeps what is stored.
              </td>
            </tr>
          </tbody>
        </table>
      </details>
    </container>
    <ImportLogSection ref="log" class="mt-3" />
  </common-layout>
</template>
