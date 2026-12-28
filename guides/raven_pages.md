# RAVEN v4 admin: pages and features

Every page in the RAVEN v4 admin UI, with a screenshot and what it can do. The companion
guide [raven_db_vs_reporting_schema.md](raven_db_vs_reporting_schema.md) covers how the
database maps onto the AQR3 v5.02 reporting tables.

**About the screenshots.** The screenshots were taken on a test instance with demo data
(country Malta / MT, timezone UTC+01) with no plugins installed, running RAVEN version
4.502.40. Dialogs were only opened, never saved.

**No plugins.** This documents core RAVEN only. Plugins are not covered, so plugin pages, menu
items and columns do not appear. Where a page has a plugin extension point, the text says so.

**Menu groups and permissions.** The sidebar groups are Management, Data, Import process,
Quality control, Misc and Access. Each item appears only if the user's group has the right
claim (see [Permissions and menu items](#permissions-and-menu-items)).
Three management pages have no menu entry of their own: Assessment regime zones, Assessment
data and Compliance assessment method. You reach them from Assessment or by a direct link.

## Contents

1. [App shell and login](#1-app-shell-and-login)
2. [Management](#2-management): Documents, Authorities, Zones, Networks, Stations, Sampling Points, Sampling Processes, Assessment regime zones, Assessment data, Assessment, Compliance assessment method, Spatial Representativeness, Models / OBE, Pollution Level Adjustments
3. [Data](#3-data): Dashboard, Latest, Historical, Dataflow, Statistics, Exceedances, Map, R Notebook
4. [Import process, quality control, misc and access](#4-import-process-quality-control-misc-and-access): Import (upload and import log), Auto validate, Convert, Calculate, Scale, Groups, Validate, Verify, Settings, Pre aggregation, Local AQI, Notifications, Plugins, Finish the upgrade, Users, Access groups, Forbidden, 404

---

## 1. App shell and login

RAVEN v4 is a web client on top of a REST API. Permissions are JWT claims. The sidebar hides menu items the user's claims do not allow, the API enforces the same claims on every route, and network access limits which stations and sampling points each user sees.

---

### App shell (all pages except login)

Layout: a progress bar, toast messages, the session expiry banner, the **sidebar**, the **top bar**, the page itself and the **quick-jump palette**.

#### Sidebar
- **Brand/logo**: shows app name and subtitle. Clicking it goes to "Home", which redirects to the page chosen as the start page (see Default view below).
- **Collapse / expand**: the **Collapse** button at the bottom switches to a 72 px icon rail. The **Expand sidebar** icon switches back. The setting is kept per browser. The rail is the default: the sidebar only starts expanded if the user expanded it before. In rail mode, hovering or tapping a group icon opens a flyout listing that group's pages.
- **Groups**: Management, Data, Import process, Quality control, Misc, Access, plus any plugin groups. Click a group header to fold or unfold it (kept per browser). Groups and items the user's claims do not allow are hidden.
- **Filter ("Find page…")**: filters the menu by page name or group name. Press `/` to focus it, Enter to open the first match, Esc to clear. Shows "No pages match …" when nothing matches.
- **Alerts**: a **Server restart required** button (shown when a plugin needs a restart; opens Plugins) and a **New version available** button (opens the GitHub CHANGELOG).
- **User card** (footer): avatar with initials, the user's name, and the version (`v4.502.x`). Double-click the version to copy it. The **Sign out** button logs out and goes to /login.
- **Palette picker**: six colour swatches (Graphite (default), Forest, Petrol, Copper, Light, Indigo). They change the sidebar and accent colours, kept per browser. In rail mode one button cycles to the next palette. There is **no dark mode** for the content area; the "Light" palette only gives a light sidebar.
- **Mobile (<1024 px)**: the sidebar becomes an off-canvas drawer, opened with the hamburger in the top bar. It closes after you pick a page.

#### Top bar
- Breadcrumb: group icon/name › page icon/name. The browser tab title is set to `<page> · <tabTitle>`.
- **Go to page…** button (shortcut Ctrl+/ or ⌘/) opens the quick-jump palette: fuzzy search over every page the user may open, with arrow keys and Enter. Ctrl+K is a different thing: the per-page grid filter on pages such as Latest data.

#### Session expiry warning
- A banner appears at the top centre 2 minutes before the JWT expires (default lifetime 1 h): "Your session expires in m:ss."
- **Stay signed in** calls `/api/auth/refresh` and swaps the token without leaving the page, so form input survives. **Sign out** ends the session.
- When the token has expired the banner says "Your session has expired. Sign in again to continue." and offers **Sign in again**, which goes to login and comes back to the same page.

#### Default view preference
- The route `/` redirects to `/data/dashboard` if the Dashboard was chosen as the start page, otherwise to `/data/latest`.
- Both pages have a heart icon in their toolbar ("Open here after login" / "Opens here after login") that makes that page the start page. This is a per-browser setting.

#### Extension points (no plugins installed)
- Plugin menu groups.
- Dashboard panels.
- Historical series pickers.
- Plugin menu groups can be gated with plugin permissions on the access groups.


---

### Login — `/login`
![Login](assets/screenshots/login.png)

- **Purpose**: sign in to RAVEN. On a fresh database it is also where the built-in `admin` account gets its password.
- **Required permission**: none (public route). Every other route sends a signed-out user to `/login?redirect=<path>`.
- **Features**:
  - Split layout: a brand panel ("Air quality data, managed end to end." with the pills Monitoring / Quality control / AQR reporting) on large screens, and the form.
  - **Welcome back** form: Username and Password fields, then **Sign in** (Enter also submits). Errors show in a red box. After 10 wrong passwords in 15 minutes the user must wait up to 15 minutes; the message says how long. After login the user goes to the `redirect` path if it is a same-site path, otherwise to Home (the default view).
  - **First-time setup** (when `/api/auth/cancreateadmin` is true): "Create the admin user". Username is fixed to `admin`; you enter Password and Confirm password ("Passwords do not match" appears if they differ), then click **Create admin user**.
- **Data sources**: `POST /api/auth/signin`, `GET /api/auth/cancreateadmin`, `POST /api/auth/create`, and `users` / `groups` (the claims come from the user's groups).
- **Notes**: each browser tab has its own session. The redirect is sanitised against open redirects.


---


**Expanded sidebar and "Go to page" palette (Ctrl+K)**

![Sidebar expanded](assets/screenshots/shell_sidebar_expanded.png)

![Go to page](assets/screenshots/shell_goto_page.png)

---

## 2. Management

The AQR3 table codes used below are AUT, STA, SPO, SPL, SPP, MOE, MRI, MRE, ZGE, ARZ, CAM, SRS, SRI, SRE, ADJ and DOC.

**Menu placement.** The sidebar's **Management** group lists Documents, Authorities, Zones, Networks, Stations, Sampling Points, Sampling Processes, Assessment, Spatial Representativeness, Models / OBE and Pollution Level Adjustments. **Assessment regime zones**, **Assessment data** and **Compliance assessment method** have no menu entry of their own. You reach them inside Assessment (each step's **Table** view, or its **Open as full page** icon next to Columns), through deep links (`?focus=`), or by typing the route.

**Permission claims** (JWT). `management` shows a page. `management && allnetworks` shows it only to users who can see all networks. The API sometimes asks for more than the menu does. Those cases are listed under each page.


---

### Shared behaviour: the generic manager

Most pages use the same layout: a toolbar, an AG Grid table and a create/edit dialog (generic, or a page-specific replacement). The behaviour below is shared and is not repeated per page.

**Toolbar**
- Page title.
- **Add** (blue `+` button, title "Add"): opens the Add dialog. Some pages hide it.
- **Upload** (upload icon, title "Upload"): shown only on pages that support CSV import. It opens a file picker that accepts `.csv` and `.gpkg`, posts the file and reloads the grid. On success it shows "*<Page> imported successfully*".
- **Download** (download icon, title "Download"): downloads the table as CSV. Some pages hide it.
- Page-specific toolbar buttons, such as the wand icons, appear after these.
- **Type to filter** search box on the right. It is a client-side, case-insensitive substring match across *all* fields of each row, including hidden columns.
- **Ctrl+K** opens a "Filter this page…" palette that drives the same filter and shows the result count. Enter or Esc closes it.

**Grid**
- Every column is sortable and has an AG Grid column filter in its header menu.
- Long headers show a tooltip when truncated.
- **⊞ Columns** (above the grid, top-right) shows or hides columns. Some columns are hidden by default. Your choices are stored per page in the browser.
- **Double-click** a row, or press **Enter** on it, to open the Edit dialog.
- **Right-click** a row, use the **⋮** button at the end of the row, or press **Shift+F10** (or the menu key) for the context menu, which has an "Actions" header:
  - **Edit**
  - **Duplicate**, only where enabled. It opens Add, prefilled from the row.
  - **Delete**, which asks first and names the row
  - Page-specific items
  - Always present: **Copy cell value**, **Copy rows as CSV** and **Copy headers as CSV** (to the clipboard).
- **Deep link `?focus=<key>[,<key>…]`** selects, highlights (yellow) and scrolls to those rows, and clears the search box first. A composite key is written as its values joined with `|`. If the row is missing, a warning toast appears. Compliance feedback links on Dataflow and Assessment use this.
- **`?from=setup`**: when a page is opened from Assessment (the **Open as full page** icon), an **← Assessment** button appears in the toolbar and returns to the same year, step and table view.

**Create/Edit dialog** (generic)
- Titled "Add <Entity>" or "Edit <Entity>".
- Fields are split into **Required** and **Optional** sections. Some pages place them side by side, others stack them.
- Field types: text, number, checkbox, lookup (dropdown), textarea, and date-time picker (sent as `yyyy-MM-dd HH:00`, so minutes are dropped).
- Fields that cannot change after creation, usually the Id, show as disabled in Edit.
- Fields can have an ⓘ help tooltip. Some include a link to the directive.
- **Save** stays disabled until every required field has a value. Number 0 and unchecked checkboxes count as values.
- Empty strings are sent as `null`.
- **Escape** or **×** closes the dialog. If something was changed, Raven asks first. **Cancel** closes it without asking.
- Messages: "Inserting/Updating/Deleting data, Please wait!", then "<Page> saved" or "<Page> deleted".
- Server errors appear as the API's message.

**Keys**
- Most pages use a single `id` column.
- AQR3 tables with composite keys are keyed on all key columns. For those, an update sends `{key: <original key>, values}`, so changing a key field *moves* the row rather than leaving the old one behind. Delete removes one row at a time by key.

**CSV import/export** (generic `/api/imports/<table>` and `/api/exports/<table>`)
- Used by Authorities, Zones, Networks, Stations, Sampling points, Sampling processes and Documents.
- Both import and export need **`management` + `allnetworks`** on the API side.
- The export has v1 (legacy) column headers and doubles as the import template. A `/api/v2/...` variant with AQR3 v5.02 headers exists, but the UI does not use it.
- The import accepts `.csv`, or `.gpkg` (the geometry becomes WKT in `geom`). Each row is validated by type.
- Rows are **upserted** on the table's primary key, so re-importing an exported file updates the existing rows.

**Per-entity CSV import/export** (`…/import` and `…/export`)
- Used by Assessment data, Models, Pollution level adjustments and Spatial representativeness.
- Each row goes through the same checks as the form.
- Errors are reported as "Row N: …".
- The whole file is rolled back on the first error.
- The export is the template.

**Plugins.** Only **Sampling points** has a plugin extension point. Plugins can add fields, lookups and service hooks there. No plugins are installed, so none appear. Lookup dropdowns tolerate a missing plugin lookup.

---

### Documents — `/management/documents`
![Documents](assets/screenshots/management_documents.png)

<details><summary>More screenshots</summary>

**context menu**

![context menu](assets/screenshots/management_documents__context_menu.png)

</details>

- **Purpose:** Register the supporting documents (reports, QA documents, justifications) that other records reference, and optionally host their PDFs. Feeds AQR3 **DOC** (Documentation).
- **Required permission:** `management && allnetworks` (the API itself only checks `management`).
- **Features:**
  - Standard grid, search, Add, Edit, Delete, CSV **Upload** and **Download** (table `documents`).
  - **Custom Create/Edit dialog**:
    - **Id builder.** Choose **Data Table** and **Type** first. A read-only prefix `DOC_<type>_<table>_` is then built from their short codes, and you type the rest (e.g. `NO0042A_1`).
    - The rest may only contain letters, digits and `_ - .`, and the whole Id is at most 255 characters. An inline error and a live "Id: …" preview are shown.
    - The suffix box stays disabled until both dropdowns are chosen.
    - The Id cannot be changed after creation.
  - Optional **PDF** file input in the dialog. The row is saved first and the PDF uploaded afterwards. When a file is chosen, Attachment and Original URL are disabled because they are filled from the upload. If the upload fails, the document is kept without the file.
  - Row context menu **Upload PDF** opens the "Upload PDF — <id>" dialog:
    - Pick a file and click **Upload**.
    - Shows the resulting **Public URL** with a link and a **Copy** button.
    - Each upload creates a new permanent URL. Old URLs keep serving the old file.
- **Fields:**

| Field | DB column | Mandatory |
|---|---|---|
| Data Table | `datatable_id` (lookup) | yes |
| Type | `documentobject_id` (lookup) | yes |
| Id | `id` (DOC_04) | yes (prefix generated, not editable later) |
| Attachment | `documentattachment` (DOC_05, max 100) | no |
| Original URL | `document_original_url` (DOC_06, max 100) | no |
| PDF | stored in `document_files` | no |

- **Notes/gotchas:**
  - The API rejects files that are not PDF (it checks the extension and the `%PDF-` magic bytes) and files over the size limit.
  - The public URL must fit in 100 characters (DOC_06). Set `PUBLIC_BASE_URL` short enough.
  - Deleting a document deletes its files, and their URLs stop working.
  - The EEA flags documents that nothing references. Reference each document from a station, process, model, regime, adjustment or plan.
  - Other pages' document dropdowns are filtered by Data Table. For example, Stations only lists documents whose Data Table is MeasurementStation.


---

### Authorities — `/management/authorities`
![Authorities](assets/screenshots/management_authorities.png)

- **Purpose:** Contact details of the bodies responsible for air quality reporting and assessment, and their roles. Feeds AQR3 **AUT** (Authority). CountryCode comes from the instance setting.
- **Required permission:** `management && allnetworks`. The API also requires `allnetworks`.
- **Features:**
  - Standard grid, search, Add, Edit, Delete, CSV Upload and Download (`authorities`).
  - Composite key **(Instance Id, Role, Email)**. All three are editable, and editing moves the row.
  - The dialog shows Required and Optional side by side.
  - URL and Address are hidden columns by default. Show them via ⊞ Columns.
- **Fields:**

| Field | DB column | Mandatory |
|---|---|---|
| Instance Id | `id` (AUT_02: country, NUTS, zone or network id) | yes (key) |
| Role | `authority_role_id` (AUT_03) | yes (key) |
| Email | `email` (AUT_04) | yes (key) |
| Name | `authority_name` (AUT_06) | yes |
| Instance | `authority_instance_id` (AUT_05) | no |
| Person | `person_name` (AUT_09) | no |
| URL | `authority_url` (AUT_07) | no |
| Address | `authority_address` (AUT_08) | no |
| Status | `authority_status_id` (AUT_10) | no |

- **Notes/gotchas:** Email is part of the key, so the same role for the same instance can have several organisations (e.g. the submitting authority and the national reference lab).


---

### Zones — `/management/zones`
![Zones](assets/screenshots/management_zones.png)

<details><summary>More screenshots</summary>

**edit map**

![edit map](assets/screenshots/management_zones__edit_map.png)

</details>

- **Purpose:** Air quality zones (and NUTS regions) with their boundary geometry. Feeds AQR3 **ZGE** (ZoneGeometry) and the zone attributes of **ARZ**. Zones are also used to match stations to regimes by location.
- **Required permission:** `management && allnetworks`. The API also requires `allnetworks`.
- **Features:**
  - Standard grid, search, Add, Edit, Delete, CSV Upload and Download (`zones`). A `.gpkg` upload carries the geometry.
  - **Custom Create/Edit dialog** with a geometry section:
    - **Source EPSG Code** selector: EPSG:4326 WGS84, 4258 ETRS89 or 3035 LAEA. The server transforms the geometry to 4326.
    - **Upload GeoJSON File** (`.json` or `.geojson`). It accepts a FeatureCollection (the first feature is used), a Feature, or a bare Geometry.
    - "✓ Geometry loaded" or "No geometry" indicator.
    - Leaflet **Preview** map with a basemap. The polygon is drawn in red and the map zooms to fit it.
  - **Save is disabled until a geometry is loaded.** The other required fields are *not* enforced client-side in this dialog.
- **Fields:**

| Field | DB column | Mandatory |
|---|---|---|
| Id | `id` | yes (fixed after create) |
| National Code | `zone_national_code` | yes |
| Name | `name` | yes |
| Area (km²) | `zone_area` | yes |
| Type | `zone_type_id` | no |
| Category | `zone_category_id` (ARZ_06, default `aqzone`) | yes |
| Geometry | `geom` (from GeoJSON) | yes |

- **Notes/gotchas:**
  - Area is typed in by hand and is not computed from the geometry.
  - Editing a zone without uploading a new file keeps its current geometry, because the existing GeoJSON is loaded into the dialog.
  - Help tooltips are not shown in this dialog.


---

### Networks — `/management/networks`
![Networks](assets/screenshots/management_networks.png)

- **Purpose:** Monitoring networks, which group stations and carry the timezone and organisational level. They have no AQR3 table of their own; the values are denormalised onto every **STA** row (NetworkId, NetworkName, NetworkOrganisationalLevel, Timezone, NetworkDocumentId).
- **Required permission:** `management`.
  - Creating a network (insert) and the lookups endpoint additionally require `allnetworks` on the API.
  - The grid only lists networks the user has access to.
- **Features:** Standard grid, search, Add, Edit, Delete, CSV Upload and Download (`networks`).
- **Fields:**

| Field | DB column | Mandatory |
|---|---|---|
| Id | `id` | yes (fixed after create) |
| Name | `name` | yes |
| Organisational Level | `network_organisational_level_id` | yes |
| Timezone | `timezone_id` (STA_06) | yes |
| Document | `network_document_id` | no (not shown in the grid) |

- **Notes/gotchas:**
  - A user without `allnetworks` gets the page in the menu, but the lookups call fails, so the dropdowns are empty and they cannot create networks.
  - CSV import and export also need `allnetworks`.


---

### Stations — `/management/stations`
![Stations](assets/screenshots/management_stations.png)

<details><summary>More screenshots</summary>

**edit**

![edit](assets/screenshots/management_stations__edit.png)

**new**

![new](assets/screenshots/management_stations__new.png)

</details>

- **Purpose:** Measurement stations. Feeds AQR3 **STA** (MeasurementStation). The station's coordinates, altitude, area classification and supersite flag also provide the defaults for **SPL** (SamplingPointLocation).
- **Required permission:** `management`. Rows are limited to the user's accessible networks. The API checks access to the station or network on insert, update and delete.
- **Features:**
  - Standard grid, search, Add, Edit, Delete, CSV Upload and Download (`stations`). Upload and Download need `allnetworks`.
  - Help tooltips on **EEA Reporting** and **EoI Code**.
  - Supersite is a Y / N / Not applicable dropdown.
- **Fields:**

| Field | DB column | Mandatory |
|---|---|---|
| Id | `id` | yes (fixed after create) |
| Name | `name` (STA station name) | yes |
| National Code | `station_national_code` | yes |
| Latitude / Longitude | `latitude`, `longitude` (SPL_09/10 default) | yes |
| Altitude | `altitude` (m, SPL_11 default) | yes |
| Area | `station_area_id` (SPL_05 default) | yes |
| Network | `network_id` | yes |
| Supersite | `supersite` Y/N/X (SPL_08, default N) | yes |
| Document | `document_id` | yes (UI) |
| EEA Reporting | `report_to_eea` (default on) | no |
| EoI Code | `station_eoi_code` (STA_02) | no |

- **Notes/gotchas:**
  - The station and all its sampling points are left out of AQR3 when **EEA Reporting** is off.
  - A reporting station also needs an **EoI Code**, because AQR3 is keyed on it. Stations marked for reporting without a code are listed on the Dataflow page.
  - The EoI code must not change once reported.
  - The Document dropdown only lists documents with Data Table *MeasurementStation*, so create one on Documents first. The form requires it.
  - Name, National Code, coordinates and Document are hidden from the grid and cannot be shown via ⊞ Columns.


---

### Sampling Points — `/management/samplingpoints`
![Sampling Points](assets/screenshots/management_samplingpoints.png)

<details><summary>More screenshots</summary>

**context menu**

![context menu](assets/screenshots/management_samplingpoints__context_menu.png)

**edit**

![edit](assets/screenshots/management_samplingpoints__edit.png)

**location history**

![location history](assets/screenshots/management_samplingpoints__location_history.png)

**view log**

![view log](assets/screenshots/management_samplingpoints__view_log.png)

</details>

- **Purpose:** The measured series (one pollutant at one station). Feeds AQR3 **SPO** (SamplingPoint) and the default values of **SPL** (SamplingPointLocation). Per-period location overrides are kept in the Location history dialog.
- **Required permission:** `management`. The API checks station or sampling point access. CSV Upload and Download need `allnetworks`.
- **Features:**
  - Standard grid, search, Add, Edit, Delete, CSV Upload and Download (`sampling_points`). `from_time` and `to_time` are included, so Active From can be bulk-set.
  - **Auto-generated Id.** Leave Id empty on create to get `SPO_<StationEoICode>_<PollutantId as 4 digits>_<n>`, using the lowest free n from 100 (e.g. `SPO_MT00007_0008_100`). This needs the station's EoI code and an EEA pollutant; otherwise the API asks you to type an Id. Existing ids are never renamed.
  - **Auto-generated / validated Reference Id** (SPO_03):
    - Left empty, it becomes `SPOref_<EoI>_<pollutant 4 digits>_<1–99>`.
    - If you type one, it must match that format and name the point's own station and pollutant.
    - Clear it after moving the point to another station or pollutant so it is regenerated.
  - Extensive ⓘ help per field (AQR3 code, guide text). Hotspot links to Directive (EU) 2024/2881.
  - Context menu **View log** opens "Sampling point log — <id>":
    - Lists entries with Created, By, Type (Manual / Daily check / Migration), Period from/to and Comment.
    - **Add entry** opens a form with Period from \*, Period to \* and Comment \*.
  - Context menu **Location history** opens "Location history — <id>" (AQR3 SPL periods):
    - Table of Begin, End ("current"), Station area, Category, Lat, Lon, Alt and Inlet, with edit and delete icons per row.
    - **Add period** prefills Location begin with the latest period's end.
    - Form fields: Location begin \*, Location end, Station area, Category, Hotspot, Supersite, Latitude, Longitude, Altitude, Inlet height, Building, Kerb and Emission source distance.
    - An empty field falls back to the sampling point or station value, which is shown as the placeholder or "— value —" option.
    - The API **rejects overlapping periods**.
    - Delete asks for a browser confirm.
  - Plugin extension point. A plugin can add fields here, for example to identify local components that have no EEA pollutant. No plugins are installed, so none appear.
- **Fields:**

| Field | DB column | Mandatory |
|---|---|---|
| Id | `id` (SPO_02) | no (generated if empty; fixed after create) |
| Station | `station_id` (SPO_05) | yes |
| Time Resolution | `time_resolution_id` | yes |
| Unit | `unit_id` | yes |
| Category | `sampling_point_category_id` (SPL_06) | yes |
| Private / Public API | `private`, `use_in_public_api` | yes (checkbox) |
| Inlet Height | `inlet_height` (SPL_12) | yes |
| Building / Kerb Distance | `building_distance`, `kerb_distance` (SPL_13–14) | only when Category is Traffic |
| Emission Source Distance | `emission_source_distance` (SPL_15) | only when Category is Industrial, Port or Airport |
| Reference Id | `sampling_point_reference_id` (SPO_03) | no (generated) |
| Active From / To | `from_time` (SPL_03 default) / `to_time` (SPL_04) | no (but From is part of the SPL key) |
| Hotspot | `hotspot` Y/N/X (SPL_07, default N) | yes (in Optional block, has default) |
| Logger Id | `logger_id` | no |
| Daily Check | `daily_check` | no |
| EEA Reporting | `report_to_eea` (default on) | no |
| Pollutant | `pollutant_id` (SPO_04) | no |
| PNSD Inversion | `pnsd_inversion_id` (OMP_17, `aq/PNSDinversion`); for a PNSD series (pollutant 6004) only. Column hidden in the grid by default | no |

- **Notes/gotchas:**
  - Leaving **Active From** empty produces a blank mandatory SPL_03 column in the export.
  - A point is reportable only if its station is reportable with an EoI code, it has an EEA pollutant, and **EEA Reporting** is on.
  - A point is closed by ending its process, not by deletion.
  - Location periods are for small moves and changed surroundings of fixed points, not for mobile sensors.


---

### Sampling Processes — `/management/processes`
![Sampling Processes](assets/screenshots/management_processes.png)

<details><summary>More screenshots</summary>

**edit**

![edit](assets/screenshots/management_processes__edit.png)

</details>

- **Purpose:** The equipment configuration and operating period behind a sampling point. Feeds AQR3 **SPP** (SamplingProcess).
- **Required permission:** `management`. Delete on the API also requires `allnetworks`.
- **Features:**
  - Standard grid, search, Add, Edit, Delete, CSV Upload and Download (`processes`).
  - Composite key **(Id, Sampling Point, Activity Begin)**. The same ProcessId may be reused across several sampling points. Editing a key field moves the row.
  - Read-only grid columns are joined from the sampling point: **Station** and **Pollutant**, plus **Time Resolution** and **Unit** (hidden by default).
  - Many columns are hidden by default (⊞ Columns): Sampling Point, Measurement Type, Method, Analytical Technique, Equivalence Demonstrated and the three Document columns.
- **Fields:**

| Field | DB column | Mandatory |
|---|---|---|
| Id | `id` (SPP_02) | yes (fixed after create) |
| Sampling Point | `sampling_point_id` (SPP_03) | yes |
| Activity Begin | `process_activity_begin` | yes |
| Activity End | `process_activity_end` | no |
| Measurement Type | `measurement_type_id` | no |
| Method | `method_id` | no |
| Equipment | `equipment_id` | no |
| Equipment Identifier | `equipment_identifier` (Raven-internal serial/asset tag) | no |
| Analytical Technique | `analytical_technique_id` | no |
| Equivalence Demonstrated | `equivalence_demonstrated_id` | no |
| Data Quality / Equivalence Demonstration / Process Document | `data_quality_document_id`, `equivalence_demonstration_document_id`, `process_document_id` | no |

- **Notes/gotchas:**
  - The menu label is "Sampling Processes" and the page title is "Sampling processes".
  - The SPP export inner-joins sampling points, so a process without a valid sampling point is dropped.
  - The pollutant (SPP_06) is read from the sampling point and is edited there.
  - Date-times are saved at whole hours.


---

### Assessment regime zones — `/management/assessmentregimezones`
![Assessment regime zones](assets/screenshots/management_assessmentregimezones.png)

<details><summary>More screenshots</summary>

**linked**

![linked](assets/screenshots/management_assessmentregimezones__linked.png)

</details>

- **Purpose:** Assessment regimes: zone × pollutant × environmental objective × classification year. Feeds AQR3 **ARZ** (AssessmentRegimeZone). This is the raw table behind step 1 of Assessment.
- **Required permission:** No menu entry. Reach it from Assessment (shown for `management && allnetworks`). The API requires `management` + `allnetworks`.
- **Features:**
  - Grid, search, Add, Edit and Delete.
  - **No Download and no Upload.** The service has neither.
  - The dialog shows Required and Optional side by side.
  - **Auto-derived Id.** Leave Id empty and the API builds `ARE_<ZoneId>_<PollutantId>_<ObjectiveType>_<ProtectionTarget>_<ReportingMetric>_<ClassificationYear>_<idx>`. A typed Id must match that mandatory format. The Id cannot be edited afterwards.
  - Threshold Exceedance is validated against the classifications the objective allows.
  - Toolbar **wand icon** ("Generate regimes for a year") opens the **Generate assessment regimes** popup:
    - **Classification Year** (current year and five back) and the **Only pollutants assessed in the zone (measured or modelled)** checkbox.
    - **Find missing** lists zone × objective combinations without a regime, with columns Zone Code, Zone, Pollutant, Objective Type, Protection Target, Reporting Metric and Points in zone.
    - An editable **Classification** column is proposed from the previous five years against the assessment thresholds. Hover to see the reasoning; click to change it.
    - Optional **Classification Document**.
    - Select rows and click **Generate** (with nothing selected, all listed rows are generated).
    - **Next: link sampling points →** goes to Assessment step 2.
    - Opening the page with `?wizard=1&year=` opens this popup directly.
  - Context menu **Linked sampling points / models** opens the links dialog (described under Assessment). It lists, edits and deletes links, and **Add sampling points / models…** multi-links them.
- **Fields:**

| Field | DB column | Mandatory |
|---|---|---|
| Pollutant | `pollutant_id` | yes |
| Zone | `zone_id` | yes |
| Objective Type | `objective_type_id` | yes |
| Protection Target | `protection_target_id` | yes |
| Reporting Metric | `reporting_metric_id` | yes |
| Classification Year | `classification_year` | yes |
| Id | `id` (ARZ_02) | no (derived) |
| Threshold Exceedance | `assessment_threshold_exceedance_id` | no |
| Postponement Year | `postponement_year` | no |
| Fixed Measurement Reduction | `fixed_measurement_reduction` Y/N/X (default N) | no |
| Resident Population / Year | `zone_resident_population`, `zone_resident_population_year` | no |
| Classification Document | `classification_document_id` | no |

- **Notes/gotchas:**
  - Deleting a regime cascades to its assessment-data links and compliance rows.
  - A regime without linked methods produces no CAM rows, and the EEA flags it.
  - Malformed legacy ids are repaired on Misc → Finish the upgrade (`repair-id`), not here.


---

### Assessment data — `/management/assessmentdata`
![Assessment data](assets/screenshots/management_assessmentdata.png)

- **Purpose:** Records which assessment methods (sampling points, MOD_ models, OBE_ estimates) assess which regime, over which period. It is not an AQR3 table itself. It is the junction from which **CAM** (ComplianceAssessmentMethod, CAM_05/CAM_07) is derived. This is the raw table behind step 2 of Assessment.
- **Required permission:** No menu entry. Reach it via Assessment. The API requires `management` + `allnetworks`.
- **Features:**
  - Grid, search, Add, Edit, Delete, CSV **Upload** and **Download** (per-entity import with form checks; the export is the template).
  - Resolved read-only grid columns: Zone, Pollutant, Objective (type/metric), Assessment Method and Kind. **Check** (hidden by default) shows "⚠" for legacy rows whose method does not fit their type.
  - **Custom dialog**:
    - Choose **Assessment Type** (CAM_07) first.
    - The single method field then relabels and filters to match: measurement types (fixed, fixedrandom, indicative, other) → **Sampling Point**; Modelling → **Model (MOD_)**; Objective estimation → **Objective Estimation (OBE_)**.
    - Changing the type clears a method that no longer fits.
    - Legacy mismatched rows open with a yellow warning.
    - The API refuses both methods or neither, and refuses mismatches.
  - **Suggest mode** via deep link `?link=<sampling point>&year=`, which the compliance feedback's "Add a link →" uses:
    - Opens "Link <sp>" with that year's regimes for the point's pollutant as a checklist.
    - Each regime is tagged *in zone*, *other zone* or *already linked*. In-zone regimes are pre-ticked.
    - **Save N links** inserts them all together (all or nothing).
  - Toolbar **wand icon** ("Link sampling points by zone") opens the **Link sampling points by zone** popup:
    - Pick a Classification Year.
    - It lists, for each regime of the year, the reporting sampling points that measure the regime's pollutant, sit at a station inside the zone, and are not yet linked. Type defaults to the previous type or *fixed*.
    - Select rows and click **Link** (with nothing selected, all listed rows are linked).
    - **← Regimes** and **Next: calculate compliance →** navigate to Assessment steps 1 and 3.
    - Opening the page with `?wizard=1&year=` opens this popup directly.
- **Fields:**

| Field | DB column | Mandatory |
|---|---|---|
| Assessment Regime | `assessment_regime_id` | yes |
| Assessment Type | `assessmenttype` (CAM_07) | yes |
| Sampling Point / Model (MOD_/OBE_) | `sampling_point_id` / `model_id` → generated `assessmentlocal_id` (CAM_05) | exactly one |
| Valid From / Valid To | `from_time`, `to_time` | no (blank = unbounded) |
| Description | `assessmentmethodedescription` | no |

- **Notes/gotchas:**
  - **Set Valid To instead of deleting.** A deleted link removes its CAM rows on the next recalculation, including years that were already submitted.
  - The by-zone linker matches by station coordinates. Models have no location, so link them per regime via "Linked sampling points / models".


---

### Assessment — `/management/assessment`
![Assessment](assets/screenshots/management_assessmentsetup.png)

<details><summary>More screenshots</summary>

**existing**

![existing](assets/screenshots/management_assessmentsetup__existing.png)

**step2**

![step2](assets/screenshots/management_assessmentsetup__step2.png)

**step3**

![step3](assets/screenshots/management_assessmentsetup__step3.png)

</details>

- **Purpose:** One page that shows and completes a reporting year's assessment: an overview, then regimes (**ARZ**) → assessment-method links (Assessment data) → compliance (**CAM**). (Screenshots are from the earlier "Assessment" layout.)
- **Required permission:** `management && allnetworks`.
- **Features:**
  - **Year selector**, covering the current year and five years back. The default is last year. The year is kept in `?year=`.
  - **Stepper:** Overview, 1 Regimes, 2 Sampling points, 3 Compliance. Each step shows a status (✓ done, ! todo, – blocked) and a note such as "3 to generate", "12 to link" or "4 without a level". Deep link: `?step=0|1|2|3` (0, the overview, is the default). **← previous** / **Next →** buttons at the bottom move between the steps.
  - **Help text** is one line per view; **More** expands the details. The choice is remembered per browser.
  - **Overview:** one card per step with the year's counts, what is missing (for regimes both the combinations assessed in a zone and all EEA combinations), and buttons to review or fix it (Review regimes, Generate n, Review links, Link n, View, Calculate/Recalculate). A year with no regimes shows "<year> is not set up yet" with **Start: generate regimes →**.
  - **Step 1 – Regimes.** Opens on the year's regimes with Zone, Pollutant, Objective, Classification and **Linked methods**. A count of 0 is shown in red bold. Double-click a regime, or right-click → **Linked sampling points / models**, to open the links dialog. This is the only place a model is linked.
    - **Generate missing (n):** the embedded generator. It offers the **Only pollutants assessed in the zone (measured or modelled)** checkbox, **Refresh**, Classification Document, the editable Classification column and **Generate**. **← Back to list** returns.
    - **Table:** the embedded Assessment regime zones manager, covering every year, with an **Open as full page** icon (⤢) next to **Columns** in its toolbar.
  - **Step 2 – Sampling points.** Opens on the year's links: Zone, Pollutant, Objective, Assessed by, Kind, Type, Valid to and Check.
    - **Link missing (n):** the embedded by-zone linker with **Link**.
    - **Table:** the embedded Assessment data manager, with an **Open as full page** icon (⤢) next to **Columns** in its toolbar.
    - An amber expandable notice lists **regimes with no sampling point that could be linked**. Each has **Link model…**, which opens the links dialog, and **Delete**, which deletes the regime after a confirm. Its links and compliance rows go with it.
  - **Step 3 – Compliance.**
    - **Summary:** read-only CAM grid with Zone, Pollutant, Objective, Assessed by, Type, Exceeds (Y in red), Level ("missing" in red), Coverage % and Preliminary. Retracted rows are struck through. A count line has a link to the rows without a pollution level.
    - **Calculate <year>** / **Recalculate <year>** button. It is disabled when nothing is linked.
    - After a run, the **compliance feedback** box shows rows written, skipped counts by reason, out-of-scope points, regimes with no rows, and per-entry links to fix things: "Add a link →", the regime, the sampling point or model, and "link by zone →".
    - **Table:** the embedded Compliance assessment method manager for the year, with an **Open as full page** icon (⤢) next to **Columns** in its toolbar.
  - **Linked sampling points / models dialog**:
    - Lists links with Assessment method, Kind, Assessment type, Valid from/to and Description, each with **Edit** (inline; only types valid for that method) and **Delete** (with a warning confirm).
    - **Add sampling points / models…** opens a multi-add view. Choose Assessment type (which filters to sampling points, MOD_ or OBE_), Search, Valid from/to and Description, tick candidates (or tick all), then click **Link N selected**. **Back** returns to the list.
- **Notes/gotchas:**
  - The raw tables are mounted only when their view is first picked, and they keep their filter state afterwards.
  - Recalculation keeps the hand-entered CAM values (pollution level, MQI, deletion and so on).
  - The page counts regimes by `classification_year`.


---

### Compliance assessment method — `/management/complianceassessmentmethod`
![Compliance assessment method](assets/screenshots/management_complianceassessmentmethod.png)

- **Purpose:** The yearly compliance situation per regime and assessment method. Feeds AQR3 **CAM** (ComplianceAssessmentMethod). Rows are derived by *Recalculate compliance*. Here you fill in the figures the evaluation does not produce and retract rows.
- **Required permission:** No menu entry. Reach it via Assessment step 3 or Dataflow feedback links. The API requires `management` + `allnetworks`.
- **Features:**
  - **No Add, no Delete and no Download/Upload.** Edit only, by double-click or context menu → Edit.
  - Toolbar **year selector**. Calculated years are listed, plus last year and the linked year; uncalculated years are marked "(not calculated)". It honours `?year=` with `?focus=`.
  - Toolbar **wand icon** ("Recalculate compliance for <year>") opens a yellow confirm banner with **Assessment**, **Recalculate <year>** and **Cancel**. After a run, the compliance feedback box appears. `?wizard=1` opens the banner directly.
  - Retracted rows (Deletion) are shown at 50 % opacity.
  - The key columns are shown read-only in the dialog: Reporting Year, Assessment Regime Id, Data Aggregation Process Id and Assessment Method Id.
  - Grid-only columns: Assessment Method, Zone, Data Aggregation Process, Pollutant, Assessment Type and Attainment Id. Objective Type, Reporting Metric and Calculated At are hidden by default.
- **Fields (editable):**

| Field | DB column | Mandatory |
|---|---|---|
| Is Exceedance | `is_exceedance` Y/N/X/unknown (CAM_08) | no |
| Data Coverage (%) | `data_coverage` (CAM_09) | no |
| Pollution Level | `pollution_level` (CAM_10) | no in UI, but **required by AQR3** |
| Pollution Level Adjusted | `pollution_level_adjusted` (CAM_11) | no |
| Relative Uncertainty Value (%) | `relative_uncertainty_limit` (CAM_12 RelativeUncertaintyValue, sampling points) | no |
| Assessment MQI | `assessment_mqi` (CAM_13, models) | no |
| Correction Flag | `correction_flag` Y/N/X (CAM_14) | no |
| Preliminary Reason | `preliminary_reason_id` (CAM_17) | no |
| SRS Id | `srs_id` (CAM_16; lookup of Spatial Representativeness areas) | no |
| Attainment Index | `attainment_index` (CAM_15 ordering index 1–99, default 1) | no |
| Deletion | `deletion` (CAM_18) | no |

- **Notes/gotchas:**
  - A recalculation keeps the hand-entered values only while the evaluation has no value of its own. A computed value wins.
  - Raise Attainment Index only to split a regime into several compliance situations.
  - The SRS Id dropdown is empty until an area exists on Spatial Representativeness.


---

### Spatial Representativeness — `/management/spatialrepresentativeness`
![Spatial Representativeness](assets/screenshots/management_spatialrepresentativeness.png)

<details><summary>More screenshots</summary>

**new**

![new](assets/screenshots/management_spatialrepresentativeness__new.png)

</details>

- **Purpose:** Spatial representativeness areas of sampling points or models, and exceedance extents. Feeds AQR3 **SRS** (SpatialRepresentativeness), **SRI** (SRSInline, the grid cells) and **SRE** (SRSExternal, the GeoTIFF reference). CAM_16 links to the SRS Id.
- **Required permission:** `management`. The API also requires only `management`.
- **Features:**
  - An SRS Id that is not in the mandatory AQR3 format, or whose middle part names no existing sampling point (AssessmentMethodId) or zone and pollutant, or whose metric is not a reporting metric, is shown in **red**. Such areas usually arrived from an older Raven, SQL or a migration. The **Id format** column (off by default; turn it on under Columns) says OK, Wrong format, Unknown sampling point or zone, or Unknown reporting metric, so filtering on it lists only the ones to fix. The editor refuses the same ids on save, and Finish the upgrade reports them.
  - Grid, search, Add, Edit, Delete, **Duplicate** (enabled in the context menu), CSV **Upload** and **Download**. The CSV holds the applications only, without the cells.
  - Key: **SRS Application Id**. The grid shows a **Cells** count.
  - **Custom dialog**:
    - **SRS Id** with **Generate…**. Pick *Sampling point* or *Model (zone and pollutant)*, then the sampling point or zone + pollutant, the Reporting metric and the Reporting year, and click **Use this SRS Id**. The API builds `SRS_<AssessmentMethodId>_<metric>_<year>_<n>` or `SRS_<ZoneId>_<PollutantId>_<metric>_<year>_<n>` with the lowest free n.
    - **SRS Application** (spo_sr / exc_sr).
    - **SRS Application Id** is auto-filled as `<SRS Id>_spo` or `<SRS Id>_exc` until you type your own, and is fixed after save.
    - **Result Encoding** (inline / external).
    - **Spatial Resolution**.
    - **Representativeness Assessment Method** (optional).
    - **GeoTIFF Attachment**, shown only for *external*.
  - **Area (grid cells)** for inline areas:
    - Source EPSG (4326 / 4258 / 3035) and **Upload spatial file**. Accepted formats: GeoJSON, GeoPackage, Shapefile (.shp or .zip), GeoParquet and GeoTIFF.
    - Polygons and lines are filled with cells of the chosen Spatial Resolution, so choose the resolution first. Changing the resolution re-parses the file.
    - The area is stored in EPSG:3035.
    - Shows "✓ N points". The Leaflet preview draws at most 2000 points, but all points are saved.
  - Duplicate copies the cells from the source application, typically to create the area's other application.
- **Fields:**

| Field | DB column | Mandatory |
|---|---|---|
| SRS Id | `srs_id` (SRS_02, mandatory format) | yes |
| SRS Application | `srs_application` (SRS_04) | yes (default spo_sr) |
| SRS Application Id | `srs_application_id` (SRS_03, ≤50) | yes (auto) |
| Result Encoding | `result_encoding_id` (SRS_05) | yes (default inline) |
| Spatial Resolution | `spatial_resolution` (SRI_05/SRE_03) | yes |
| Representativeness Assessment Method | `representativeness_assessment_method_id` (SRS_06, model/OBE) | no |
| GeoTIFF Attachment | `geotiff_attachment` (SRE_04) | yes when external |
| Area | SRI cells | yes for a new inline area |

- **Notes/gotchas:**
  - An area may have at most one application of each kind.
  - An external area has no cells. You upload its GeoTIFF to Reportnet3 yourself.
  - Staged uploads expire. If saving fails with "no longer available", re-upload the file.


---

### Models / OBE — `/management/models`
![Models / OBE](assets/screenshots/management_models.png)

<details><summary>More screenshots</summary>

**context menu**

![context menu](assets/screenshots/management_models__context_menu.png)

</details>

- **Purpose:** Models and objective-estimation methods used as assessment methods. Feeds AQR3 **MOE** (ModelObjectiveEstimation), **MRI** (MOEResultInline, gridded results) and **MRE** (MOEResultExternal). They also feed CAM_05 when linked to regimes.
- **Required permission:** `management && allnetworks` (the API only checks `management`).
- **Features:**
  - Grid, search, Add, Edit, Delete, CSV **Upload** and **Download**. One model per row with form checks; gridded results are not included.
  - **Id format** is enforced by the API: it must start with `MOD_` (model) or `OBE_` (objective estimation). The prefix decides which assessment types can link the method.
  - Context menu **Upload gridded results** opens "Upload gridded results — <id>":
    - **Choose file** (GeoTIFF) \*, Spatial resolution \*, Aggregation process \* (defaults to the model's), Start \*, End, Pollutant (defaults to the model's), Unit and Validity.
    - Pixels are reprojected and snapped to the EEA INSPIRE grid in EPSG:3035, and averaged per cell.
    - Re-uploading the same timestep and aggregation process replaces the earlier cells.
    - The result shows "Stored N grid cell(s) at X m".
  - Context menu **External gridded results** opens "External gridded results — <id>" (MRE):
    - One row per timestep, with Start, End, Aggregation, Pollutant, Unit, Res. and GeoTIFF columns.
    - **Add result** form: Start \* and Aggregation process \* (both part of the key), End, Pollutant, Unit, Validity, Spatial resolution, and GeoTIFF file name (.tif or .tiff, ≤100 characters).
    - Edit and delete icons per row.
- **Fields:**

| Field | DB column | Mandatory |
|---|---|---|
| Id | `id` (MOD_… / OBE_…) | yes (fixed after create) |
| Aggregation Process | `data_aggregation_process_id` | yes |
| Pollutant | `pollutant_id` | yes |
| Result Encoding | `result_encoding_id` | yes |
| Method Application | `method_application_id` | yes |
| Name | `assessment_method_name` | no |
| Generic MQI | `generic_mqi` | no |
| Data Quality Document / Method Document | `data_quality_document_id`, `method_document_id` | no |

- **Notes/gotchas:**
  - For external results, Raven stores only the file name. The raster itself must be attached in Reportnet 3 under exactly that name.
  - Generic MQI and the document fields are not shown in the grid and cannot be shown via ⊞ Columns.


---

### Pollution Level Adjustments — `/management/pollutionleveladjustment`
![Pollution Level Adjustments](assets/screenshots/management_pollutionleveladjustment.png)

- **Purpose:** Deductions from measured levels for natural sources or winter sanding/salting, per attainment. Feeds AQR3 **ADJ** (PollutionLevelAdjustment).
- **Required permission:** `management && allnetworks`. The API also requires `allnetworks`.
- **Features:**
  - Grid, search, Add, Edit, Delete, CSV **Upload** and **Download** (per-entity import with form checks; the export is the template).
  - Composite key **(Attainment, Adjustment Source)**. Both are editable, and editing moves the row.
  - The dialog shows Required and Optional side by side.
  - API rule: an **assessment method can be used for only one adjustment source per attainment**. Otherwise the save is refused with an explanatory message.
- **Fields:**

| Field | DB column | Mandatory |
|---|---|---|
| Attainment | `attainment_id` (ADJ_02) | yes (key) |
| Adjustment Source | `adjustment_source_id` (ADJ_03; 16 causes) | yes (key) |
| Assessment Method | `adjustment_assessment_method_id` (ADJ_04, model/OBE) | no |
| Justifying Document | `adjustment_document_id` (ADJ_05) | no |

- **Notes/gotchas:**
  - The **Attainment** dropdown is empty until a compliance calculation has run (Recalculate compliance on Dataflow or Assessment step 3), because attainments are produced by that calculation.
  - Enter the adjusted level itself in CAM (Pollution Level Adjusted).

---

## 3. Data

### Dashboard — `/data/dashboard`
![Dashboard](assets/screenshots/data_dashboard.png)

<details><summary>More screenshots</summary>

**add plot**

![add plot](assets/screenshots/data_dashboard__add_plot.png)

</details>

- **Purpose**: a personal board of small live time-series charts (cards) for monitoring recent data, with shortcuts into validation, scaling and the daily-check log.
- **Required permission**: `data`.
- **Features**:
  - Toolbar: **Add** (+) opens the **Add Plot** dialog. The heart sets the Dashboard as the start page. The star (**Manage favorites**) opens the Favorites manager, where you can view, rename and delete saved favorites and expand one to list its series.
  - Empty state: "No plots configured yet" with an **Add your first plot** button.
  - **Add Plot / Edit Plot** dialog:
    - **Title**.
    - **Time range** presets: 6h / 12h / 24h / 3d / 7d / 14d.
    - **Plot type**: line / bar.
    - **Width**: Auto / Full row.
    - **Series** grid: multi-select of sampling points with columns Station, Pollutant, Timestep, Unit, Equipment, Eq. ID, Latest date. It has a search box and column filters.
    - Buttons: **Apply favorite** (star dropdown), **Save as favorite**, **Cancel**, **Add plot** / **Save**.
  - Each card:
    - Title and the current preset.
    - Icon buttons: **Open in Historical** (all series), **Open in Validate**, **Open in Scale** and **View daily check log**. The last three ask you to pick one series. Then **Refresh**, **Configure** and **Remove** (asks for confirmation).
    - Chart (Chart.js) with one y-axis per unit, zoom, and double-click to reset zoom.
    - Right-click a data point for a menu: **Validate at this point**, **Open in Historical here**, **Daily check log**.
  - Legend per series: click to hide or show it, hover to highlight it. A compact readout shows the AQI colour, latest value with unit, and the hour. Right-click the readout for details: latest value, coverage % (n/expected points), timestep and instrument.
  - **Daily check** checkbox on series flagged `daily_check`, shown only to users with the `management` claim. Click it to log today's check. Right-click it to add or edit a comment ("Daily check — <series>" dialog).
  - Cards lay out in a 2-column grid on wide screens. A lone last card spans the full row.
- **Data sources**:
  - `GET /api/data/dashboard/sampling_points` (sampling_points + stations + network_access + eea_pollutants / eea_times / eea_concentrations + processes / eea_measurementequipments).
  - `POST /api/data/dashboard` (aggregation over `observations`, Original values, coverage 75).
  - `GET /api/data/latest` (latest value/AQI).
  - Favorites: `/api/data/favorites*` (table `user_favorites`, per user).
  - Daily check: `/api/management/samplingpoints/log/insert` and `/log/daily_check_state`.
- **Notes/gotchas**:
  - The plot layout is stored only in the browser. It does not follow the user to another browser. Favorites are stored in the database and shared with Historical's favorites picker.
  - Cards always show Original (non-aggregated) values.
  - Plugin dashboard panels render below the cards when present.


---

### Latest data — `/data/latest`
![Latest data](assets/screenshots/data_latest.png)

<details><summary>More screenshots</summary>

**context menu**

![context menu](assets/screenshots/data_latest__context_menu.png)

</details>

- **Purpose**: one row per sampling point with its newest observation, to see at a glance which series are up to date. This is the default start page.
- **Required permission**: `data`.
- **Features**:
  - Grid columns: Station, Pollutant/Meteo, Timestep, First endDate, Latest endDate (both shown with the network time zone), AQI (coloured dot), Value, Validity, Verification, Unit, SPO.
  - Freshness colouring on Latest endDate: normal if newer than 3 h, orange if older than 3 h, red if older than 6 months. Rows whose validity is not 1 are tinted red.
  - Toolbar: a quick filter text box (also Ctrl+K), the heart to make this the start page, and **Download** (CSV `latest_data`, includes Time zone).
  - **EEA AQI / Local AQI** radio buttons, shown only if any series has a local AQI. The choice is remembered in the browser and shared with the Map.
  - Column filters. Copy options: copy rows or headers as CSV to the clipboard.
  - Right-click a row for **Plot data** (opens Historical with the last 14 days), **Validate data** (Validate with the same window), and **Scale data** (hidden for calculated series).
- **Data sources**: `GET /api/data/latest`. It reads the first and last observation per sampling point (`observations` through lateral joins), plus sampling_points, stations, network_access, eea_timezones, eea_pollutants / eea_times / eea_concentrations, processes / eea_measurementequipments, and `aqi` (EEA and LOCAL ranges).
- **Notes**: the page is read-only and loads once, so reload it to refresh. All times are endDates (period end) in the network's time zone.


---

### Historical data — `/data/historical`
![Historical data](assets/screenshots/data_historical.png)

<details><summary>More screenshots</summary>

**pivot**

![pivot](assets/screenshots/data_historical__pivot.png)

**plotted**

![plotted](assets/screenshots/data_historical__plotted.png)

</details>

- **Purpose**: plot and tabulate any set of series over any period, with any aggregation.
- **Required permission**: `data`.
- **Features**:
  - **From / To** datetime pickers, plus **Presets**: This week, Last week, This month, Last month, This year, Last year. The default range is this week.
  - **Aggregation** list: Raw (import_value), Original (value), Hour, Day, Moving 24 hour, Moving eight hour, Moving eight hour max, Month, Year, Winter year, Winter season, Summer year, AOT40 Vegetation, AOT40 forest protection, Period.
  - **Coverage %** slider (0–100, default 75). It is disabled for Raw and Original.
  - **Sampling Points** grid: multi-select with Station, Pollutant, Timestep, Unit, Equipment and Eq. Identifier. It lists only series active in the chosen period. A star button (**Select favorite series**) applies a saved favorite.
  - **Plot data** collapses the form into a summary line (period | aggregation | coverage | n sampling points) with **Modify** and **Re-plot** buttons.
  - Chart:
    - Custom legend: click to hide a series, hover to highlight it.
    - One y-axis per unit.
    - Drag or scroll to zoom; double-click to reset zoom.
    - Checkboxes **Start Y-axis at zero:** and **Bar chart:**.
    - **Wind rose:** checkbox, only shown when a wind-direction series is plotted. It opens a Wind rose / Pollution rose panel: 16 sectors, speed classes 0.5–2 … ≥8 m/s, calm < 0.5 m/s. You pick the Wind direction, Wind speed and Pollutant series.
  - Data grid under the chart:
    - Raw/Original columns: From / To / Value / Pollutant / Unit / Valid ✓✗ / Network / Station / Equipment.
    - Aggregated columns: Datetime / Value / Coverage / ….
    - Invalid rows are tinted. Hidden series are left out of the grid.
    - **Pivot view / Row view** toggle: the pivot has one column per series.
    - A PNSD series (drawn as a heatmap) gets its own **PNSD** grid below. Row view has one row per size bin (From / To / Lower / Upper nm / Value / Unit / Validity / Verification, or Scans for averages). Its own **Pivot view / Row view** toggle, on the PNSD title line, switches to one row per scan and one column per size bin. Invalid bins are tinted, and left empty in the pivot.
  - Toolbar **Download** saves a CSV of the current view: rows (`historical_data`) or pivot (`historical_data_pivot`). PNSD goes to a separate file in the same shape (`historical_pnsd` or `historical_pnsd_pivot`).
  - Deep links: `?ids=1;2&from=…&to=…` pre-selects the series and plots straight away. Dashboard, Latest data and others use this.
- **Data sources**: `GET /api/data/historical/timeseries` (series the user can access), `POST /api/data/historical` (aggregation over `observations`), and `/api/data/favorites`.
- **Notes**:
  - Raw shows `import_value` (before scaling); Original shows the stored `value`.
  - Values that are invalid or not verified enough are NULL in `value` but kept in `actual_value` (the Value column).
  - Plugin pickers ("external series") appear under the grid when installed.


---

### Dataflow — `/data/dataflow`
![Dataflow](assets/screenshots/data_dataflow.png)

<details><summary>More screenshots</summary>

**2025**

![2025](assets/screenshots/data_dataflow__2025.png)

</details>

- **Purpose**: build the EEA e-Reporting submission. It exports the AQR3 (Reportnet3 schema v5.02) tables as CSV files, one at a time or all in a ZIP, for a chosen reporting year. It also refreshes the derived ComplianceAssessmentMethod table and lists, before export, anything that would make Reportnet3 reject the submission.
- **Up-to-date delivery (UTD, formerly E2a)** has no page. It is the API endpoint `GET /api/dataflow/utd?last_request=<ISO datetime>`, which EEA (or another client) polls about hourly. It returns the same OMR CSV as the table below, for every reportable observation whose data (value, scaled value or validity) changed after `last_request`, instead of one reporting year. Verify does not count as a change. See [`dataflow_e2a.md`](dataflow_e2a.md) for how to call it and [UTD in the schema guide](raven_db_vs_reporting_schema.md#53-how-values-leave) for what counts as a change.
- **Required permission**: `exporting` (menu item and all `/api/dataflow/*` endpoints). The upgrade-blocker panel also needs `management`. Without it the panel is silently hidden.
- **Features** (toolbar title "Dataflow Export"):
  - **Reporting Year** select. The list holds the years in which any sampling point was active. It defaults to last year if that year is in the list.
  - **Check column widths**: lists exported values longer than the AQR3 v5.02 column allows (Reportnet 3 rejects those rows), for the selected year. Shown in a red panel with the table, column, row, length and value, and a **Dismiss** button. A value that is an EEA codelist term is marked "EEA codelist term — report to EEA": the data is right, and the guide's column is too narrow for its own codelist (for example `spatialrepresentativeness`, 25 characters, in MOE MethodApplication, which is varchar(20)). RAVEN assumes EEA will accept these codelist terms; see [gotcha 23 in the schema guide](raven_db_vs_reporting_schema.md#6-gotchas). It runs on demand because it renders every table.
  - **Recalculate compliance**: runs the exceedance evaluation (directive 2024/2881) for the year and stores the CAM rows, replacing that year's rows.
    - A compliance feedback panel then shows the rows written, rows skipped by reason, points out of scope, and assessment regimes that produced no rows.
    - The panel has links into Assessment data, for example "link by zone →" and "Add a link →", and a **Dismiss** button.
    - The panel is cleared when the year changes.
  - **Download all (ZIP)**: `aqr3_export_<timestamp>.zip` holding every table.
    - Tables with no rows are included as header-only files and marked **empty** in the list. A toast says "Exported X of N tables with data…".
    - Year-dependent tables are skipped only when no year is given.
  - Export table, listing the AQR3 tables the server provides. Columns are Code, File (`<Name>[_<year>].csv`), Description, and a download button per table. The 18 tables:
    - AUT Authority
    - STA MeasurementStation
    - SPO SamplingPoint
    - SPL SamplingPointLocation
    - SPP SamplingProcess
    - MOE ModelObjectiveEstimation
    - **OMR ObservationMeasurementResult** (year)
    - **MRI MOEResultInline** (year)
    - **MRE MOEResultExternal** (year)
    - ZGE ZoneGeometry
    - ARZ AssessmentRegimeZone
    - **CAM ComplianceAssessmentMethod** (year)
    - SRS SpatialRepresentativeness
    - SRI SRSInline
    - SRE SRSExternal
    - ADJ PollutionLevelAdjustment
    - DOC Documentation
    - **OMP ObservationMeasurementResultPNSD** (year): particle number size distribution, one row per size bin
  - Single-table downloads are streamed and gzip-compressed. OMR can be several hundred MB for a year.
  - **Blocker panel** (red), shown only when there are blockers: "N things will have this submission rejected". Each item says "fix in <where>" and the panel links to Misc → Finish the upgrade.
  - **Before you submit panel** (amber), shown only when there is something to fix:
    - Stations with `report_to_eea` but no EoI code, with their names listed.
    - Sampling points missing a station EoI code, an EEA pollutant, a unit or a time resolution.
    - Sampling points that measure a meteorological parameter (wind, temperature and so on). AQR3 cannot report them, so they are left out of every table.
    - Fix for those three: complete the metadata, or switch EEA Reporting off on the Stations and Sampling Points pages.
    - No reporting timezone in Settings, for users who cannot see the blocker panel.
    - Exported sampling points whose unit or time resolution is not a term of the AQR3 codelist (a database seeded with abbreviations such as `h` or `5min`). Fix: refresh the EEA vocabularies and pick the matching term.
    - Pollution level adjustments whose AttainmentId no compliance row has. Fix: recalculate compliance, or pick the attainment again on Management → Pollution Level Adjustments.
- **Data sources**:
  - `GET /api/dataflow/csv/tables` (the list of AQR3 tables).
  - `GET /api/dataflow/csv/available_years` (sampling_points from/to).
  - `GET /api/dataflow/scope` (stations / sampling_points `report_to_eea`, settings timezone, unit and time resolution URIs, pollution_level_adjustment vs CAM AttainmentIds).
  - `GET /api/dataflow/widths?year=` (the column width check).
  - `POST /api/dataflow/csv/<code>` (one table as CSV).
  - `POST /api/dataflow/csv/download_all` (the ZIP; response headers `X-AQR3-Included`, `X-AQR3-Empty`, `X-AQR3-Skipped`).
  - `POST /api/dataflow/compliance/recalculate` (runs the exceedance evaluation and stores the CAM rows).
  - `GET /api/dataflow/utd?last_request=` (no page, since 4.502.38; the OMR rows filtered on `observations.data_changed_at` since 4.502.41).
  - `GET /api/management/upgrade/tasks`.
  - Underlying tables: authorities, networks, stations, sampling_points, processes, observations, zones, assessment regimes, assessment data / CAM, spatial representativeness, models, pollution level adjustments, documents, and the eea_* vocabularies.
- **Notes/gotchas**:
  - CAM is derived data. Run **Recalculate compliance** before exporting CAM or the ZIP, otherwise CAM is stale or empty.
  - Attachment columns (DOC_05 PDF, MRE_11 / SRE_04 GeoTIFF) carry only filenames. The files themselves must be uploaded to Reportnet3 separately.
  - Since 4.502.22 the reporting scope is an explicit `report_to_eea` flag.


---

### Statistics — `/data/statistics`
![Statistics](assets/screenshots/data_statistics.png)

<details><summary>More screenshots</summary>

**shown**

![shown](assets/screenshots/data_statistics__shown.png)

</details>

- **Purpose**: compute yearly AQ statistics (EEA aggregation processes) per sampling point for one pollutant, over one or more years.
- **Required permission**: `data`.
- **Features**:
  - **Years**: multi-select list (Ctrl/Cmd-click). Years run from the earliest to the latest sampling point; the newest is pre-selected.
  - **Pollutants**: only pollutants that have entries in the `statistics` table.
  - **Aggregation Process**: depends on the pollutant, e.g. P1Y, P1Y-hr-max, P1Y-day-max, P1Y-P1D-per99, P1Y-3daysabove50, P1Y-daysabove25, winter-AVG, AOT40c, AOT40c-P5Y ….
  - Directive indicators: green dots for **Directive 2008/50** and **Directive 2024/2881**, showing which directives use the chosen aggregation process.
  - **Show statistics** fills the grid: Network, EOI, Station, SPO, Pollutant, Aggregation Process, Year, Level, Coverage. The grid has column filters and selectable text.
  - **Download CSV** (appears once there is data): `statistics_<pollutant>_<process>_<timestamp>.csv`.
  - A link to the EEA aggregationprocess vocabulary.
- **Data sources**:
  - `GET /api/data/statistics/years`.
  - `GET /api/data/statistics/pollutants_and_aggregationprocess` (tables `statistics`, `eea_pollutants`, `eea_aggregationprocess`).
  - `POST /api/data/statistics/values` (computed from `observations`). Results are filtered to the user's networks.
- **Notes**:
  - Statistics are computed on the fly for each year, so several years at once can be slow.
  - AOT40 is scaled to the possible hours of the period: measured AOT40 × possible hours / valid hours.
  - Hours are counted on hourly means, also for series with shorter steps.


---

### Exceedances — `/data/exceedances`
![Exceedances](assets/screenshots/data_exceedances.png)

<details><summary>More screenshots</summary>

**evaluated**

![evaluated](assets/screenshots/data_exceedances__evaluated.png)

</details>

- **Purpose**: check every sampling point of one pollutant against the thresholds of a chosen directive for a year (limit / target values, alert / information thresholds, critical levels, WHO guidelines).
- **Required permission**: `data`.
- **Features**:
  - **Year**: years with observations.
  - **Directive**: Directive 2008/50/EC, Directive 2024/2881 (default), WHO Air Quality Guidelines.
  - **Pollutant**: only pollutants that have thresholds for the chosen directive. The list reloads when the directive changes.
  - **Evaluate Exceedances** (shows "Evaluating..." while it runs).
  - Summary: red count of Exceeded, green count of Compliant, grey count of Unknown (no value, or nothing over the threshold but less data than the directive asks for: 75 %, 14 % for metals, BaP and benzene), and the total number of assessments.
  - Grid, one row per sampling point × objective: Air Quality Station Name, Air Quality Network, Air Quality Station Code, Year, Sampling Point Id, Air Pollutant, Protection Target (Health / Vegetation), Objective Type (LV, TV, ALT, INT, CL, LTO, ERT…), Reporting Metric, Air Pollution Level (in the threshold's unit), Unit, Data Coverage, Is Exceedance. The grid has filters and selectable text.
  - An info box and a link to the EEA environmentalobjective vocabulary.
- **Data sources**:
  - `GET /api/data/exceedances/years` (observations).
  - `/directives` (fixed list).
  - `/pollutants?directive=` (pollutants with thresholds for the directive; the thresholds are built in).
  - `POST /api/data/exceedances/evaluate` (computes each objective's statistic and compares it with the threshold).
  - Further endpoints `/evaluate/regime`, `/regimes` and `/sampling_points` exist but this page does not use them.
- **Notes**:
  - There is no CSV button on this page. Copy from the grid instead.
  - A level is rounded once, half up, to the limit's decimals before it is compared (Decision 2011/850/EU, Annex I): 20.4 is not above 20, 20.5 is. The grid shows the level before that rounding.
  - Ozone over three years needs one valid year, AOT40 over five years three; the average is over the valid years.
  - Users limited to some networks see those networks' sampling points.
  - Metals and BaP are evaluated for the PM10 fraction; deposition, PM2.5 and TSP series are left out.
  - This is the per-station evaluation. The zone/regime-based compliance used for reporting is the CAM recalculation on Dataflow.


---

### Map — `/data/map`
![Map](assets/screenshots/data_map.png)

<details><summary>More screenshots</summary>

**tooltip**

![tooltip](assets/screenshots/data_map__tooltip.png)

</details>

- **Purpose**: a map of all accessible stations, coloured by the current AQI of their latest observations.
- **Required permission**: `data`.
- **Features**:
  - Leaflet map on a vector basemap (OpenFreeMap tiles via MapLibre, no API key). It zooms to fit all stations automatically.
  - Circle marker per station. Its colour is the worst AQI among the station's series and its radius grows with the AQI level. Grey (#cccccc) means no data.
  - Hover tooltip (interactive) with station name, network and area classification, plus a table of the station's series sorted by AQI: AQI dot, pollutant, timestep, latest value, unit and station classification.
  - Legend at bottom left: the AQI colour scale, from the best to the worst description.
  - **EEA AQI / LOCAL AQI** radio buttons, shown only when local AQI levels exist. Changing them reloads the stations. The choice is shared with Latest data.
- **Data sources**: `GET /api/data/map/legend` (table `aqi`) and `GET /api/data/map?aqi_type=EEA|LOCAL` (observations at `sampling_points.to_time`, plus stations (lat/lon), network_access, eea_pollutants / times / concentrations, eea_areaclassifications, eea_spocategory, and `aqi` ranges by pollutant + timestep + calculation_type).
- **Notes**:
  - Stations without coordinates do not appear.
  - The page has no time selector; it always shows the latest values.
  - AQI ranges are configured under Misc → Local AQI.


---

### R Notebook — `/data/rnotebook`
![R Notebook](assets/screenshots/data_rnotebook.png)

- **Purpose**: a simple R notebook that runs R snippets against the RAVEN database on a server-side R runner, for ad-hoc analysis and plots.
- **Required permission**: `data` and `allnetworks`, for both the menu item and every `/api/rnotebook/*` route. `allnetworks` because the notebook's database role sees every network. File names are kept inside the `rfiles` folder.
- **Features**:
  - **Workspace** panel: an explanation that a persistent R object **`ravendb_conn`** (RPostgres connection) exists, e.g. `dbReadTable(ravendb_conn, "observations")`. It also shows the status text ("Working document (not saved)" / "Unsaved changes" / "Saved work" / "Loaded file"), a **Filename** field, and the buttons **Save**, **Update** (when a file is loaded) and **Clear** (new empty notebook).
  - **Run All**: resets the R workspace, re-sources the imported files, then runs every section in order.
  - **Add Section**. The notebook starts with 7 empty sections.
  - Per section:
    - "Section n" header showing the first line when collapsed.
    - ▶️ runs this section only, after resetting the workspace and re-sourcing the imports.
    - Status dot: idle grey, running amber, done green.
    - Expand/collapse arrow.
    - CodeMirror editor in R mode.
    - Output area with text output, errors in red, an "Objects:" list and a PNG plot.
  - **Saved Files** sidebar: a list of `.R` files. Click a name to load it; sections are separated by `# ---SECTION n ---` lines. **Import** sources the file into the session so later runs keep it (status "Imported"). **Delete** asks for confirmation.
- **Data sources**: `/api/rnotebook/run`, `/reset`, `/ls`, `/import`, `/rfiles` (GET/POST), `/rfiles/<name>` (GET/PUT/DELETE). The API proxies these to a separate R runner service (`R_API_URL`) with a 300 s timeout. Files are stored in the `rfiles` folder on the server.
- **Notes/gotchas**:
  - It needs the separate R runner service. Without it, runs fail.
  - `ravendb_conn` connects as the read-only role `raven_r_reader` (`sql/r_readonly_role.sql`), using the R service's own `PG*` environment variables, never the API's `DB_URI`. It can read measurements, metadata and reporting tables in every network, but not accounts, groups, notification e-mail lists, plugin configuration or upload tokens, and it cannot write. Before each run the API checks the connection and refuses one that can read `users` or is not read-only.
  - Saved files and the R session are shared by all users. They are not per user.
  - The page uses its own older styling, without the standard toolbar.

---

## 4. Import process, quality control, misc and access

This section covers the menu groups **Import process**, **Quality control**, **Misc** and **Access**, plus the `/forbidden` and 404 pages.

#### How the pipeline fits together

```
Import page / logger push ──► Import
   1 validate CSV columns/types       5 Calculate   (calculated_series → new result rows)
   2 import_value := value            6 Convert     (converted_series factor)
   3 verify (no duplicates, no         7 Fill in missing timesteps (-9900, validity -1, verification 3)
     calculated targets, no verified   8 Auto-validate flagging (autovalidated_series min/max/repeat)
     rows in range, timestep, tz)        + propagate validity to sampling point group members
   4 Scale      (scaling_points)      9 Upsert into observations
                    │
                    ▼
     Quality control ► Validate (observationvalidity_id, per value)
                     ► Verify   (observationverification_id, per sampling point × month)
                    │
                    ▼
     Pre-aggregation (materialized views) ► Data pages / Statistics / Dataflow (reporting)
```

Observation columns written by these pages (`observations` table):

| Column | Meaning | Written by |
|---|---|---|
| `import_value` | Raw value as imported (`-9900` = missing) | Import |
| `scaled_value` | Value after scaling (NULL when the series has no scaling points) | Import, Scale |
| `value` | Final value (scaled → converted, or calculated) | Import, Scale |
| `observationvalidity_id` | EEA validity: `-99` maintenance, `-1` not valid, `1` valid, `2` below detection limit, `3` valid with 0.5×DL substituted, `4` valid, ozone measured with CCQM.O3.2019 | Import (auto-validate, fill-in), Validate |
| `observationverification_id` | EEA verification: `1` verified, `2` preliminary verified, `3` not verified | Import (from file; fill-in and calculated rows get `3`), Verify |
| `touched` | Last write time, by anything | Database trigger on every insert and update |
| `data_changed_at` | When the reported data last changed. Drives the UTD delivery and the AQR3 ResultTime (since 4.502.41). Empty for rows unchanged since that upgrade. | Database trigger on insert and when `value`, `scaled_value` or validity change, so Import, Scale and Validate set it; Verify and updates that change nothing do not |

Every UPDATE to `observations` also goes into `observation_log` through a database trigger. The API records the user name and a change source (`qc_validate`, `qc_verify`, `scaling`, or the value reserved for external importers) with each change, so the **Observation Change History** popup can show who changed what. Manual CSV import does not set a change source.

#### Permissions and menu items

Permissions are booleans on a **Group** (Access → Groups). A user can belong to several groups, and at sign-in the API ORs them together into JWT claims. The sidebar reads the claims to hide menu items. Every API route checks the same claims again, and a 403 response makes the client redirect to `/forbidden`. The router has no per-route guard (only "is logged in"), so typing a URL for a page you lack rights to opens the page shell, and its first API call then sends you to `/forbidden`.

| Claim (Groups checkbox) | Menu items unlocked |
|---|---|
| `management` (Management) | Management group: Networks, Stations, Sampling Points, Sampling Processes, Spatial Representativeness. Together with `allnetworks` it also unlocks Documents, Authorities, Zones, Assessment, Models / OBE, Pollution Level Adjustments, the whole **Misc** group (Settings, Pre aggregation, Local AQI, Notifications, Plugins, Finish the upgrade) and **Import** (was *Manual import*) |
| `data` (Data) | Data group: Dashboard, Latest data, Historical data, Statistics, Exceedances, Map, R Notebook |
| `exporting` (EEA dataflow) | Data → Dataflow (the Data group header shows with `data` OR `exporting`) |
| `importing` (Importing) | Import process → **Import** (was *Manual import*), but only with `allnetworks`. Lets a user import observations without metadata-editing rights (the API accepts `management` OR `importing`, plus `allnetworks`) |
| `processing` (Processing) | Import process → Auto validate, Convert, Calculate, Scale, Sampling point groups |
| `qualitycontrol` (Quality control) | Quality control → Validate, Verify |
| `users` (Users) | Access → Users, Groups |
| `allnetworks` (All networks) | No menu item on its own. It removes the network restriction and is required in addition to `management` for the national/instance-wide pages listed above |
| Networks (multi-select, used when `allnetworks` is off) | Restricts which stations and sampling points the user sees and changes. Processing, QC and management lists are filtered through `network_access`, and write routes reject series outside the user's networks ("Access denied for samplingpoint") |
| Plugin permissions | Shown only when an installed plugin declares group permissions. They gate that plugin's menu groups (none are installed here) |

The Import process group header shows when `processing` OR ((`management` OR `importing`) AND `allnetworks`).

---

### Import — `/processing/import`
![Import](assets/screenshots/processing_import.png)

- **Purpose:** Upload a CSV file of observations into the `observations` table, and follow every import (manual or API) in the import log below the upload. This is the start of the pipeline: an upload runs the full import flow (scale → calculate → convert → fill gaps → auto-validate flagging → upsert).
- **Required permission:** `management` or `importing`, and also `allnetworks` (menu item "Import"; called "Manual import" before 4.502.45).
- **Features:**
  - A collapsible **CSV format** box (closed by default) lists the required CSV headers: `sampling_point_id` (links to Sampling Points), `begin_position`, `end_position` (ISO 8601, e.g. `2001-01-01T00:00:00+01:00`), `value`, `validation_flag`, `verification_flag`, with links to the EEA observationvalidity and observationverification vocabularies, and the optional `data_capture` (percent, AQR3 DataCapture).
  - A file picker and an **Upload** button. Since 4.502.45 the file is imported in the background: the upload returns at once ("… uploaded. It is imported in the background: you can leave this page…"), and when the import ends a message says so on whatever page the user is on (inserted/updated counts, or the error). Pending imports are followed across page reloads (sessionStorage).
- **Data written/read:** writes `observations` (upsert on sampling_point_id + from_time + to_time, setting `value`, `import_value`, `scaled_value` and both flags; the timestamps are set by the database). Reads `sampling_points`, `eea_times`, `calculated_series`, `converted_series`, `scaling_points`, `autovalidated_series`, `sampling_point_groups` and `settings` (timezone). API: `POST /api/imports/observations` (the page sends `background=1` and gets 202 + `import_id`; without it the request waits for the import, as scripts expect). Every import writes an `import_log` row (see Import log). A related endpoint, `POST /api/imports/logger`, is used by data loggers rather than this page.
- **Notes/gotchas:**
  - The import is rejected as a whole if any of these is true: duplicate timestamps for a series, an unknown `sampling_point_id`, a target that is the *result* of a calculation ("Calculated values cannot be imported"), any **verified** observation (verification = 1) already in the date range, including the calculated results that depend on the series ("Import blocked: verified (approved) data already exists…"), a period length that does not match the series timestep, mixed timezones, or a timezone offset different from the one in Settings. Timestamps without an offset are taken as-is.
  - Empty or non-numeric values become `-9900`. Since 4.502.39 every `-9900` value is stored with validity -1, whatever validity the file sends. Gaps between the series' last stored `to_time` and the new data are filled with `-9900` rows (validity -1, verification 3).
  - Auto-validation flags only rows that are not verified and currently valid. When it flags a value, that validity is copied to the other members of the series' sampling-point group that are in the same file.
  - Unlike the logger endpoint, CSV import does not run the extra recalculation of dependent calculated series after the import is saved.
  - Background imports run one at a time per API worker process; a second upload waits as *Queued*. If the API process stops mid-import, nothing from that import is saved and the log shows it as *Interrupted* within about five minutes.

#### Import log (lower part of the Import page)

- **Purpose:** Every import, manual or API, with when it ran, how it ended and what it wrote, so an operator can tell what happened to an upload without looking in the database.
- **Required permission:** the same as the Import page. The old `/processing/importlog` route redirects to `/processing/import`.
- **Features:**
  - One row per import, newest first: **Status** (Queued, Running, Done, Failed, Interrupted), **Type** (Manual = uploaded in RAVEN; API = scripts and data loggers), **What** (Observations (E1a), Logger push, PNSD, Metadata: <table>), File, Size, User, Started, Finished, Took, **Stage** (while running: Checking N rows, Scaling, Calculating…, Writing N values, Committing), Rows in file, Inserted, Updated, Sampling points, Data from/to, **Error**.
  - Filters: Type (All/Manual/API) and **Include logger pushes** (off by default: loggers push every few minutes and would bury the uploads). A search box and column filters as on other tables.
  - A **Columns** button to show or hide columns, remembered per browser. Shown by default: Status, File, Started, Took, Rows in file, Inserted, Sampling points and Error; the others (Type, What, Size, User, Finished, Stage, Updated, Data from, Data to) can be switched on. Status is always shown.
  - Refreshes itself every 5 seconds while an import is queued or running.
- **Data written/read:** reads `import_log` (migration 045). API: `GET /api/imports/log?kind=&status=&include_logger=&limit=` and `GET /api/imports/log/<id>`. The import endpoints (`/api/imports/observations`, `/logger`, `/pnsd`, `/api/imports/<table>`, `/api/v2/imports/<table>`) write it on their own connection, so a failed import still records its error.
- **Notes/gotchas:**
  - Rows older than 90 days are deleted.
  - An import whose API process stopped (restart, out of memory) is marked *Interrupted* once its heartbeat is five minutes old; upload it again.
  - Times are shown in the browser's local time; Data from/to are as stored.

### Auto validate — `/processing/autovalidate`
![Auto validate](assets/screenshots/processing_autovalidate.png)

<details><summary>More screenshots</summary>

**new**

![new](assets/screenshots/processing_autovalidate__new.png)

</details>

- **Purpose:** Set range and repeat checks per pollutant. They run automatically while data is imported and mark suspicious values as not valid (`observationvalidity_id = -1`) before a person reviews them on Validate.
- **Required permission:** `processing`.
- **Features (generic Manager grid):**
  - A grid with columns Pollutant/Meteo, Minimum, Maximum, Repeat. The toolbar has a text filter (Ctrl+K opens the quick filter palette).
  - **Add** (toolbar "+") opens "Create Item": *Pollutant/Meteo* (lookup that lists only pollutants without a rule yet), *Minimum* (float), *Maximum* (float), *Repeat* (int, the largest allowed number of identical consecutive values).
  - Right-click a row for **Edit** and **Delete**. Double-click also opens Edit. The pollutant cannot be changed when editing.
- **Data written/read:** `autovalidated_series` (min, max, rep, pollutant_id, enabled). It is read during every import (manual and logger). Rules apply to all sampling points with that pollutant whose rule has `enabled = true`.
- **Notes/gotchas:**
  - Rules do not change data already stored. They act only on values imported afterwards, and only on rows with verification > 1 and validity > 0.
  - The repeat check also looks at stored neighbouring values before the first value, after the last value and around gaps, so a run of repeats can continue across imports. A gap of more than one hour, or one timestep in a slower series, breaks a run.
  - The `enabled` column is not shown in the UI. New rules get the database default.
  - This page has no Download button.

### Convert — `/processing/convert`
![Convert](assets/screenshots/processing_convert.png)

<details><summary>More screenshots</summary>

**new**

![new](assets/screenshots/processing_convert__new.png)

</details>

- **Purpose:** Convert imported values from the unit the instrument delivers into the sampling point's own unit by multiplying by a factor. This runs during import, after scaling and calculation.
- **Required permission:** `processing`.
- **Features (generic Manager grid):**
  - A grid with columns Station, Pollutant/Meteo, Timestep, From unit, To unit (the sampling point's unit) and Factor, plus a text filter.
  - **Add** opens "Create Item": *Timeseries* (lookup of sampling points in the user's networks that have no conversion yet, labelled "Station, pollutant, timestep, unit"), *From unit* (any `eea_concentrations` unit), *Factor*.
  - Right-click for **Edit** (change From unit and Factor; the series is fixed) and **Delete**.
  - **Download** (toolbar) exports `conversions.csv`.
- **Data written/read:** `converted_series` (sampling_point_id, source, target = the sampling point's `unit_id`, factor, createdby). Read on import.
- **Notes/gotchas:**
  - The server rejects a From unit equal to the sampling point's unit.
  - Conversion applies only to values imported after the rule exists. Stored values are not converted again.
  - The missing-value marker `-9900` is never converted. The sentinels `-990` and `-999` on invalid rows are not multiplied either.

### Calculate — `/processing/calculate`
![Calculate](assets/screenshots/processing_calculate.png)

<details><summary>More screenshots</summary>

**new**

![new](assets/screenshots/processing_calculate__new.png)

</details>

- **Purpose:** Define derived series computed from two measured series at the same station: `Result = Primary ± Secondary` (the classic case is NO = NOx − NO2). Result values are created during import, and again when scaling re-processes a series.
- **Required permission:** `processing`.
- **Features:**
  - A grid (title "Calculations") with columns Station, Primary, Operator, Secondary, Result, plus a filter and **Download** (`calculations.csv`).
  - **Add** opens the "Add Calculation" popup: *Station* (pick first; the series lists are then limited to that station), *Primary*, *Operator* (`+` or `-`), *Secondary*, *Result*. The three series must be different, and each list hides the series picked in the other two.
  - An **Also create a sampling point group** checkbox (Add only) puts primary, secondary and result into a new sampling point group, so validity flags are shared between them.
  - Right-click for **Edit** ("Edit Calculation"; the station is locked) and **Delete**.
- **Data written/read:** `calculated_series` (primary, secondary, result, operator). Optionally `sampling_point_groups`. At import, result rows are written to `observations` with verification 3 and validity 1 only if both inputs are valid (otherwise -1). A missing input (`-9900`) gives a missing result.
- **Notes/gotchas:**
  - Once a series is a result, it can no longer be imported or scaled. Imports of the primary or secondary are blocked if the result already has verified data in that range.
  - Creating or editing a calculation does not back-fill history. Results appear only for data imported (or re-scaled) afterwards.
  - The calculation uses the inputs' scaled values. Inputs without scaling points use the imported value.

### Scale — `/processing/scale`
![Scale](assets/screenshots/processing_scale.png)

- **Purpose:** Manage zero/span calibration ("scaling points") for gas analysers. Raw imported values are corrected with linear interpolation between consecutive calibrations. Saving a scaling point re-scales the stored observations it affects and runs calculate and convert on them again.
- **Required permission:** `processing`.
- **Features:**
  - A **Sampling point** dropdown (only non-calculated series in the user's networks; series that already have scaling points are listed first and marked with a coloured left border) and a **Show scaling points** button. `?id=<sampling_point_id>` in the URL preselects a series and loads it.
  - Two charts: the zero-point history, and span plus gas concentration (dashed). Each related series has its own colour. A **Show last** selector (10 / 50 / 100 / 1000 / All points in chart).
  - A table (newest first) with columns Pollutant, Timestamp, 0-point, Span, Gas concentration and a colour dot. It includes scaling points of the *partner* series that share a `calculated_series` with the selected one (e.g. NOx and NO2).
  - **Add** (toolbar "+") opens "Add Scaling Point". The timestamp defaults to the current whole hour and gas concentration defaults to the last value. It has Zero point, Span value and Gas concentration fields for the selected series *and one row per calculation partner*, so the whole analyser is entered at once.
  - Right-click a row for **Edit** and **Delete**, plus **Duplicate** (opens Add prefilled). Double-click opens Edit.
  - In the dialog, **Preview** shows the zero-point history and gas/span history with the new point marked as a triangle (±5 points of context). It also shows a **Raw vs Scaled** chart of the affected observations, including derived calculated results (scroll to zoom, drag to pan, double-click to reset). If verified data is in range, the preview shows a warning.
  - Validation: span cannot equal zero point ("Cannot equal zero point"), every field is required, and a duplicate timestamp is refused on add ("A scaling point already exists at this time. To change it, use Edit instead.").
- **Data written/read:** `scaling_points` (zero_point, span_value, gas_concentration, timestamp, createdby). Observations in the affected range (from the previous scaling point to the next) are recomputed from `import_value` and written back to `observations` (`value`, `scaled_value`, plus calculated result rows), logged as change source `scaling`. Import also applies existing scaling points to new data. The formula is `scaled = gas / (span − zero) × (raw − zero)`, with zero and span interpolated in time between two points (before the first or after the last point, the nearest point is used).
- **Notes/gotchas:**
  - Insert, update and delete are refused if any affected observation is verified ("Cannot scale values with verification flag 1"). Un-verify the month on Verify first.
  - Scaling points cannot be added to a calculated (result) series.
  - Deleting a scaling point re-scales its range without it.
  - The Add button is shown before a sampling point is chosen. Clicking it then shows "Choose a sampling point first."

### Groups (sampling point groups) — `/processing/samplingpointgroups`
![Groups](assets/screenshots/processing_samplingpointgroups.png)

<details><summary>More screenshots</summary>

**new**

![new](assets/screenshots/processing_samplingpointgroups__new.png)

</details>

- **Purpose:** Group sampling points at the same station that come from one instrument (e.g. NO/NO2/NOx), so a validity flag on one member is applied to all of them. The groups are used by auto-validation during import and by manual flagging on Validate.
- **Required permission:** `processing` (the menu item is "Sampling point groups" under Import process; not the Access → Groups page).
- **Features:**
  - A grid with columns Group ID, Station, Members, plus a toolbar filter.
  - **Add** opens "Add group": choose a *Station*, then tick *Members* in a checklist (with an "N selected" counter). The list shows only that station's sampling points that are not yet in a group.
  - Right-click a row for **Edit** ("Edit group": the station is locked; tick or untick members, and each change is saved as a separate add or remove call) and **Delete** (confirm text: "This will ungroup N sampling points. Are you sure?"). Double-click opens Edit.
- **Data written/read:** `sampling_point_groups` (group_id, sampling_point_id). Read by auto-validation during import and by flagging on Validate. Validate also shows the group members' values side by side.
- **Notes/gotchas:**
  - A sampling point can be in only one group, and all members must belong to the same station (enforced by the server).
  - Deleting a group only removes the grouping, not data.
  - Calculate's "Also create a sampling point group" option also creates groups.
  - Scale's "group members" are calculation partners (`calculated_series`), not these groups.

### Validate — `/qualitycontrol/validate`
![Validate](assets/screenshots/qualitycontrol_validate.png)

<details><summary>More screenshots</summary>

**data**

![data](assets/screenshots/qualitycontrol_validate__data.png)

**flag menu**

![flag menu](assets/screenshots/qualitycontrol_validate__flag_menu.png)

</details>

- **Purpose:** Manual quality control of single observations. Review a series in a chart and a table and set the EEA **validity** flag (`observationvalidity_id`) on chosen values. This step follows import and auto-validation, and comes before monthly verification.
- **Required permission:** `qualitycontrol`.
- **Features:**
  - **From** / **To** date-time pickers (default: the last 14 days) and a **Presets** menu (This week, Last week, This month, Last month, This year, Last year).
  - A **Sampling Point** dropdown that lists only series with data in the chosen period ("No sampling points found for time period" if none). A **Filter by favorite** picker (star) narrows the list to a saved favorite, shown as a removable chip.
  - **Show data** loads a chart of `value` over time (green = valid, red = not valid; invalid `-9900` values are drawn at 0) with a **Show only valid values** checkbox, and a table.
  - Table columns: From, To, Value, the group members' values (a combined "NO2 / NOx"-style column when the series is in a sampling point group), Import value, Validation, Verification (verified rows show 1 and a lock icon), and a history icon. Rows with validity < 1 are tinted red.
  - Multi-row selection. Right-click opens **Set validation to:** *Not valid due to maintenance (-99)*, *Not valid (-1)*, *Valid (1)*, *Valid, below detection limit (2)*, *Valid, 0.5\*detection limit (3)*, *Valid, but Ozone only using CCQM.O3.2019 (4)*. Flag 4 is available since 4.502.37. When a plugin (such as a QA plugin) supplies its own flag set, that list replaces these six. The flag goes to all selected rows, or to the right-clicked row if none are selected. Clicking a point in the chart selects its row and opens the same menu.
  - The history icon opens the **Observation Change History** popup (from `observation_log`) for that timestamp. It has a "Columns and filters" menu that uses the rules defined in Settings.
  - **Download** (toolbar) exports the loaded rows to CSV in the browser, named after the series label.
  - A link to the EEA observationvalidity vocabulary.
  - Deep links: `?ids=<sp>;...&from=&to=` loads the data directly, and `&ts=<to_time>` (sent from Dashboard right-click) scrolls to and highlights the nearest row.
- **Data written/read:** reads `observations` (and the group members' observations) in `[from, to)`. `POST /api/qualitycontrol/validate/flag` updates `observations.observationvalidity_id` for the chosen rows of the selected sampling point and *also for every group member at the same `from_time`s*, logged as `qc_validate` in `observation_log`.
- **Notes/gotchas:**
  - Verified rows are never changed. They are skipped and counted ("Validation flag updated. N verified row(s) skipped."), and a selection of only verified rows is refused. Verified group members are skipped the same way. Un-verify on Verify first.
  - Times are sent rounded to the hour (`yyyy-MM-dd HH:00`).
  - Extension point: an enabled plugin can replace the six EEA choices with its own QA flag list (with a filter box when there are more than 10 flags) and add a column. No plugins are installed.

### Verify — `/qualitycontrol/verify`
![Verify](assets/screenshots/qualitycontrol_verify.png)

<details><summary>More screenshots</summary>

**datasets**

![datasets](assets/screenshots/qualitycontrol_verify__datasets.png)

**menu**

![menu](assets/screenshots/qualitycontrol_verify__menu.png)

</details>

- **Purpose:** Monthly sign-off. Set the EEA **verification** level (`observationverification_id`) for all observations of one sampling point in a calendar month. Verified data (level 1) is locked against re-import and re-scaling and is what gets reported.
- **Required permission:** `qualitycontrol`.
- **Features:**
  - **Station** dropdown (stations in the user's networks; the first is preselected) and **Year** dropdown (the years covered by the station's sampling points, newest first), then **Show datasets**. A **Filter by favorite** picker. A toolbar text filter.
  - A grid with columns Id (sampling point), Station, Pollutant/Meteo, Timestep, Month, Verified, Pre verified, Not verified (the number of observations at each level). Row tint: yellow = all pre-verified, red = all not verified, orange = mixed with nothing verified, none = verified.
  - Right-click a row for **Set verification:** *Set to verified* (1), *Set to pre verified* (2), *Set to not verified* (3). Only levels the row does not already fully have are offered. **View history** opens the Observation Change History for that series and month.
  - **Download** exports the filtered grid to `verify.csv` in the browser.
  - A link to the EEA observationverification vocabulary.
- **Data written/read:** reads per-month counts from `observations`. `POST /api/qualitycontrol/verify/flag` sets `observationverification_id` for every observation of the sampling point in `[month start, next month)`, logged as `qc_verify`.
- **Notes/gotchas:**
  - The flag applies to the whole month for one sampling point, not to single values.
  - Verifying blocks later CSV or logger imports and scaling changes that touch that month (including derived calculated series). To correct data, set the month back to not verified or pre verified first.
  - Extension point: plugins can add extra right-click entries.

### Settings — `/misc/settings`
![Settings](assets/screenshots/misc_settings.png)

<details><summary>More screenshots</summary>

**rule**

![rule](assets/screenshots/misc_settings__rule.png)

</details>

- **Purpose:** Instance-wide settings: the reporting **Country** and the **Timezone** that the data is stored in, plus the default filter rules for the Observation Change History.
- **Required permission:** `management` + `allnetworks`.
- **Features:**
  - **Country\*** (from `eea_countries`) and **Timezone\*** (from `eea_timezones`, e.g. UTC, UTC+01) dropdowns. **Save Settings** stays disabled until both are set.
  - **Observation log filters**: a table of rules (Rule, Action = hide / show only, an **On by default** checkbox, **Edit**, **Delete**) and an **Add rule** button. The "Filter rule" popup has *Name*, *Action* (Hide matching entries / Show only matching entries), *Match* (All conditions / Any condition), *On by default*, and *Conditions* (field: Source, Changed by, Verification old/new, Validity old/new, Value old/new; operators such as is, is not, is one of, contains, is between, is empty; and a value). **Add condition** adds a row, and a live "Preview: …" sentence describes the rule. **Save rule** closes the popup.
- **Data written/read:** the singleton `settings` row (`country_code_id`, `timezone_id`, `observation_log_config` JSONB). Saving is an UPDATE of only the supplied fields (INSERT if the row is missing). The timezone is used by import validation. The country is used in reporting. The rules are applied in the Observation Change History popup. Each user can switch rules off for themselves (saved in `user_log_preferences`).
- **Notes/gotchas:**
  - Rule edits are kept only in the page until you click **Save Settings**. "Save rule" alone does not save them.
  - Changing the timezone after data has been imported does not shift stored timestamps. It changes what offset future CSV imports must carry.
  - "Finish the upgrade" lists unset country or timezone as a blocker.

### Pre aggregation — `/misc/preaggregation`
![Pre aggregation](assets/screenshots/misc_preaggregation.png)

- **Purpose:** Monitor and trigger the refresh of the materialized views of pre-aggregated statistics (daily, yearly, seasonal, AOT40, daily 8-h max). Statistics, exceedance and reporting pages read these views, so new or changed data appears there only after a refresh.
- **Required permission:** menu: `management` + `allnetworks`. The API checks only `management`.
- **Features:**
  - A grid with one row per aggregation type (aot40 forrest, aot40 vegetation, day, day 8h max, summer year, winter season, winter year, year), with columns Values count, Samplingpoints count, Average coverage (%), Last date (latest aggregated period) and **Last updated** (refresh time, bold). It has column filters.
  - The **Manually aggregate data** button starts a background refresh. It changes to "Aggregating..." and the page checks the status every 5 s, then reloads the grid with "Aggregation finished". A refresh that is already running (started by the cron job or by someone else) is detected when the page opens. You can leave the page while it runs.
  - A red box says when the last refresh failed (with the error) or was interrupted, or when the last one is more than 36 hours old.
- **Data written/read:** calls `raven_refresh_aggregates()`, which refreshes `observations_day`, `observations_year`, `observations_winter_season`, `observations_winter_year`, `observations_summer_year`, `observations_aot40v`, `observations_aot40f`, `observations_day_8hmax`, etc. All of them count validity ≥ 1 (1, 2, 3 and 4) as valid. Every refresh writes a row to `aggregation_runs`. **Cron:** the cron container runs the same function nightly (`CRON_AGGREGATION_SCHEDULE`, default `30 2 * * *`, always enabled). It logs to the container's output and exits 1 when it fails. A manual refresh and the nightly one never run at the same time.
- **Notes/gotchas:** a refresh can take minutes on large databases. It runs in the background inside the API, so restarting the API stops it.

### Local AQI — `/misc/aqi`
![Local AQI](assets/screenshots/misc_aqi.png)

- **Purpose:** Define a national or local Air Quality Index (levels with colours, and concentration bands per pollutant and timestep) as an alternative to the built-in EEA AQI. Latest data and Map can then show either index ("EEA AQI" / "Local AQI" radio buttons).
- **Required permission:** `management` + `allnetworks`.
- **Features:**
  - With no configuration, a message ("Raven uses EEA methodology… you can set up your own local AQI configuration") and a **Setup Local AQI** button.
  - **Levels** table: Index, Description, Color (colour picker). **Add Level**, **Remove Level** (removes the last level and the last band of every pollutant), **Delete Local AQI** (clears everything; takes effect on Save).
  - **Pollutant Groups**: choose a pollutant (AQI pollutants lookup) and a timestep, then **Add Pollutant Group** (disabled if that pair already exists). Each group card has Range from / Range to per level and a **Remove** button.
  - **Save** (disabled until every level has a description and colour and every band has both from and to) and **Cancel** (reload from the database).
- **Data written/read:** the `aqi` table (pollutant, timestep, level, description, color, range). Save deletes all rows and inserts the new set. Read by Map and Latest data.
- **Notes/gotchas:** saving an empty configuration also clears the browser's EEA/Local AQI choice, so Latest and Map fall back to EEA.

### Notifications — `/misc/notifications`
![Notifications](assets/screenshots/misc_notifications.png)

<details><summary>More screenshots</summary>

**new**

![new](assets/screenshots/misc_notifications__new.png)

</details>

- **Purpose:** Send e-mail alerts when sampling points stop delivering data. Each notification is a named list of recipients and a set of sampling points (or all of them).
- **Required permission:** `management` + `allnetworks`.
- **Features:**
  - A notifications grid with columns enabled (read-only checkbox), Name, Emails. Add with the toolbar **+**. Right-click a row for **Edit** and **Delete** ("Are you sure you want to delete the notification?"). Double-click opens Edit.
  - The "Add/Edit Notifications" popup (almost full screen) has *Name*, *Emails (semicolon-separated)*, *Enabled*, and a filterable multi-select grid of sampling points (SPO, Station, Pollutant, Concentration, Timestep) with selected rows first. Selecting every row is stored as "all current and future sampling points" (an empty list). **Save** needs Name and Emails.
  - **Last 5 email notifications**: Email sent, Missing sampling points, Notifications sent, Notifications failed, Email server, Status (SUCCESS / PARTIAL_SUCCESS / ERROR). A red "?" icon opens the error message.
  - **Sampling points with missing data**: active sampling points without new data for 3 hours after it was due. A filterable grid (SPO, Station, Pollutant, Concentration, Timestep, Last Update, Time Ago).
- **Data written/read:** `notifications` (name, emails, enabled) and `notifications_samplingpoints`. Saving deletes the notification under its original name and inserts it again, so renaming works. `notifications_runs` holds the log. **Cron:** the cron container runs the missing-data check if `CRON_NOTIFICATIONS_ENABLED=true` on `CRON_NOTIFICATIONS_SCHEDULE` (default `10 * * * *`). It finds active sampling points without new data for `CRON_NOTIFICATIONS_MIN_INTERVAL_HOURS` (default 3) after it was due: directly for hourly series, one step after the last value for daily and slower ones (`raven_missing_data()`, also used by the page, always with 3 hours). It e-mails each enabled notification about its points, and writes a summary row to `notifications_runs`.
- **Mail delivery** (`MAIL_METHOD`; the `graph` method is available since 4.502.37):
  - `smtp` (default): `SMTP_SERVER`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`.
  - `graph`: Microsoft Graph API with app-only auth. Set `GRAPH_TENANT_ID`, `GRAPH_CLIENT_ID`, `GRAPH_CLIENT_SECRET` and `GRAPH_SENDER`, an existing mailbox that every alert is sent from. The Entra ID app needs the **application** permission `Mail.Send` with admin consent. The README describes the setup and how to limit the app to the one mailbox.
  - The cron gets one token per run. The **Email server** column then shows `graph:<sender>`. A failed token request or send is stored in `notifications_runs` and shown behind the red "?".
  - Status is **ERROR** when nothing could be delivered, **PARTIAL_SUCCESS** when some recipients failed, and **SUCCESS** otherwise.
- **Notes/gotchas:**
  - The "older than 3 hours" panel is fixed at 3 h, while the cron interval can be configured.
  - Sampling points with a local (non-EEA) pollutant, unit or timestep are reported too, as on the page.
  - Decommissioned sampling points with an old `to_time` count as "missing".
  - Nothing is sent unless the cron container has notifications enabled. The run log stays empty until then.

### Plugins (Plugin Manager) — `/misc/plugins`
![Plugins](assets/screenshots/misc_plugins.png)

*The screenshot shows only the general-purpose plugins in the catalog. Entries for one specific
deployment were left out.*

- **Purpose:** Install, configure, enable or disable, update and remove RAVEN plugins from the plugin registry (catalog) without rebuilding the images.
- **Required permission:** `management` + `allnetworks` (all `/api/misc/plugins/*` management routes). The `enabled`, `client.js` and `public-config` endpoints are public.
- **Features:**
  - **Installed** list: one card per plugin with name, `vX.Y.Z`, description and badges: *restart required*, *backend only* (no frontend module loaded), *update available* (the catalog has a newer semver). Each card has **⚙️ Config** (only if the plugin's `configSchema` has fields), **🆙 vX** (update; this is the same as Install for the new version), the **Enabled/Disabled** toggle, and **🗑️** remove.
  - **Available** list: catalog entries that are not installed, each with **⬇️ Install**. If the registry cannot be reached: "Could not reach plugin registry, or no plugins available."
  - **Configure: <name>** popup: fields from the plugin's `configSchema` (text, number, checkbox, image ≤ 100 KB stored as a data URL, with optional help text). **Save** / **Cancel**.
  - The **Server restart required** banner appears when any plugin has `restart_required`. It explains `kubectl rollout restart deployment/raven-api` and has a **🔄 Restart Server** button (Docker only).
- **Lifecycle:**
  1. **Catalog:** `GET /api/misc/plugins/catalog` fetches the catalog from `PLUGIN_REGISTRY_URL` (default `https://raven-plugins.nilu.no/api/catalog`). If the registry cannot be reached or returns invalid data, the list is empty.
  2. **Install / update:** `POST /api/misc/plugins/install` downloads the plugin package and unpacks it into the API's plugin folder, **`api/plugins/<id>`**, replacing any earlier version. A **`plugin_registry`** row is created or updated. Plugins with frontend code only need a page reload ("Plugin installed. Reload the page to activate it."). Plugins with backend code are marked *restart required* ("Restart the server to activate backend changes.").
  3. **Startup loading:** when the API starts, it loads each plugin folder under `api/plugins/` that has a `plugin_registry` entry, registers its backend routes, updates its registry entry (name, version, description) and clears *restart required*. The existing enabled state and configuration are kept. **A folder without a registry entry is not loaded** (the API logs a warning), so a leftover folder cannot bring back an uninstalled plugin.
  4. **Frontend loading:** when the page loads, the client asks `GET /api/misc/plugins/enabled` for the enabled plugins and loads each one's script (`/api/plugins/<id>/client.js`). The script adds the plugin's menu groups, pages and hooks.
  5. **Enable/Disable:** sets `plugin_registry.enabled`. A disabled plugin's script is not loaded on the next page load, and its menu groups are hidden at once. RAVEN does **not** switch off a disabled plugin's backend routes. Whether its API refuses calls is up to the plugin.
  6. **Config:** `GET/POST /api/misc/plugins/<id>/config` reads and writes `plugin_registry.config` (JSONB). Frontend plugins can read it without signing in through `/public-config`.
  7. **Uninstall (🗑️ → "Remove <name>? This will delete all plugin files. This cannot be undone."):** `DELETE /api/misc/plugins/<id>` deletes the plugin's files and its `plugin_registry` entry. It does **not** drop the plugin's own database tables (`plugin_*`) or their data, so reinstalling the plugin later finds its data again. If the plugin had backend code, the response asks for a restart ("Restart the server to unload backend code"). **The plugin's backend routes stay active until the API is restarted.** Because the registry entry is gone, no restart banner appears for it.
  8. **Restart Server:** `POST /api/misc/plugins/restart` works only in a Docker Compose deployment. It clears *restart required* on all plugins and restarts the API process, and the page reloads after 5 s. In Kubernetes it returns 400 with the kubectl hint, so restart the deployment there (for example `kubectl rollout restart deployment/raven-api`).
- **Data written/read:** `plugin_registry` (id, name, version, description, enabled, config, restart_required, updated_at). Plugin files under `api/plugins/`. Plugins may create their own `plugin_*` tables.
- **Notes/gotchas:**
  - In Kubernetes, files written into the pod are lost when it is recreated unless `api/plugins` is on a persistent volume. A restart then brings back only the plugins whose folders survive. Registry rows of vanished plugins remain.
  - No plugins are installed in the screenshots. Plugin-only features (QA flag menus, verify actions, group permissions, dashboard panels, log filter fields) are absent.

### Finish the upgrade — `/misc/upgrade`
![Finish the upgrade](assets/screenshots/misc_upgrade.png)

- **Purpose:** A live checklist of what is still missing before a database (usually one migrated from RAVEN v3) can be submitted to Reportnet 3 under AQR3 v5.02. The list is rebuilt from the database every time the page opens, so fixed items disappear.
- **Required permission:** `management` + `allnetworks`.
- **Features:**
  - "Checking…" while loading. With nothing left: a green **Nothing outstanding** box that points to Dataflow.
  - Otherwise a summary ("N things to finish…, M of which Reportnet 3 will reject the submission over") and one card per task: a badge (**Must fix** = blocker, red; **Should fix** = recommended, yellow), title, *why*, numbered *how* steps, example ids ("… and N more").
  - A **Go to <where>** button that opens the page to fix it: Assessment → Regimes table (identifier format, regime without zone), Assessment → Sampling points (sampling points not linked to a regime), Documents (missing classification document), Settings (country/timezone not set), Stations (no EoI code), Authorities (no e-mail), Dataflow (compliance not calculated), Sampling Points (no location history), Spatial Representativeness (SRSId not in the mandatory format or naming no existing sampling point or zone), Assessment → Compliance table (SRSId naming no spatial representativeness area).
  - For badly formatted regime identifiers (not `ARE_…`), the button **Rebuild N identifier(s) now** calls `/api/management/assessmentregimes/repair-id` for each example. It reports how many were rebuilt and which failed because data is missing.
- **Data written/read:** read-only `GET /api/management/upgrade/tasks` over `assessment_regimes`, `documents`, `settings`, `stations`, `authorities`, `sampling_points`, `assessment_data`, SPL and compliance tables. The repair action updates `assessment_regimes` ids.
- **Notes/gotchas:**
  - On a database that was never migrated, the page can still list real gaps, or show nothing.
  - "Rebuild" acts only on the example ids returned (a limited sample), so it may need to be run more than once.
  - The menu item is hidden once the list is empty (checked when the menu loads and each time the page opens). The page is still reachable at `/misc/upgrade`.

### Users — `/access/users`
![Users](assets/screenshots/acess_users.png)

<details><summary>More screenshots</summary>

**new**

![new](assets/screenshots/acess_users__new.png)

</details>

(The old address, spelled `/acess/`, still works.)

- **Purpose:** Manage local user accounts and their group membership. The groups decide the permissions.
- **Required permission:** `users`.
- **Features (Manager grid):**
  - Columns: Id, Name, Username, Created by, Created, Groups. Toolbar filter.
  - **Add** opens "Add User": *Name*, *Username* (unique), *Password*, *Groups* (multi-select list). **Save** needs Name and Username.
  - Right-click for **Edit** ("Edit User"; leave Password empty to keep the current one) and **Delete**. Double-click opens Edit.
- **Data written/read:** `users` (password hashed), `usergroup`. API: `/api/access/users[/insert|/update|/delete]`.
- **Notes/gotchas:**
  - *Locked* users (e.g. the first admin created at setup) cannot be deleted and their groups cannot be changed.
  - Sign-in joins users to their groups, so a user with **no group cannot log in**.
  - Permission changes take effect when the user signs in again or the token refreshes.
  - This page has no Download button.

### Groups (access) — `/access/groups`
![Groups](assets/screenshots/acess_groups.png)

<details><summary>More screenshots</summary>

**edit**

![edit](assets/screenshots/acess_groups__edit.png)

</details>

- **Purpose:** Define permission groups. These are the claims described in the permissions table at the top of this section, and they control what users see and can do.
- **Required permission:** `users`.
- **Features (Manager grid):**
  - Columns: Id, Name, Management, Data, EEA dataflow, Processing, Quality control, Importing, Users, All networks (checkboxes), Referenced by ("N user(s)", red when 0). Toolbar filter.
  - **Add** / right-click **Edit** opens "Add Group" / "Edit Group": *Name*, checkboxes **Management**, **Data**, **EEA dataflow** (`exporting`), **Processing**, **Quality control**, **Importing**, **Users**, **All networks**, and a **Networks** multi-select (disabled when All networks is ticked). When plugins declare permissions, a **Plugin Permissions** section appears (none in the screenshot).
  - Right-click **Delete**.
- **Data written/read:** `"group"` (boolean columns + `plugin_permissions` JSONB), `groupnetwork` (network restrictions), read with `usergroup`.
- **Notes/gotchas:**
  - "Networks cannot be empty when allnetworks is false": a group without All networks needs at least one network.
  - Locked groups (the built-in admin group) cannot be updated or deleted.
  - Permissions from several groups are ORed. A user is limited to specific networks only if *none* of their groups has All networks, and then the networks of all their groups are combined.
  - This page has no Download button.

### Forbidden — `/forbidden`
![Forbidden](assets/screenshots/forbidden.png)

- A static page with "403 / Forbidden / Access to this resource was denied". The client goes here whenever an API call returns HTTP 403, e.g. when a user without the needed claim opens a page by URL, and Home does when the user has no permission at all. It needs no permission. (401/422 responses sign the user out and send them to login.)

### Page not found (404) — any unknown route
![Page not found](assets/screenshots/notfound.png)

- The catch-all route `/:pathMatch(.*)*` shows "404 / Page Not Found / The page you are looking for does not exists or another error occured". The client also redirects to `/notfound` on a 404 from a non-API URL, which lands on this catch-all. No permission needed.
