"""
Update checking against a GitHub repo's Releases API.

This is pull-based only: the app asks "what's the latest release?" when
told to (manually via the toolbar, or on startup if the user has opted
in via Settings) -- nothing is pushed to the app, no telemetry or user
data is sent, it's a single anonymous HTTPS GET to GitHub's public API.
True server-push isn't necessary (or worth the added complexity/attack
surface) for a tool like this; checking on demand is the standard pattern
for small desktop apps and is what this implements.

If you don't have a GitHub repo for this project, leave UPDATE_REPO as
None -- update checks will just silently report "unavailable" rather
than erroring.
"""

import json
import logging
import urllib.error
import urllib.request

logger = logging.getLogger("gate_pyq_viewer")

# Set once; see .github/workflows/release.yml for the matching publish step.
# See .github/workflows/release.yml for the matching automated release
# workflow that builds Windows/macOS/Linux executables and publishes them
# here whenever you push a version tag.
UPDATE_REPO = "sb-n/gate_pdf_tracker"

REQUEST_TIMEOUT_SECONDS = 6


def _parse_version(v: str):
    v = (v or "").strip().lstrip("vV")
    parts = []
    for p in v.split("."):
        digits = "".join(ch for ch in p if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def is_newer(remote_version: str, local_version: str) -> bool:
    try:
        return _parse_version(remote_version) > _parse_version(local_version)
    except Exception:
        return False


def fetch_latest_release(repo: str = None):
    """
    Returns {tag, url, notes, published_at} for the latest GitHub release
    of `repo` ("owner/name"), or None if unset/unavailable/offline.
    Never raises -- network failure just means "couldn't check".
    """
    repo = repo or UPDATE_REPO
    if not repo:
        return None

    api_url = f"https://api.github.com/repos/{repo}/releases/latest"
    req = urllib.request.Request(
        api_url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "gate-pyq-viewer-update-check",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, urllib.error.HTTPError, ValueError, OSError, TimeoutError) as e:
        logger.debug("Update check failed (this is normal if offline): %s", e)
        return None

    return {
        "tag": data.get("tag_name", ""),
        "url": data.get("html_url") or f"https://github.com/{repo}/releases/latest",
        "notes": (data.get("body") or "").strip(),
        "published_at": data.get("published_at", ""),
    }
