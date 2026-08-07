#!/usr/bin/env python3
"""Tell the operator whether the outbound pipeline is actually ready, in plain language.

Standard library only.

Usage:
    python3 check-setup.py <workspace>

Setting this up means touching a terminal, Google Cloud, a config file and a suppression list.
Any one of them can be half-done in a way that only shows up later as a confusing refusal from
the send gate, or - worse - as a campaign that quietly does nothing. This prints one line per
thing that matters, says what to do about each failure, and finishes by stating plainly whether
sending is currently possible.

It never changes anything. Running it is always safe.
"""
import csv, json, os, shutil, subprocess, sys

OK, WARN, BAD = "[ ok ]", "[note]", "[FAIL]"
TODO = "TODO"


def line(status, label, detail=""):
    print(f"{status} {label}" + (f"\n         {detail}" if detail else ""))


def working_python():
    for c in ("python3", "python", "py"):
        if shutil.which(c):
            try:
                if subprocess.run([c, "-c", ""], capture_output=True, timeout=15).returncode == 0:
                    return c
            except (OSError, subprocess.SubprocessError):
                continue
    return None


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f), None
    except FileNotFoundError:
        return None, "missing"
    except (OSError, ValueError) as e:
        return None, str(e)


def main():
    if len(sys.argv) < 2:
        print("usage: check-setup.py <workspace>")
        return 2
    ws = os.path.abspath(sys.argv[1])
    problems, notes = [], []

    print(f"\nADVERT360 outbound readiness - {ws}\n" + "-" * 60)

    # --- prerequisites -------------------------------------------------
    py = working_python()
    if py:
        line(OK, f"Python found and runs (`{py}`)")
    else:
        line(BAD, "No working Python interpreter",
             "Install Python 3.8+. On Windows, `python3` is often the Microsoft Store stub "
             "that only pretends to exist - disable it under Settings > Apps > Advanced app "
             "settings > App execution aliases.")
        problems.append("python")

    if shutil.which("uv") or shutil.which("uvx"):
        line(OK, "uv installed (runs the Google connector)")
    else:
        line(BAD, "uv not found",
             "README step 9a. Install it, then CLOSE the terminal and open a new one - that "
             "second part is what most people miss.")
        problems.append("uv")

    # --- workspace -----------------------------------------------------
    if os.path.exists(os.path.join(ws, "agency.md")):
        line(OK, "Agency workspace found")
    else:
        line(BAD, "No agency.md here", f"{ws} is not an ADVERT360 workspace. Check the path.")
        problems.append("workspace")

    pipeline = os.path.join(ws, "pipeline")
    cfg, err = read_json(os.path.join(pipeline, "pipeline-config.json"))
    if cfg is None:
        line(BAD, "Pipeline not set up" if err == "missing" else "pipeline-config.json is broken",
             "Run: pipeline-init.py <workspace>   (README step 10)" if err == "missing" else err)
        problems.append("pipeline")
        cfg = {}
    else:
        line(OK, "Pipeline scaffolded")

    # --- sender identity: the most common half-finished thing ----------
    sender = cfg.get("sender_identity") or {}
    unfilled = [k for k in ("from_address", "physical_address", "unsubscribe_url_base")
                if TODO in str(sender.get(k, TODO))]
    if cfg and not unfilled:
        line(OK, "Sender identity filled in")
    elif cfg:
        line(BAD, f"Sender identity still has placeholders: {', '.join(unfilled)}",
             "Edit pipeline/pipeline-config.json (README step 10). The gate refuses to send any "
             "message whose body does not contain the physical address and the unsubscribe URL "
             "exactly as written there - both are legally required in cold email.")
        problems.append("sender")

    # --- suppression: cheap to seed, unrecoverable to forget -----------
    sup = os.path.join(pipeline, "suppression.csv")
    n_sup = 0
    try:
        with open(sup, newline="", encoding="utf-8-sig") as f:
            n_sup = sum(1 for r in csv.DictReader(f) if (r.get("entry") or "").strip())
    except OSError:
        pass
    clients = []
    cdir = os.path.join(ws, "clients")
    if os.path.isdir(cdir):
        clients = [d for d in os.listdir(cdir) if os.path.isdir(os.path.join(cdir, d))]
    if n_sup:
        line(OK, f"Suppression list has {n_sup} entr{'y' if n_sup == 1 else 'ies'}")
    elif clients:
        line(BAD, f"Suppression list is empty but you have {len(clients)} client(s)",
             "README step 11. Add every existing client's domain now. Cold-emailing your own "
             "client is the one mistake here you cannot apologise your way out of.")
        problems.append("suppression")
    else:
        line(WARN, "Suppression list is empty (no clients yet, so that is fine for now)")
        notes.append("suppression")

    # --- campaigns -----------------------------------------------------
    croot = os.path.join(pipeline, "campaigns")
    campaigns = sorted(d for d in os.listdir(croot)) if os.path.isdir(croot) else []
    live = []
    if not campaigns:
        line(WARN, "No campaigns yet", "pipeline-init.py <workspace> --campaign <slug> --owner agency")
    for cid in campaigns:
        c, _ = read_json(os.path.join(croot, cid, "campaign.json"))
        if not c:
            line(BAD, f"{cid}: campaign.json unreadable")
            problems.append(cid)
            continue
        dry = c.get("dry_run") is not False
        state = "DRY RUN" if dry else "LIVE - will really send"
        line(OK if dry else WARN, f"{cid}: {c.get('status', '?')}, {state}")
        if not dry:
            live.append(cid)

    # --- the bottom line ------------------------------------------------
    print("-" * 60)
    halted = os.path.exists(os.path.join(pipeline, "HALT"))
    enabled = cfg.get("enabled") is True

    if halted:
        print("SENDING: STOPPED. The kill switch (pipeline/HALT) is engaged.")
        print("         Nothing will send until someone removes that file deliberately.")
    elif not enabled:
        print("SENDING: OFF. `enabled` is false in pipeline-config.json - the shipped default.")
        print("         Nothing can send. This is the correct state until you have done a dry run.")
    elif not live:
        print("SENDING: ON, but every campaign is in dry run. Still nothing transmits.")
    else:
        print(f"SENDING: LIVE for {', '.join(live)}. Real email will go to real people.")
        print("         Stop everything instantly with:  touch " +
              os.path.join(pipeline, "HALT"))

    if problems:
        print(f"\n{len(problems)} thing(s) to fix above before this will work.")
        return 1
    print("\nEverything checks out." + (" Google sign-in is the only thing this cannot verify - "
          "you will find out the first time SCOUT uses it." if not problems else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
