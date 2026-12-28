<script setup>
import useLatestRequest from "../../../composables/useLatestRequest";
import { yesNoNaLabel } from "../../../helpers/yesNoNa.js";
import { computed, onMounted, provide, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import CommonLayout from "../../../components/CommonLayout.vue";
import Confirm from "../../../components/Confirm.vue";
import DataTable from "../../../components/DataTable.vue";
import ComplianceFeedback from "../../../components/ComplianceFeedback.vue";
import HelpText from "../../../components/HelpText.vue";
import Eventy from "../../../helpers/eventy";
import GenerateRegimes from "../assessmentregimes/GenerateRegimes.vue";
import LinkedMethods from "../assessmentregimes/LinkedMethods.vue";
import GenerateAssessmentData from "../assessmentdata/GenerateAssessmentData.vue";
import RegimesService from "../assessmentregimes/service";
import LinksService from "../assessmentdata/service";
import ComplianceService from "../complianceassessmentmethod/service";
import IconLinks from "~icons/material-symbols/link";
import IconTable from "~icons/tabler/table";
import AssessmentRegimes from "../assessmentregimes/AssessmentRegimes.vue";
import AssessmentData from "../assessmentdata/AssessmentData.vue";
import ComplianceAssessmentMethod from "../complianceassessmentmethod/ComplianceAssessmentMethod.vue";

// The assessment of one year: an overview, then three steps.
//   0 Overview         what exists for the year and what is missing, with a way to each
//   1 Regimes          which zone x objective combinations are assessed (AQR3 ARZ)
//   2 Sampling points  which methods assess them (Assessment data, the CAM junction)
//   3 Compliance       ComplianceAssessmentMethod, derived from the two
//
// Each step opens on what already exists; the wizards that add the missing rows are a
// second view ("missing"), and the raw AQR3 table a third ("table"), mounted on first
// pick. All steps stay mounted, so the overview and the stepper know every count.

const route = useRoute();
const router = useRouter();

const now = new Date().getFullYear();
const years = Array.from({ length: 6 }, (_, i) => now - i);
const year = ref(Number(route.query.year) || now - 1);
// ?step= (and ?view=table) from the standalone pages' wizard and back buttons.
const step = ref([0, 1, 2, 3].includes(Number(route.query.step)) ? Number(route.query.step) : 0);
watch(step, (n) => router.replace({ query: { ...route.query, step: n || undefined, view: undefined } }));

// Each step's view switch. "table" is the raw AQR3 table, mounted on first pick and
// then only hidden, so its filters and scroll survive switching away.
const view = ref({ 1: "existing", 2: "existing", 3: "summary" });
const tableMounted = ref(new Set());
const showView = (n, v) => {
  view.value[n] = v;
  if (v === "table") tableMounted.value.add(n);
};
if (route.query.view === "table") showView(step.value, "table");
const goTo = (n, v) => {
  step.value = n;
  if (v) showView(n, v);
};

// The raw tables as pages of their own; they show a way back here (Manager, ?from=setup).
const FULL_PAGES = { 1: "AssessmentRegimes", 2: "AssessmentData", 3: "ComplianceAssessmentMethod" };
const openFullPage = (n) => router.push({ name: FULL_PAGES[n], query: { year: year.value, step: n, from: "setup" } });
// The embedded tables show it as an icon in their own toolbar, next to Columns.
provide("assessmentFullPage", (_name, n) => openFullPage(n));

// -- Step 1 ---------------------------------------------------------------------
const regimeLookups = ref({});
const regimes = ref([]);           // the year's existing regimes
const yearLinks = ref([]);         // the links of those regimes
const linkCounts = ref({});        // regime id -> number of linked methods
const missingRegimes = ref(null);  // from GenerateRegimes (assessed in the zone), null until loaded
const missingAll = ref(null);      // every zone x objective combination without a regime
const linksRegime = ref(null);

const regimeColumns = [
  { field: "zone", headerName: "Zone", sortable: true, filter: true, minWidth: 150, flex: 1.5 },
  { field: "pollutant", headerName: "Pollutant", sortable: true, filter: true, minWidth: 100, flex: 1 },
  { field: "objective", headerName: "Objective", sortable: true, filter: true, minWidth: 130, flex: 1,
    valueGetter: (p) => [p.data?.objective_type, p.data?.protection_target, p.data?.reporting_metric].filter(Boolean).join(" / ") },
  { field: "assessment_threshold_exceedance", headerName: "Classification", sortable: true, filter: true, minWidth: 120, flex: 1,
    valueFormatter: (p) => p.value || "—" },
  { field: "methods", headerName: "Linked methods", sortable: true, sort: "asc", filter: true, minWidth: 110, flex: 0.8,
    valueGetter: (p) => linkCounts.value[p.data?.id] ?? 0,
    cellClass: (p) => (p.value ? "" : "text-nord11 font-bold"),
    headerTooltip: "Sampling points and models assessing the regime. A regime with none reports no compliance." }
];

const loadRegimes = async () => {
  try {
    const [all, links] = await Promise.all([RegimesService.get(), LinksService.get()]);
    regimes.value = (all ?? []).filter((r) => Number(r.classification_year) === year.value);
    const ids = new Set(regimes.value.map((r) => r.id));
    yearLinks.value = (links ?? []).filter((l) => ids.has(l.assessment_regime_id));
    const counts = {};
    for (const l of links ?? []) counts[l.assessment_regime_id] = (counts[l.assessment_regime_id] ?? 0) + 1;
    linkCounts.value = counts;
  } catch {
    Eventy.showHideMessage("Could not load the assessment regimes.", "error", 4000);
  }
};

// Every combination, whatever is measured: shown next to the assessed count so a short
// "assessed" list (no coordinates, no zone geometry, a point not reporting) shows up.
const loadMissingAll = async () => {
  const y = year.value;
  try {
    const rows = await RegimesService.candidates(y, "all", false);
    if (y === year.value) missingAll.value = rows?.length ?? 0;
  } catch {
    // The overview just leaves that line out.
  }
};

// Set by a generation; the generator recounts right after it. Only then does an empty
// list send the user back to the regimes: opening the generator to look at the other
// combinations (checkbox unticked) must not bounce them out.
let justGenerated = false;

const onRegimesCounted = (n, scope = "measured") => {
  const generatedNow = justGenerated;
  justGenerated = false;
  // The generator's checkbox is unticked: that list is the "all" one.
  if (scope === "all") {
    missingAll.value = n;
  } else {
    missingRegimes.value = n;
  }
  // Nothing left to generate: back to the list, which now has them.
  if (generatedNow && n === 0 && view.value[1] === "missing") view.value[1] = "existing";
};

const onRegimeMenu = ({ action, data }) => {
  if (action === "linked_methods") linksRegime.value = data?.row ?? null;
};

const unlinkedRegimes = computed(() => regimes.value.filter((r) => !linkCounts.value[r.id]).length);

// -- Step 2 ---------------------------------------------------------------------
const missingLinks = ref(null);
// Remount step 2 when step 1 changed the regimes, so it reloads its candidates.
const linksVersion = ref(0);

const candidateRegimes = ref(null); // Set of regime ids step 2 has a point for; null until loaded
const onLinksCounted = ({ missing, candidateRegimes: ids }) => {
  missingLinks.value = missing;
  candidateRegimes.value = new Set(ids ?? []);
  if (missing === 0 && view.value[2] === "missing") view.value[2] = "existing";
};

// Regimes with no method and no sampling point that could be linked: no reporting point
// measuring the pollutant lies inside the zone. Only a model or deleting them clears these.
const strandedRegimes = computed(() => (candidateRegimes.value === null
  ? []
  : regimes.value.filter((r) => !linkCounts.value[r.id] && !candidateRegimes.value.has(r.id))));
const regimeLabel = (r) => [r.zone, r.pollutant,
  [r.objective_type, r.protection_target, r.reporting_metric].filter(Boolean).join(" / ")].filter(Boolean).join(" · ");

const pendingDelete = ref(null);
const deleteText = computed(() => (pendingDelete.value
  ? `${regimeLabel(pendingDelete.value)}\n${pendingDelete.value.id}\n\n` +
    "Its links and compliance rows go with it."
  : ""));

const deleteRegime = async () => {
  const r = pendingDelete.value;
  pendingDelete.value = null;
  if (!r) return;
  try {
    await RegimesService.delete({ ids: [r.id] });
    Eventy.showHideMessage("Regime deleted.", "success", 2500);
    await onRawRegimesOrLinksChanged();
    rawVersion.value++;
  } catch {
    // Request already surfaced the server message.
  }
};
// Remount the raw tables when a step itself wrote rows, so they show them. Not after an
// edit made in a raw table -- that one already shows it, and would lose its state.
const rawVersion = ref(0);

const onGenerated = async () => {
  justGenerated = true;
  loadMissingAll();
  await loadRegimes();
  linksVersion.value++;
  rawVersion.value++;
};
const onLinked = async () => {
  await loadRegimes();
  rawVersion.value++;
};
const onLinksPopupClosed = async () => {
  linksRegime.value = null;
  await loadRegimes();
  linksVersion.value++;
  rawVersion.value++;
};
// An edit in the regimes or links table changes what steps 1 and 2 count.
const onRawRegimesOrLinksChanged = async () => {
  await loadRegimes();
  linksVersion.value++;
};

const linkColumns = [
  { field: "zone_name", headerName: "Zone", sortable: true, filter: true, minWidth: 140, flex: 1.3 },
  { field: "regime_pollutant", headerName: "Pollutant", sortable: true, filter: true, minWidth: 90, flex: 0.8 },
  { field: "objective", headerName: "Objective", sortable: true, filter: true, minWidth: 110, flex: 0.9,
    valueGetter: (p) => [p.data?.objective_type, p.data?.reporting_metric].filter(Boolean).join(" / ") },
  { field: "assessment_method", headerName: "Assessed by", sortable: true, filter: true, minWidth: 170, flex: 1.5,
    valueGetter: (p) => p.data?.assessment_method ?? p.data?.assessmentlocal_id },
  { field: "assessment_method_kind", headerName: "Kind", sortable: true, filter: true, minWidth: 90, flex: 0.6 },
  { field: "assessment_type", headerName: "Type", sortable: true, filter: true, minWidth: 90, flex: 0.7 },
  { field: "to_time", headerName: "Valid to", sortable: true, filter: true, minWidth: 100, flex: 0.7,
    valueFormatter: (p) => (p.value ? String(p.value).slice(0, 10) : "") },
  { field: "method_mismatch", headerName: "Check", sortable: true, filter: true, minWidth: 120, flex: 1,
    valueFormatter: (p) => (p.value ? `⚠ ${p.value}` : ""), cellClass: "text-nord11" }
];

const linkedTotal = computed(() => regimes.value.reduce((n, r) => n + (linkCounts.value[r.id] ?? 0), 0));

// -- Step 3 ---------------------------------------------------------------------
const camYears = ref([]);
const camRows = ref([]);
const recalc = ref(null);
const running = ref(false);
const camLoading = ref(false);

const calculated = computed(() => camYears.value.includes(year.value));
const activeCam = computed(() => camRows.value.filter((r) => !r.deletion));
const incomplete = computed(() => activeCam.value.filter((r) => r.pollution_level === null || r.pollution_level === undefined).length);
const exceeding = computed(() => activeCam.value.filter((r) => r.is_exceedance === "Y").length);

const yesNo = yesNoNaLabel;
const camColumns = [
  { field: "zone_name", headerName: "Zone", sortable: true, filter: true, minWidth: 140, flex: 1.3 },
  { field: "pollutant", headerName: "Pollutant", sortable: true, filter: true, minWidth: 90, flex: 0.8 },
  { field: "objective", headerName: "Objective", sortable: true, filter: true, minWidth: 110, flex: 0.9,
    valueGetter: (p) => [p.data?.objective_type, p.data?.reporting_metric].filter(Boolean).join(" / ") },
  { field: "assessment_method", headerName: "Assessed by", sortable: true, filter: true, minWidth: 170, flex: 1.5,
    valueGetter: (p) => p.data?.assessment_method ?? p.data?.assessment_method_id },
  { field: "assessment_type", headerName: "Type", sortable: true, filter: true, minWidth: 90, flex: 0.7 },
  { field: "is_exceedance", headerName: "Exceeds", sortable: true, filter: true, minWidth: 80, flex: 0.6,
    valueFormatter: (p) => yesNo(p.value),
    cellClass: (p) => (p.value === "Y" ? "text-nord11 font-bold" : "") },
  { field: "pollution_level", headerName: "Level", sortable: true, filter: true, minWidth: 80, flex: 0.6,
    valueFormatter: (p) => (p.value === null || p.value === undefined ? "missing" : p.value),
    cellClass: (p) => (p.value === null || p.value === undefined ? "text-nord11" : ""),
    headerTooltip: "AQR3 requires a pollution level on every row" },
  { field: "data_coverage", headerName: "Coverage %", sortable: true, filter: true, minWidth: 90, flex: 0.6,
    valueFormatter: (p) => p.value ?? "—" },
  { field: "preliminary_reason", headerName: "Preliminary", sortable: true, filter: true, minWidth: 100, flex: 0.8,
    valueFormatter: (p) => p.value || "" }
];
const camRowStyle = (p) => (p.data?.deletion ? { opacity: 0.5, textDecoration: "line-through" } : null);

const latestCompliance = useLatestRequest();
const loadCompliance = async () => {
  const isLatest = latestCompliance.next();
  camLoading.value = true;
  try {
    const lookups = await ComplianceService.lookups();
    camYears.value = lookups?.years ?? [];
    const rows = calculated.value ? (await ComplianceService.get(year.value)) ?? [] : [];
    if (isLatest()) camRows.value = rows;
  } catch {
    Eventy.showHideMessage("Could not load compliance.", "error", 4000);
  } finally {
    if (isLatest()) camLoading.value = false;
  }
};

const recalculate = async () => {
  running.value = true;
  Eventy.showMessage(`Calculating compliance for ${year.value}...`, "loading");
  try {
    recalc.value = await ComplianceService.recalculate(year.value);
    Eventy.hideMessage();
    await loadCompliance();
    rawVersion.value++;
  } catch {
    // Request already surfaced the server message.
  } finally {
    running.value = false;
  }
};


// -- Tabs -----------------------------------------------------------------------
// state: "done" | "todo" | "blocked" | "loading"
const tabs = computed(() => {
  const r = regimes.value.length;
  const one = missingRegimes.value === null
    ? { state: "loading", note: "…" }
    : missingRegimes.value > 0
      ? { state: "todo", note: `${missingRegimes.value} to generate` }
      : r > 0 ? { state: "done", note: `${r} regime(s)` } : { state: "blocked", note: "nothing to assess" };

  const two = r === 0
    ? { state: "blocked", note: "needs regimes" }
    : missingLinks.value === null
      ? { state: "loading", note: "…" }
      : missingLinks.value > 0
        ? { state: "todo", note: `${missingLinks.value} to link` }
        : unlinkedRegimes.value > 0
          ? { state: "todo", note: `${unlinkedRegimes.value} regime(s) without a method` }
          : { state: "done", note: `${linkedTotal.value} linked` };

  const three = linkedTotal.value === 0
    ? { state: "blocked", note: "needs links" }
    : !calculated.value
      ? { state: "todo", note: "not calculated" }
      : incomplete.value > 0
        ? { state: "todo", note: `${incomplete.value} without a level` }
        : { state: "done", note: `${activeCam.value.length} row(s)` };

  return [
    { n: 0, label: "Overview", state: "none", note: "" },
    { n: 1, label: "Regimes", ...one },
    { n: 2, label: "Sampling points", ...two },
    { n: 3, label: "Compliance", ...three }
  ];
});

const mark = { done: "✓", todo: "!", blocked: "–", loading: "…", none: "" };
const markClass = { done: "bg-nord14 text-white", todo: "bg-nord12 text-white", blocked: "bg-nord4 text-nord3",
  loading: "bg-nord4 text-nord3", none: "" };
const cardBorder = { done: "border-nord14/60", todo: "border-nord12/70", blocked: "border-nord4", loading: "border-nord4" };

// Nothing for the year yet: the overview offers one way in.
const notSetUp = computed(() => regimes.value.length === 0 && missingRegimes.value !== null);
const stepTitle = { 1: "Regimes", 2: "Sampling points", 3: "Compliance" };

// -- Year -----------------------------------------------------------------------
const loadYear = () => {
  loadMissingAll();
  loadRegimes();
  loadCompliance();
};

// Only on a change of year: the embedded wizards count once on mount, possibly before
// onMounted below gets here, and resetting then would leave the counts at "…".
watch(year, (y) => {
  missingRegimes.value = null;
  missingAll.value = null;
  missingLinks.value = null;
  candidateRegimes.value = null;
  recalc.value = null;
  router.replace({ query: { ...route.query, year: y } });
  loadYear();
});

onMounted(async () => {
  try {
    regimeLookups.value = (await RegimesService.lookups()) ?? {};
  } catch {
    // The document picker stays empty; generating still works.
  }
  loadYear();
});
</script>

<template>
  <common-layout>
    <linked-methods :show="!!linksRegime" :regime="linksRegime" @close="onLinksPopupClosed" />
    <confirm :show="!!pendingDelete" title="Delete regime" :text="deleteText" ok-text="Delete" danger
             @close="pendingDelete = null" @ok="deleteRegime" />

    <!-- Page header: title, year, help and stepper on one surface -->
    <header class="card p-3 sm:p-4 mb-3 shrink-0">
    <div class="flex flex-wrap items-center gap-3 mb-1">
      <h1 class="font-display font-bold text-xl text-nord0">Assessment</h1>
      <select v-model="year" aria-label="Year" class="select w-28 text-sm" title="Classification and reporting year">
        <option v-for="y in years" :key="y" :value="y">{{ y }}</option>
      </select>
    </div>
    <help-text class="max-w-4xl" storage-key="assessment">
      Which zones and objectives are assessed in {{ year }}, by which sampling points and models, and the
      compliance that follows.
      <template #more>
        Work through the steps in order: <strong>Regimes</strong> (zone × pollutant × objective, AQR3 ARZ),
        <strong>Sampling points</strong> (the methods assessing each regime) and <strong>Compliance</strong>
        (ComplianceAssessmentMethod, calculated from the two and the measured data). Each step shows what
        already exists for the year; what is missing can be added from there. The AQR3 tables behind each
        step (ids, aggregation, SRS, hand-kept figures) are under <em>Table</em>.
      </template>
    </help-text>

    <!-- Stepper -->
    <nav class="flex flex-wrap items-center gap-y-1 mt-3 pt-3 border-t border-nord4/70" aria-label="Assessment steps">
      <template v-for="(t, i) in tabs" :key="t.n">
        <span v-if="i > 0" class="hidden sm:block w-6 h-px bg-nord4 mx-1"></span>
        <button class="flex items-center gap-2 px-3 py-1.5 rounded-full border transition-colors"
                :class="step === t.n ? 'border-nord10 bg-nord10/10' : 'border-transparent hover:bg-nord6'"
                :aria-current="step === t.n ? 'step' : undefined" @click="step = t.n">
          <span class="grid place-items-center size-5 rounded-full text-[0.7rem] font-bold"
                :class="step === t.n ? 'bg-nord10 text-white' : t.n === 0 ? 'bg-nord4 text-nord1' : markClass[t.state]">
            {{ t.n === 0 ? "≡" : step === t.n ? t.n : (mark[t.state] || t.n) }}
          </span>
          <span class="flex flex-col items-start leading-tight">
            <span class="font-bold text-sm" :class="step === t.n ? 'text-nord10' : 'text-nord0'">{{ t.label }}</span>
            <span v-if="t.note" class="text-[0.7rem] text-nord3">{{ t.note }}</span>
          </span>
        </button>
      </template>
    </nav>
    </header>

    <!-- 0 Overview -->
    <div v-show="step === 0" class="flex-1 min-h-0 overflow-auto">
      <div v-if="notSetUp && missingRegimes > 0" class="mb-3 rounded-xl border border-nord10/40 bg-nord10/5 px-4 py-3 flex flex-wrap items-center gap-3">
        <div class="flex-1 min-w-64">
          <div class="font-bold text-nord0">{{ year }} is not set up yet</div>
          <div class="text-xs text-nord3">
            {{ missingRegimes }} zone and objective combination(s) are measured or modelled<template v-if="missingAll !== null"> ({{ missingAll }} in all)</template>.
            Start by generating their regimes.
          </div>
        </div>
        <button class="button button-primary" @click="goTo(1, 'missing')">Start: generate regimes →</button>
      </div>

      <div class="grid gap-3 md:grid-cols-3">
        <!-- Regimes -->
        <section class="rounded-xl border-2 bg-white p-4 flex flex-col gap-2" :class="cardBorder[tabs[1].state]">
          <header class="flex items-center gap-2">
            <span class="grid place-items-center size-5 rounded-full text-[0.7rem] font-bold" :class="markClass[tabs[1].state]">1</span>
            <h2 class="font-bold text-nord0">Regimes</h2>
          </header>
          <div class="text-2xl font-bold text-nord0">{{ regimes.length }}</div>
          <ul class="text-xs space-y-1 flex-1">
            <li v-if="missingRegimes === null" class="text-nord3">Checking for missing combinations…</li>
            <li v-else-if="missingRegimes" class="text-nord12">{{ missingRegimes }} assessed combination(s) without a regime</li>
            <li v-else class="text-nord14">Every assessed combination has a regime</li>
            <li v-if="missingAll !== null" class="text-nord3"
                title="Every zone × environmental objective, including pollutants with no sampling point in the zone and no model. To list them, untick the checkbox under Generate missing.">
              {{ missingAll }} of all EEA combinations without a regime
            </li>
            <li v-if="unlinkedRegimes" class="text-nord11">{{ unlinkedRegimes }} regime(s) without a method</li>
          </ul>
          <div class="flex flex-wrap gap-2">
            <button class="button" @click="goTo(1, 'existing')">Review regimes →</button>
            <button class="button" @click="goTo(1, 'missing')">{{ missingRegimes ? `Generate ${missingRegimes}` : "Generate…" }}</button>
          </div>
        </section>

        <!-- Sampling points -->
        <section class="rounded-xl border-2 bg-white p-4 flex flex-col gap-2" :class="cardBorder[tabs[2].state]">
          <header class="flex items-center gap-2">
            <span class="grid place-items-center size-5 rounded-full text-[0.7rem] font-bold" :class="markClass[tabs[2].state]">2</span>
            <h2 class="font-bold text-nord0">Sampling points</h2>
          </header>
          <div class="text-2xl font-bold text-nord0">{{ linkedTotal }} <span class="text-sm font-normal text-nord3">link(s)</span></div>
          <ul class="text-xs space-y-1 flex-1">
            <li v-if="!regimes.length" class="text-nord3">Needs regimes first</li>
            <template v-else>
              <li v-if="missingLinks === null" class="text-nord3">Checking for unlinked points…</li>
              <li v-else-if="missingLinks" class="text-nord12">{{ missingLinks }} point(s) inside a zone not linked</li>
              <li v-else class="text-nord14">Every point inside the zones is linked</li>
              <li v-if="strandedRegimes.length" class="text-nord11">{{ strandedRegimes.length }} regime(s) with no point that could be linked</li>
            </template>
          </ul>
          <div class="flex flex-wrap gap-2">
            <button class="button" :disabled="!regimes.length" @click="goTo(2, 'existing')">Review links →</button>
            <button v-if="missingLinks" class="button" @click="goTo(2, 'missing')">Link {{ missingLinks }}</button>
          </div>
        </section>

        <!-- Compliance -->
        <section class="rounded-xl border-2 bg-white p-4 flex flex-col gap-2" :class="cardBorder[tabs[3].state]">
          <header class="flex items-center gap-2">
            <span class="grid place-items-center size-5 rounded-full text-[0.7rem] font-bold" :class="markClass[tabs[3].state]">3</span>
            <h2 class="font-bold text-nord0">Compliance</h2>
          </header>
          <div class="text-2xl font-bold text-nord0">
            <template v-if="calculated">{{ activeCam.length }} <span class="text-sm font-normal text-nord3">row(s)</span></template>
            <span v-else class="text-base font-normal text-nord3">Not calculated</span>
          </div>
          <ul class="text-xs space-y-1 flex-1">
            <li v-if="camLoading" class="text-nord3">Loading…</li>
            <template v-else-if="calculated">
              <li :class="exceeding ? 'text-nord11' : 'text-nord14'">{{ exceeding }} exceedance(s)</li>
              <li v-if="incomplete" class="text-nord12">{{ incomplete }} row(s) without a pollution level</li>
            </template>
            <li v-else-if="linkedTotal === 0" class="text-nord3">Needs linked sampling points first</li>
            <li v-else class="text-nord12">Ready to calculate</li>
          </ul>
          <div class="flex flex-wrap gap-2">
            <button class="button" :disabled="!calculated" @click="goTo(3, 'summary')">View →</button>
            <button class="button" :disabled="running || linkedTotal === 0" @click="recalculate">
              {{ running ? "Calculating…" : calculated ? "Recalculate" : "Calculate" }}
            </button>
          </div>
        </section>
      </div>

      <ComplianceFeedback v-if="recalc && step === 0" class="mt-3" :summary="recalc" @dismiss="recalc = null" />
    </div>

    <!-- Steps 1-3 share one card: header row, body, previous / next -->
    <section v-show="step > 0" class="card p-3 sm:p-4 flex-1 min-h-0 flex flex-col">
    <!-- Steps 1-3: one header row each -->
    <template v-for="n in [1, 2, 3]" :key="`head-${n}`">
      <div v-if="step === n" class="flex flex-wrap items-center gap-2 mb-2">
        <h2 class="font-bold text-nord0 mr-1">
          {{ stepTitle[n] }}
          <span v-if="view[n] === 'missing'" class="font-normal text-nord3">— {{ n === 1 ? "generate missing" : "link missing" }}</span>
          <span v-else-if="view[n] === 'table'" class="font-normal text-nord3">— table</span>
        </h2>
        <span class="flex-1"></span>
        <button v-if="view[n] !== 'existing' && view[n] !== 'summary'" class="button"
                @click="showView(n, n === 3 ? 'summary' : 'existing')">← Back to {{ n === 3 ? "summary" : "list" }}</button>
        <!-- Always offered: with nothing assessed missing, the generator (its checkbox
             unticked) still lists every other EEA combination. -->
        <button v-if="n === 1 && view[1] === 'existing'" class="button" :class="{ 'button-primary': missingRegimes }"
                @click="showView(1, 'missing')">
          {{ missingRegimes ? `Generate missing (${missingRegimes})` : "Generate regimes…" }}
        </button>
        <button v-if="n === 2 && view[2] === 'existing' && missingLinks" class="button button-primary" @click="showView(2, 'missing')">
          Link missing ({{ missingLinks }})
        </button>
        <button v-if="n === 3 && view[3] === 'summary'" class="button button-primary" :disabled="running || linkedTotal === 0" @click="recalculate">
          {{ running ? "Calculating…" : calculated ? `Recalculate ${year}` : `Calculate ${year}` }}
        </button>
        <button v-if="view[n] !== 'table'" class="button" :title="n === 3 ? 'Enter pollution levels, MQI and uncertainty; retract rows' : 'Every year\'s rows: edit, delete, import, ids'"
                @click="showView(n, 'table')">
          <icon-table class="text-base text-nord3" /> Table
        </button>
      </div>
    </template>

    <!-- 1 Regimes -->
    <div v-show="step === 1" class="flex-1 min-h-[32rem] flex flex-col">
      <generate-regimes v-show="view[1] === 'missing'" embedded :initial-year="year" :lookups="regimeLookups"
                        @counted="onRegimesCounted" @generated="onGenerated" />

      <div v-show="view[1] === 'existing'" class="flex-1 min-h-0 flex flex-col">
        <help-text class="mb-2" storage-key="assessment-regimes">
          The regimes of {{ year }}. Double-click one to see or change the sampling points and models assessing it.
          <span v-if="unlinkedRegimes" class="text-nord11">{{ unlinkedRegimes }} have no method and will report no compliance.</span>
          <template #more>
            A regime is one zone × pollutant × environmental objective for the classification year (AQR3 ARZ).
            The linked-sampling-points dialog (also on right-click) is the only place a model is linked.
          </template>
        </help-text>
        <div class="flex-1 min-h-0 text-xs">
          <DataTable :data="regimes" :columns="regimeColumns" :filter="true" :floating-filter="false"
                     @on-double-click="(row) => (linksRegime = row)" @context-menu-action="onRegimeMenu">
            <template #context-menu-items="{ handleAction }">
              <div class="pl-2 pr-4 py-1.5 flex cursor-pointer hover:bg-nord6" @click="handleAction('linked_methods')">
                <icon-links class="text-nord10 text-base self-center" />
                <div class="self-center ml-1">Linked sampling points / models</div>
              </div>
            </template>
          </DataTable>
        </div>
      </div>

      <div v-if="tableMounted.has(1)" v-show="view[1] === 'table'" class="flex-1 min-h-0 flex flex-col">
        <assessment-regimes :key="`regimes-${rawVersion}`" embedded @changed="onRawRegimesOrLinksChanged" />
      </div>
    </div>

    <!-- 2 Sampling points -->
    <div v-show="step === 2" class="flex-1 min-h-[32rem] flex flex-col">
      <details v-if="view[2] !== 'table' && strandedRegimes.length"
               class="mb-2 shrink-0 rounded border border-nord12/50 bg-nord12/10 px-3 py-2 text-xs">
        <summary class="cursor-pointer text-nord0">
          <strong>{{ strandedRegimes.length }} regime(s) have no sampling point that could be linked</strong>
          and will report no compliance. Link a model, or delete the regime.
        </summary>
        <p class="mt-1 text-nord3">No reporting sampling point measuring the pollutant lies inside the zone.</p>
        <ul class="mt-2 max-h-48 overflow-auto divide-y divide-nord12/20">
          <li v-for="r in strandedRegimes" :key="r.id" class="flex items-center gap-3 py-1">
            <span class="flex-1 min-w-0 truncate" :title="r.id">{{ regimeLabel(r) }}</span>
            <button class="text-nord10 hover:underline shrink-0" @click="linksRegime = r">Link model…</button>
            <button class="text-nord11 hover:underline shrink-0" @click="pendingDelete = r">Delete</button>
          </li>
        </ul>
      </details>

      <div v-show="view[2] === 'existing'" class="flex-1 min-h-0 flex flex-col">
        <help-text class="mb-2" storage-key="assessment-links">
          The sampling points and models assessing the regimes of {{ year }}.
          <template #more>
            Each row is one method assessing one regime (AQR3 assessment data, CAM_05/CAM_07). To stop a method
            assessing a regime, set its <em>Valid to</em> in the table rather than deleting it. Models are linked
            per regime from the Regimes step.
          </template>
        </help-text>
        <div class="flex-1 min-h-0 text-xs">
          <DataTable :data="yearLinks" :columns="linkColumns" :filter="true" :floating-filter="false" />
        </div>
      </div>

      <generate-assessment-data v-show="view[2] === 'missing'" :key="`links-${linksVersion}`" embedded :initial-year="year"
                                @counted="onLinksCounted" @linked="onLinked" />

      <div v-if="tableMounted.has(2)" v-show="view[2] === 'table'" class="flex-1 min-h-0 flex flex-col">
        <assessment-data :key="`links-raw-${rawVersion}`" embedded @changed="onRawRegimesOrLinksChanged" />
      </div>
    </div>

    <!-- 3 Compliance -->
    <div v-show="step === 3" class="flex-1 min-h-[32rem] flex flex-col">
      <div v-show="view[3] === 'summary'" class="flex-1 min-h-0 flex flex-col">
        <help-text class="mb-2" storage-key="assessment-compliance">
          Compliance per regime and method for {{ year }}. Calculate again after changing regimes or links.
          <template #more>
            Rows are derived from the regimes, their linked methods and the measured data. Values entered in
            <em>Table</em> (pollution level, MQI, uncertainty, retraction) are kept when recalculating.
          </template>
        </help-text>

        <ComplianceFeedback v-if="recalc" :summary="recalc" @dismiss="recalc = null" />

        <div class="text-xs text-nord3 mb-1">
          <template v-if="camLoading">Loading...</template>
          <template v-else-if="!calculated">Not calculated for {{ year }} yet.</template>
          <template v-else>
            {{ activeCam.length }} row(s); {{ exceeding }} exceed<template v-if="incomplete">,
            <a class="text-nord11 hover:underline cursor-pointer" @click="showView(3, 'table')">{{ incomplete }} have no pollution level</a>
            (AQR3 requires one)</template>.
          </template>
        </div>
        <div class="flex-1 min-h-0 text-xs">
          <DataTable :data="camRows" :columns="camColumns" :filter="true" :floating-filter="false"
                     :get-row-style="camRowStyle" />
        </div>
      </div>

      <div v-if="tableMounted.has(3)" v-show="view[3] === 'table'" class="flex-1 min-h-0 flex flex-col">
        <compliance-assessment-method :key="`cam-${year}-${rawVersion}`" embedded :year="year"
                                      @changed="loadCompliance" />
      </div>
    </div>

    <!-- Previous / next -->
    <div v-if="step > 0" class="flex items-center gap-2 border-t border-nord4/70 mt-3 pt-3 shrink-0">
      <button class="button" @click="step = step - 1">← {{ tabs[step - 1].label }}</button>
      <span class="flex-1"></span>
      <button v-if="step < 3" class="button" @click="step = step + 1">Next: {{ tabs[step + 1].label }} →</button>
      <button v-else class="button" @click="step = 0">Back to overview</button>
    </div>
    </section>
  </common-layout>
</template>
