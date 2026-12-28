# RAVEN Administration

**RAVEN** is an open source web based Air Quality data validation and e-reporting system, with the aim to control the flow, metadata inventory, the quality of the monitoring data and producing the XML files required for the Air Quality B-G, except from D1b (Information on the assessment methods - for models and objective estimation) and E1b (Information on primary validated assessment data – modelled).  
The system is managed and developed by `NILU`, with support from `4sFera`, on the behalf of the `European Environmental Agency`.

## Requirements

Python version `3.12+`  
Node version `24.5.0`  
Postgres version `12+`  
Postgis extension  
NPM

R requirements:

- R must be installed and Rscript available on PATH.
- Minimum required R packages: `plumber`, `jsonlite`
- For using 4sfera code snippets: `RPostgres`, `DBI`, `tidyr`, `dplyr`, `lubridate`, `openair`, `ggplot2`

## **Clone repository from git**

```powershell
git clone https://git.nilu.no/raven/raven-administration
```

## Setup the database

> **Migrating from Raven v3?** Do not use these steps: follow
> [`sql/raven4_migrate/README.md`](sql/raven4_migrate/README.md) instead. Some of the scripts
> below must not be run on a migrated database.

**Run db scripts to create the database**

1. Create a postgres database, ie `ravendb`
2. Install Postgis (https://postgis.net/install/) and enable it on the database `CREATE EXTENSION postgis;`
3. Run the `sql\schema.sql` script
4. Run the `sql\data.sql` script
5. ~~Run the `sql\pre_aggregates.sql` script~~ — `schema.sql` creates the pre-aggregate
   views since 4.502.25 (migration 025). Run it only to drop and rebuild them from scratch.
6. Run the `sql\use_in_public_api.sql` script
7. Run the `sql\meteo.sql` script
8. Run the `sql\aqi.sql` script
9. Run the `sql\notifications.sql` script
10. Run the `sql\statistics.sql` script

`sql\meteo_concentration.sql` used to be step 10. It seeded ten `uom/meteo` units into
`eea_concentrations`, which reports the `uom/concentration` vocabulary (AQR3 OMR_11), and it
keyed them by their full URI. Non-concentration units are handled properly now: since
migration 012 a series with no vocabulary unit carries `unit_id = NULL` and the real unit as
text in `plugin_sp_extended.unit`. Migration `016_vocabulary_id_normalisation.sql` removes
the rows from databases that already have them.

## Deploy with Docker Compose

`docker-compose.yml` runs four containers. The database is not one of them: RAVEN expects
an existing PostgreSQL server.

| Service  | What it does                                                                                    |
|----------|-------------------------------------------------------------------------------------------------|
| `api`    | Flask API (gunicorn, port 5000). Builds the Vue client on first start and applies SQL migrations on every start. |
| `client` | nginx on `CLIENT_PORT`. Serves the built client and proxies `/api` and `/mcp`.                  |
| `mcp`    | Read-only MCP server for AI assistants. Exits at start unless `MCP_ENABLED=true`.               |
| `cron`   | Nightly aggregate refresh and missing-data e-mails.                                             |
| `rnotebook` | Optional R Notebook service, commented out by default. See [R Notebook](#r-notebook-optional). |

### 1. Prepare the server

- Docker Engine with the Compose plugin.
- PostgreSQL 12+ with PostGIS, reachable from the containers. For a database on the Docker
  host itself, use `host.docker.internal` (Docker Desktop) or `172.17.0.1` (Linux) as the host.
- A database created as in [Setup the database](#setup-the-database). New migrations in
  `sql/migrations/` are applied automatically when the `api` container starts, so you only
  run the scripts once, on a new database.

### 2. Create `.env`

```bash
cp .env.example .env
```

Edit it. `.env.example` describes every variable. At least set:

| Variable          | Value                                                                             |
|-------------------|-----------------------------------------------------------------------------------|
| `DB_URI`          | `postgresql://user:password@host:5432/database`. The user owns the RAVEN tables: migrations run as this user. |
| `JWT_SECRET_KEY`  | A long random string, for example `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Changing it signs everyone out. |
| `CLIENT_PORT`     | The port RAVEN is served on (default 80).                                         |
| `SMTP_*`          | Only if missing-data e-mails are on (`CRON_NOTIFICATIONS_ENABLED=true`).          |

The `api` and `cron` images copy `.env` when they are built, so `.env` must exist before the
first build, and a change to it needs a rebuild (`docker compose up -d --build`), not just a
restart.

### 3. Start

```bash
docker compose up -d --build
```

The first start of `api` takes a few minutes: it builds the client into the shared
`client-dist` volume, then applies pending migrations. If a migration fails, `api` refuses to
start and the log says which one (`docker compose logs api`).

### 4. Check it

```bash
docker compose ps                 # api, client, cron up; mcp exited unless enabled
docker compose logs api | tail    # "[raven] Applying pending SQL migrations..." then gunicorn
curl http://localhost:${CLIENT_PORT:-80}/api/health
curl http://localhost:${CLIENT_PORT:-80}/api/version
```

Open `http://<server>:<CLIENT_PORT>`. On a database with no users, RAVEN first asks for a
password for the `admin` user. Sign in with it and create the other users and groups under
**Access**.

### 5. HTTPS

The `client` container only speaks HTTP. In production, put a TLS-terminating reverse proxy
(nginx, Traefik, a load balancer) in front of `CLIENT_PORT`. HTTPS is required if MCP is on,
because MCP clients send the user's password with every request. Set `PUBLIC_BASE_URL` to the
public `https://` address so links to uploaded document PDFs use it.

### Upgrading

```bash
git pull
docker compose up -d --build
```

`up --build` rebuilds the images. When the `api` container starts it applies new migrations
and, if the `client-dist` volume holds a client built by another version (or none), rebuilds
the client into it; this takes a minute, and the log shows `[raven] Building Vue frontend`.
Then reload the browser. To force a rebuild by hand:
`docker compose exec api sh -c "cd /app/client && npm run build"`.

Take a database backup before upgrading: migrations change data, and they are not rolled back.

### Updating from the web page

When a new release is out, the menu shows **New version available**. Clicking it shows what is
new and the commands above. A Docker Compose installation can also update from there with an
**Update now** button, by turning on the optional `updater` container. In `.env`:

```bash
COMPOSE_PROFILES=updater
UPDATER_TOKEN=<a long random string>   # python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Then `docker compose up -d --build` once. Users with **Management** and **All networks** now
get the button. It runs the same steps as above: `git fetch`, fast-forward the checkout to the
new release tag (`git merge --ff-only`; a detached checkout is checked out at the tag), then
`docker compose up -d --build` for every service but the updater. Raven is unavailable for a
few minutes, and the page reloads when the new version answers. A failed step leaves the
running version in place and shows the log.

Know what you turn on: the updater has the Docker socket, which is root on the host, and write
access to the raven-admin folder. It publishes no port, only the `api` container can reach it,
and only with `UPDATER_TOKEN`; it accepts nothing but a release tag newer than the installed
one. Local changes to tracked files that conflict with the update make it stop with Git's
message. The updater itself is not rebuilt by an update; after an update that changes
`updater/` run `docker compose up -d --build updater`.

### Data that lives outside the database

| Where                          | What                          | Kept when the container is recreated? |
|--------------------------------|-------------------------------|---------------------------------------|
| Volume `rfiles-data`           | Saved R Notebook scripts      | Yes                                   |
| Volume `client-dist`           | Built client                  | Yes (rebuilt automatically on upgrade) |
| `/app/api/plugins` in `api`    | Plugins installed from the Plugin Manager | **No**. Mount a volume there to keep them, for example `- raven-plugins:/app/api/plugins` under `api.volumes` and `raven-plugins:` under `volumes`. |

Everything else (data, metadata, users, plugin settings in `plugin_registry`) is in PostgreSQL.

### R Notebook (optional)

1. Create the read-only database role, once per database, as a user that may create roles:

   ```bash
   psql -d <database> -v r_password='<secret>' -f sql/r_readonly_role.sql
   ```

   Rerun it after upgrades that add tables: new tables are not readable until then.
2. Set `R_PGHOST`, `R_PGPORT`, `R_PGDATABASE`, `R_PGUSER` and `R_PGPASSWORD` in `.env`.
3. Uncomment the `rnotebook` service in `docker-compose.yml` and run
   `docker compose up -d --build`.

The R service never gets the API's `DB_URI`. The role reads measurements, metadata and
reporting tables, but no accounts, groups, notification e-mail lists, plugin configuration or
upload tokens, and it cannot write. The API refuses to give notebook code a connection that
can read `users`. All notebook users share one R session, so R Notebook needs the `data` and
`allnetworks` permissions.

### MCP (optional)

Set `MCP_ENABLED=true` and run `docker compose up -d --build`. See
[MCP server](#mcp-server-ai-assistants).

## Background Jobs

RAVEN includes configurable background jobs for data aggregation and notifications.

### Aggregation

Refreshes materialized views and pre-aggregated data. Can be triggered manually in the app or automated via cron.

It always runs in the `cron` container. A failed run is logged there (`docker logs`) and shown on Misc -> Pre aggregation. **Environment variable:**

```
CRON_AGGREGATION_SCHEDULE=30 2 * * *
```

### Notifications

Sends email alerts for missing data: active sampling points without new data for `CRON_NOTIFICATIONS_MIN_INTERVAL_HOURS` after it was due.

**Environment variables:**

```
CRON_NOTIFICATIONS_ENABLED=true
CRON_NOTIFICATIONS_SCHEDULE=10 * * * *
CRON_NOTIFICATIONS_MIN_INTERVAL_HOURS=3

MAIL_METHOD=smtp # smtp or graph
```

**Sending with SMTP (default):**

```
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your.email@gmail.com
SMTP_PASSWORD=your-app-password
SMTP_FROM=noreply@yourorg.com
```

**Sending with Microsoft Graph API (`MAIL_METHOD=graph`):**

```
GRAPH_TENANT_ID=your-tenant-id
GRAPH_CLIENT_ID=your-client-id
GRAPH_CLIENT_SECRET=your-client-secret
GRAPH_SENDER=raven@yourorg.com
```

Requirements in Microsoft Entra ID (Azure AD):

1. Register an app and create a client secret. The Tenant ID and Client ID are on the app's overview page.
2. Add the **application** permission `Mail.Send` for Microsoft Graph (not delegated), and click **Grant admin consent**.
3. `GRAPH_SENDER` must be an existing mailbox (user or shared mailbox) in the tenant. All notifications are sent from this address.
4. Recommended: `Mail.Send` lets the app send as any mailbox in the tenant. Limit it to the sender mailbox with [RBAC for Applications in Exchange Online](https://learn.microsoft.com/en-us/exchange/permissions-exo/application-rbac).

Errors from Microsoft (for example an invalid secret or missing consent) are logged in the `notifications_runs` table.

**Cron schedule format:** `minute hour day month weekday` ([crontab.guru](https://crontab.guru) for examples)

### Manual Setup (Alternative)

For non-Docker deployments, use system schedulers:

**Linux cron:**

```bash
# Daily aggregation at 2:30 AM
30 2 * * * cd /path/to/raven && python3 cron/refresh_views.py

# Hourly notifications at minute 10
10 * * * * cd /path/to/raven && python3 cron/email_when_missing.py
```

**Windows schtasks:**

```powershell
schtasks /create /SC DAILY /TN raven-aggregation /TR "python <path>\cron\refresh_views.py" /ST 02:30
schtasks /create /SC HOURLY /TN raven-notifications /TR "python <path>\cron\email_when_missing.py"
```

## Guides as one HTML page

The guides in `guides/*.md` can be read as one page with a contents sidebar, screenshots and
diagrams included:

```bash
node guides/build_html.mjs                        # writes guides/raven_docs.html
node guides/build_html.mjs --version 4.502.40.4   # with the full deploy version
```

The page shows the release version: `--version`, else the `VERSION` file, else the schema
version of the newest migration in `sql/migrations/` (for example `4.502.40`, without the build
counter).

The `.md` files stay the source; rerun the script after editing them. The result is a single
self-contained file (about 20 MB) that opens from disk without a server or internet, so it can
be shared as an attachment. The first run needs internet to fetch the markdown and diagram
libraries into `guides/.vendor/`. Both are git-ignored.

## Development

**Create a virtual environment and activate it**

```powershell
# create
python -m venv venv
# activate on Windows
.\venv\Scripts\activate
# activate on Mac and Linux
source venv/bin/activate
```

**Create `.env`** in the root folder from `.env.example` (`DB_URI` and `JWT_SECRET_KEY` at
least). The API reads it from the root or from `api/`.

**In the `api` folder install the required python packages**

```powershell
pip install -r requirements.txt
```

**In the `client` folder install the required js packages**

```powershell
npm install
```

**Run Raven**

```powershell
# from inside the api folder start backend server
# on Windows
$env:FLASK_APP = "app.py"
flask run

# on Mac and Linux
export FLASK_APP=app.py
flask run

# from inside the client folder start the frontend
npm run dev

# from the r folder start r notebook backend server
Rscript r/app.R
```

## MCP server (AI assistants)

Raven can let AI assistants such as Claude query its data: series, latest values, statistics,
exceedances, zones, assessment regimes and the observation log. It is read-only, and each user signs in
with their own Raven username and password, so they see exactly what they see in the web client.

The one exception is AI flagging. With the **ai-flags** plugin installed, an agent can call
`get_observations_for_flagging` and `submit_ai_flags` to store *advisory* flag suggestions. They appear
in the "AI flag" column on Quality control -> Validate, where a person accepts or rejects them. Only
accepting changes the data, through the normal validate path, logged as `ai_flag_accept`. The user
needs the quality control claim and the `ai-flags` plugin permission. Use a dedicated service user
(e.g. `hermes`) so its suggestions are easy to tell apart. `list_ai_flags` shows how earlier
suggestions were reviewed.

Examples of what you can ask:

- "Which stations measure NO2, and what are the latest values?"
- "Show monthly PM10 averages at station X for 2025."
- "What was the annual mean NO2 per station in 2025, and how good was the data coverage?"
- "Which PM10 sampling points exceeded the 2024/2881 limit values in 2025?"
- "Which zones and assessment regimes do we have for O3, and does zone X meet its objectives?"
- "Who changed the validity flags for this series last month, and when?"

Questions about zones need the management and all-networks permissions, and questions about change
history need the quality control permission.

### Enable it

1. In `.env`, set:

   ```
   MCP_ENABLED=true
   ```

2. Rebuild and start:

   ```bash
   docker compose up -d --build
   ```

3. The MCP server is now available at `https://<raven-host>/mcp`.

Serve Raven over HTTPS only: the MCP connection sends the user's password with every request.
To turn it off again, set `MCP_ENABLED=false` and run `docker compose up -d` again.

### Connect an AI assistant

**Claude Code:** run, with your own Raven username and password. `--scope user` makes Raven available in
all your Claude Code sessions:

```bash
claude mcp add --scope user --transport http raven https://<raven-host>/mcp -H "X-Raven-Username: your-username" -H "X-Raven-Password: your-password"
```

**Claude Desktop:** requires [Node.js](https://nodejs.org). Open Settings, Developer, Edit Config, add the
following to `claude_desktop_config.json`, then restart Claude Desktop:

```json
{
  "mcpServers": {
    "raven": {
      "command": "npx",
      "args": ["mcp-remote", "https://<raven-host>/mcp",
               "--header", "X-Raven-Username:${RAVEN_USERNAME}",
               "--header", "X-Raven-Password:${RAVEN_PASSWORD}"],
      "env": { "RAVEN_USERNAME": "your-username", "RAVEN_PASSWORD": "your-password" }
    }
  }
}
```
