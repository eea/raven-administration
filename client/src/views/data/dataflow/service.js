import { Get, Post, Download, DownloadWithHeaders } from "../../../helpers/request";

const Service = {
  // The export list comes from the AQR3 registry on the server, so adding a
  // reporting table needs no frontend change.
  tables: async () => Get("/api/dataflow/csv/tables"),
  getAvailableYears: async () => Get("/api/dataflow/csv/available_years"),

  // What is marked for EEA reporting, what will actually export, and what cannot.
  // Year-independent: it is about metadata being present, not about a year's data.
  scope: async () => Get("/api/dataflow/scope"),

  // Exported values longer than AQR3 allows. On demand: it renders every table.
  widths: async (year) => Get("/api/dataflow/widths" + (year ? `?year=${year}` : "")),

  downloadTable: async (code, year) =>
    Download(`/api/dataflow/csv/${code}`, year ? { year } : {}),

  // Returns the response, not just the file: X-AQR3-Empty lists the tables that
  // exported as a header row only.
  downloadAll: async (year) =>
    DownloadWithHeaders("/api/dataflow/csv/download_all", year ? { year } : {}),

  // CAM is derived rather than entered, so it has to be refreshed before export.
  recalculateCompliance: async (year) =>
    Post("/api/dataflow/compliance/recalculate", { year }),

  // Everything still outstanding before this database can be submitted. The same
  // list as Misc -> Finish the upgrade; shown here because this is the page where
  // a submission is actually built, and a problem found after sending is the
  // expensive kind.
  upgradeTasks: async () => Get("/api/management/upgrade/tasks")
};

export default Service;
