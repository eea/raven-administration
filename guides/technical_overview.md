# Technical Overview

## Overview

**RAVEN** is an open source web based Air Quality data validation and e-reporting system. It manages the metadata inventory, controls the flow and quality of the monitoring data, and produces the AQR3 v5.02 tables for Reportnet 3 as CSV files, plus an up-to-date (UTD) feed of recent measurements.  
The system is managed and developed by `NILU`, with support from `4sFera`, on the behalf of the `European Environmental Agency`.

## Technologies Used

### Backend

- **Python 3.12+**: Core programming language.
- **Web Framework**:
  - **Flask**: Micro-framework for the API.
  - **Flask Extensions**:
    - `Flask-JWT-Extended`: JWT based authentication.
    - `Flask-Cors`: Handling Cross Origin Resource Sharing (CORS).
    - `Flask-Compress`: Response compression.
    - `Flask-HTTPAuth`: Basic HTTP authentication.
- **Data Processing & Analysis**:
  - **Pandas** & **NumPy**: Data manipulation and numerical analysis.
  - **GeoPandas**: Spatial data operations.
  - **Pydantic**: Data validation and settings management.
- **Database Interaction**:
  - **Psycopg2**: PostgreSQL adapter for Python.
- **Utilities**:
  - `requests`: HTTP library.
  - `python-dotenv`: Environment variable management.

### Frontend

- **Core Framework**:
  - **Vue.js 3**: Progressive JavaScript framework.
  - **Vue Router**: Official router for Vue.js.
- **Build Tooling**:
  - **Vite**: Next generation frontend tooling.
  - **Node.js**: Runtime environment for build tools.
- **UI & Styling**:
  - **Tailwind CSS**: Utility-first CSS framework.
  - **Ag-Grid Vue**: Advanced data grid for displaying complex datasets.
  - **CodeMirror**: In-browser code editor.
- **Visualization**:
  - **Chart.js**: Simple yet flexible JavaScript charting.
  - **Leaflet** (`@vue-leaflet/vue-leaflet`): Interactive maps.
- **Utilities**:
  - **Axios**: Promise based HTTP client.
  - **Luxon** & **Date-fns**: Date and time manipulation.
  - **VueUse**: Collection of essential Vue Composition Utilities.
  - **Mitt**: Tiny functional event emitter.

### Deployment

- **PostgreSQL 12+ with PostGIS**: The database. SQL migrations are applied automatically when the API starts.
- **Docker**: Containerization tool used to package the application for a consistent and portable environment.
- **Nginx**: Web server used as a reverse proxy. It directs incoming requests to the client or the API based on the request path.

## Database Architecture

![Raven DB Architecture](./assets/ravendb.png)

Click the image to zoom. How the tables map onto the reporting schema is described in
[raven_db_vs_reporting_schema.md](raven_db_vs_reporting_schema.md).

## Installation

1. Clone the repository:

   ```bash
   git clone https://github.com/eea/raven-administration.git
   ```

2. Create the database (see the README, "Setup the database").

3. Create the `.env` file from `.env.example` and set at least `DB_URI` and `JWT_SECRET_KEY`.

4. Build and run with Docker:

   ```bash
   docker compose up -d --build
   ```

5. Access the application via `http://localhost` (or the port set in `CLIENT_PORT`). On an
   empty database RAVEN first asks for a password for the `admin` user.

The README section "Deploy with Docker Compose" covers settings, HTTPS, upgrades and the
optional services in detail.

## License

Raven is licensed under the **GNU GPLv3** license.
