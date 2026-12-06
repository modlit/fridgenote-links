#!/usr/bin/env python3
"""Check the Digital Asset Links file and that the public site is reachable.

    check_assetlinks.py validate [FILE]   validate a local assetlinks.json
    check_assetlinks.py live [BASE_URL]   validate the deployed file and check
                                          the join/ and privacy/ pages load

Standard library only, so CI needs no installs. A broken assetlinks file fails
silently on the phone (links just open the browser), so this is loud instead.
"""
import json
import re
import sys
import urllib.error
import urllib.request

DEFAULT_FILE = ".well-known/assetlinks.json"
DEFAULT_BASE = "https://fridge.modlit.io"
RELATION = "delegate_permission/common.handle_all_urls"
# Packages that must be listed. The current app id; com.fridgenote is the
# legacy id and may be dropped once no installs use it.
REQUIRED_PACKAGES = {"io.modlit.fridgenote"}
PACKAGE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+$")
FINGERPRINT_RE = re.compile(r"^[0-9A-F]{2}(:[0-9A-F]{2}){31}$")
PAGES = ["/join/", "/privacy/"]
TIMEOUT = 20


def validate(data):
    """Return a list of problems with parsed assetlinks data (empty if fine)."""
    errors = []
    if not isinstance(data, list) or not data:
        return ["top level must be a non-empty JSON array of statements"]
    packages = set()
    for i, stmt in enumerate(data):
        where = f"statement {i}"
        if not isinstance(stmt, dict):
            errors.append(f"{where}: must be an object")
            continue
        relation = stmt.get("relation")
        if not isinstance(relation, list) or RELATION not in relation:
            errors.append(f"{where}: 'relation' must be a list containing {RELATION!r}")
        target = stmt.get("target")
        if not isinstance(target, dict):
            errors.append(f"{where}: 'target' must be an object")
            continue
        if target.get("namespace") != "android_app":
            errors.append(f"{where}: target.namespace must be 'android_app'")
        pkg = target.get("package_name")
        if not isinstance(pkg, str) or not PACKAGE_RE.match(pkg):
            errors.append(f"{where}: target.package_name {pkg!r} is not a valid package name")
        else:
            if pkg in packages:
                errors.append(f"{where}: package {pkg} is listed twice")
            packages.add(pkg)
        fps = target.get("sha256_cert_fingerprints")
        if not isinstance(fps, list) or not fps:
            errors.append(f"{where}: target.sha256_cert_fingerprints must be a non-empty list")
            continue
        for fp in fps:
            if not isinstance(fp, str) or not FINGERPRINT_RE.match(fp):
                errors.append(
                    f"{where}: fingerprint {fp!r} is not 32 upper-case hex bytes separated by ':'"
                )
        if len(set(fps)) != len(fps):
            errors.append(f"{where}: duplicate fingerprints")
    for pkg in sorted(REQUIRED_PACKAGES - packages):
        errors.append(f"required package {pkg} is not listed")
    return errors


def report(label, errors):
    if errors:
        for e in errors:
            print(f"::error::{label}: {e}")
        return False
    print(f"ok: {label}")
    return True


def cmd_validate(path=DEFAULT_FILE):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        return report(path, [f"cannot read as JSON: {e}"])
    return report(path, validate(data))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # surface 3xx as an HTTPError instead of following it


def fetch(url, follow_redirects=True):
    handlers = [] if follow_redirects else [NoRedirect()]
    opener = urllib.request.build_opener(*handlers)
    req = urllib.request.Request(url, headers={"User-Agent": "fridgenote-links-ci"})
    with opener.open(req, timeout=TIMEOUT) as resp:
        return resp.status, resp.headers.get("Content-Type", ""), resp.read()


def cmd_live(base=DEFAULT_BASE):
    base = base.rstrip("/")
    ok = True

    # Android fetches this over HTTPS and does not follow redirects; it must
    # also be served as application/json.
    url = base + "/" + DEFAULT_FILE
    try:
        status, ctype, body = fetch(url, follow_redirects=False)
    except (urllib.error.URLError, OSError) as e:
        ok = report(url, [f"not reachable without redirects: {e}"]) and ok
    else:
        errors = []
        if status != 200:
            errors.append(f"HTTP {status}, expected 200")
        if not ctype.split(";")[0].strip().lower() == "application/json":
            errors.append(f"Content-Type is {ctype!r}, expected application/json")
        try:
            errors += validate(json.loads(body))
        except (ValueError, UnicodeDecodeError) as e:
            errors.append(f"not valid JSON: {e}")
        ok = report(url, errors) and ok

    for page in PAGES:
        url = base + page
        try:
            status, _, _ = fetch(url)
        except (urllib.error.URLError, OSError) as e:
            ok = report(url, [f"not reachable: {e}"]) and ok
        else:
            ok = report(url, [] if status == 200 else [f"HTTP {status}"]) and ok
    return ok


def main(argv):
    if len(argv) < 2 or argv[1] not in ("validate", "live") or len(argv) > 3:
        print(__doc__, file=sys.stderr)
        return 2
    fn = cmd_validate if argv[1] == "validate" else cmd_live
    return 0 if fn(*argv[2:]) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
