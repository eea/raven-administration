<script setup>
import { ref, computed, onMounted, watch } from "vue";
import Service from "./service";
import Eventy from "../../../helpers/eventy";
import Auth from "../../../helpers/auth";
import CommonLayout from "../../../components/CommonLayout.vue";
import ToolBar from "../../../components/ToolBar.vue";
import Container from "../../../components/Container.vue";
import ComplianceFeedback from "../../../components/ComplianceFeedback.vue";
import IconDownload from "~icons/material-symbols/download";

const isDownloading = ref(false);
const downloadingKey = ref(null);
const isLoading = ref(true);
const selectedYear = ref(null);
const yearOptions = ref([]);
const tables = ref([]);
// Filenames the last ZIP exported with a header row and no data.
const emptyFiles = ref(new Set());
// What is marked for EEA reporting versus what can actually be expressed in AQR3.
// Since reporting scope became an explicit decision, a station or series that is
// marked for reporting but has no EoI code, no EEA pollutant, no unit or no time
// resolution is a discrepancy rather than an ordinary omission -- and a submission
// missing something you meant to report is the expensive kind of mistake.
const scope = ref(null);
// The scope check also carries the metadata problems that make Reportnet QC reject a
// submission: a meteo series marked for reporting, no reporting timezone, a unit or
// time resolution outside the AQR3 codelist, adjustments on a vanished AttainmentId.
const notExported = computed(
  () =>
    !!scope.value &&
    (scope.value.stations.in_scope !== scope.value.stations.exported ||
      scope.value.sampling_points.in_scope !== scope.value.sampling_points.exported)
);
const pointsMissing = computed(() =>
  scope.value
    ? scope.value.sampling_points.in_scope -
      scope.value.sampling_points.exported -
      (scope.value.sampling_points.meteo ?? 0)
    : 0
);
const meteoCount = computed(() => scope.value?.sampling_points.meteo ?? 0);
const meteoPoints = computed(() =>
  (scope.value?.sampling_points.not_reportable ?? []).filter((p) => p.meteo)
);
const badVocabulary = computed(() => scope.value?.sampling_points.bad_vocabulary ?? []);
const orphanedAdjustments = computed(() => scope.value?.adjustments?.orphaned ?? []);
const orphanedAttainments = computed(() => [
  ...new Set(orphanedAdjustments.value.map((a) => a.attainment_id))
]);
// The upgrade checklist above says the same to users with the management claim;
// this is for exporting-only users, who cannot load that checklist.
const timezoneMissing = computed(
  () =>
    !!scope.value?.settings?.timezone_missing &&
    !upgrade.value?.tasks?.some((t) => t.id === "settings-incomplete")
);
// Fields AQR3 needs that the forms leave optional (generated, recalculated, or
// filled in before 4.502.46): each {id, count, ids, more, title, why, where}.
const metadataWarnings = computed(() => scope.value?.metadata ?? []);
const scopeIssues = computed(
  () =>
    notExported.value ||
    timezoneMissing.value ||
    badVocabulary.value.length > 0 ||
    orphanedAdjustments.value.length > 0 ||
    metadataWarnings.value.length > 0
);
// Result of the last "Check column widths" for the selected year.
const widths = ref(null);
// The outcome of the last Recalculate compliance. A toast cannot carry it: a run can
// skip rows for four different reasons, and one of them -- an assessment regime every
// one of whose rows was skipped -- means a regime is declared in AssessmentRegimeZone
// and reports no compliance at all, which nobody spots from a number.
const recalc = ref(null);

// Outstanding upgrade tasks, shown above the export. A migrated database can be
// perfectly healthy as a database and still produce a submission Reportnet 3
// rejects, and this is the page where that submission gets built.
const upgrade = ref(null);
const claims = Auth.claims();

onMounted(async () => {
  try {
    isLoading.value = true;
    const [years, registry, reportingScope, upgradeTasks] = await Promise.all([
      Service.getAvailableYears(),
      Service.tables(),
      // Informational, so a failure here must not stop the export list rendering.
      Service.scope().catch(() => null),
      // Needs management + allnetworks; without them the 403 would leave this page.
      claims.management && claims.allnetworks ? Service.upgradeTasks().catch(() => null) : null
    ]);
    scope.value = reportingScope;
    upgrade.value = upgradeTasks;
    yearOptions.value = years;
    const lastYear = new Date().getFullYear() - 1;
    selectedYear.value = years.includes(lastYear) ? lastYear : years[0] ?? null;
    tables.value = registry;
  } catch {
    const y = new Date().getFullYear();
    yearOptions.value = [y];
    selectedYear.value = y;
  } finally {
    isLoading.value = false;
  }
});

// Which tables are empty is answered per year, so the markers must not survive a
// change of year — they would then describe a different export than the one shown.
watch(selectedYear, () => {
  emptyFiles.value = new Set();
  widths.value = null;
  // A summary for another year describes a different run.
  recalc.value = null;
});

const download = async (table) => {
  isDownloading.value = true;
  downloadingKey.value = table.code;
  const filename = table.year_dependent
    ? `${table.name}_${selectedYear.value}.csv`
    : table.filename;
  Eventy.showMessage(`Downloading ${filename}...`, "loading");
  try {
    await Service.downloadTable(table.code, table.year_dependent ? selectedYear.value : null);
    Eventy.hideMessage();
  } catch {
    // error shown by request helper
  } finally {
    isDownloading.value = false;
    downloadingKey.value = null;
  }
};

const recalculate = async () => {
  isDownloading.value = true;
  downloadingKey.value = "recalc";
  Eventy.showMessage(`Recalculating compliance for ${selectedYear.value}...`, "loading");
  try {
    const summary = await Service.recalculateCompliance(selectedYear.value);
    recalc.value = summary;
    // Nothing stored is not success — the backend explains why in `message`.
    if (summary.message) {
      Eventy.showMessage(summary.message, "warning");
      return;
    }
    const skipped = summary.skipped_total ? ` ${summary.skipped_total} skipped — see below.` : "";
    Eventy.showMessage(
      `ComplianceAssessmentMethod: ${summary.written} row(s) stored for ${summary.reporting_year}.${skipped}`,
      summary.skipped_total || summary.regimes_without_rows?.length ? "warning" : "success"
    );
  } catch {
    // error shown by request helper
  } finally {
    isDownloading.value = false;
    downloadingKey.value = null;
  }
};

const checkWidths = async () => {
  isDownloading.value = true;
  downloadingKey.value = "widths";
  try {
    widths.value = await Service.widths(selectedYear.value);
    if (!widths.value.findings.length) {
      Eventy.showMessage(`Every value fits the AQR3 column widths (${selectedYear.value}).`, "success");
    }
  } catch {
    // error shown by request helper
  } finally {
    isDownloading.value = false;
    downloadingKey.value = null;
  }
};

const downloadAll = async () => {
  isDownloading.value = true;
  downloadingKey.value = "all";
  Eventy.showMessage("Creating ZIP file with all exports. Please wait...", "loading");
  try {
    const response = await Service.downloadAll(selectedYear.value);

    // Every table is exported now, so a file in the ZIP does not mean it has
    // data. Mark the header-only ones in the list and summarise the split.
    const header = response?.headers?.["x-aqr3-empty"] ?? "";
    emptyFiles.value = new Set(header.split(",").filter(Boolean));

    const total = tables.value.length;
    const blank = emptyFiles.value.size;
    if (blank) {
      Eventy.showMessage(
        `Exported ${total - blank} of ${total} tables with data. ` +
          `${blank} exported as headers only — marked "empty" below.`,
        "warning"
      );
    } else {
      Eventy.hideMessage();
    }
  } catch {
    // error shown by request helper
  } finally {
    isDownloading.value = false;
    downloadingKey.value = null;
  }
};
</script>

<template>
  <common-layout>
    <tool-bar title="Dataflow Export" :show-filter="false" :show-add="false" :show-download="false" />

    <container>
      <!-- Year selector + Download All -->
      <div class="flex items-center gap-4 mb-6">
        <label for="dataflow-dataflow-reporting-year" class="block font-bold">Reporting Year</label>
        <select id="dataflow-dataflow-reporting-year" v-model="selectedYear" class="select" :disabled="isDownloading || isLoading">
          <option v-if="isLoading" disabled>Loading...</option>
          <option v-for="year in yearOptions" :key="year" :value="year">{{ year }}</option>
        </select>
        <div class="text-nord3 text-sm">Reportnet3 schema v5.02</div>
        <button class="button ml-auto" @click="checkWidths" :disabled="isDownloading || isLoading"
          title="Find values longer than the AQR3 v5.02 column widths, which Reportnet 3 rejects">
          {{ downloadingKey === "widths" ? "Checking..." : "Check column widths" }}
        </button>
        <button class="button" @click="recalculate" :disabled="isDownloading || isLoading"
          title="ComplianceAssessmentMethod is derived from the exceedance calculation — refresh it before exporting">
          {{ downloadingKey === "recalc" ? "Recalculating..." : "Recalculate compliance" }}
        </button>
        <button class="button flex items-center gap-2" @click="downloadAll" :disabled="isDownloading || isLoading">
          <IconDownload class="text-base" />
          {{ downloadingKey === "all" ? "Creating ZIP..." : "Download all (ZIP)" }}
        </button>
      </div>

      <!-- Marked for reporting but not expressible in AQR3. Only rendered when
           there is something to say; a clean instance sees nothing. -->
      <!-- Things that will have the submission rejected, found before it is sent
           rather than after. Silent when there is nothing to say. -->
      <div v-if="upgrade && upgrade.blockers"
        class="mb-6 p-3 rounded border border-nord11 bg-nord11/5 text-sm">
        <div class="font-bold mb-1">
          {{ upgrade.blockers }} thing{{ upgrade.blockers === 1 ? "" : "s" }} will have this
          submission rejected
        </div>
        <div v-for="t in upgrade.tasks.filter((x) => x.severity === 'blocker')" :key="t.id"
          class="text-nord3 mt-1">
          {{ t.title }} &mdash; fix in <strong>{{ t.where }}</strong>.
        </div>
        <div class="text-nord3 text-xs mt-2">
          <router-link :to="{ name: 'FinishTheUpgrade' }">Misc &rarr; Finish the upgrade</router-link>
          explains each one and what to do about it.
        </div>
      </div>

      <!-- What will be left out or rejected, from metadata alone. Silent when clean. -->
      <div v-if="scopeIssues" class="mb-6 p-3 rounded border border-nord13 bg-nord13/10 text-sm">
        <div class="font-bold mb-1">Before you submit</div>
        <template v-if="notExported">
          <div v-if="scope.stations.in_scope !== scope.stations.exported" class="text-nord3">
            {{ scope.stations.in_scope - scope.stations.exported }} of
            {{ scope.stations.in_scope }} stations marked for EEA reporting have no EoI code, so
            AQR3 cannot name them.
            <span v-if="scope.stations.without_eoi_code.length">
              {{ scope.stations.without_eoi_code.map((s) => s.name).join(", ") }}
            </span>
          </div>
          <div v-if="pointsMissing > 0" class="text-nord3">
            {{ pointsMissing }} of {{ scope.sampling_points.in_scope }} sampling points marked for
            EEA reporting are missing a station EoI code, an EEA pollutant, a unit or a time
            resolution.
          </div>
          <div v-if="meteoCount" class="text-nord3">
            {{ meteoCount }} sampling point{{ meteoCount === 1 ? " measures a meteorological parameter" : "s measure meteorological parameters" }},
            which AQR3 cannot report, so {{ meteoCount === 1 ? "it is" : "they are" }} left out.
            <span v-if="meteoPoints.length">{{ meteoPoints.map((p) => p.id).join(", ") }}</span>
          </div>
          <div class="text-nord3 mt-1 text-xs">
            Either give them what they are missing, or switch EEA Reporting off for them on the
            Stations and Sampling Points pages.
          </div>
        </template>
        <div v-if="timezoneMissing" class="text-nord3 mt-1">
          No reporting timezone is set, so every date and time is exported without an offset.
          Set it on <strong>Misc &rarr; Settings</strong>.
        </div>
        <div v-if="badVocabulary.length" class="text-nord3 mt-1">
          {{ badVocabulary.length }} exported sampling point{{ badVocabulary.length === 1 ? " uses" : "s use" }}
          a unit or time resolution that is not in the AQR3 codelist:
          {{ badVocabulary.map((p) => p.id + " (" + (p.bad_unit ? p.unit : p.time_resolution) + ")").join(", ") }}.
          Refresh the EEA vocabularies and pick the matching term.
        </div>
        <div v-if="orphanedAdjustments.length" class="text-nord3 mt-1">
          {{ orphanedAdjustments.length }} pollution level adjustment{{ orphanedAdjustments.length === 1 ? " points" : "s point" }}
          at an AttainmentId that no compliance row has: {{ orphanedAttainments.join(", ") }}.
          Recalculate compliance, or pick the attainment again on
          <strong>Management &rarr; Pollution Level Adjustment</strong>.
        </div>
        <div v-for="w in metadataWarnings" :key="w.id" class="text-nord3 mt-1">
          {{ w.count }} {{ w.title }}<span v-if="w.ids.length">:
            {{ w.ids.join(", ") }}<span v-if="w.more"> and {{ w.more }} more</span></span>.
          {{ w.why }} Fix in <strong>{{ w.where }}</strong>.
        </div>
      </div>

      <!-- Values longer than AQR3 allows. Only after "Check column widths". -->
      <div v-if="widths && widths.findings.length"
        class="mb-6 p-3 rounded border border-nord11 bg-nord11/5 text-sm">
        <div class="flex items-center mb-1">
          <div class="font-bold">
            {{ widths.truncated ? "More than " : "" }}{{ widths.findings.length }}
            value{{ widths.findings.length === 1 ? " is" : "s are" }} longer than AQR3 allows.
            Reportnet 3 rejects these rows.
          </div>
          <button class="ml-auto text-nord3 hover:underline text-xs" @click="widths = null">Dismiss</button>
        </div>
        <table class="w-full text-xs">
          <thead>
            <tr class="text-left text-nord3">
              <th class="pr-3 font-semibold">Table</th>
              <th class="pr-3 font-semibold">Column</th>
              <th class="pr-3 font-semibold">Row</th>
              <th class="pr-3 font-semibold">Length</th>
              <th class="font-semibold">Value</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(f, i) in widths.findings" :key="i" class="text-nord3">
              <td class="pr-3 font-mono">{{ f.table }}</td>
              <td class="pr-3">{{ f.column }}</td>
              <td class="pr-3 font-mono">{{ f.key }}</td>
              <td class="pr-3">{{ f.length }} / {{ f.max }}</td>
              <td class="break-all">
                {{ f.value }}
                <span v-if="f.codelist" class="italic"
                  title="The value is an EEA codelist term, so the data is right: the guide's column is too narrow for its own codelist.">
                  (EEA codelist term &mdash; report to EEA)
                </span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- What the last recalculation did. Only rendered after one has run. -->
      <ComplianceFeedback v-if="recalc" :summary="recalc" @dismiss="recalc = null" />

      <!-- Exports table, driven by the AQR3 registry -->
      <table class="w-full text-sm border-collapse">
        <thead>
          <tr class="border-b border-nord4 text-left text-nord3">
            <th class="py-2 pr-4 font-semibold w-16">Code</th>
            <th class="py-2 pr-4 font-semibold w-64">File</th>
            <th class="py-2 font-semibold">Description</th>
            <th class="py-2 w-12"></th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="isLoading">
            <td colspan="4" class="py-4 text-nord3">Loading reporting tables...</td>
          </tr>
          <tr v-for="table in tables" :key="table.code" class="border-b border-nord6 hover:bg-nord6/50">
            <td class="py-2 pr-4 font-mono text-nord3">{{ table.code }}</td>
            <td class="py-2 pr-4 font-medium">
              {{ table.name }}<span v-if="table.year_dependent" class="text-nord3 font-normal">_{{ selectedYear }}</span>.csv
              <span v-if="emptyFiles.has(table.filename)"
                class="ml-2 px-1.5 py-0.5 rounded text-xs font-normal bg-nord13/40 text-nord3"
                title="Exported with a header row but no records">empty</span>
            </td>
            <td class="py-2 text-nord3">{{ table.description }}</td>
            <td class="py-2 text-right">
              <button class="button py-1 px-2 flex items-center gap-1 ml-auto"
                @click="download(table)"
                :disabled="isDownloading"
                :title="`Download ${table.filename}`">
                <IconDownload class="text-base" />
                <span v-if="downloadingKey === table.code" class="text-xs">...</span>
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </container>
  </common-layout>
</template>
