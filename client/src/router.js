import { createWebHistory, createRouter } from "vue-router";
import Auth from "./helpers/auth";
import Eventy from "./helpers/eventy";

const Login = () => import("./views/login/Login.vue");

const Authorities = () => import("./views/management/authorities/Authorities.vue");
const Zones = () => import("./views/management/zones/Zones.vue");
const Networks = () => import("./views/management/networks/Networks.vue");
const Stations = () => import("./views/management/stations/Stations.vue");
const SamplingPoints = () => import("./views/management/samplingpoints/Samplingpoints.vue");
const Processes = () => import("./views/management/processes/Processes.vue");
const AssessmentRegimes = () => import("./views/management/assessmentregimes/AssessmentRegimes.vue");
const AssessmentData = () => import("./views/management/assessmentdata/AssessmentData.vue");
const Assessment = () => import("./views/management/assessment/Assessment.vue");
const PollutionLevelAdjustment = () => import("./views/management/pollutionleveladjustment/PollutionLevelAdjustment.vue");
const ComplianceAssessmentMethod = () => import("./views/management/complianceassessmentmethod/ComplianceAssessmentMethod.vue");
const Documents = () => import("./views/management/documents/Documents.vue");
const SpatialRepresentativeness = () => import("./views/management/spatialrepresentativeness/SpatialRepresentativeness.vue");
const Models = () => import("./views/management/models/Models.vue");

const Latest = () => import("./views/data/latest/Latest.vue");
const Dashboard = () => import("./views/data/dashboard/Dashboard.vue");
const Historical = () => import("./views/data/historical/Historical.vue");
const Dataflow = () => import("./views/data/dataflow/Dataflow.vue");
const Statistics = () => import("./views/data/statistics/Statistics.vue");
const DataExceedances = () => import("./views/data/exceedances/Exceedances.vue");
const Map = () => import("./views/data/map/Map.vue");
const RNotebook = () => import("./views/data/rnotebook/RNotebook.vue");

const Import = () => import("./views/processing/import/Import.vue");
const Calculate = () => import("./views/processing/calculate/Calculate.vue");
const Convert = () => import("./views/processing/convert/Convert.vue");
const AutoValidate = () => import("./views/processing/autovalidate/Autovalidate.vue");
const Scale = () => import("./views/processing/scale/Scale.vue");
const SamplingPointGroups = () => import("./views/processing/samplingpointgroups/SamplingPointGroups.vue");

const Validate = () => import("./views/qualitycontrol/validate/Validate.vue");
const Verify = () => import("./views/qualitycontrol/verify/Verify.vue");

const Settings = () => import("./views/misc/settings/Settings.vue");
const PreAggregation = () => import("./views/misc/preaggregation/PreAggregation.vue");
const Aqi = () => import("./views/misc/aqi/Aqi.vue");
const Notifications = () => import("./views/misc/notifications/Notifications.vue");

const Users = () => import("./views/access/users/Users.vue");
const Groups = () => import("./views/access/groups/Groups.vue");

const PluginManager = () => import("./views/misc/plugins/Plugins.vue");
const FinishTheUpgrade = () => import("./views/misc/upgrade/FinishTheUpgrade.vue");

const Forbidden = () => import("./views/forbidden/Forbidden.vue");
const Notfound = () => import("./views/notfound/Notfound.vue");

// Plugin routes – resolved at build time via Vite glob import.
// Returns {} (empty object) when no plugins are installed, so pluginRoutes stays [].
const pluginModules = import.meta.glob("./plugins/*/index.js", { eager: true });
const pluginRoutes = Object.values(pluginModules).flatMap((m) => m.routes ?? []);

// Latest and Dashboard need the data claim. Without it, the first page the user may open.
const homeWithoutData = () => {
  if (!Auth.isAuth()) return null;
  const c = Auth.claims();
  if (c.data) return null;
  if (c.management) return "/management/stations";
  if (c.importing && c.allnetworks) return "/processing/import";
  if (c.processing) return "/processing/convert";
  if (c.qualitycontrol) return "/qualitycontrol/validate";
  if (c.exporting) return "/data/dataflow";
  if (c.users) return "/access/users";
  return "/forbidden";
};

const routes = [
  { path: "/", redirect: () => {
    const home = homeWithoutData();
    if (home) return home;
    const pref = localStorage.getItem("raven_default_view");
    return pref === "Dashboard" ? "/data/dashboard" : "/data/latest";
  }, name: "Home" },
  { path: "/login", component: Login, name: "Login" },

  { path: "/management/authorities", component: Authorities, name: "Authorities" },
  { path: "/management/zones", component: Zones, name: "Zones" },
  { path: "/management/networks", component: Networks, name: "Networks" },
  { path: "/management/stations", component: Stations, name: "Stations" },
  { path: "/management/samplingpoints", component: SamplingPoints, name: "SamplingPoints" },
  { path: "/management/processes", component: Processes, name: "Processes" },
  // AQR3 names the table AssessmentRegimeZone, so the route and the menu say that.
  // The module keeps the shorter `assessmentregimes` name -- see its routes.py.
  { path: "/management/assessmentregimezones", component: AssessmentRegimes, name: "AssessmentRegimes" },
  { path: "/management/assessmentdata", component: AssessmentData, name: "AssessmentData" },
  { path: "/management/assessment", component: Assessment, name: "Assessment" },
  { path: "/management/pollutionleveladjustment", component: PollutionLevelAdjustment, name: "PollutionLevelAdjustment" },
  { path: "/management/complianceassessmentmethod", component: ComplianceAssessmentMethod, name: "ComplianceAssessmentMethod" },
  { path: "/management/documents", component: Documents, name: "Documents" },
  { path: "/management/spatialrepresentativeness", component: SpatialRepresentativeness, name: "SpatialRepresentativeness" },
  { path: "/management/models", component: Models, name: "Models" },

  { path: "/data/dashboard", component: Dashboard, name: "Dashboard" },
  { path: "/data/latest", component: Latest, name: "Latest" },
  { path: "/data/historical", component: Historical, name: "Historical" },
  { path: "/data/dataflow", component: Dataflow, name: "Dataflow" },
  { path: "/data/statistics", component: Statistics, name: "Statistics" },
  { path: "/data/exceedances", component: DataExceedances, name: "DataExceedances" },
  { path: "/data/map", component: Map, name: "Map" },
  { path: "/data/rnotebook", component: RNotebook, name: "RNotebook" },

  { path: "/processing/import", component: Import, name: "Import" },
  // The import log is part of the Import page now.
  { path: "/processing/importlog", redirect: "/processing/import" },
  { path: "/processing/calculate", component: Calculate, name: "Calculate" },
  { path: "/processing/convert", component: Convert, name: "Convert" },
  { path: "/processing/autovalidate", component: AutoValidate, name: "AutoValidate" },
  { path: "/processing/scale", component: Scale, name: "Scale" },
  { path: "/processing/samplingpointgroups", component: SamplingPointGroups, name: "SamplingPointGroups" },

  { path: "/qualitycontrol/validate", component: Validate, name: "Validate" },
  { path: "/qualitycontrol/verify", component: Verify, name: "Verify" },

  { path: "/misc/settings", component: Settings, name: "Settings" },
  { path: "/misc/preaggregation", component: PreAggregation, name: "PreAggregation" },
  { path: "/misc/aqi", component: Aqi, name: "Aqi" },
  { path: "/misc/notifications", component: Notifications, name: "Notifications" },
  { path: "/misc/plugins", component: PluginManager, name: "PluginManager" },
  { path: "/misc/upgrade", component: FinishTheUpgrade, name: "FinishTheUpgrade" },

  { path: "/access/users", component: Users, name: "Users" },
  { path: "/access/groups", component: Groups, name: "Groups" },
  // The spelling before 4.502.49.2, for bookmarks.
  { path: "/acess/:page(users|groups)", redirect: (to) => `/access/${to.params.page}` },

  ...pluginRoutes,

  { path: "/forbidden", component: Forbidden, name: "Forbidden" },
  { path: "/:pathMatch(.*)*", component: Notfound }
];

const router = createRouter({
  history: createWebHistory(),
  routes
});

router.beforeEach(async (to, from, next) => {
  Eventy.hideMessage();
  var isAuth = Auth.isAuth();
  if (to.name !== "Login" && !isAuth) next(to.fullPath === "/" || to.redirectedFrom?.fullPath === "/" ? { name: "Login" } : { name: "Login", query: { redirect: to.fullPath } });
  else next();
});

export default router;
