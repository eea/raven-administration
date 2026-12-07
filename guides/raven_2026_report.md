# RAVEN in 2026: work report

What was done on RAVEN in 2026, up to 4 December. The changes between the two versions are
described in [raven3_to_raven4.md](raven3_to_raven4.md); this report is about the work and
when it was done.

## Summary

- **RAVEN 4 was built this year.** It reports to Reportnet 3 under AQR3 v5.02 and replaces
  RAVEN 3's XML dataflows. All 17 AQR3 tables are exported, plus the up-to-date data (UTD)
  endpoint.
- **Scale:** 325 commits on the RAVEN 4 branch, about 65,000 lines added and 24,000
  removed. The database went from the first v4 structure to schema version **4.502.42**
  through 32 numbered migrations (011–042), applied automatically when the API starts.
- **RAVEN 3 can be upgraded.** A migration script copies a RAVEN 3 database into RAVEN 4,
  and the *Finish the upgrade* page lists what still has to be filled in before the first
  submission.
- **Compliance is calculated.** Assessment regimes, their links to sampling points and
  models, and the compliance rows (CAM) are set up in one wizard, and the compliance
  figures are computed from the measurements.
- **Checks before submitting** catch, before Reportnet 3 does, the series and values it
  would reject.
- **New platform features:** plugins, an observation change log, a dashboard, statistics,
  directive exceedances, an R Notebook, a read-only MCP server for AI assistants, and a
  redesigned interface.
- **RAVEN 3 was maintained alongside:** eight releases, 3.5.2 to 3.6.0.
- **Documentation:** a page-by-page guide, a guide mapping the database onto AQR3, a
  RAVEN 3 to 4 guide and a deployment guide. They are also built as one HTML page.

---

## RAVEN 4, month by month

### January–February: the new database structure

- Frontend and backend packages upgraded; Python 3.12.
- Docker set up for more concurrent requests; health endpoint; nginx caching and routing
  for the single-page client.
- Export of dataflows H–K to the Plans and Programmes system.
- Every page moved onto the new database structure: Settings, Authorities, Networks,
  Stations, Sampling points, Processes, Zones, Latest and Historical data, Map, Validate,
  Auto validate, Convert, Calculate, Statistics, Local AQI and Notifications.
- Samples merged into sampling points, observing capabilities into processes.
- Add and edit moved from a side panel to dialogs, laid out the same way on every page.

### March: migration, AQR3 export, documents and spatial representativeness

- **RAVEN 3 to 4 migration script**, including an `--init-only` mode that builds an empty
  RAVEN 4 database.
- New Reportnet 3 export; the old Reportnet 3 code and endpoints removed.
- **Documents** module.
- **Spatial representativeness**, with its export.
- First version of the **Dashboard**.
- Historical data:
  - plots grouped in the hover, and the same time axis whatever the browser's time zone;
  - the hour or day highlighted in the table;
  - equipment shown, and invalid values visible;
  - separate downloads of the aggregated values.
- Validity flag 4 counted as valid.
- Code lists shown by notation rather than label.
- Missing values stored as -9900.
- Clock-skew tolerance for tokens.
- Cron merged into the main `docker-compose.yml`.

### April: plugins

- **Plugin system:**
  - plugins load at runtime;
  - install, update and uninstall from the Plugin Manager;
  - plugins can supply branding, a public configuration and extra fields on pages.
- Document upload.
- Column chooser on tables; responsive table height.
- The version is read from the deployment rather than written into the code.

### May: grouped processing and the dashboard

- **Sampling point groups** for validation, import and scaling.
- Calculated series in Scale; pivot view in Historical data.
- Ctrl+K search on pages.
- Dashboard: sampling points without data yet, keyboard shortcuts, better charts.
- Fixes: a race condition that left calculations undone, and imports from loggers with an
  unknown sampling point.

### June–July: logs and permissions

- **Observation log**: every change to a measurement is recorded, with who made it and why.
  It can be viewed per timestamp.
- **Sampling point log**: comments and events for each sampling point.
- **Plugin permissions** on user groups, and plugin panels on the Dashboard.
- **Favourites**: saved dashboard plots for each user.
- Plugin actions in Validate's context menu.

### August: AQR3 v5.02

- Database brought to AQR3 v5.02:
  - settings hold the country and reporting time zone;
  - time zone offsets are derived from the code list;
  - assessment regime columns renamed to the AQR3 names.
- Migrations take a lock, so two API instances cannot apply them at once. Migrations
  001–010 were folded into `schema.sql`.
- The export streams large tables instead of holding them in memory. Empty tables are
  still written, as files with only a header.
- The remaining AQR3 entities can now be managed:
  - sampling point location history (SPL);
  - gridded and external model results (MRI, MRE);
  - assessment regimes (ARZ);
  - pollution level adjustments (ADJ);
  - external spatial representativeness areas (SRE);
  - document attachment and original URL (DOC_05, DOC_06).
- Code-list columns and the station EoI code may be empty, for series and stations that
  are not reported.
- **Observation change history** with filter rules and user preferences.
- **Daily check log**.
- Date range presets.

### September: authorities, processes and compliance

- **Authorities** rebuilt around the AQR3 key: authority instance, role and e-mail.
- **Processes** keyed on id, sampling point and activity begin, with generated ProcessIds.
- **Compliance assessment method** page.
- Explicit **reporting scope**: which stations and sampling points are reported to EEA.
- Directive thresholds and exceedance calculations updated.
- Meteorological parameters moved into the pollutant id space, kept out of reporting.
- Plugins can supply sampling point metadata: local names, units and comments.
- Help tips on the sampling point fields.

### October: finishing the upgrade

- **Finish the upgrade** page.
- Documents: upload a PDF or give a URL; generated DocumentId prefix.
- SPL reports a sampling point's whole lifetime.
- CSV import on Assessment data, Models, Pollution level adjustments and Spatial
  representativeness.
- Spatial representativeness:
  - uploaded areas are saved whole, however large;
  - polygons and lines are filled with grid cells;
  - one row per SRS application, as in AQR3.
- Assessment regimes: linked sampling points and models; the assessment type decides which
  kind of method can be linked.
- **The RAVEN 3 XML code removed.**
- MapLibre maps.
- Latest data shows the end of the period and the network time zone.
- Compliance:
  - a recalculation filtered by zone or pollutant keeps the other rows;
  - recalculation feedback links to the row that needs fixing.
- Pre-aggregation runs in the background.
- Statistics configuration seeded in the v4 form.

### November: assessment setup, review fixes and the new interface

- **Assessment setup**: one page for regimes, links and compliance, with a wizard that
  generates a year's regimes and links sampling points by zone.
- **CAM figures computed**: IsExceedance, PollutionLevel and DataCoverage.
- AQR3 output corrected after an external review against the reporting guide:
  - code-list terms;
  - Y/N/X booleans;
  - the SRSId format;
  - ZoneCategory;
  - generated SamplingPoint ids (`SPO_<EoI>_<pollutant>_<n>`).
- **Importing** permission: a group can import measurements without being able to edit
  metadata.
- **Redesigned interface**: collapsible sidebar, quick jump to any page, colour palettes,
  new typography.
- Session expiry warning, with *Stay signed in*.
- Historical data: wind rose and pollution rose, and external data sources through
  plugins.
- **Read-only MCP server** for AI assistants, off by default.
- Plans and Programmes export can use the stored compliance.
- Migration instructions for RAVEN 3 databases.

### December (to the 4th)

- **UTD** (up-to-date data, formerly E2a): rows changed since the caller's last request,
  in the OMR format. A new `data_changed_at` column decides which rows have changed, and
  it is also the ResultTime.
- **Checks before submitting**, on Dataflow:
  - meteorological series are kept out of the export and listed;
  - code-list terms Reportnet 3 rejects;
  - a missing time zone;
  - adjustments no compliance row refers to;
  - values longer than the AQR3 columns allow.
- Fixes ported from RAVEN 3:
  - e-mail through Microsoft Graph;
  - ozone validity flag 4.
- A missing value (-9900) is never valid.
- Convert and Calculate downloads fixed.
- Validate skips verified rows instead of failing the request.
- Verify is faster on large databases.
- R Notebook:
  - a read-only database role;
  - stricter permissions;
  - file names confined to the notebook folder.
- Deployment guide in the README.
- Guides: page by page, database vs AQR3, and a single HTML page.
- Custom logo; logo and favicon follow the colour palette; a default palette for the site.

---

## RAVEN 3 maintenance

RAVEN 3 stayed in use while RAVEN 4 was built and got eight releases:

| Release | Date | Changes |
|---|---|---|
| 3.5.2 | 18 June | Ozone validity flag 4 in validation |
| 3.5.3–3.5.4 | 3–4 August | Flag 4 included in the queries; small fixes |
| 3.5.5 | 12 August | Earliest selectable year changed to 2005 |
| 3.5.6 | 16 September | New map background tiles |
| 3.5.7 | 24 September | E-mail notifications through Microsoft Graph |
| 3.5.8 | 9 October | Latest data shows the time zone offset |
| 3.6.0 | 20 November | Importing permission; script for the Strong acidity (SA) pollutant; clearer e-mail log |

The fixes that apply to RAVEN 4 have been ported to it.

---

## Open items

- **MOE MethodApplication width.** The AQR3 guide gives MOE_07 as varchar(20), but three
  terms in the EEA model application code list are longer, among them
  `spatialrepresentativeness` (25). RAVEN assumes EEA accepts varchar(50). This needs EEA's
  confirmation.
- The first paragraph of the README still describes the RAVEN 3 XML dataflows.
