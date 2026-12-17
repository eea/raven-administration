<script setup>
import { nextTick, onMounted, ref, inject } from "vue";
import { useRoute } from "vue-router";
import Manager from "../../../components/n-manager/Manager.vue";
import CircleHover from "../../../components/CircleHover.vue";
import Service from "./service";
import AssessmentDataCrud from "./AssessmentDataCrud.vue";
import GenerateAssessmentData from "./GenerateAssessmentData.vue";
import pageOptions from "./pageOptions";
import IconGenerate from "~icons/material-symbols/wand-stars";

// Which assessment methods assess which assessment regime. Not an AQR3 table of its
// own -- it is the junction ComplianceAssessmentMethod is derived from, so until this
// page existed a fresh Raven v4 install could build zones, sampling points and
// assessment regimes and still export an empty CAM.
//
// Its own form, because the assessment type decides whether the method is a sampling
// point, a MOD_ model or an OBE_ one (methodKind.js). The wand opens step 2 of the
// assessment setup wizard, which links the sampling points inside each regime's zone.

// embedded: shown inside Management -> Assessment, which has the linker itself.
const props = defineProps({ embedded: { type: Boolean, default: false } });
// Inside Assessment: the toolbar's full-page icon opens this table on its own page.
const openFullPage = inject("assessmentFullPage", null);
const fullPage = props.embedded && openFullPage ? () => openFullPage("AssessmentData", 2) : null;
const emit = defineEmits(["changed"]);

const route = useRoute();
const options = ref({});
const showGenerate = ref(false);
const wizardYear = ref(Number(route.query.year) || null);
// Remount Manager after linking so its row set reloads.
const dataVersion = ref(0);

// ?link=<sampling point>[&year=<y>] -- from a compliance run's "not linked" line: open
// the create form for that point, with the regimes it could assess that year ticked.
const initialAdd = ref(null);
const prefillLink = async () => {
  if (!route.query.link || props.embedded) return;
  try {
    const found = await Service.suggest(route.query.link, Number(route.query.year) || null);
    initialAdd.value = {
      assessmenttype: found.sampling_point.assessmenttype,
      sampling_point_id: found.sampling_point.id,
      _suggest: found
    };
    // Manager opens the form on the change; clear it so a remount (after linking) does not reopen it.
    await nextTick();
    initialAdd.value = null;
  } catch {
    // Request already surfaced the server message; the page works as usual.
  }
};

// The form saves a suggested link to several regimes at once; that goes through
// insert-many (all or nothing), one row per regime.
const pageService = {
  ...Service,
  insert: async (o) => {
    const { regimes, ...link } = o;
    if (!Array.isArray(regimes)) return Service.insert(link);
    return Service.insertMany(regimes.map((id) => ({ ...link, id: null, assessment_regime_id: id })));
  }
};

onMounted(async () => {
  const lookups = await Service.lookups();
  options.value = pageOptions(lookups);
  if (route.query.wizard && !props.embedded) showGenerate.value = true;
  await prefillLink();
});
</script>

<template>
  <generate-assessment-data v-if="!embedded" :show="showGenerate" :initial-year="wizardYear"
                            @close="showGenerate = false" @linked="dataVersion++" />

  <Manager :full-page="fullPage" :key="dataVersion" name="Assessment data" :options="options" :service="pageService"
           :crud-component="AssessmentDataCrud" :embedded="embedded" :initial-add="initialAdd"
           @changed="emit('changed')">
    <template v-if="!embedded" #toolbar>
      <CircleHover class="ml-1 self-center" title="Link sampling points by zone (also on Management → Assessment)"
                   @click="showGenerate = true">
        <icon-generate class="text-nord10 text-base self-center" />
      </CircleHover>
    </template>
  </Manager>
</template>
