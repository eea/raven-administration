"""MCP server for Raven, read-only apart from advisory AI flags.

Served over Streamable HTTP behind Raven's nginx at /mcp. Every request carries the
user's Raven login, either as the headers X-Raven-Username / X-Raven-Password or as
HTTP Basic auth; the server signs in to the Raven API as that user, so the API's
network access and claims apply unchanged. Only GET routes and
POST routes that read are called, with one exception: submit_ai_flags stores advisory
flag suggestions through the ai-flags plugin. It never changes observations; a person
accepts or rejects suggestions in the Validate grid. The ai-flags tools need that plugin
installed and the 'ai-flags' plugin permission.

Environment:
    MCP_ENABLED    true to serve; anything else exits at start
    RAVEN_API_URL  the API as seen from this container, e.g. http://api:5000 (no trailing /api)
    MCP_PORT       port to listen on, default 8000
"""
import base64
import binascii
import hashlib
import os
import sys
from typing import Literal, Optional

import requests
from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

API_URL = os.environ.get("RAVEN_API_URL", "http://api:5000").rstrip("/")
PORT = int(os.environ.get("MCP_PORT", "8000"))

# ponytail: fixed cap so one call can't flood the model's context; narrow the query instead of raising it
MAX_ROWS = 500

READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True)
# Writes rows to the ai-flags plugin's own table only; observations are never touched.
ADVISORY_WRITE = ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False)

# Flagging needs the raw series, so allow more rows than MAX_ROWS but return them compactly
# (one list per row). ~1000 rows is about 6 weeks of hourly data.
FLAGGING_MAX_ROWS = 1000

# Mirrors core.data.mean.MeanType in the API. Copied, not imported: this server only talks HTTP.
MEAN_TYPES = {
    "Original": 0, "Hour": 1, "Day": 2, "MovingEightHour": 3, "Year": 4, "MovingDay": 5,
    "MovingEightHourMax": 6, "Month": 7, "WinterYear": 8, "Aot40Vegetation": 9,
    "Aot40ForestProtection": 10, "WinterSeason": 11, "SummerYear": 12,
}

mcp = MCPServer("raven")

# Raven JWT per login, keyed by a hash of username:password so the password itself is never kept.
# ponytail: in-process dict, fine for one container; move to a shared cache if the service is ever scaled out
_tokens: dict[str, str] = {}


def _error_text(r: requests.Response) -> str:
    try:
        body = r.json()
        msg = body.get("msg") or body.get("message") or body.get("description") if isinstance(body, dict) else None
    except ValueError:
        msg = None
    return f"Raven API returned {r.status_code}: {msg or r.text[:300]}"


def _credentials(ctx: Context) -> tuple[str, str]:
    headers = ctx.headers or {}
    # Plain headers, so users can write their username and password into the client config as is.
    if headers.get("x-raven-username"):
        return headers["x-raven-username"], headers.get("x-raven-password", "")
    scheme, _, encoded = headers.get("authorization", "").partition(" ")
    if scheme.lower() != "basic" or not encoded:
        raise ToolError("Not signed in: configure this MCP server with the headers 'X-Raven-Username' and "
                        "'X-Raven-Password' (or an 'Authorization: Basic ...' header).")
    try:
        username, sep, password = base64.b64decode(encoded).decode("utf-8").partition(":")
    except (binascii.Error, UnicodeDecodeError):
        sep = ""
    if not sep or not username:
        raise ToolError("Malformed Basic auth header: expected base64 of 'username:password'.")
    return username, password


def _sign_in(username: str, password: str, forwarded_for: str = None) -> str:
    try:
        r = requests.post(f"{API_URL}/api/auth/signin", json={"username": username, "password": password},
                          # Raven limits failed sign-ins per user and address; without this
                          # every MCP user would have this server's address.
                          headers={"X-Forwarded-For": forwarded_for} if forwarded_for else None, timeout=30)
    except requests.RequestException:
        raise ToolError("Cannot reach the Raven API.")
    if not r.ok:
        raise ToolError(f"Sign-in failed for user {username}: {_error_text(r)}")
    return r.json()["token"]


def _call(ctx: Context, method: str, path: str, params: dict = None, body: dict = None):
    username, password = _credentials(ctx)
    key = hashlib.sha256(f"{username}:{password}".encode()).hexdigest()
    for attempt in (1, 2):
        token = _tokens.get(key)
        if token is None:
            token = _tokens[key] = _sign_in(username, password, (ctx.headers or {}).get("x-forwarded-for"))
        try:
            r = requests.request(method, f"{API_URL}{path}", params=params, json=body,
                                 headers={"Authorization": f"Bearer {token}"}, timeout=120)
        except requests.RequestException:
            raise ToolError("Cannot reach the Raven API.")
        # Tokens expire (1 h by default): sign in again once, then give up.
        if r.status_code == 401 and attempt == 1:
            _tokens.pop(key, None)
            continue
        if not r.ok:
            raise ToolError(_error_text(r))
        return r.json()


def _capped(rows: list) -> dict:
    return {"total": len(rows), "truncated": len(rows) > MAX_ROWS, "rows": rows[:MAX_ROWS]}


def _filter(rows: list, station: Optional[str], pollutant: Optional[str]) -> list:
    if station:
        rows = [r for r in rows if station.lower() in (r.get("station") or "").lower()]
    if pollutant:
        rows = [r for r in rows if (r.get("pollutant") or "").lower() == pollutant.lower()]
    return rows


@mcp.tool(annotations=READ_ONLY)
def list_series(ctx: Context, station: Optional[str] = None, pollutant: Optional[str] = None) -> dict:
    """List the measurement series (sampling points) you have access to, with station, pollutant,
    timestep, unit and the period covered. Use the returned sampling_point_id with get_measurements
    and get_observation_log.

    station: part of the station name, case-insensitive.
    pollutant: exact pollutant notation, e.g. NO2, PM10, O3.
    """
    return _capped(_filter(_call(ctx, "GET", "/api/data/historical/timeseries"), station, pollutant))


@mcp.tool(annotations=READ_ONLY)
def latest_values(ctx: Context, station: Optional[str] = None, pollutant: Optional[str] = None) -> dict:
    """Newest observation per series: value, unit, time, validity/verification flags,
    status (0 = updated in the last 3 hours, 1 = within 6 months, 2 = older) and AQI levels.

    station: part of the station name, case-insensitive.
    pollutant: exact pollutant notation, e.g. NO2, PM10, O3.
    """
    return _capped(_filter(_call(ctx, "GET", "/api/data/latest"), station, pollutant))


@mcp.tool(annotations=READ_ONLY)
def statistics_options(ctx: Context) -> dict:
    """Years with data, and for each pollutant the aggregation processes (statistics) available,
    with whether each applies to directive 2008/50 and 2024/2881. Call this before get_statistics."""
    return {
        "years": _call(ctx, "GET", "/api/data/statistics/years"),
        "pollutants": _call(ctx, "GET", "/api/data/statistics/pollutants_and_aggregationprocess"),
    }


@mcp.tool(annotations=READ_ONLY)
def get_statistics(ctx: Context, pollutant: str, aggregation_process: str, years: list[int]) -> dict:
    """Annual statistics per sampling point (e.g. annual mean, number of exceedance hours),
    as shown on Raven's Statistics page.

    pollutant: pollutant notation, e.g. NO2.
    aggregation_process: an aggregation process id from statistics_options.
    years: one or more years.
    """
    body = {"pollutant": pollutant, "aggregation_process": aggregation_process, "years": years}
    return _capped(_call(ctx, "POST", "/api/data/statistics/values", body=body))


Directive = Literal["2008/50", "2024/2881", "WHO"]


@mcp.tool(annotations=READ_ONLY)
def exceedance_options(ctx: Context, directive: Optional[Directive] = None) -> dict:
    """Directives, years with observations, and pollutants that have thresholds
    (optionally only those with a threshold in the given directive). Call this before
    evaluate_exceedances."""
    params = {"directive": directive} if directive else None
    return {
        "directives": _call(ctx, "GET", "/api/data/exceedances/directives"),
        "years": _call(ctx, "GET", "/api/data/exceedances/years"),
        "pollutants": _call(ctx, "GET", "/api/data/exceedances/pollutants", params=params),
    }


@mcp.tool(annotations=READ_ONLY)
def evaluate_exceedances(ctx: Context, year: int, pollutant: str, directive: Directive,
                         aggregation_process: Optional[str] = None, exceeded_only: bool = False) -> dict:
    """Compare each sampling point's statistics for a year with the directive's thresholds
    (limit values, target values, alert/information thresholds, ...). One row per sampling point
    and objective, with measured value, threshold, coverage and whether it was exceeded: true,
    false, or null when there is no value or too little data to tell.

    pollutant: pollutant notation, e.g. NO2.
    aggregation_process: only evaluate this statistic, e.g. P1Y.
    exceeded_only: return only rows where the threshold was exceeded.
    """
    body = {"year": year, "pollutant": pollutant, "directive": directive}
    if aggregation_process:
        body["aggregation_process"] = aggregation_process
    rows = _call(ctx, "POST", "/api/data/exceedances/evaluate", body=body)
    if exceeded_only:
        rows = [r for r in rows if r.get("exceeded")]
    return _capped(rows)


@mcp.tool(annotations=READ_ONLY)
def list_zones(ctx: Context) -> dict:
    """Air quality zones: id, national code, name, area, type and category.
    Needs the management and all-networks permissions."""
    zones = _call(ctx, "GET", "/api/management/zones")
    # The zone polygons are large and useless to the model.
    return _capped([{k: v for k, v in z.items() if k != "geojson"} for z in zones])


@mcp.tool(annotations=READ_ONLY)
def list_assessment_regimes(ctx: Context, zone_id: str, pollutant: Optional[str] = None) -> dict:
    """Assessment regimes of a zone (which pollutant/objective is assessed and how).
    Use a regime id with evaluate_assessment_regime.

    zone_id: zone id from list_zones.
    pollutant: optional pollutant notation, e.g. NO2.
    """
    params = {"zone_id": zone_id}
    if pollutant:
        params["pollutant"] = pollutant
    return _capped(_call(ctx, "GET", "/api/data/exceedances/regimes", params=params))


@mcp.tool(annotations=READ_ONLY)
def evaluate_assessment_regime(ctx: Context, regime_id: str, year: int, directive: Directive) -> dict:
    """Evaluate one assessment regime for a year: whether the zone exceeds the objective,
    based on the regime's sampling points."""
    return _call(ctx, "POST", "/api/data/exceedances/evaluate/regime",
                 body={"regime_id": regime_id, "year": year, "directive": directive})


@mcp.tool(annotations=READ_ONLY)
def get_measurements(ctx: Context, sampling_point_ids: list[str], from_dt: str, to_dt: str,
                     mean_type: Literal[tuple(MEAN_TYPES)] = "Day", coverage: int = 75) -> dict:
    """Measured values for one or more series over a period, aggregated to mean_type.
    Prefer Day, Month or Year for long periods; Hour or Original returns many rows.

    sampling_point_ids: ids from list_series.
    from_dt, to_dt: ISO date/time, e.g. 2025-01-01 or 2025-01-01T00:00:00.
    coverage: minimum data coverage in percent for an aggregated value.
    """
    body = {"sampling_point_ids": sampling_point_ids, "from_dt": from_dt, "to_dt": to_dt,
            "meantype": MEAN_TYPES[mean_type], "coverage": coverage}
    return _capped(_call(ctx, "POST", "/api/data/historical", body=body))


@mcp.tool(annotations=READ_ONLY)
def get_observation_log(ctx: Context, sampling_point_id: str, from_dt: Optional[str] = None, to_dt: Optional[str] = None,
                        limit: int = 100) -> dict:
    """Change history of a series' observations (who changed values or validity/verification
    flags, when, and from what to what), newest first. Needs the quality control permission.

    from_dt, to_dt: optional period, both or neither, e.g. 2025-01-01.
    limit: up to 500 rows.
    """
    params = {"sampling_point_id": sampling_point_id, "limit": max(1, min(limit, MAX_ROWS))}
    if from_dt and to_dt:
        params.update(from_dt=from_dt, to_dt=to_dt)
    result = _call(ctx, "GET", "/api/qualitycontrol/log", params=params)
    return {"rows": result["rows"], "has_more": result["has_more"]}


# --- ai-flags plugin --------------------------------------------------------------------

def _plugin_call(ctx: Context, method: str, path: str, params: dict = None, body: dict = None):
    try:
        return _call(ctx, method, path, params=params, body=body)
    except ToolError as e:
        if "returned 404" in str(e):
            raise ToolError("The ai-flags plugin is not installed on this Raven instance "
                            "(Management -> Plugins), or the API has not been restarted since.")
        raise


@mcp.tool(annotations=READ_ONLY)
def get_observations_for_flagging(ctx: Context, sampling_point_id: str, from_dt: str, to_dt: str) -> dict:
    """Raw observations of one series for anomaly flagging, oldest first, in compact form:
    `columns` names the fields and each row in `rows` is a list in that order.

    Fields: id (use it in submit_ai_flags), from_time, value, import_value (value before
    scaling), validity (EEA observationvalidity: 1 valid, 2 above detection range,
    3 below detection limit, 4 below detection limit replaced, -1 not valid, -99 not valid
    due to maintenance), verification (1 verified, 2 preliminary, 3 not verified),
    instrument_flag and instrument_validity (raw logger values from ADACS, may be null),
    ai_flag (an open AI suggestion already stored for that row, else null).

    Also returns the series' station, pollutant, unit and timestep. Up to 1000 rows: keep
    the period to about 6 weeks for hourly data.

    from_dt, to_dt: e.g. 2025-01-01 or 2025-01-01T00:00:00; to_dt is exclusive.
    """
    result = _plugin_call(ctx, "POST", "/api/plugins/ai-flags/observations",
                          body={"sampling_point_id": sampling_point_id, "from_dt": from_dt,
                                "to_dt": to_dt, "limit": FLAGGING_MAX_ROWS + 1})
    rows = result["rows"]
    cols = ["id", "from_time", "value", "import_value", "validity", "verification",
            "instrument_flag", "instrument_validity", "ai_flag"]
    return {
        "series": result.get("series"),
        "columns": cols,
        "total": min(len(rows), FLAGGING_MAX_ROWS),
        "truncated": len(rows) > FLAGGING_MAX_ROWS,
        "rows": [[r.get(c) for c in cols] for r in rows[:FLAGGING_MAX_ROWS]],
    }


class AiFlag(BaseModel):
    observation_id: int = Field(description="id from get_observations_for_flagging")
    suggested_validity: int = Field(description="EEA validity to suggest: -1 not valid, -99 maintenance, "
                                                "1 valid (to suggest clearing a wrong invalid flag), 2, 3 or 4")
    score: float = Field(ge=0, le=1, description="confidence 0..1")
    category: Literal["spike", "flatline", "negative", "step", "drift", "outlier", "gap_edge", "other"]
    reason: str = Field(max_length=1000, description="short, specific justification a reviewer can check")


@mcp.tool(annotations=ADVISORY_WRITE)
def submit_ai_flags(ctx: Context, sampling_point_id: str, flags: list[AiFlag], model: str,
                    run_id: Optional[str] = None) -> dict:
    """Store advisory flag suggestions for observations of ONE series. This does not change
    the data: suggestions appear in the 'AI flag' column of Raven's Validate grid, where a
    person accepts or rejects them. A new suggestion replaces an open one on the same row.
    Rows that are verified (verification 1) are skipped.

    model: the model that produced the flags, e.g. qwen3-32b.
    run_id: optional id grouping one flagging pass, so a run can be reviewed or discarded together.
    Up to 2000 flags per call.
    """
    if not flags:
        raise ToolError("No flags given.")
    body = {"sampling_point_id": sampling_point_id, "model": model, "run_id": run_id,
            "flags": [f.model_dump() for f in flags]}
    return _plugin_call(ctx, "POST", "/api/plugins/ai-flags/flags", body=body)


@mcp.tool(annotations=READ_ONLY)
def list_ai_flags(ctx: Context, sampling_point_id: str, from_dt: Optional[str] = None, to_dt: Optional[str] = None,
                  status: Optional[Literal["open", "accepted", "rejected", "superseded"]] = None,
                  run_id: Optional[str] = None) -> dict:
    """AI flag suggestions stored for a series, newest observation first, with their review
    status (open, accepted, rejected, superseded), reviewer and time. Use it to see how
    earlier suggestions were judged.

    from_dt, to_dt: optional observation period, e.g. 2025-01-01.
    """
    params = {"sampling_point_id": sampling_point_id}
    for k, v in (("from_dt", from_dt), ("to_dt", to_dt), ("status", status), ("run_id", run_id)):
        if v:
            params[k] = v
    return _capped(_plugin_call(ctx, "GET", "/api/plugins/ai-flags/flags", params=params))


if __name__ == "__main__":
    if os.environ.get("MCP_ENABLED", "false").strip().lower() not in ("true", "1", "yes", "on"):
        print("MCP server is disabled (set MCP_ENABLED=true in .env to enable it). Exiting.", file=sys.stderr)
        sys.exit(0)
    # Stateless JSON: no sessions to lose on restart, and every request is self-contained.
    # DNS-rebinding protection is off because nginx in front decides which Host reaches us.
    mcp.run("streamable-http", host="0.0.0.0", port=PORT, stateless_http=True, json_response=True,
            transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False))
