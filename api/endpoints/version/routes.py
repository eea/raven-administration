from flask import Blueprint
from pathlib import Path
import os
import re
import requests

version_endpoint = Blueprint('version', __name__)

RAVEN_MAJOR = "4"
EEA_SCHEMA = "502"  # AQR3 v5.02


def _version_from_migrations():
    """4.502.<newest migration>, the same fallback guides/build_html.mjs uses.

    Without APP_VERSION a self-hosted install used to report "dev", and the client
    then took any GitHub tag (3.6.0) for a newer release.
    """
    migrations = Path(__file__).resolve().parents[3] / "sql" / "migrations"
    numbers = [int(m.group(1)) for f in migrations.glob("*.sql")
               if (m := re.match(r"(\d+)_", f.name))]
    if not numbers:
        return "dev"
    return f"{RAVEN_MAJOR}.{EEA_SCHEMA}.{max(numbers)}"


current_version = os.environ.get("APP_VERSION") or _version_from_migrations()


def _parts(version):
    """Numeric parts of a version, or None if it is not purely numeric."""
    parts = version.strip().lstrip("v").lstrip(".").split(".")
    return [int(p) for p in parts] if all(p.isdigit() for p in parts) else None


def _latest_release(tags):
    """The newest tag of the running major version; None if there is none.

    The repository's tags are v3 releases (v.3.6.0, ...). They must never be offered
    as an update to v4.
    """
    mine = _parts(current_version)
    if not mine:
        return None
    same_major = [(p, t) for t in tags if (p := _parts(t)) and p[0] == mine[0]]
    if not same_major:
        return None
    return ".".join(str(n) for n in max(same_major)[0])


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
