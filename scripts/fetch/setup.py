#!/usr/bin/env python3
"""Interactive setup for ADVERT360 credentials.

Puts the config file somewhere private, stores every secret in the operating system's
credential store rather than in the file, locks down permissions, and prints the
scheduling command for this machine.

Run it from the plugin directory:
    python3 scripts/fetch/setup.py

Nothing here talks to a marketing platform. It only writes local configuration.
"""
import json, os, sys, stat, getpass, platform, subprocess, shutil
from pathlib import Path

SERVICE = "advert360"
SYS = platform.system()
HOME = Path.home()
CONFIG_DIR = HOME / ".advert360"
CONFIG_FILE = CONFIG_DIR / "credentials.json"

SOURCES = {
    "google_ads": {
        "label": "Google Ads",
        "secrets": [("GOOGLE_ADS_DEVELOPER_TOKEN", "Developer token (from API Center)"),
                    ("GOOGLE_OAUTH_CLIENT_ID", "OAuth client id"),
                    ("GOOGLE_OAUTH_CLIENT_SECRET", "OAuth client secret"),
                    ("GOOGLE_ADS_REFRESH_TOKEN", "Refresh token (scope: adwords)")],
        "plain": [("login_customer_id", "Your manager/MCC account id, digits only (blank if none)")],
        "id_map": ("customers", "each client's Google Ads customer id, digits only"),
        "extra": {"api_version": "v24"},
    },
    "meta_ads": {
        "label": "Meta Ads",
        "secrets": [("META_SYSTEM_USER_TOKEN", "System user access token (ads_read)")],
        "plain": [],
        "id_map": ("accounts", "each client's ad account id, e.g. act_1234567890"),
        "extra": {"api_version": "v25.0"},
    },
    "ga4": {
        "label": "GA4",
        "secrets": [("GOOGLE_OAUTH_CLIENT_ID", "OAuth client id"),
                    ("GOOGLE_OAUTH_CLIENT_SECRET", "OAuth client secret"),
                    ("GOOGLE_ANALYTICS_REFRESH_TOKEN", "Refresh token (scope: analytics.readonly)")],
        "plain": [],
        "id_map": ("properties", "each client's NUMERIC property id (not the G-XXXX id)"),
        "extra": {},
    },
    "search_console": {
        "label": "Search Console",
        "secrets": [("GOOGLE_OAUTH_CLIENT_ID", "OAuth client id"),
                    ("GOOGLE_OAUTH_CLIENT_SECRET", "OAuth client secret"),
                    ("GOOGLE_ANALYTICS_REFRESH_TOKEN", "Refresh token (scope: webmasters.readonly)")],
        "plain": [],
        "id_map": ("sites", "each client's property string, e.g. sc-domain:example.com"),
        "extra": {},
    },
    "email_platform": {
        "label": "Email platform (Klaviyo or Mailchimp)",
        "secrets": [],
        "plain": [("provider", "klaviyo or mailchimp"),
                  ("revision", "Klaviyo API revision date, e.g. 2026-01-15 (blank for Mailchimp)"),
                  ("conversion_metric_id", "Klaviyo Placed Order metric id (blank for Mailchimp)")],
        "id_map": ("api_keys", "each client's API key — stored in the keychain, one per client"),
        "extra": {},
        "per_client_secret": True,
    },
}

# ------------------------------------------------------------------ ui

def say(*a): print(*a)
def head(t): say(f"\n{'-'*68}\n{t}\n{'-'*68}")

def ask(prompt, default=""):
    d = f" [{default}]" if default else ""
    v = input(f"{prompt}{d}: ").strip()
    return v or default

def yes(prompt, default=True):
    d = "Y/n" if default else "y/N"
    v = input(f"{prompt} [{d}]: ").strip().lower()
    return default if not v else v.startswith("y")

def secret(prompt):
    """Read without echoing. Never printed, never logged."""
    return getpass.getpass(f"{prompt} (hidden, blank to skip): ").strip()

# ------------------------------------------------------------------ keychain

def store_secret(name, value):
    try:
        if SYS == "Darwin":
            subprocess.run(["security", "add-generic-password", "-U", "-s", SERVICE,
                            "-a", name, "-w", value], check=True, capture_output=True)
        elif SYS == "Windows":
            sdir = CONFIG_DIR / "secrets"
            sdir.mkdir(parents=True, exist_ok=True)
            ps = (f"$v=$args[0];"
                  f"ConvertTo-SecureString $v -AsPlainText -Force | ConvertFrom-SecureString | "
                  f"Set-Content -Path '{sdir / (name + '.dat')}'")
            subprocess.run(["powershell", "-NoProfile", "-Command", ps, value],
                           check=True, capture_output=True)
        else:
            if not shutil.which("secret-tool"):
                return False, "secret-tool not installed (apt install libsecret-tools)"
            subprocess.run(["secret-tool", "store", "--label", f"{SERVICE} {name}",
                            "service", SERVICE, "key", name],
                           input=value, text=True, check=True, capture_output=True)
        return True, None
    except subprocess.CalledProcessError as e:
        return False, (e.stderr or b"").decode("utf-8", "replace")[:200] if isinstance(e.stderr, bytes) else str(e.stderr)[:200]
    except FileNotFoundError as e:
        return False, str(e)

def keystore_name():
    return {"Darwin": "macOS Keychain", "Windows": "Windows DPAPI (per-user encrypted)"}.get(
        SYS, "Linux Secret Service (libsecret)")

# ------------------------------------------------------------------ main

def main():
    head("ADVERT360 credential setup")
    say(f"Machine: {SYS}.  Credential store: {keystore_name()}.")
    say(f"Config file will be written to: {CONFIG_FILE}")
    say("")
    say("Secrets go into the OS credential store, NOT into the config file. The config")
    say("file ends up holding only account ids and the names of secrets, so it is safe")
    say("even if it is synced or shared.")
    say("")
    say("Run this on your own machine. Do not run it inside an AI assistant's sandbox —")
    say("that is an isolated VM and anything stored there disappears.")

    if CONFIG_FILE.exists():
        say("")
        if not yes(f"\n{CONFIG_FILE} already exists. Update it?", True):
            say("Nothing changed."); return
        cfg = json.loads(CONFIG_FILE.read_text())
    else:
        cfg = {}

    head("Which clients?")
    say("Enter the client slugs you manage, comma separated. Use the same slugs as the")
    say("folder names under clients/ in your agency workspace.")
    slugs = [s.strip() for s in ask("Client slugs", ",".join(
        sorted({k for src in cfg.values() if isinstance(src, dict)
                for m in ("customers","accounts","properties","sites","api_keys")
                for k in (src.get(m) or {})}))).split(",") if s.strip()]
    if not slugs:
        say("No clients given. Exiting."); return

    stored, skipped, failed = [], [], []

    for key, spec in SOURCES.items():
        head(spec["label"])
        if not yes(f"Configure {spec['label']}?", key in cfg):
            cfg.setdefault(key, {})["enabled"] = False
            skipped.append(spec["label"]); continue

        entry = cfg.get(key, {})
        entry["enabled"] = True
        entry.update({k: entry.get(k, v) for k, v in spec["extra"].items()})

        for name, desc in spec["secrets"]:
            if name in stored:
                say(f"  {desc}: already stored this run as {name}, reusing"); continue
            val = secret(f"  {desc}")
            if not val:
                say(f"  skipped — fetches needing {name} will fail until it is set")
                continue
            ok, err = store_secret(name, val)
            if ok:
                say(f"  stored in {keystore_name()} as '{name}'"); stored.append(name)
            else:
                say(f"  COULD NOT STORE: {err}")
                say(f"  falling back to an environment variable reference for {name}")
                failed.append(name)

        for pk, desc in spec["plain"]:
            v = ask(f"  {desc}", str(entry.get(pk, "")))
            if v: entry[pk] = v
            else: entry.pop(pk, None)

        for name, _ in spec["secrets"]:
            entry[{"GOOGLE_ADS_DEVELOPER_TOKEN": "developer_token",
                   "GOOGLE_OAUTH_CLIENT_ID": "client_id",
                   "GOOGLE_OAUTH_CLIENT_SECRET": "client_secret",
                   "GOOGLE_ADS_REFRESH_TOKEN": "refresh_token",
                   "GOOGLE_ANALYTICS_REFRESH_TOKEN": "refresh_token",
                   "META_SYSTEM_USER_TOKEN": "access_token"}[name]] = (
                f"${{{name}}}" if name in failed else f"keychain:{name}")

        table, hint = spec["id_map"]
        say(f"\n  Now {hint}. Leave blank to skip a client.")
        entry.setdefault(table, {})
        for slug in slugs:
            if spec.get("per_client_secret"):
                val = secret(f"    {slug} API key")
                if not val: entry[table].pop(slug, None); continue
                vname = f"{key.upper()}_{slug.upper().replace('-','_')}"
                ok, err = store_secret(vname, val)
                entry[table][slug] = f"keychain:{vname}" if ok else f"${{{vname}}}"
                say(f"    stored as '{vname}'" if ok else f"    could not store: {err}")
            else:
                v = ask(f"    {slug}", str(entry[table].get(slug, "")))
                if v: entry[table][slug] = v
                else: entry[table].pop(slug, None)
        cfg[key] = entry

    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2) + "\n")
    try:
        os.chmod(CONFIG_FILE, stat.S_IRUSR | stat.S_IWUSR)   # 600
    except OSError:
        pass

    head("Done")
    say(f"Wrote {CONFIG_FILE}")
    say(f"Secrets stored in {keystore_name()}: {len(stored)}")
    if failed:
        say(f"\nCould not reach the credential store for: {', '.join(failed)}")
        say("Those are written as ${ENV_VAR} references instead. Set them in your shell profile.")
    if skipped:
        say(f"Skipped: {', '.join(skipped)}")

    head("Point the scripts at the config")
    if SYS == "Windows":
        say(f'  setx ADVERT360_CREDENTIALS "{CONFIG_FILE}"')
        say("  (open a new terminal afterwards for it to take effect)")
    else:
        rc = "~/.zshrc" if os.environ.get("SHELL", "").endswith("zsh") else "~/.bashrc"
        say(f'  echo \'export ADVERT360_CREDENTIALS="{CONFIG_FILE}"\' >> {rc}')
        say(f"  source {rc}")

    head("Schedule the fetch")
    plugin = Path(__file__).resolve().parents[1]
    say("Replace WORKSPACE with the path to your agency workspace folder.\n")
    if SYS == "Windows":
        say("  PowerShell, run once:")
        say(f'    $a = \'"{plugin / "fetch-all.py"}" "WORKSPACE" CLIENT_SLUG\'')
        say('    schtasks /Create /TN "ADVERT360 weekly fetch" /SC WEEKLY /D MON /ST 06:00 ^')
        say('             /TR "python $a"')
    else:
        say("  crontab -e, then add — Monday 6am, every client in the roster:\n")
        say(f"    0 6 * * 1 for s in $(tail -n +2 WORKSPACE/portfolio/roster.csv | cut -d, -f1); do \\")
        say(f"                python3 {plugin / 'fetch-all.py'} WORKSPACE \"$s\"; done")
    say("\nTest it by hand first:")
    say(f"    python3 {plugin / 'fetch-all.py'} WORKSPACE {slugs[0]}")
    say("\nThen let Claude run the marketing cycle against the CSVs it produced.")
    say("Claude never needs a credential — it reads the digest, not the platforms.")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nCancelled. Nothing was written.")
