"""Raven updater: updates a Docker Compose installation to a newer release tag.

Opt-in (compose profile `updater`). The api container cannot update itself -- its
code is baked into its image and it has no access to Docker -- so this small service
does it from the host side: it has the raven-admin checkout mounted at /repo and the
Docker socket, which together amount to root on the host. Hence:

  * it publishes no port; only containers on the compose network can reach it;
  * every request needs UPDATER_TOKEN (from .env); without one it refuses everything;
  * it runs a fixed sequence of commands with argument lists, never a shell, and the
    only input it takes is a tag that must look like a v4 release and be newer than
    the checkout.

The sequence:  git fetch --tags  ->  fast-forward (or check out) to the tag  ->
docker compose up -d --build for every service except this one. The api entrypoint
then applies migrations and rebuilds the client, as on any upgrade. Compose builds
before it replaces anything, so a failed build leaves the old containers running.

Git runs as the owner of /repo, so files it writes stay the user's, not root's.
"""
import hmac
import json
import os
import re
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

REPO = "/repo"
SELF = "updater"                       # this service, left out of the rebuild
TOKEN = os.environ.get("UPDATER_TOKEN", "")
PORT = int(os.environ.get("UPDATER_PORT", "8080"))
TAG_RE = re.compile(r"^v\.(4\.\d+\.\d+(?:\.\d+)?)$")
LOG_KEEP = 400                          # lines kept for /status

_lock = threading.Lock()
_state = {"state": "idle", "tag": None, "started": None, "finished": None, "error": None}
_log: list[str] = []


def _parts(version):
    return [int(p) for p in version.split(".")] if re.fullmatch(r"\d+(\.\d+)*", version or "") else None


def _current_version():
    try:
        with open(os.path.join(REPO, "VERSION"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return None


def _say(line):
    line = line.rstrip()
    print(line, flush=True)
    _log.append(time.strftime("%H:%M:%S ") + line)
    del _log[:-LOG_KEEP]


class StepFailed(Exception):
    pass


def _owner_env():
    """uid/gid of /repo, so git leaves files owned by the user and not by root."""
    st = os.stat(REPO)
    return st.st_uid, st.st_gid


def _run(args, as_owner=False, check=True):
    """Run one command (argument list, no shell) and stream its output to the log."""
    _say("$ " + " ".join(args))
    kwargs = {}
    env = dict(os.environ)
    if as_owner:
        uid, gid = _owner_env()
        if uid != 0:
            kwargs.update(user=uid, group=gid, extra_groups=[])
            env["HOME"] = "/tmp"
    env["GIT_TERMINAL_PROMPT"] = "0"
    proc = subprocess.Popen(args, cwd=REPO, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, **kwargs)
    out = []
    for line in proc.stdout:
        out.append(line)
        _say(line)
    proc.wait()
    if check and proc.returncode != 0:
        raise StepFailed(f"{args[0]} {args[1]} failed (exit {proc.returncode})")
    return proc.returncode, "".join(out)


def _git(*args, check=True):
    return _run(["git", "-c", f"safe.directory={REPO}", *args], as_owner=True, check=check)


def _compose_project():
    """The compose project this container belongs to, so `docker compose` here acts
    on the user's stack and does not start a second one named after /repo."""
    code, out = _run(["docker", "inspect", os.environ.get("HOSTNAME", ""), "--format",
                      '{{index .Config.Labels "com.docker.compose.project"}}'])
    project = out.strip().splitlines()[-1] if out.strip() else ""
    if not project:
        raise StepFailed("cannot tell which compose project this updater belongs to")
    return project


def _update(tag):
    m = TAG_RE.match(tag)
    target = m.group(1)

    _git("fetch", "--tags", "--force", "origin")
    code, _ = _git("rev-parse", "-q", "--verify", f"refs/tags/{tag}^{{commit}}", check=False)
    if code != 0:
        raise StepFailed(f"tag {tag} not found on origin")

    code, branch = _git("symbolic-ref", "-q", "--short", "HEAD", check=False)
    branch = branch.strip() if code == 0 else ""
    if branch:
        # Stay on the branch so a later manual `git pull` still works. --ff-only:
        # a checkout with commits of its own is not ours to merge.
        _git("merge", "--ff-only", tag)
    else:
        _git("checkout", "--quiet", tag)

    now = _current_version()
    if now != target:
        raise StepFailed(f"checkout is at {now} after the update, expected {target}")

    project = _compose_project()
    compose = ["docker", "compose", "-p", project, "--project-directory", REPO]
    _, services = _run(compose + ["config", "--services"])
    services = [s for s in services.split() if s and s != SELF]
    _run(compose + ["up", "-d", "--build", *services])
    _say(f"Updated to {target}. The api applies migrations and rebuilds the client "
         "as it starts; that takes a minute or two.")


def _worker(tag):
    try:
        _update(tag)
        _state.update(state="done")
    except Exception as e:  # noqa: BLE001 -- reported to the user, never swallowed
        _say(f"ERROR: {e}")
        _state.update(state="failed", error=str(e))
    finally:
        _state["finished"] = time.time()
        _lock.release()


def start(tag):
    """Validate and start an update in the background. Returns (http status, body)."""
    m = TAG_RE.match(tag or "")
    if not m:
        return 400, {"msg": "tag must look like v.4.502.45.10"}
    current = _current_version()
    if not _parts(current) or _parts(m.group(1)) <= _parts(current):
        return 400, {"msg": f"{tag} is not newer than the installed {current}"}
    if not _lock.acquire(blocking=False):
        return 409, {"msg": "an update is already running"}
    _log.clear()
    _state.update(state="running", tag=tag, started=time.time(), finished=None, error=None)
    _say(f"Updating from {current} to {m.group(1)}")
    threading.Thread(target=_worker, args=(tag,), daemon=True).start()
    return 202, status()


def status():
    return {**_state, "current": _current_version(), "log": _log[-80:]}


class Handler(BaseHTTPRequestHandler):
    def _reply(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _authorised(self):
        given = self.headers.get("X-Updater-Token", "")
        return bool(TOKEN) and hmac.compare_digest(given.encode(), TOKEN.encode())

    def do_GET(self):
        if not self._authorised():
            return self._reply(401, {"msg": "bad or missing updater token"})
        if self.path == "/status":
            return self._reply(200, status())
        self._reply(404, {"msg": "not found"})

    def do_POST(self):
        if not self._authorised():
            return self._reply(401, {"msg": "bad or missing updater token"})
        if self.path != "/update":
            return self._reply(404, {"msg": "not found"})
        try:
            length = min(int(self.headers.get("Content-Length") or 0), 4096)
            body = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, json.JSONDecodeError):
            return self._reply(400, {"msg": "body must be JSON"})
        self._reply(*start(str(body.get("tag") or "")))

    def log_message(self, fmt, *args):  # quiet: one line per request is noise here
        pass


if __name__ == "__main__":
    if not TOKEN:
        print("[updater] UPDATER_TOKEN is not set: every request will be refused.", flush=True)
    print(f"[updater] listening on :{PORT}, repo {REPO}, version {_current_version()}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
