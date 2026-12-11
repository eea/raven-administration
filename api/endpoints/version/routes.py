from flask import Blueprint
from pathlib import Path
import re
import requests

version_endpoint = Blueprint('version', __name__)

RAVEN_MAJOR = "4"
EEA_SCHEMA = "502"  # AQR3 v5.02


def _find_upwards(relative):
    """The first parent of this file that contains `relative`, joined with it.

    raven-admin's own image keeps the API in /app/api next to /app/sql and
    /app/VERSION; NILU's image puts it in /app itself. A fixed depth fits only one.
    """
    for parent in Path(__file__).resolve().parents:
        candidate = parent / relative
        if candidate.exists():
            return candidate
    return None


def _read_version():
    """The release this code is: the VERSION file at the repository root.

    deploy.py writes it and tags the commit v.<version> on GitHub, so every install
    -- NILU's, Docker Compose, Windows -- reports the same number for the same code.
    A checkout without the file falls back to 4.502.<newest migration>.
    """
    version_file = _find_upwards("VERSION")
    if version_file and version_file.is_file():
        text = version_file.read_text(encoding="utf-8").strip()
        if text:
            return text
    migrations = _find_upwards(Path("sql") / "migrations")
    numbers = [int(m.group(1)) for f in (migrations.glob("*.sql") if migrations else [])
               if (m := re.match(r"(\d+)_", f.name))]
    if numbers:
        return f"{RAVEN_MAJOR}.{EEA_SCHEMA}.{max(numbers)}"
    return "dev"


current_version = _read_version()


def _parts(version):
    """Numeric parts of a version (v.4.502.44.7 -> [4, 502, 44, 7]), or None."""
    parts = version.strip().lstrip("v").lstrip(".").split(".")
    return [int(p) for p in parts] if all(p.isdigit() for p in parts) else None


def _latest_release(tags):
    """The newest tag that is newer than this code, as a version string; else None.

    Only tags of the running major version count: the repository's v3 tags
    (v.3.6.0, ...) are never an update for v4. Tags are compared on as many parts
    as the current version has, so a checkout that only knows 4.502.44 does not
    take 4.502.44.x for something newer.
    """
    mine = _parts(current_version)
    if not mine:
        return None
    newer = [p for t in tags
             if (p := _parts(t)) and p[0] == mine[0] and p[:len(mine)] > mine]
    if not newer:
        return None
    return ".".join(str(n) for n in max(newer))


@version_endpoint.route('/api/version', methods=['GET'])
def version():
    try:
        response = requests.get("https://api.github.com/repos/eea/raven-administration/tags",
                                timeout=5)
        response.raise_for_status()
        latest = _latest_release([t["name"] for t in response.json()])
        return {"current": current_version, "latest": latest or current_version}
    except Exception:
        return {"current": current_version, "latest": current_version}
