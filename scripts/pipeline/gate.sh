#!/bin/sh
# Launcher for send-gate.py. POSIX sh, no bashisms.
#
# Why this wrapper exists: the hook cannot just say `python3 send-gate.py`.
# On Windows, `python3` is frequently the Microsoft Store alias stub — it resolves on PATH,
# prints "Python was not found", and exits non-zero WITHOUT running anything. Claude Code
# treats a non-zero exit that is not exactly 2 as a non-blocking error, so the gate would be
# skipped and the send would proceed ungated. A safety control that silently fails open is
# worse than no safety control, because you believe you have one.
#
# So: find an interpreter that actually executes, and if none does, fail CLOSED for anything
# that looks like a send while staying out of the way of everything else.

DIR=$(dirname "$0")
payload=$(cat)

for c in python3 python py; do
    command -v "$c" >/dev/null 2>&1 || continue
    # Verify it really runs. This is what filters out the Store stub.
    "$c" -c "" >/dev/null 2>&1 || continue
    printf '%s' "$payload" | "$c" "$DIR/send-gate.py"
    exit $?
done

# No working Python. Reads, searches and form calls are none of our business — let them through
# rather than breaking Semrush and every other connector over a missing dependency.
if printf '%s' "$payload" | grep -qiE 'send_gmail|send_email|send_message|send_mail|gmail_send|people_match|bulk_match|_enrich'; then
    echo "ADVERT360 send gate: no working Python interpreter was found on PATH, so the outbound send caps, suppression list and dedupe ledger cannot be checked. Blocking this send. Install Python 3.8+ and make sure 'python' or 'python3' actually runs. On Windows, 'python3' is often the Microsoft Store alias stub, which does not." >&2
    exit 2
fi
exit 0
