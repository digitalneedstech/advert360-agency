"""Shared helpers for ADVERT360 fetch scripts.

Standard library only - urllib, json, csv. No pip installs, no vendor SDKs.
Every platform below has a REST interface, so the heavy client libraries buy
nothing except dependency drift.

Design rules:
  - Never print or log a token, even truncated.
  - Fail loudly with the platform's own error text. A swallowed API error becomes
    an agent reporting "no data" when the truth is "your token expired".
  - Write CSVs that digest-exports.py already understands, so nothing downstream changes.
"""
import json, os, sys, csv, re, time, subprocess, platform, urllib.request, urllib.parse, urllib.error
from datetime import date, timedelta

CONFIG_NAME = "credentials.json"
CONFIG_ENV = "ADVERT360_CREDENTIALS"   # absolute path to a credentials file kept outside the workspace

# Patterns that look like a real secret pasted in rather than an ${ENV_VAR} reference.
SECRET_SHAPES = (
    ("Google OAuth refresh token", r'"1//[A-Za-z0-9_\-]{20,}'),
    ("Google OAuth client secret", r'"GOCSPX-[A-Za-z0-9_\-]{10,}'),
    ("Meta access token",          r'"EAA[A-Za-z0-9]{30,}'),
    ("Klaviyo private key",        r'"pk_[a-f0-9]{30,}'),
    ("Mailchimp API key",          r'"[a-f0-9]{32}-us\d+"'),
)

class FetchError(Exception):
    pass

# ---------------------------------------------------------------- config

def config_path(workspace):
    """Locate the credentials file.

    Preferred: $ADVERT360_CREDENTIALS pointing somewhere OUTSIDE the workspace, so the
    file is never inside a folder that gets synced, shared, committed, or connected to
    an AI assistant. Falls back to the workspace root for convenience.
    """
    env_path = os.environ.get(CONFIG_ENV)
    if env_path:
        if not os.path.exists(env_path):
            raise FetchError(f"${CONFIG_ENV} is set to {env_path} but no file exists there.")
        return env_path, "env"
    return os.path.join(workspace, CONFIG_NAME), "workspace"

def audit_config(path, raw_text, where):
    """Warn about a credentials file that is riskier than it needs to be.

    Never blocks - a warning the operator ignores is better than a fetch that refuses to
    run. But say it every time, because 'I'll fix it later' is how tokens end up in git.
    """
    warnings = []
    literals = []
    for label, pattern in SECRET_SHAPES:
        if re.search(pattern, raw_text, re.M):
            literals.append(label)
            warnings.append(f"a literal {label} appears to be stored in this file")
    # A file holding only keychain:/${ENV} references contains nothing secret, so its
    # location matters far less. Only nag about placement when real secrets are present.
    if where == "workspace" and literals:
        warnings.append(
            f"the file sits inside the agency workspace, which may be synced to cloud storage or "
            f"connected to an AI assistant. Move it out and set ${CONFIG_ENV} to its path")
    d = os.path.dirname(os.path.abspath(path))
    while True:
        if os.path.isdir(os.path.join(d, ".git")):
            gi = os.path.join(d, ".gitignore")
            ignored = os.path.basename(path) in open(gi).read() if os.path.exists(gi) else False
            if not ignored:
                warnings.append(f"this path is inside a git repository ({d}) and is NOT in .gitignore")
            break
        parent = os.path.dirname(d)
        if parent == d: break
        d = parent
    try:
        mode = oct(os.stat(path).st_mode)[-3:]
        if os.name != "nt" and mode not in ("600", "400"):
            warnings.append(f"file permissions are {mode}; run: chmod 600 {path}")
    except OSError:
        pass
    if warnings:
        print("SECURITY WARNING:", file=sys.stderr)
        for w in warnings:
            print(f"  - {w}", file=sys.stderr)
        print("  Prefer ${ENV_VAR} references for every secret and keep the file outside the "
              "workspace.\n", file=sys.stderr)
    return warnings

def load_config(workspace):
    """Read the credentials file. Values may be ${ENV_VAR} refs, which is the preferred form."""
    path, where = config_path(workspace)
    if not os.path.exists(path):
        raise FetchError(
            f"No credentials file found.\n"
            f"Looked for: {path}\n\n"
            f"Recommended setup - keep it out of the workspace entirely:\n"
            f"  1. Copy scripts/fetch/credentials.example.json somewhere private, e.g.\n"
            f"     ~/.advert360/credentials.json  (Windows: %USERPROFILE%\\.advert360\\credentials.json)\n"
            f"  2. Set ${CONFIG_ENV} to that path\n"
            f"  3. Write every secret as ${{ENV_VAR}} and set those in your shell profile\n\n"
            f"Quick alternative: put {CONFIG_NAME} at the workspace root and add it to .gitignore. "
            f"You will get a warning each run, because anything in the workspace can be read by "
            f"whatever has access to that folder."
        )
    with open(path, encoding="utf-8") as f:
        raw = f.read()
    audit_config(path, raw, where)
    try:
        cfg = json.loads(raw)
    except json.JSONDecodeError as e:
        raise FetchError(f"{path} is not valid JSON: {e}")
    return _expand(cfg)

SERVICE = "advert360"

def keychain_get(name):
    """Read a secret from the operating system's credential store.

    Better than an environment variable for desktop use: encrypted at rest by the OS,
    scoped to the logged-in user, survives reboots, and never appears in a shell profile,
    a process listing, or a file that might get synced.
    """
    sysname = platform.system()
    try:
        if sysname == "Darwin":
            r = subprocess.run(["security", "find-generic-password", "-s", SERVICE,
                                "-a", name, "-w"], capture_output=True, text=True)
            if r.returncode == 0: return r.stdout.strip()
            hint = "Store it with:  advert360 setup   (or: security add-generic-password " \
                   f"-s {SERVICE} -a {name} -w)"
        elif sysname == "Windows":
            ps = (f"$p=Join-Path $env:USERPROFILE '.advert360\\secrets\\{name}.dat';"
                  f"if(Test-Path $p){{"
                  f"$s=Get-Content $p|ConvertTo-SecureString;"
                  f"[Runtime.InteropServices.Marshal]::PtrToStringAuto("
                  f"[Runtime.InteropServices.Marshal]::SecureStringToBSTR($s))}}")
            r = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                               capture_output=True, text=True)
            if r.returncode == 0 and r.stdout.strip(): return r.stdout.strip()
            hint = "Store it by running the setup wizard:  python scripts/fetch/setup.py"
        else:
            r = subprocess.run(["secret-tool", "lookup", "service", SERVICE, "key", name],
                               capture_output=True, text=True)
            if r.returncode == 0 and r.stdout: return r.stdout.strip()
            hint = f"Store it with:  secret-tool store --label='{SERVICE} {name}' " \
                   f"service {SERVICE} key {name}"
    except FileNotFoundError:
        raise FetchError(
            f"Config asks for keychain:{name} but this system has no credential store tool "
            f"available ({'secret-tool' if sysname not in ('Darwin','Windows') else sysname}). "
            f"Use ${{ENV_VAR}} references instead, or run the setup wizard.")
    raise FetchError(f"No secret named '{name}' in the {sysname} credential store.\n{hint}")

def _expand(o):
    if isinstance(o, dict):  return {k: _expand(v) for k, v in o.items()}
    if isinstance(o, list):  return [_expand(v) for v in o]
    if isinstance(o, str) and o.startswith("keychain:"):
        return keychain_get(o[len("keychain:"):].strip())
    if isinstance(o, str) and o.startswith("${") and o.endswith("}"):
        var = o[2:-1]
        val = os.environ.get(var)
        if not val:
            raise FetchError(
                f"Config references ${{{var}}} but that environment variable is not set.\n"
                f"If you are running this through an AI assistant's sandbox, that is expected - the "
                f"sandbox is an isolated VM and does not inherit your machine's environment. Run this "
                f"script on your own machine instead, where your secrets live.")
        return val
    return o

# Per-source: (lookup-table key, canonical single key)
ID_KEYS = {
    "google_ads":     ("customers",  "customer_id"),
    "meta_ads":       ("accounts",   "account_id"),
    "ga4":            ("properties", "property_id"),
    "search_console": ("sites",      "site_url"),
    "email_platform": ("api_keys",   "api_key"),
}

def scoped(cfg, source, slug):
    """Resolve one source's config for one client, honouring both ownership models.

    Agency-owned model (the common one): one set of agency credentials - an MCC, a
    Business Manager system user, an agency Google login - with access to many client
    accounts. Only the account id varies per client.

        "google_ads": { "refresh_token": "...", "customers": { "bloom-skincare": "987..." } }

    Client-owned model: a client whose account cannot or will not be linked into the
    agency's manager account, so it needs its own credentials. Put them under
    clients.<slug> and they override the agency defaults key by key.

        "google_ads": { "refresh_token": "agency-token",
                        "clients": { "acme-corp": { "refresh_token": "acme-token",
                                                    "customer_id": "555...",
                                                    "login_customer_id": "" } } }

    Both can coexist in one file. Most clients inherit; the awkward ones override.
    """
    base = dict(cfg.get(source) or {})
    pair = ID_KEYS.get(source)
    if pair:
        table, canon = pair
        found = (base.get(table) or {}).get(slug)
        if found:
            base[canon] = found
    override = (base.get("clients") or {}).get(slug) or {}
    base.update(override)
    base["_slug"] = slug
    base["_source"] = source
    return base

def need(d, *keys, ctx=""):
    missing = [k for k in keys if not d.get(k)]
    if missing:
        slug = d.get("_slug", "")
        src = d.get("_source", ctx)
        raise FetchError(
            f"Missing required config for {src}"
            + (f", client '{slug}'" if slug else "") + f": {', '.join(missing)}\n"
            f"Set it at the {src} level to share across all clients, or under "
            f"{src}.clients.{slug or '<slug>'} to apply to this client only.")
    return [d[k] for k in keys]

# ---------------------------------------------------------------- http

def request(url, method="GET", headers=None, body=None, params=None, retries=4):
    """One HTTP call with backoff on 429 and 5xx. Returns parsed JSON."""
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    data = None
    headers = dict(headers or {})
    if body is not None:
        data = json.dumps(body).encode()
        headers.setdefault("Content-Type", "application/json")
    headers.setdefault("Accept", "application/json")

    last = None
    for attempt in range(retries):
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                raw = r.read().decode("utf-8", "replace")
                return json.loads(raw) if raw.strip() else {}
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:1200]
            if e.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                wait = 2 ** attempt * 3
                print(f"  {e.code} from API, retrying in {wait}s", file=sys.stderr)
                time.sleep(wait); last = detail; continue
            raise FetchError(f"HTTP {e.code} from {url.split('?')[0]}\n{detail}")
        except urllib.error.URLError as e:
            if attempt < retries - 1:
                time.sleep(2 ** attempt * 3); continue
            raise FetchError(f"Network error reaching {url.split('?')[0]}: {e.reason}")
    raise FetchError(f"Gave up after {retries} attempts. Last response:\n{last}")

def google_access_token(client_id, client_secret, refresh_token):
    """Exchange a long-lived refresh token for a short-lived access token.

    Used by Google Ads, GA4, and Search Console alike - all three sit behind the
    same OAuth2 endpoint, so one refresh token with the right scopes covers them.
    """
    r = urllib.request.Request(
        "https://oauth2.googleapis.com/token",
        data=urllib.parse.urlencode({
            "client_id": client_id, "client_secret": client_secret,
            "refresh_token": refresh_token, "grant_type": "refresh_token",
        }).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded"}, method="POST")
    try:
        with urllib.request.urlopen(r, timeout=60) as resp:
            tok = json.load(resp).get("access_token")
    except urllib.error.HTTPError as e:
        raise FetchError(
            "Google OAuth token refresh failed: " + e.read().decode("utf-8", "replace")[:600] +
            "\nUsual causes: the refresh token was revoked, the OAuth client was deleted, "
            "or the consent screen is in testing mode (tokens expire after 7 days)."
        )
    if not tok:
        raise FetchError("Google OAuth returned no access_token.")
    return tok

# ---------------------------------------------------------------- dates

def period_bounds(period):
    """'2026-08' -> ('2026-08-01', '2026-08-31'). Clipped to yesterday if current month."""
    y, m = (int(x) for x in period.split("-")[:2])
    start = date(y, m, 1)
    end = date(y + (m == 12), (m % 12) + 1, 1) - timedelta(days=1)
    yesterday = date.today() - timedelta(days=1)
    if end > yesterday:
        end = max(start, yesterday)
    return start.isoformat(), end.isoformat()

# ---------------------------------------------------------------- output

def write_csv(client_dir, name, header, rows, period):
    """Write to clients/<slug>/data/<name>-<period>.csv in the shape digest-exports.py expects."""
    ddir = os.path.join(client_dir, "data")
    os.makedirs(ddir, exist_ok=True)
    path = os.path.join(ddir, f"{name}-{period}.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"  wrote {os.path.relpath(path, client_dir)}  ({len(rows):,} rows)")
    return {"file": path, "rows": len(rows)}

def dig(d, *path, default=0):
    """Safe nested lookup. API responses omit keys rather than returning zeros."""
    for k in path:
        if isinstance(d, list):
            d = d[k] if isinstance(k, int) and len(d) > k else default
        elif isinstance(d, dict):
            d = d.get(k, default)
        else:
            return default
    return d if d not in (None, "") else default
