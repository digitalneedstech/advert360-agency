#!/bin/sh
# Run a pipeline script with whichever Python actually works on this machine.
#
#   sh run.sh check-setup.py <workspace>
#   sh run.sh pipeline-init.py <workspace> --campaign saas-founders --owner agency
#
# Why this exists: skills cannot hardcode `python3`. On Windows that name is frequently the
# Microsoft Store alias stub, which resolves on PATH, prints "Python was not found", and exits
# non-zero without running anything. An agent that ran `python3 pipeline-init.py` would report a
# confusing failure to an operator whose Python is installed and fine.
#
# Resolves python3 -> python -> py, verifying each actually executes, and says something useful
# if none do.

DIR=$(dirname "$0")
SCRIPT=$1
if [ -z "$SCRIPT" ]; then
    echo "usage: run.sh <script.py> [args...]" >&2
    exit 2
fi
shift

if [ ! -f "$DIR/$SCRIPT" ]; then
    echo "run.sh: no such script: $DIR/$SCRIPT" >&2
    exit 2
fi

for c in python3 python py; do
    command -v "$c" >/dev/null 2>&1 || continue
    "$c" -c "" >/dev/null 2>&1 || continue
    exec "$c" "$DIR/$SCRIPT" "$@"
done

echo "run.sh: no working Python interpreter found on PATH. Install Python 3.8+. On Windows, note that 'python3' is often the Microsoft Store alias stub, which resolves but does not run - disable it under Settings > Apps > Advanced app settings > App execution aliases." >&2
exit 2
